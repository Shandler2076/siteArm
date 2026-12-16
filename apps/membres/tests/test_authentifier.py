"""Page publique « Authentifier un document » (16/12/2026, inspirée de service-public.bj).

Chaque document vérifiable (fiche d'identification, autorisation d'événement, courrier envoyé)
porte, sous son code QR, un code de vérification court (12 caractères, sans lettres ambiguës).
Quand le QR est abîmé ou qu'on n'a pas de téléphone, on saisit ce code sur /authentifier/ :
le site renvoie vers la page de vérification du document, avec les mêmes règles (jamais le nom
sur la fiche, jamais le texte du courrier). On ne cherche JAMAIS par le numéro de fiche (suite
prévisible) : seulement par ce code secret.
"""

import re
from html import unescape

import pytest
from django.core.cache import cache
from django.test import Client

from apps.securite.codes import ALPHABET, afficher_code, normaliser_code, nouveau_code


@pytest.fixture(autouse=True)
def _cache_vide():
    cache.clear()
    yield
    cache.clear()


def _html(r):
    return unescape(r.content.decode())


def test_code_court_sans_lettres_ambigues():
    codes = {nouveau_code() for _ in range(200)}
    assert len(codes) == 200
    for code in codes:
        assert re.fullmatch(r"[0-9A-Z]{12}", code)
        assert not set(code) & set("ILOU")
        assert set(code) <= set(ALPHABET)


def test_affichage_et_saisie_tolerante():
    code = "AB12CD34EF56"
    assert afficher_code(code) == "AB12-CD34-EF56"
    assert normaliser_code(" ab12-cd34 ef56 ") == code
    # O lu comme zéro, I et L comme un : le code reste juste malgré la confusion.
    assert normaliser_code("ABI2-CD34-EF56") == code
    assert normaliser_code("ABL2CD34EF56") == code
    assert normaliser_code("AB12CD3OEF56") == "AB12CD30EF56"
    assert normaliser_code("trop court") == ""
    assert normaliser_code("") == ""


def test_page_sans_connexion_avec_formulaire():
    r = Client().get("/authentifier/")
    assert r.status_code == 200
    html = _html(r)
    assert "Authentifier un document" in html and 'name="code"' in html
    assert r["X-Robots-Tag"] == "noindex"


def test_code_d_une_fiche_mene_a_sa_verification(membre_enregistre, compte_bn):
    from apps.membres.authenticite import emettre_fiche

    fiche = emettre_fiche(membre_enregistre.membre, par=compte_bn)
    assert fiche.code and len(fiche.code) == 12
    r = Client().get("/authentifier/", {"code": afficher_code(fiche.code).lower()})
    assert r.status_code == 302 and r["Location"] == f"/membres/verifier/{fiche.jeton}/"


def test_code_inconnu_ou_mal_forme(db):
    html = _html(Client().get("/authentifier/", {"code": "AAAA-BBBB-CCCC"}))
    assert "Aucun document ne correspond" in html
    html = _html(Client().get("/authentifier/", {"code": "12"}))
    assert "12 caractères" in html


def test_le_numero_de_fiche_ne_suffit_pas(membre_enregistre, compte_bn):
    from apps.membres.authenticite import emettre_fiche

    fiche = emettre_fiche(membre_enregistre.membre, par=compte_bn)
    r = Client().get("/authentifier/", {"code": fiche.numero})
    assert r.status_code == 200 and "Aucun document ne correspond" in _html(r)


def test_essais_limites_par_adresse(db):
    client = Client()
    for _ in range(30):
        assert client.get("/authentifier/", {"code": "AAAA-BBBB-CCCC"}).status_code == 200
    r = client.get("/authentifier/", {"code": "AAAA-BBBB-CCCC"})
    assert r.status_code == 429 and "Trop d'essais" in _html(r)


def test_code_imprime_sur_la_fiche(membre_enregistre, compte_bn):
    import io

    from pypdf import PdfReader

    from apps.membres.authenticite import emettre_fiche
    from apps.membres.pdf import fiche_identification_pdf

    fiche = emettre_fiche(membre_enregistre.membre, par=compte_bn)
    pdf = fiche_identification_pdf(membre_enregistre.membre, fiche=fiche)
    texte = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    assert afficher_code(fiche.code) in texte and "/authentifier/" in texte


def test_codes_des_documents_deja_emis_repris(membre_enregistre, compte_bn):
    """Les documents émis avant le 16/12/2026 reçoivent un code (migration)."""
    from apps.membres.authenticite import emettre_fiche
    from apps.membres.models import FicheEmise

    emettre_fiche(membre_enregistre.membre, par=compte_bn)
    assert not FicheEmise.objects.filter(code__isnull=True).exists()


def test_lien_depuis_l_accueil_public(db):
    html = _html(Client().get("/site/"))
    assert 'href="/authentifier/"' in html
