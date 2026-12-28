"""Empreinte du concepteur du site (28/12/2026, choix du mainteneur : pseudo « Shandler2076 »).

SEUL endroit où le nom du concepteur est écrit : pied de chaque page, page « À propos du site »,
propriétés de chaque PDF (« Créateur ») et de chaque classeur Excel produit par le site.
L'auteur officiel des documents reste l'Armée du Salut du Bénin."""

import datetime

CONCEPTEUR = "Shandler2076"
DEBUT_DU_PROJET = datetime.date(2026, 11, 9)
AUTEUR_OFFICIEL = "Armée du Salut du Bénin"
CREATEUR = f"Site de l'Armée du Salut du Bénin — conception et réalisation : {CONCEPTEUR}"


def nouveau_pdf(tampon, pagesize=None, auteur: str = AUTEUR_OFFICIEL):
    """Toile ReportLab marquée : auteur officiel et créateur (le concepteur)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(tampon, pagesize=pagesize or A4)
    c.setAuthor(auteur)
    c.setCreator(CREATEUR)
    return c


def nouveau_classeur():
    """Classeur openpyxl marqué (propriété « Auteur » du fichier)."""
    from openpyxl import Workbook

    wb = Workbook()
    wb.properties.creator = CREATEUR
    wb.properties.lastModifiedBy = CREATEUR
    return wb
