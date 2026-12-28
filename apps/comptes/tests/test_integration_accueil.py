"""Intégration de l'accueil (15/12/2026) : logo 3D dans l'en-tête, écran d'accueil animé avant la
page d'accueil, navigation publique, balises meta, vrai pied de page.

Décisions du mainteneur : liens Mentions légales / Accessibilité / Contact retirés (pages non
écrites) ; « noindex » seulement sur le site d'essai ; écran d'accueil pour tout le monde, avant la
page d'accueil seulement (« / » et « /site/ »)."""

from html import unescape
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client, override_settings


def _html(client, url="/"):
    r = client.get(url)
    assert r.status_code == 200, url
    return unescape(r.content.decode())


def _tete(html):
    return html[: html.index("</head>")]


def _corps(html):
    return html[html.index("<body>") :]


@pytest.fixture
def compte(db):
    from apps.comptes.models import Compte

    c = Compte.objects.create_user("2015-01AS-0157", "MotDePasse!2026")
    c.doit_changer_mot_de_passe = False
    c.save()
    return c


@pytest.fixture
def membre_connecte(compte):
    c = Client()
    c.force_login(compte)
    return c


def test_feuilles_de_style_apres_site_css(client, db):
    tete = _tete(_html(client))
    site = tete.index("css/site")
    assert site < tete.index("css/ameliorations-site") < tete.index("css/logo3d-splash")


@pytest.mark.parametrize("url", ["/", "/site/"])
def test_ecran_d_accueil_avant_la_page_d_accueil(client, db, url):
    html = _html(client, url)
    tete = _tete(html)
    balise = tete[tete.rindex("<script", 0, tete.index("js/splash")) :].split(">", 1)[0]
    assert "defer" not in balise and "async" not in balise
    corps = _corps(html)
    # Juste après <body> : le lien d'évitement, puis l'écran d'accueil.
    assert corps.index('class="lien-evitement"') < corps.index('id="splash"')
    assert corps.index('id="splash"') < corps.index('class="entete"')
    assert 'class="splash__devise"' in corps and "FOI – AMOUR – JUSTICE" in corps


def test_ecran_d_accueil_aussi_pour_un_membre_connecte(membre_connecte):
    html = _html(membre_connecte, "/")
    assert "js/splash" in _tete(html) and 'id="splash"' in html


@pytest.mark.parametrize("url", ["/connexion/", "/protection-des-donnees/"])
def test_pas_d_ecran_d_accueil_ailleurs(client, db, url):
    html = _html(client, url)
    # Sinon, une première visite ici marquerait l'écran « déjà vu » avant l'accueil.
    assert "js/splash" not in html and 'id="splash"' not in html
    assert 'class="lien-evitement"' in html  # le lien d'évitement reste partout


def test_logo_3d_dans_l_en_tete(client, db):
    html = _html(client, "/connexion/")
    entete = html[html.index('class="entete"') : html.index("</header>")]
    assert 'class="marque-logo"' in entete and 'href="/"' in entete
    assert 'class="logo3d' in entete and "img/logo-armee-du-salut" in entete
    assert "<small>Bénin</small>" in entete
    assert "entete__filet" not in html


def test_main_porte_l_ancre_du_lien_d_evitement(client, db):
    html = _html(client)
    assert 'href="#contenu"' in html and 'id="contenu"' in html
    main = html[html.index("<main") :].split(">", 1)[0]
    assert 'id="contenu"' in main


def test_navigation_publique_seulement_hors_connexion(client, membre_connecte):
    html = _html(client)
    nav = html[html.index('class="entete__nav"') : html.index("</nav>")]
    ancres = ("", "#mission", "#organisation", "#espace-membres")
    for ancre in (f'href="/{a}"' for a in ancres):
        assert ancre in nav
    assert 'aria-current="page"' in nav
    assert "entete__nav" not in _html(membre_connecte, "/")
    assert "entete__nav" not in _html(membre_connecte, "/site/")


def test_balises_meta(client, db):
    tete = _tete(_html(client))
    assert '<meta name="description"' in tete
    assert 'property="og:title" content="Armée du Salut du Bénin"' in tete
    assert 'property="og:url" content="http://testserver/"' in tete
    assert 'property="og:image" content="http://testserver/static/img/logo-armee-du-salut' in tete


