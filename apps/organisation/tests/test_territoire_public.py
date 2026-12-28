"""Accueil (28/12/2026) : texte « Notre organisation », textes centrés, et liste publique des
régions, circuits et paroisses ouverte par les trois chiffres de l'accueil."""

from html import unescape
from pathlib import Path

import pytest
from django.conf import settings

from apps.organisation.models import Circuit, Paroisse, Region


@pytest.fixture
def petit_territoire(db):
    r1 = Region.objects.create(code="01", nom="PORTO-NOVO")
    r2 = Region.objects.create(code="02", nom="COTONOU")
    c1 = Circuit.objects.create(region=r1, nom="DAVO")
    c2 = Circuit.objects.create(region=r2, nom="ZOGBO")
    Paroisse.objects.create(circuit=c1, nom="Paroisse Saint Michel de TOKPOTA DAVO")
    Paroisse.objects.create(circuit=c2, nom="Paroisse de ZOGBOHOUE TOTO")
    fermee = Region.objects.create(code="03", nom="ANCIENNE")
    fermee.fermer()
    cf = Circuit.objects.create(region=r1, nom="FERME")
    cf.fermer()
    return r1


def _html(client, url):
    r = client.get(url)
    assert r.status_code == 200, url
    return unescape(r.content.decode())


def test_texte_notre_organisation(client, petit_territoire):
    html = _html(client, "/")
    bloc = html[html.index('id="organisation"') : html.index('id="espace-membres"')]
    debut = "Sur l'ensemble du territoire national béninois, la Congrégation compte à ce jour"
    assert debut in bloc
    assert "2 régions, 2 circuits et 2 paroisses" in bloc
    assert "placé sous l'autorité du" in bloc and "Bureau National de Commandement" in bloc


def test_les_trois_chiffres_ouvrent_la_liste(client, petit_territoire):
    html = _html(client, "/")
    bloc = html[html.index('id="organisation"') : html.index('id="espace-membres"')]
    for vue in ("regions", "circuits", "paroisses"):
        assert f'href="/territoire/?vue={vue}"' in bloc


def test_liste_publique_sans_connexion(client, petit_territoire):
    html = _html(client, "/territoire/")
    assert "PORTO-NOVO" in html and "COTONOU" in html
    assert "ANCIENNE" not in html  # unités fermées : jamais dans la liste publique
    html = _html(client, "/territoire/?vue=circuits")
    assert "DAVO" in html and "ZOGBO" in html and "FERME" not in html
    html = _html(client, "/territoire/?vue=paroisses")
    assert "Paroisse Saint Michel de TOKPOTA DAVO" in html
    assert "Paroisse de ZOGBOHOUE TOTO" in html


def test_vue_inconnue_revient_aux_regions(client, petit_territoire):
    html = _html(client, "/territoire/?vue=<script>")
    assert "PORTO-NOVO" in html and "<script>" not in html.split("<main")[1].split("</main>")[0]


def test_liste_publique_peu_de_requetes(client, petit_territoire, django_assert_max_num_queries):
    for vue in ("regions", "circuits", "paroisses"):
        with django_assert_max_num_queries(8):
            client.get(f"/territoire/?vue={vue}")


def test_textes_de_l_accueil_centres():
    css = (Path(settings.BASE_DIR) / "static/css/ameliorations-site.css").read_text()
    assert "#espace-membres, #informations, #organisation { text-align: center; }" in css
    assert "#espace-membres p, #organisation p, #informations > p { margin-inline: auto; }" in css
