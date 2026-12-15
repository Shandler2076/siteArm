"""Export Word modifiable des quatre formes administratives de courrier."""

import io
from html.parser import HTMLParser

import segno
from django.utils import formats, timezone
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

from apps.courrier import services
from apps.courrier.models import FormeDocument
from apps.courrier.pdf import LIGNES_FIXES, LOGO_EN_TETE, PIED, url_verification
from apps.membres.pdf import LOGO_AS

BLEU = "14284B"
OR = "F2C230"
JAUNE = "F7D417"
ORANGE = "F29A1F"
BORDEAUX = "7A1F2B"
POLICE = "Times New Roman"
LARGEUR_CORPS = Inches(6.3)
FORMES_ADMINISTRATIVES = {
    FormeDocument.LETTRE_SERVICES,
    FormeDocument.LETTRE_PERSONNELLE,
    FormeDocument.NOTE_SERVICE,
    FormeDocument.COMPTE_RENDU,
}


class _TexteFormate(HTMLParser):
    """Transcrit les seules marques de mise en forme produites par services.mise_en_forme."""

    def __init__(self, paragraphe):
        super().__init__(convert_charrefs=True)
        self.paragraphe = paragraphe
        self.styles = [(False, False, False, "")]

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.paragraphe.add_run().add_break()
            return
        if tag in {"b", "i", "u"}:
            gras, italique, souligne, _ = self.styles[-1]
            self.styles.append(
                (
                    gras or tag == "b",
                    italique or tag == "i",
                    souligne or tag == "u",
                    tag,
                )
            )

    def handle_endtag(self, tag):
        if len(self.styles) > 1 and self.styles[-1][3] == tag:
            self.styles.pop()

    def handle_data(self, data):
        run = self.paragraphe.add_run(data)
        run.bold, run.italic, run.underline, _ = self.styles[-1]
        _police_run(run)


def _police_run(run):
    run.font.name = POLICE
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for nom in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{nom}"), POLICE)


def _fond(cellule, couleur):
    tc_pr = cellule._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), couleur)
    tc_pr.append(shading)


def _fond_paragraphe(paragraphe, couleur):
    p_pr = paragraphe._p.get_or_add_pPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), couleur)
    p_pr.append(shading)


def _marges_cellule(cellule, haut=60, debut=60, bas=60, fin=60):
    tc_pr = cellule._tc.get_or_add_tcPr()
    marges = OxmlElement("w:tcMar")
    for nom, valeur in (
        ("top", haut),
        ("start", debut),
        ("bottom", bas),
        ("end", fin),
    ):
        element = OxmlElement(f"w:{nom}")
        element.set(qn("w:w"), str(valeur))
        element.set(qn("w:type"), "dxa")
        marges.append(element)
    tc_pr.append(marges)


def _sans_bordures(tableau):
    propriete = tableau._tbl.tblPr
    bordures = OxmlElement("w:tblBorders")
    for cote in ("top", "left", "bottom", "right", "insideH", "insideV"):
        bordure = OxmlElement(f"w:{cote}")
        bordure.set(qn("w:val"), "nil")
        bordures.append(bordure)
    propriete.append(bordures)


def _bordure_tableau(tableau, couleur, epaisseur):
    propriete = tableau._tbl.tblPr
    bordures = propriete.find(qn("w:tblBorders"))
    if bordures is None:
        bordures = OxmlElement("w:tblBorders")
        propriete.append(bordures)
    bas = bordures.find(qn("w:bottom"))
    if bas is None:
        bas = OxmlElement("w:bottom")
        bordures.append(bas)
    bas.set(qn("w:val"), "single")
    bas.set(qn("w:sz"), str(epaisseur))
    bas.set(qn("w:color"), couleur)


