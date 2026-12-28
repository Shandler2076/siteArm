"""Empreinte du concepteur (28/12/2026, choix du mainteneur : A + B + C + F, pseudo Shandler2076).

A : mention en bas de chaque page ; B : page publique « À propos du site » ; C : le concepteur
dans les propriétés de chaque PDF et fichier Excel produit ; F : fichier AUTEURS.md du dépôt."""

import io
import re
from html import unescape
from pathlib import Path

from django.conf import settings

from apps.comptes.conception import CONCEPTEUR, CREATEUR, nouveau_classeur, nouveau_pdf

RACINE = Path(settings.BASE_DIR)
MENTION = "Conception et réalisation : Shandler2076, pour le Bureau National de Commandement"


def test_concepteur_est_le_pseudo():
    assert CONCEPTEUR == "Shandler2076"
    assert "Shandler2076" in CREATEUR


def test_mention_en_bas_de_chaque_page(client, db):
    for url in ("/", "/aide/", "/connexion/", "/protection-des-donnees/", "/a-propos/"):
        html = unescape(client.get(url).content.decode())
        pied = html[html.rindex("<footer") :]
        assert MENTION in pied, url
        assert 'href="/a-propos/"' in pied, url


def test_page_a_propos_publique(client, db):
    r = client.get("/a-propos/")
    assert r.status_code == 200
    html = unescape(r.content.decode())
    assert "À propos du site" in html
    assert "Shandler2076" in html and "09/11/2026" in html
    assert "Bureau National de Commandement" in html


def test_pdf_porte_le_concepteur():
    from pypdf import PdfReader

    tampon = io.BytesIO()
    c = nouveau_pdf(tampon)
    c.drawString(100, 100, "essai")
    c.save()
    infos = PdfReader(io.BytesIO(tampon.getvalue())).metadata
    assert infos.creator == CREATEUR
    assert infos.author == "Armée du Salut du Bénin"


def test_classeur_porte_le_concepteur():
    from openpyxl import load_workbook

    wb = nouveau_classeur()
    tampon = io.BytesIO()
    wb.save(tampon)
    assert load_workbook(io.BytesIO(tampon.getvalue())).properties.creator == CREATEUR


def test_aucun_document_cree_sans_la_marque():
    """Tout PDF et tout classeur passent par nouveau_pdf / nouveau_classeur ; le courrier
    (BaseDocTemplate) reçoit creator=CREATEUR."""
    fautifs = []
    for f in (RACINE / "apps").rglob("*.py"):
        if "tests" in f.parts or f.name == "conception.py":
            continue
        texte = f.read_text(encoding="utf-8")
        if re.search(r"canvas\.Canvas\(|\bWorkbook\(\)", texte):
            fautifs.append(str(f.relative_to(RACINE)))
        if "BaseDocTemplate(" in texte and "creator=CREATEUR" not in texte:
            fautifs.append(str(f.relative_to(RACINE)))
    assert fautifs == []


def test_fichier_auteurs():
    texte = (RACINE / "AUTEURS.md").read_text(encoding="utf-8")
    assert "Shandler2076" in texte and "Bureau National de Commandement" in texte
