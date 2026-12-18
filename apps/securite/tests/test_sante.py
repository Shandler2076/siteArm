"""Diagnostic du 17/12/2026 : page « Santé du site » du BNC (sauvegarde, sécurité de la
semaine, qualité des fiches) et résumé de sécurité chaque lundi (S4, D1)."""

# ruff: noqa: F811
import datetime
import os

import pytest
from axes.models import AccessFailureLog
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.bureaux.tests.conftest import (  # noqa: F401
    compte_technique,
    donner_mandat,
    monde,
    nouveau_membre,
    territoire,
)
from apps.notifications.models import Notification
from apps.securite.sante import etat_sauvegarde

URL = "/securite/sante/"


@pytest.fixture(autouse=True)
def _simple(settings):
    settings.DOUBLE_VERIFICATION_BN = False


@pytest.fixture
def president(monde, nouveau_membre, donner_mandat):
    p = nouveau_membre(monde["P1"], "President")
    donner_mandat(p, "Président")
    return p


def _client(membre):
    c = Client()
    c.force_login(membre.compte)
    return c


def _etat(tmp_path, il_y_a_heures):
    f = tmp_path / "derniere-sauvegarde.txt"
    f.write_text("2026-12-17T02:30:00+0100\nsiteArm-sauvegarde-x.tar.gz.gpg\n")
    t = (timezone.now() - datetime.timedelta(hours=il_y_a_heures)).timestamp()
    os.utime(f, (t, t))
    return f


def test_etat_sauvegarde(settings, tmp_path):
    settings.FICHIER_ETAT_SAUVEGARDE = ""
    assert etat_sauvegarde()["suivie"] is False
    settings.FICHIER_ETAT_SAUVEGARDE = str(_etat(tmp_path, 5))
    e = etat_sauvegarde()
    assert e["suivie"] and not e["trop_ancienne"] and e["nom"].startswith("siteArm-sauvegarde")
    settings.FICHIER_ETAT_SAUVEGARDE = str(_etat(tmp_path, 40))
    assert etat_sauvegarde()["trop_ancienne"]
    settings.FICHIER_ETAT_SAUVEGARDE = str(tmp_path / "absent.txt")
    assert etat_sauvegarde()["trop_ancienne"]  # suivie, mais jamais faite


def test_page_reservee_au_bnc(monde, president):
    assert _client(monde["sec_p1"]).get(URL).status_code == 403
    assert _client(monde["m1"]).get(URL).status_code == 403
    assert _client(president).get(URL).status_code == 200


def test_page_montre_securite_et_qualite(monde, president, settings, tmp_path):
    settings.FICHIER_ETAT_SAUVEGARDE = str(_etat(tmp_path, 50))
    AccessFailureLog.objects.create(
        username="2015-01AS-0009", ip_address="10.1.1.1", user_agent="x", locked_out=True
    )
    html = _client(president).get(URL).content.decode()
    assert "Dernière sauvegarde" in html and "trop ancienne" in html
    assert "Échecs de connexion" in html and "10.1.1.1" in html
    # Chaque chiffre ouvre la liste correspondante (mêmes filtres).
    assert "/bureau/national/membres/?manque=photo" in html
    assert f"/bureau/region-{monde['HOULENOU'].pk}/membres/?manque=naissance" in html


def test_lien_dans_le_menu(monde, president):
    html = _client(president).get("/").content.decode()
    assert 'href="/securite/sante/"' in html


def test_resume_de_la_semaine(monde, president, settings, tmp_path):
    settings.FICHIER_ETAT_SAUVEGARDE = str(_etat(tmp_path, 50))
    for _ in range(3):
        AccessFailureLog.objects.create(
            username="2015-01AS-0009", ip_address="10.1.1.1", user_agent="x", locked_out=False
        )
    call_command("resume_securite")
    n = Notification.objects.get(destinataire=president.compte)
    assert "3 échecs de connexion" in n.message
    assert "TROP ANCIENNE" in n.message
    assert n.lien == URL