def _bordure_paragraphe(paragraphe, cote, couleur, epaisseur):
    p_pr = paragraphe._p.get_or_add_pPr()
    bordures = p_pr.find(qn("w:pBdr"))
    if bordures is None:
        bordures = OxmlElement("w:pBdr")
        p_pr.append(bordures)
    bordure = OxmlElement(f"w:{cote}")
    bordure.set(qn("w:val"), "single")
    bordure.set(qn("w:sz"), str(epaisseur))
    bordure.set(qn("w:space"), "3")
    bordure.set(qn("w:color"), couleur)
    bordures.append(bordure)


def _dimension_logo(chemin, max_largeur, max_hauteur):
    from PIL import Image as ImagePIL

    with ImagePIL.open(chemin) as image:
        largeur, hauteur = image.size
    echelle = min(max_largeur / largeur, max_hauteur / hauteur)
    return largeur * echelle, hauteur * echelle


def _ajouter_logo(paragraphe, chemin):
    run = paragraphe.add_run()
    largeur, hauteur = _dimension_logo(chemin, 0.95 * 914400, 0.65 * 914400)
    run.add_picture(str(chemin), width=Inches(largeur / 914400), height=Inches(hauteur / 914400))


def _entete(section, courrier):
    header = section.header
    paragraphe_vide = header.paragraphs[0]
    paragraphe_vide.paragraph_format.space_after = Pt(0)
    paragraphe_vide.paragraph_format.line_spacing = Pt(1)
    if paragraphe_vide.runs:
        paragraphe_vide.runs[0].font.size = Pt(1)

    tableau = header.add_table(rows=1, cols=3, width=LARGEUR_CORPS)
    tableau.alignment = WD_TABLE_ALIGNMENT.CENTER
    tableau.autofit = False
    tableau.columns[0].width = Inches(0.95)
    tableau.columns[1].width = Inches(4.4)
    tableau.columns[2].width = Inches(0.95)
    _sans_bordures(tableau)
    _bordure_tableau(tableau, OR, 18)
    gauche, centre, droite = tableau.rows[0].cells
    for cellule in (gauche, centre, droite):
        cellule.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        _marges_cellule(cellule)
    _fond(gauche, BLEU)
    _fond(centre, BLEU)
    _fond(droite, BLEU)

    for cellule, logo in ((gauche, LOGO_EN_TETE), (droite, LOGO_AS)):
        paragraphe = cellule.paragraphs[0]
        paragraphe.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraphe.paragraph_format.space_after = Pt(0)
        _fond_paragraphe(paragraphe, "FFFFFF")
        if logo.exists():
            _ajouter_logo(paragraphe, logo)

    couleurs = (("FFFFFF", 8.5), (JAUNE, 8.5), (JAUNE, 8.5), (ORANGE, 7))
    for index, (texte, (couleur, taille)) in enumerate(zip(LIGNES_FIXES, couleurs, strict=True)):
        paragraphe = centre.paragraphs[0] if index == 0 else centre.add_paragraph()
        paragraphe.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraphe.paragraph_format.space_after = Pt(0)
        paragraphe.paragraph_format.line_spacing = 1
        run = paragraphe.add_run(texte)
        run.bold = True
        run.font.name = "Arial"
        run.font.size = Pt(taille)
        run.font.color.rgb = RGBColor.from_string(couleur)
    paragraphe = centre.add_paragraph()
    paragraphe.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraphe.paragraph_format.space_after = Pt(0)
    paragraphe.paragraph_format.line_spacing = 1
    run = paragraphe.add_run(courrier.expediteur_libelle)
    run.bold = True
    run.font.name = "Arial"
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor.from_string(OR)


def _pied(section):
    footer = section.footer
    ligne = footer.paragraphs[0]
    ligne.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ligne.paragraph_format.space_before = Pt(0)
    ligne.paragraph_format.space_after = Pt(2)
    _bordure_paragraphe(ligne, "top", BORDEAUX, 12)
    run = ligne.add_run(PIED)
    run.font.name = "Arial"
    run.font.size = Pt(7)
    page = footer.add_paragraph()
    page.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    page.paragraph_format.space_before = Pt(0)
    page.paragraph_format.space_after = Pt(0)
    page_run = page.add_run("Page ")
    page_run.font.name = "Arial"
    page_run.font.size = Pt(7)
    champ = OxmlElement("w:fldSimple")
    champ.set(qn("w:instr"), "PAGE")
    page._p.append(champ)


