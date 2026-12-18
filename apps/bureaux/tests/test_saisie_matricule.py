"""Saisie simplifiée du matricule partout où il faut taper un matricule exact (18/12/2026,
demande du mainteneur) : on tape les chiffres, les tirets et « AS » s'ajoutent (page) ; le
serveur accepte aussi « 2015030001 » ou « 2015 03 0001 » sans JavaScript."""

import re
from html import unescape
from pathlib import Path

import pytest
from django.conf import settings as reglages
from django.test import Client


def _client(membre):
    c = Client()
    c.force_login(membre.compte)
    return c


def _sans_tirets(matricule):
    return re.sub(r"\D", "", matricule)  # « 2015-03AS-0001 » → « 2015030001 »


def test_verifier_avec_les_chiffres_seulement(monde, nouveau_membre, donner_mandat):
    sec_p4 = nouveau_membre(monde["P4"], "SecWeme")
    donner_mandat(sec_p4, "Secrétaire paroissial", monde["P4"])
    c = _client(sec_p4)
    assert 'data-format="matricule"' in c.get("/bureau/verifier/").content.decode()
    m1 = monde["m1"]
    r = c.post(
        "/bureau/verifier/",
        {"matricule": _sans_tirets(m1.matricule), "motif": "visite"},
        follow=True,
    )
    assert m1.nom_complet in unescape(r.content.decode())


def test_mutation_avec_les_chiffres_seulement(monde):
    c = _client(monde["sec_p1"])
    url = f"/bureau/paroisse-{monde['P1'].pk}/mutations/nouvelle/"
    assert 'data-format="matricule"' in c.get(url).content.decode()
    m2 = monde["m2"]
    r = c.post(url, {"matricule": _sans_tirets(m2.matricule)}, follow=True)
    assert m2.nom_complet in unescape(r.content.decode())


def test_payer_pour_avec_les_chiffres_seulement(monde):
    c = _client(monde["m1"])
    assert 'data-format="matricule"' in c.get("/tresorerie/payer-pour/").content.decode()
    m2 = monde["m2"]
    r = c.post("/tresorerie/payer-pour/", {"matricule": _sans_tirets(m2.matricule)}, follow=True)
    assert "Test B." in unescape(r.content.decode())  # confirmation réduite : prénom + initiale


@pytest.mark.parametrize(
    "gabarit",
    [
        "bureaux/bn_installer.html",
        "bureaux/bn_pourvoir.html",
        "bureaux/bn_remplacer.html",
        "bureaux/bn_delegations.html",
        "tresorerie/payer_pour.html",
    ],
)
def test_champs_de_matricule_des_bureaux_mis_en_forme(gabarit):
    """Chaque case où l'on tape un matricule exact (installer un bureau, pourvoir un poste,
    remplacer un titulaire, déléguer) porte la mise en forme automatique."""
    source = (Path(reglages.BASE_DIR) / "templates" / gabarit).read_text(encoding="utf-8")
    champs = [
        c
        for c in re.findall(r"<input[^>]*>", source)
        if ("atricule" in c or "Ex. 20" in c) and 'type="hidden"' not in c
    ]
    assert champs, gabarit
    for champ in champs:
        assert 'data-format="matricule"' in champ, champ
