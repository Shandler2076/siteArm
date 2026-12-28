"""Exports officiels : liste des membres (PDF, Excel) et page de statistiques (PDF)."""

import datetime
import io

from django.utils import timezone
from openpyxl.styles import Font
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from apps.bureaux.perimetre import Unite
from apps.comptes.conception import nouveau_classeur, nouveau_pdf
from apps.listes.colonnes import COLONNES_LISTE, lignes, preparer
from apps.listes.filtres import membres_filtres, resume_filtres
from apps.membres.models import Statut
from apps.membres.pdf import GRIS, MARINE, OR, _ajuste, _polices

MARGE = 16 * mm
LARGEUR_PORTRAIT = A4[0] - 2 * MARGE  # 178 mm
LARGEUR_PAYSAGE = A4[1] - 2 * MARGE  # 265 mm


def _horodatage() -> str:
    maintenant = timezone.localtime()
    return f"Généré le {maintenant:%d/%m/%Y} à {maintenant:%H:%M}"


def _texte(v) -> str:
    return "" if v is None else str(v)


def entete_officiel(c: canvas.Canvas, titre: str, sous_titres: list[str], larg, haut) -> float:
    """En-tête commun de l'Église (`apps/membres/entete.py`, 20/11/2026), puis les sous-titres
    et un filet doré. Renvoie la hauteur où commence le contenu."""
    from apps.membres.entete import entete_eglise

    petit = min(larg, haut) < 140 * mm  # reçu (A6)
    hauteur = 22 * mm if petit else 30 * mm
    marge = 8 * mm if petit else MARGE
    y = entete_eglise(c, larg, haut, titre, hauteur=hauteur, marge=marge) - 2 * mm
    c.setFillColor(MARINE)
    c.setFont("Sans", 9)
    for ligne in sous_titres:
        c.drawString(marge, y, _ajuste(ligne, "Sans", 9, larg - 2 * marge))
        y -= 4.5 * mm
    c.setStrokeColor(OR)
    c.setLineWidth(1.2)
    c.line(marge, y, larg - marge, y)
    return y - 6 * mm


def pied_de_page(c: canvas.Canvas, numero: int, larg) -> None:
    c.setFillColor(GRIS)
    c.setFont("Sans", 8)
    c.drawString(MARGE, 10 * mm, _horodatage())
    c.drawRightString(larg - MARGE, 10 * mm, f"Page {numero}")


def _en_tete_liste(unite: Unite, form, total: int) -> tuple[str, list[str]]:
    titre = f"Liste des membres — {unite.libelle}"
    sous = ["Filtres : " + " ; ".join(resume_filtres(form))]
    sous.append(f"{total} membre{'s' if total > 1 else ''}")
    return titre, sous


def liste_pdf(unite: Unite, form, aujourdhui: datetime.date) -> tuple[bytes, int]:
    _polices()
    colonnes = form.cleaned_data["colonnes"]
    qs = membres_filtres(unite, form.cleaned_data, aujourdhui)
    total = qs.count()
    largeurs = [COLONNES_LISTE[k][1] * mm for k in colonnes]
    somme = sum(largeurs)
    taille = A4 if somme <= LARGEUR_PORTRAIT else landscape(A4)
    utile = taille[0] - 2 * MARGE
    if somme > utile:
        largeurs = [w * utile / somme for w in largeurs]
    larg, haut = taille
    tampon = io.BytesIO()
    c = nouveau_pdf(tampon, pagesize=taille)
    titre, sous = _en_tete_liste(unite, form, total)
    c.setTitle(titre)
    numero = 1

    def nouvelle_page() -> float:
        y = entete_officiel(c, titre, sous, larg, haut)
        c.setFillColor(MARINE)
        c.setFont("Sans-Gras", 8.5)
        x = MARGE
        for k, w in zip(colonnes, largeurs, strict=True):
            c.drawString(x, y, _ajuste(COLONNES_LISTE[k][0], "Sans-Gras", 8.5, w - 2 * mm))
            x += w
        return y - 6 * mm

    y = nouvelle_page()
    for rangee in lignes(preparer(qs, aujourdhui).iterator(chunk_size=500), colonnes, aujourdhui):
        if y < 18 * mm:
            pied_de_page(c, numero, larg)
            c.showPage()
            numero += 1
            y = nouvelle_page()
        c.setFillColor(MARINE)
        c.setFont("Sans", 8.5)
        x = MARGE
        for v, w in zip(rangee, largeurs, strict=True):
            c.drawString(x, y, _ajuste(_texte(v), "Sans", 8.5, w - 2 * mm))
            x += w
        y -= 5.5 * mm
    pied_de_page(c, numero, larg)
    c.showPage()
    c.save()
    return tampon.getvalue(), total