def _document(courrier):
    document = Document()
    section = document.sections[0]
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.header_distance = Cm(0.3)
    section.footer_distance = Cm(0.8)
    normal = document.styles["Normal"]
    normal.font.name = POLICE
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.first_line_indent = Cm(1.25)
    _entete(section, courrier)
    _pied(section)
    return document


def _paragraphe(document, texte, *, aligne=WD_ALIGN_PARAGRAPH.JUSTIFY, alinea=True):
    paragraphe = document.add_paragraph()
    paragraphe.alignment = aligne
    paragraphe.paragraph_format.line_spacing = 1.15
    paragraphe.paragraph_format.space_after = Pt(6)
    paragraphe.paragraph_format.first_line_indent = Cm(1.25) if alinea else None
    formateur = _TexteFormate(paragraphe)
    formateur.feed(services.mise_en_forme(texte or "").replace("\n", "<br/>"))
    formateur.close()
    return paragraphe


def _paragraphes(document, texte, *, aligne=WD_ALIGN_PARAGRAPH.JUSTIFY, alinea=True):
    for bloc in (texte or "").replace("\r\n", "\n").split("\n\n"):
        bloc = bloc.strip()
        if bloc:
            _paragraphe(document, bloc, aligne=aligne, alinea=alinea)


def _ligne(document, libelle, valeur, *, aligne=WD_ALIGN_PARAGRAPH.LEFT, gras=False):
    if not valeur:
        return
    paragraphe = document.add_paragraph()
    paragraphe.alignment = aligne
    paragraphe.paragraph_format.first_line_indent = None
    paragraphe.paragraph_format.line_spacing = 1.15
    paragraphe.paragraph_format.space_after = Pt(6)
    etiquette = paragraphe.add_run(libelle)
    etiquette.bold = True
    _police_run(etiquette)
    contenu = paragraphe.add_run(str(valeur))
    contenu.bold = gras
    _police_run(contenu)


def _etiquette(document, texte):
    paragraphe = document.add_paragraph()
    paragraphe.paragraph_format.first_line_indent = None
    paragraphe.paragraph_format.space_after = Pt(2)
    run = paragraphe.add_run(texte)
    run.bold = True
    _police_run(run)


def _titre(document, texte):
    paragraphe = document.add_paragraph()
    paragraphe.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraphe.paragraph_format.first_line_indent = None
    paragraphe.paragraph_format.space_before = Pt(5)
    paragraphe.paragraph_format.space_after = Pt(10)
    run = paragraphe.add_run(texte)
    _police_run(run)
    run.bold = True
    run.font.size = Pt(15)
    run.font.color.rgb = RGBColor.from_string(BLEU)


def _date(instant):
    if not instant:
        return "……………"
    if hasattr(instant, "date"):
        instant = timezone.localtime(instant).date()
    return formats.date_format(instant, "j F Y")


def _haut_document(document, courrier):
    tableau = document.add_table(rows=1, cols=2)
    tableau.alignment = WD_TABLE_ALIGNMENT.CENTER
    tableau.autofit = False
    tableau.columns[0].width = Inches(3.8)
    tableau.columns[1].width = Inches(2.5)
    _sans_bordures(tableau)
    gauche, droite = tableau.rows[0].cells
    for cellule in (gauche, droite):
        _marges_cellule(cellule, 0, 0, 0, 0)
        cellule.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    p = gauche.paragraphs[0]
    p.paragraph_format.first_line_indent = None
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(courrier.numero or "Projet — numéro attribué à la signature")
    run.font.size = Pt(9)
    _police_run(run)
    p = gauche.add_paragraph()
    p.paragraph_format.first_line_indent = None
    run = p.add_run(courrier.expediteur_libelle)
    run.bold = True
    _police_run(run)
    p = droite.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.first_line_indent = None
    p.add_run(f"{courrier.lieu}, le {_date(courrier.date_envoi)}")


