"""Copie des sauvegardes sur le disque du BNC (18/12/2026) : le programme Windows du Bureau
National de Commandement télécharge les sauvegardes, vérifie leur empreinte, puis signale au site
« copie reçue ». La page « Santé du site » et le résumé du lundi alertent si le BNC n'est pas
venu depuis plus de 8 jours."""

# ruff: noqa: F811
import datetime
import json

import pytest
from django.test import Client
from django.utils import timezone

from apps.bureaux.tests.conftest import (  # noqa: F401
    donner_mandat,
    monde,
    nouveau_membre,
    territoire,
)
from apps.journal.lecture import lire
from apps.journal.models import COPIE_BNC_RECUE, EntreeJournal
from apps.securite import sante

URL = "/securite/copie-recue/"
JETON = "jeton-de-test-0123456789abcdef0123456789"
NOM = "siteArm-sauvegarde-2026-12-18_02h30.tar.gz.gpg"
EMPREINTE = "a" * 64


@pytest.fixture(autouse=True)
def _reglages(settings, tmp_path):
    settings.DOUBLE_VERIFICATION_BN = False
    settings.JETON_COPIE_BNC = JETON
    settings.FICHIER_ETAT_SAUVEGARDE = str(tmp_path / "derniere-sauvegarde.txt")


def _envoyer(corps=None, jeton=JETON, client=None):
    corps = corps if corps is not None else {"fichier": NOM, "sha256": EMPREINTE, "taille": 1234}
    entetes = {"HTTP_AUTHORIZATION": f"Bearer {jeton}"} if jeton else {}
    return (client or Client()).post(
        URL, data=json.dumps(corps), content_type="application/json", **entetes
    )


@pytest.mark.django_db
def test_sans_jeton_regle_la_page_n_existe_pas(settings):
    settings.JETON_COPIE_BNC = ""
    assert _envoyer().status_code == 404


@pytest.mark.django_db
def test_mauvais_jeton_ou_absent_refuse():
    assert _envoyer(jeton="faux").status_code == 403
    assert _envoyer(jeton="").status_code == 403
    assert not EntreeJournal.objects.filter(action=COPIE_BNC_RECUE).exists()


@pytest.mark.django_db
def test_get_refuse():
    assert Client().get(URL, HTTP_AUTHORIZATION=f"Bearer {JETON}").status_code == 405


@pytest.mark.django_db
@pytest.mark.parametrize(
    "corps",
    [
        {"fichier": "../../etc/passwd", "sha256": EMPREINTE, "taille": 1},
        {"fichier": NOM, "sha256": "pas-une-empreinte", "taille": 1},
        {"fichier": NOM, "sha256": EMPREINTE, "taille": -5},
        "pas du json",
    ],
)
def test_contenu_invalide(corps):
    assert _envoyer(corps).status_code == 400
    assert not EntreeJournal.objects.filter(action=COPIE_BNC_RECUE).exists()


@pytest.mark.django_db
def test_copie_recue_inscrite_au_journal():
    r = _envoyer()
    assert r.status_code == 200
    e = EntreeJournal.objects.get(action=COPIE_BNC_RECUE)
    assert e.auteur is None
    assert e.details["fichier"] == NOM and e.details["taille"] == 1234
    texte = lire([e])[0].texte
    assert "disque du Bureau National de Commandement" in texte and NOM in texte


@pytest.mark.django_db
def test_empreinte_comparee_a_celle_du_serveur(tmp_path):
    (tmp_path / f"{NOM}.sha256").write_text(f"{'b' * 64}  {NOM}\n")
    assert _envoyer().status_code == 409  # le BNC a une copie abîmée : pas d'accusé
    assert not EntreeJournal.objects.filter(action=COPIE_BNC_RECUE).exists()
    assert _envoyer({"fichier": NOM, "sha256": "B" * 64, "taille": 9}).status_code == 200


@pytest.mark.django_db
def test_page_exemptee_de_csrf():
    c = Client(enforce_csrf_checks=True)
    assert _envoyer(client=c).status_code == 200


@pytest.mark.django_db
def test_etat_copie_bnc(settings, monkeypatch):
    settings.JETON_COPIE_BNC = ""
    assert sante.etat_copie_bnc()["suivie"] is False
    settings.JETON_COPIE_BNC = JETON
    e = sante.etat_copie_bnc()
    assert e["suivie"] and e["date"] is None and e["trop_ancienne"]
    _envoyer()
    e = sante.etat_copie_bnc()
    assert e["nom"] == NOM and not e["trop_ancienne"]
    plus_tard = timezone.now() + datetime.timedelta(days=9)
    monkeypatch.setattr(sante.timezone, "now", lambda: plus_tard)
    assert sante.etat_copie_bnc()["trop_ancienne"]


@pytest.mark.django_db
def test_resume_et_page_sante(monde, nouveau_membre, donner_mandat):
    assert "AUCUNE copie sur le disque du BNC" in sante.resume_de_la_semaine()
    _envoyer()
    assert "copie sur le disque du BNC le" in sante.resume_de_la_semaine()
    p = nouveau_membre(monde["P1"], "President")
    donner_mandat(p, "Président")
    c = Client()
    c.force_login(p.compte)
    html = c.get("/securite/sante/").content.decode()
    assert "Copie sur le disque du BNC" in html and NOM in html
