"""Rubrique « Paramètres » (demande du 15/12/2026) : le thème du site et les autres réglages
personnels (mot de passe, double vérification) réunis sur une page, avec son entrée de menu.
Les visiteurs non connectés gardent le choix du thème dans l'en-tête (ils n'ont pas de menu)."""

from html import unescape

import pytest
from django.test import Client, RequestFactory, override_settings


@pytest.fixture
def compte(db):
    from apps.comptes.models import Compte

    c = Compte.objects.create_user("2015-01AS-0157", "MotDePasse!2026")
    c.doit_changer_mot_de_passe = False
    c.save()
    return c


def _client(compte):
    c = Client()
    c.force_login(compte)
    return c


def _html(reponse):
    assert reponse.status_code == 200
    return unescape(reponse.content.decode())


def test_page_reservee_aux_connectes(client, db):
    r = client.get("/parametres/")
    assert r.status_code == 302 and "/connexion/" in r.url


def test_page_parametres(compte):
    html = _html(_client(compte).get("/parametres/"))
    main = html[html.index("<main") :]
    assert "<h1>Paramètres</h1>" in main
    # Thème : les cinq choix, dans la page (et plus dans l'en-tête une fois connecté).
    assert 'id="theme-selection"' in main
    for theme in ("clair", "auto", "sombre", "contraste", "sepia"):
        assert f'value="{theme}"' in main
    assert html.count('id="theme-selection"') == 1
    # Mot de passe.
    assert 'href="/mot-de-passe/changer/"' in main
    # Double vérification : seulement pour les comptes concernés.
    assert "Double vérification" not in main


def test_double_verification_pour_les_comptes_concernes(compte, monkeypatch):
    from apps.comptes import views

    monkeypatch.setattr(views, "doit_verifier", lambda user: True)
    html = _html(_client(compte).get("/parametres/"))
    assert "Double vérification" in html and "pas encore activée" in html


def test_theme_dans_l_en_tete_seulement_pour_les_visiteurs(client, compte):
    entete = _html(client.get("/connexion/")).split("</header>")[0]
    assert 'class="selecteur-theme"' in entete
    entete = _html(_client(compte).get("/parametres/")).split("</header>")[0]
    assert "selecteur-theme" not in entete


def test_rubrique_parametres_dans_le_menu(compte):
    from apps.bureaux.menu import construire_menu

    requete = RequestFactory().get("/parametres/")
    requete.user = compte
    menu = construire_menu(requete)
    dernier = menu[-1]
    assert dernier.titre == "Paramètres" and dernier.icone == "parametres" and dernier.direct
    assert dernier.liens[0].url == "/parametres/" and dernier.liens[0].actif


@override_settings(DOUBLE_VERIFICATION_BN=False)
def test_menu_rendu_avec_l_engrenage(compte):
    html = _html(_client(compte).get("/parametres/"))
    menu = html[html.index('<nav class="menu"') :]
    assert "img/icones.svg#parametres" in menu and ">Paramètres<" in menu


def test_filigrane_sans_carre_blanc_en_theme_sombre(client, db):
    """Le logo du filigrane a un fond transparent : plus de carré clair sur les thèmes sombres."""
    from pathlib import Path

    from django.conf import settings
    from PIL import Image

    html = _html(client.get("/connexion/"))
    assert "img/logo-armee-du-salut-filigrane.png" in html
    logo = Image.open(Path(settings.BASE_DIR) / "static/img/logo-armee-du-salut-filigrane.png")
    assert logo.mode == "RGBA" and logo.getpixel((2, 2))[3] == 0  # coin transparent
    assert logo.getpixel((logo.width // 2, logo.height // 2))[3] == 255  # écusson intact