def _coordonnees(document, valeur, *, alignement=WD_ALIGN_PARAGRAPH.LEFT):
    _paragraphes(document, valeur, aligne=alignement, alinea=False)


def _pieces(document, courrier):
    noms = ", ".join(courrier.pieces.values_list("nom", flat=True))
    if noms:
        _ligne(document, "Pièces jointes : ", noms)


def _image_signature(courrier):
    from PIL import Image as ImagePIL

    champ = courrier.signature.image
    champ.open("rb")
    try:
        image = ImagePIL.open(io.BytesIO(champ.read()), formats=["PNG", "JPEG"])
        image.load()
    finally:
        champ.close()
    image = image.convert("RGBA")
    cadre = image.getchannel("A").getbbox()
    if cadre:
        image = image.crop(cadre)
    image.thumbnail((600, 240))
    fond = ImagePIL.new("RGB", image.size, "white")
    fond.paste(image, mask=image.getchannel("A"))
    sortie = io.BytesIO()
    fond.save(sortie, "PNG")
    sortie.seek(0)
    return sortie


def _qr(courrier):
    sortie = io.BytesIO()
    segno.make(url_verification(courrier), error="m").save(
        sortie, kind="png", scale=6, dark=f"#{BLEU}", border=1
    )
    sortie.seek(0)
    return sortie


def _signature(document, courrier):
    tableau = document.add_table(rows=1, cols=2)
    tableau.alignment = WD_TABLE_ALIGNMENT.CENTER
    tableau.autofit = False
    tableau.columns[0].width = Inches(2.8)
    tableau.columns[1].width = Inches(3.5)
    _sans_bordures(tableau)
    gauche, droite = tableau.rows[0].cells
    for cellule in (gauche, droite):
        cellule.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.BOTTOM
        _marges_cellule(cellule, 0, 0, 0, 0)

    p = droite.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = None
    if courrier.qualite == "po":
        qualite = f"P.O. le {courrier.fonction_signataire}"
    elif courrier.fonction_signataire:
        qualite = f"Le {courrier.fonction_signataire}"
    else:
        qualite = "Le signataire"
    run = p.add_run(qualite)
    run.bold = True
    _police_run(run)

    if courrier.envoye and courrier.signature_id:
        p = droite.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None
        p.add_run().add_picture(_image_signature(courrier), width=Inches(2.0))
        p = droite.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None
        _police_run(p.add_run(courrier.nom_signataire))

        p = gauche.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None
        p.add_run().add_picture(_qr(courrier), width=Inches(0.85))
        p = gauche.add_paragraph(
            "Authenticité : scannez ce code, ou ouvrez la page de vérification du site."
        )
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None
        for run in p.runs:
            run.font.size = Pt(8)
    else:
        p = droite.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None
        p.paragraph_format.space_before = Pt(20)
        p.add_run("________________________________")
        p = droite.add_paragraph("(en attente de signature)")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None
        p = gauche.paragraphs[0]
        p.paragraph_format.first_line_indent = None
        run = p.add_run("PROJET — non signé, non envoyé.")
        run.bold = True


def _signatures_compte_rendu(document, courrier):
    tableau = document.add_table(rows=1, cols=2)
    tableau.alignment = WD_TABLE_ALIGNMENT.CENTER
    tableau.autofit = False
    tableau.columns[0].width = Inches(3.15)
    tableau.columns[1].width = Inches(3.15)
    _sans_bordures(tableau)
    for cellule, titre, nom in (
        (tableau.cell(0, 0), "Secrétaire de séance", courrier.secretaire_seance),
        (tableau.cell(0, 1), "Présidence de séance", courrier.president_seance),
    ):
        _marges_cellule(cellule, 0, 0, 0, 0)
        p = cellule.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None
        run = p.add_run(titre)
        run.bold = True
        _police_run(run)
        p = cellule.add_paragraph("\n\n\n")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None
        p = cellule.add_paragraph(nom)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None


