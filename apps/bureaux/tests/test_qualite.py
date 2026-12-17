"""Diagnostic du 17/12/2026, D1 : manques des fiches, chaque chiffre = lignes de la liste."""

import datetime

from django.test import Client

from apps.bureaux.perimetre import Niveau, Unite, membres_visibles
from apps.bureaux.qualite import doublons_probables, filtrer_manque


def test_manques(monde):
    m1 = monde["m1"]
    m1.date_naissance = datetime.date(1990, 1, 1)
    m1.telephone = ""
    m1.save()
    tous = membres_visibles(Unite(Niveau.NATIONAL, None))
    assert m1 not in filtrer_manque(tous, "naissance")
    assert m1 in filtrer_manque(tous, "telephone")
    assert monde["m2"] in filtrer_manque(tous, "photo")
    assert not filtrer_manque(tous, "affectation").exists()


def test_doublons(monde, nouveau_membre):
    jour = datetime.date(1985, 5, 5)
    a = nouveau_membre(monde["P1"], "Houngbo", "Paul")
    b = nouveau_membre(monde["P4"], "HOUNGBO", "paul")
    for m in (a, b):
        m.date_naissance = jour
        m.save()
    groupes = doublons_probables(membres_visibles(Unite(Niveau.NATIONAL, None)))
    assert [{x.pk for x in g} for g in groupes] == [{a.pk, b.pk}]


def test_liste_filtree_du_bureau(monde):
    c = Client()
    c.force_login(monde["sec_p1"].compte)
    url = f"/bureau/paroisse-{monde['P1'].pk}/membres/?manque=naissance"
    html = c.get(url).content.decode()
    assert "sans date de naissance" in html
    assert monde["m1"].matricule in html and monde["m3"].matricule not in html
