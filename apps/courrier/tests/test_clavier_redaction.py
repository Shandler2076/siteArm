"""Clavier goun à l'étape de rédaction (panne signalée le 15/12/2026).

Depuis la refonte du parcours (PR #30), le script de la langue cherchait le choix de police avant
qu'il existe dans la page : il s'arrêtait, et le clavier, caché d'office en français, ne
s'affichait jamais. Décision du mainteneur : dès « Commencer la rédaction », le clavier est
TOUJOURS là, pour l'objet comme pour le texte, quelle que soit la langue."""

import re
from html import unescape

from django.test import Client

from apps.bureaux.perimetre import Niveau, Unite
from apps.courrier import services as s

URL = "/courrier/national/nouveau/"


def _client(membre):
    c = Client()
    c.force_login(membre.compte)
    return c


def _redaction(bn, **en_plus):
    donnees = {
        "type_document": "courrier",
        "mode": "redige",
        "lieu": "Porto-Novo",
        "bureaux": [f"paroisse-{bn['P1'].pk}"],
        "action_etape": "redaction",
    } | en_plus
    r = _client(bn["sn"]).post(URL, donnees)
    assert r.status_code == 200
    return unescape(r.content.decode())


def _balise_clavier(html):
    return re.search(r'<div class="clavier"[^>]*>', html).group(0)


def test_clavier_toujours_visible_a_la_redaction(bn):
    for langue in ("fr", "gun"):
        html = _redaction(bn, langue=langue)
        assert "hidden" not in _balise_clavier(html), langue
        # Il sert l'objet et le texte.
        assert re.search(r'<input name="objet"[^>]*data-clavier', html)
        assert re.search(r'<textarea name="texte"[^>]*data-clavier', html)
        assert "js/clavier-goun.js" in html


def test_script_de_la_langue_attend_toute_la_page(bn):
    """Le choix de police est plus bas que le script : celui-ci doit attendre la page entière
    avant de le chercher, sinon il plante et rien ne marche (police, adresse, clavier)."""
    html = _redaction(bn)
    debut = html.index("closest('form')")  # le script de la langue
    script = html[debut : html.index("</script>", debut)]
    # La recherche de la police est dans demarrer(), lancée une fois la page chargée.
    assert script.index("function demarrer()") < script.index("'#choix-police'")
    assert "addEventListener('DOMContentLoaded', demarrer)" in script


def test_clavier_visible_aussi_pour_corriger_un_courrier(bn):
    c = s.preparer(
        unite=Unite(Niveau.NATIONAL, None),
        nature="lettre",
        objet="Objet",
        texte="Texte",
        bureaux=[f"paroisse-{bn['P1'].pk}"],
        par=bn["sn"].compte,
    )
    s.mettre_en_correction(c, par=bn["sn"].compte)
    r = _client(bn["sn"]).get(f"/courrier/c/{c.pk}/modifier/")
    assert r.status_code == 200
    assert "hidden" not in _balise_clavier(unescape(r.content.decode()))