def _contenu_lettre_services(document, courrier):
    if courrier.references:
        _ligne(document, "Références : ", courrier.references)
    _coordonnees(document, courrier.adresse)
    _ligne(document, "Objet : ", courrier.objet, gras=True)
    _paragraphes(document, courrier.texte)
    _pieces(document, courrier)
    _signature(document, courrier)


def _contenu_lettre_personnelle(document, courrier):
    _coordonnees(
        document, courrier.adresse_expediteur, alignement=WD_ALIGN_PARAGRAPH.RIGHT
    )
    if courrier.references:
        _ligne(document, "Références : ", courrier.references)
    _coordonnees(document, courrier.adresse)
    _ligne(document, "Objet : ", courrier.objet, gras=True)
    _coordonnees(document, courrier.formule_appel)
    _paragraphes(document, courrier.introduction)
    _paragraphes(document, courrier.developpement)
    _paragraphes(document, courrier.conclusion)
    _pieces(document, courrier)
    _signature(document, courrier)


def _contenu_note(document, courrier):
    _titre(document, "NOTE DE SERVICE")
    _coordonnees(document, courrier.adresse)
    _ligne(document, "Objet : ", courrier.objet, gras=True)
    _etiquette(document, "Directive")
    _paragraphes(document, courrier.directive)
    if courrier.date_effet:
        _ligne(document, "Date d’effet : ", _date(courrier.date_effet))
    _paragraphes(document, courrier.texte)
    _pieces(document, courrier)
    _signature(document, courrier)
    if courrier.ampliations:
        _etiquette(document, "Ampliations")
        _paragraphes(document, courrier.ampliations, alinea=False)


def _contenu_compte_rendu(document, courrier):
    _titre(document, "COMPTE RENDU DE RÉUNION")
    _ligne(document, "Objet : ", courrier.objet, gras=True)
    for libelle, valeur in (
        ("Date : ", _date(courrier.date_reunion) if courrier.date_reunion else ""),
        ("Heure de début : ", courrier.heure_debut),
        ("Lieu : ", courrier.lieu_reunion),
        ("Présidence : ", courrier.president_seance),
    ):
        _ligne(document, libelle, valeur)
    for libelle, valeur in (
        ("Présents", courrier.presents),
        ("Absents", courrier.absents),
        ("Ordre du jour", courrier.ordre_du_jour),
        ("Décisions", courrier.decisions),
        ("Heure de levée", courrier.heure_levee),
    ):
        if valeur:
            _etiquette(document, libelle)
            _paragraphes(document, valeur)
    _ligne(document, f"Fait à {courrier.lieu}, le ", _date(courrier.date_envoi))
    _signatures_compte_rendu(document, courrier)
    _signature(document, courrier)


def courrier_docx(courrier) -> bytes:
    """Produit un DOCX modifiable à partir des champs enregistrés du courrier."""
    if courrier.forme not in FORMES_ADMINISTRATIVES:
        raise ValueError("L’export Word est réservé aux formes administratives.")

    document = _document(courrier)
    _haut_document(document, courrier)
    contenu = {
        FormeDocument.LETTRE_SERVICES: _contenu_lettre_services,
        FormeDocument.LETTRE_PERSONNELLE: _contenu_lettre_personnelle,
        FormeDocument.NOTE_SERVICE: _contenu_note,
        FormeDocument.COMPTE_RENDU: _contenu_compte_rendu,
    }[courrier.forme]
    contenu(document, courrier)
    sortie = io.BytesIO()
    document.save(sortie)
    return sortie.getvalue()