def test_noindex_seulement_sur_le_site_d_essai(client, db):
    with override_settings(SITE_DEMO=True):
        assert 'name="robots" content="noindex, nofollow"' in _tete(_html(client))
    with override_settings(SITE_DEMO=False):
        assert 'name="robots"' not in _tete(_html(client))


def test_accueil_en_sections_et_pied_de_page_hors_du_main(client, db):
    html = _html(client)
    main = html[html.index("<main") :].split(">", 1)[0]
    assert "page--vitrine" in main
    assert html.index('class="vitrine-grille"') < html.index('id="mission"')
    assert html.index('id="mission"') < html.index('id="organisation"')
    assert 'id="espace-membres"' in html
    assert html.index("</main>") < html.index('<footer class="pied"')
    assert "vitrine-pied" not in html


@pytest.mark.parametrize("url", ["/connexion/", "/protection-des-donnees/"])
def test_vitrine_et_pied_de_page_seulement_sur_l_accueil(client, db, url):
    html = _html(client, url)
    assert "page--vitrine" not in html and '<footer class="pied"' not in html


def test_pied_de_page_sans_lien_mort(client, db):
    html = _html(client)
    pied = html[html.index('<footer class="pied"') : html.index("</footer>")]
    liens = [x.split('"', 1)[0] for x in pied.split('href="')[1:]]
    # 28/12/2026 : « À propos du site », avec la mention du concepteur.
    assert liens == ["/aide/", "/authentifier/", "/protection-des-donnees/", "/a-propos/"]
    for lien in liens:
        assert client.get(lien).status_code == 200
    for absent in ("/mentions-legales/", "/accessibilite/", "/contact/"):
        assert absent not in html


def test_pages_membres_gardent_leur_mise_en_page(membre_connecte):
    html = _html(membre_connecte, "/")
    assert "page--vitrine" not in html and '<footer class="pied"' not in html
    assert 'id="contenu"' in html and 'class="marque-logo"' in html


def test_aucune_trace_de_l_antivirus():
    """Aucune ligne ajoutée par l'antivirus lors d'un copier-coller (consigne du 15/12/2026)."""
    mot = "kasper" + "sky"
    racine = Path(settings.BASE_DIR)
    fautifs = [
        str(f.relative_to(racine))
        for dossier in ("templates", "static", "apps", "config")
        for f in (racine / dossier).rglob("*")
        if f.is_file()
        and f.suffix in (".html", ".css", ".js", ".py", ".txt", ".md")
        and mot in f.read_text(encoding="utf-8", errors="ignore").lower()
    ]
    assert fautifs == []


def test_accueil_titres_centres_et_soulignes_pied_centre():
    """Décision du 16/12/2026 : sur l'accueil, « Notre mission », « Notre organisation »,
    « L'espace des membres » et « Informations » sont centrés et soulignés ; le pied de page
    (nom, devise et les trois liens) est centré."""
    import re
    from pathlib import Path

    from django.conf import settings

    css = (Path(settings.BASE_DIR) / "static/css/ameliorations-site.css").read_text()
    titres = re.search(r"\.vitrine-bloc > h2 \{[^}]*\}", css).group(0)
    assert "text-align: center" in titres
    assert "text-decoration: underline" in titres
    pied = re.search(r"\.pied__contenu \{[^}]*\}", css).group(0)
    assert "text-align: center" in pied
    liens = re.search(r"\.pied ul \{[^}]*\}", css).group(0)
    assert "justify-content: center" in liens


def test_theme_reapplique_au_retour_et_retour_apres_choix(client):
    """17/12/2026 : au retour arrière, la page reprend le thème choisi (cache du navigateur) ;
    dans « Paramètres », le choix du thème ramène à la page d'où l'on venait."""
    from pathlib import Path

    from django.conf import settings

    base = (Path(settings.BASE_DIR) / "templates/base.html").read_text()
    assert 'addEventListener("pageshow"' in base.split("theme-site")[1].split("</script>")[0]
    param = (Path(settings.BASE_DIR) / "templates/comptes/parametres.html").read_text()
    assert '<select id="theme-selection" data-retour-apres-choix>' in param
    js = (Path(settings.BASE_DIR) / "static/js/site.js").read_text()
    assert "retourApresChoix" in js
