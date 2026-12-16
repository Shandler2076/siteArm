"""Navigation fluide (16/12/2026) : bouton « Retour » vers la page parente, pas d'animation
rejouée au retour arrière."""

import re

import pytest
from django.test import Client


def _client(membre):
    c = Client()
    c.force_login(membre.compte)
    return c


def _retour(html):
    m = re.search(r'<a class="retour" href="([^"]+)" data-parent-titre="([^"]*)"', html)
    assert m, "lien « Retour » introuvable"
    return m.group(1), m.group(2)


def test_retour_d_une_fiche_mene_a_la_liste_des_membres(monde):
    cle = f"paroisse-{monde['P1'].pk}"
    html = _client(monde["sec_p1"]).get(f"/bureau/{cle}/membres/{monde['m1'].matricule}/")
    assert _retour(html.content.decode()) == (f"/bureau/{cle}/membres/", "Membres")


def test_retour_par_defaut_vers_ma_page(monde):
    html = _client(monde["m1"]).get("/membres/ma-fiche/").content.decode()
    assert _retour(html) == ("/", "Ma page")


@pytest.mark.parametrize("adresse", ["/membres/ma-fiche/", "/connexion/"])
def test_animations_coupees_au_retour_arriere(client, monde, adresse):
    if adresse != "/connexion/":
        client.force_login(monde["m1"].compte)
    html = client.get(adresse).content.decode()
    tete = html.split("</head>")[0]
    assert "sans-animation" in tete and "back_forward" in tete
    assert re.search(r'<script nonce="[^"]+">[^<]*sans-animation', tete)