def liste_excel(unite: Unite, form, aujourdhui: datetime.date) -> tuple[bytes, int]:
    colonnes = form.cleaned_data["colonnes"]
    qs = membres_filtres(unite, form.cleaned_data, aujourdhui)
    classeur = nouveau_classeur()
    ws = classeur.active
    ws.title = "Membres"
    # En-tête commun de l'Église (20/11/2026), puis le tableau.
    from apps.membres.entete import entete_excel

    ligne = entete_excel(
        ws,
        f"Liste des membres — {unite.libelle}",
        [_horodatage(), "Filtres : " + " ; ".join(resume_filtres(form))],
        len(colonnes),
    )
    for i, k in enumerate(colonnes, start=1):
        cellule = ws.cell(row=ligne, column=i, value=COLONNES_LISTE[k][0])
        cellule.font = Font(bold=True)
        colonne = ws.column_dimensions[cellule.column_letter]
        colonne.width = max(colonne.width or 0, COLONNES_LISTE[k][1] * 0.6)  # place des logos
    total = 0
    rangees = lignes(preparer(qs, aujourdhui).iterator(chunk_size=500), colonnes, aujourdhui)
    for n, rangee in enumerate(rangees, start=ligne + 1):
        total += 1
        for i, v in enumerate(rangee, start=1):
            cellule = ws.cell(row=n, column=i, value=v)
            if isinstance(v, str):
                cellule.data_type = "s"  # jamais de formule (ex. nom saisi « =… »)
    ws.freeze_panes = f"A{ligne + 1}"
    tampon = io.BytesIO()
    classeur.save(tampon)
    return tampon.getvalue(), total


def statistiques_pdf(
    unite: Unite, sections, statuts: list[str], tableaux=(), filtres: list[str] = ()
) -> bytes:
    _polices()
    larg, haut = A4
    tampon = io.BytesIO()
    c = nouveau_pdf(tampon, pagesize=A4)
    titre = f"Statistiques — {unite.libelle}"
    libelles = dict(Statut.choices)
    sous = ["Statut : " + (", ".join(str(libelles[s]) for s in statuts) or "tous")]
    if filtres:
        sous.append("Filtres : " + " ; ".join(filtres))
    c.setTitle(titre)
    numero = 1
    y = entete_officiel(c, titre, sous, larg, haut)
    for section in sections:
        besoin = (len(section.cellules) + 2) * 6 * mm
        if y - besoin < 18 * mm and besoin < haut - 60 * mm:
            pied_de_page(c, numero, larg)
            c.showPage()
            numero += 1
            y = entete_officiel(c, titre, sous, larg, haut)
        c.setFillColor(MARINE)
        c.setFont("Sans-Gras", 10.5)
        c.drawString(MARGE, y, section.titre)
        y -= 6.5 * mm
        for cellule in section.cellules:
            if y < 18 * mm:
                pied_de_page(c, numero, larg)
                c.showPage()
                numero += 1
                y = entete_officiel(c, titre, sous, larg, haut)
            c.setFillColor(MARINE)
            c.setFont("Sans", 9.5)
            c.drawString(MARGE + 4 * mm, y, _ajuste(cellule.libelle, "Sans", 9.5, 120 * mm))
            c.setFont("Sans-Gras", 9.5)
            c.drawRightString(MARGE + 150 * mm, y, str(cellule.nombre))
            y -= 5.5 * mm
        y -= 4 * mm
    pied_de_page(c, numero, larg)
    c.showPage()
    for tableau in tableaux:
        numero += 1
        _dessiner_tableau(c, tableau, titre, sous, numero)
    c.save()
    return tampon.getvalue()


def _dessiner_tableau(c: canvas.Canvas, tableau, titre: str, sous: list[str], numero: int) -> int:
    """Un tableau croisé (grade × …) sur sa propre page, en paysage s'il est large."""
    taille = A4 if len(tableau.colonnes) <= 7 else landscape(A4)
    c.setPageSize(taille)
    larg, haut = taille
    premiere = 48 * mm
    largeur_col = max(11 * mm, (larg - 2 * MARGE - premiere) / max(len(tableau.colonnes), 1))
    police = 8 if largeur_col >= 16 * mm else 7

    def entete() -> float:
        y = entete_officiel(c, titre, sous, larg, haut)
        c.setFillColor(MARINE)
        c.setFont("Sans-Gras", 10.5)
        c.drawString(MARGE, y, tableau.titre)
        y -= 7 * mm
        c.setFont("Sans-Gras", police)
        for i, libelle in enumerate(tableau.colonnes):
            x = MARGE + premiere + (i + 1) * largeur_col - 1 * mm
            c.drawRightString(x, y, _ajuste(libelle, "Sans-Gras", police, largeur_col - 2 * mm))
        return y - 5.5 * mm

    y = entete()
    for libelle, cellules in tableau.lignes:
        if y < 18 * mm:
            pied_de_page(c, numero, larg)
            c.showPage()
            numero += 1
            y = entete()
        c.setFillColor(MARINE)
        c.setFont("Sans", police + 1)
        c.drawString(MARGE, y, _ajuste(libelle, "Sans", police + 1, premiere - 2 * mm))
        for i, cellule in enumerate(cellules):
            gras = i == len(cellules) - 1
            c.setFont("Sans-Gras" if gras else "Sans", police + 1)
            c.drawRightString(
                MARGE + premiere + (i + 1) * largeur_col - 1 * mm, y, str(cellule.nombre)
            )
        y -= 5.5 * mm
    pied_de_page(c, numero, larg)
    c.showPage()
    return numero
