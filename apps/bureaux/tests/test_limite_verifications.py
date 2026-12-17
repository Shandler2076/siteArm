"""Diagnostic du 17/12/2026, S1 : « Vérifier un membre » limité à 5 matricules par jour et par
compte ; au-delà, refus et alerte au Bureau National de Commandement (une fois par jour)."""

import datetime
from html import unescape

import pytest
from django.test import Client
from django.utils import timezone

from apps.journal.models import VERIFICATION_MEMBRE, VERIFICATION_REFUSEE, EntreeJournal
from apps.notifications.models import Notification

URL = "/bureau/verifier/"


@pytest.fixture
def scene(monde, nouveau_membre, donner_mandat, settings):
    settings.LIMITE_VERIFICATIONS_JOUR = 5
    t = monde
    sec_p4 = nouveau_membre(t["P4"], "SecWeme")
    donner_mandat(sec_p4, "Secrétaire paroissial", t["P4"])
    president = nouveau_membre(t["P1"], "President")
    donner_mandat(president, "Président")
    autres = [nouveau_membre(t["P1"], f"Visiteur{i}") for i in range(6)]
    c = Client()
    c.force_login(sec_p4.compte)
    return dict(t, sec_p4=sec_p4, president=president, autres=autres, c=c)


def _verifier(c, matricule):
    r = c.post(URL, {"matricule": matricule, "motif": "visite"}, follow=True)
    return unescape(r.content.decode())


def test_cinq_verifications_puis_refus(scene):
    c, autres = scene["c"], scene["autres"]
    for m in autres[:5]:
        assert m.nom_complet in _verifier(c, m.matricule)
    html = _verifier(c, autres[5].matricule)
    assert autres[5].nom_complet not in html
    assert "limite de 5 vérifications" in html
    assert EntreeJournal.objects.filter(action=VERIFICATION_MEMBRE).count() == 5
    refus = EntreeJournal.objects.get(action=VERIFICATION_REFUSEE)
    assert refus.details["saisi"] == autres[5].matricule


def test_le_meme_matricule_ne_recompte_pas(scene):
    c, autres = scene["c"], scene["autres"]
    for m in autres[:5]:
        _verifier(c, m.matricule)
    # Déjà vérifié aujourd'hui : on peut le revoir (le membre est toujours devant soi).
    assert autres[0].nom_complet in _verifier(c, autres[0].matricule)


def test_un_matricule_introuvable_compte(scene):
    c, autres = scene["c"], scene["autres"]
    for i in range(5):
        _verifier(c, f"2015-99AS-{i:04d}")
    assert autres[0].nom_complet not in _verifier(c, autres[0].matricule)


def test_alerte_au_bnc_une_fois_par_jour(scene):
    c, autres, president = scene["c"], scene["autres"], scene["president"]
    for m in autres[:5]:
        _verifier(c, m.matricule)
    _verifier(c, autres[5].matricule)
    _verifier(c, "2015-99AS-0001")
    alertes = Notification.objects.filter(
        destinataire=president.compte, message__contains="limite des vérifications"
    )
    assert alertes.count() == 1
    assert scene["sec_p4"].nom_complet in alertes.get().message
    assert EntreeJournal.objects.filter(action=VERIFICATION_REFUSEE).count() == 2


def test_la_limite_repart_le_lendemain(scene, monkeypatch):
    c, autres = scene["c"], scene["autres"]
    for m in autres[:5]:
        _verifier(c, m.matricule)
    # Le journal est immuable : on avance le début du « jour » plutôt que de vieillir les entrées.
    demain = timezone.now() + datetime.timedelta(seconds=1)
    monkeypatch.setattr("apps.membres.verification._debut_du_jour", lambda: demain)
    assert autres[5].nom_complet in _verifier(c, autres[5].matricule)


def test_le_compteur_est_affiche(scene):
    c, autres = scene["c"], scene["autres"]
    _verifier(c, autres[0].matricule)
    html = unescape(c.get(URL).content.decode())
    assert "Vérifications restantes aujourd'hui : 4 sur 5" in html
