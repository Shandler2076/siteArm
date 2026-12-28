"""PDF d'un courrier ou d'un communiqué, au format du modèle national (séance du 16/11/2026).

Bandeau bleu marine avec filet or (logos, cinq lignes, la dernière au nom du bureau) ; numéro
d'ordre et lieu-date ; objet et ligne d'adresse (« À Monsieur le … », « Hlan … ») ; texte dans la
police et la taille choisies ; signataire avec sa signature déposée, centrée, et un QR code de
vérification ; pied de page au siège national (sans e-mail).
"""

import io
from xml.sax.saxutils import escape

import segno
from django.conf import settings
from django.urls import reverse
from django.utils import formats, timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from apps.comptes.conception import CREATEUR
from apps.courrier import services
from apps.courrier.models import TAILLE_MIN_UNE_PAGE
from apps.membres.pdf import (
    LOGO_AS,
    LOGO_CONGREGATION_SANS_TEXTE,
    MARINE,
    OR,
    STATIQUE,
    _polices,
)
from apps.securite.codes import adresse_authentifier, afficher_code

LOGO_EN_TETE = LOGO_CONGREGATION_SANS_TEXTE  # triangle et deux anges, sans texte (18/11/2026)

# Polices des courriers (décision du 18/11/2026) : (fichier normal, fichier gras).
FICHIERS_POLICES = {  # (normal, gras, italique, gras italique)
    "liberation_serif": (
        "LiberationSerif-Regular",
        "LiberationSerif-Bold",
        "LiberationSerif-Italic",
        "LiberationSerif-BoldItalic",
    ),
    "liberation_sans": (
        "LiberationSans-Regular",
        "LiberationSans-Bold",
        "LiberationSans-Italic",
        "LiberationSans-BoldItalic",
    ),
    "charis": ("CharisSIL-Regular", "CharisSIL-Bold", "CharisSIL-Italic", "CharisSIL-BoldItalic"),
    "gentium": (
        "GentiumPlus-Regular",
        "GentiumPlus-Bold",
        "GentiumPlus-Italic",
        "GentiumPlus-BoldItalic",
    ),
    "noto_serif": (
        "NotoSerif-Regular",
        "NotoSerif-Bold",
        "NotoSerif-Italic",
        "NotoSerif-BoldItalic",
    ),
    "andika": (
        "Andika-Regular",
        "Andika-Bold",
        "Andika-Italic",
        "Andika-BoldItalic",
    ),
    "lato": (
        "Lato-Regular",
        "Lato-Bold",
        "Lato-Italic",
        "Lato-BoldItalic",
    ),
    "carlito": (
        "Carlito-Regular",
        "Carlito-Bold",
        "Carlito-Italic",
        "Carlito-BoldItalic",
    ),
    "caladea": (
        "Caladea-Regular",
        "Caladea-Bold",
        "Caladea-Italic",
        "Caladea-BoldItalic",
    ),
    "crimson_text": (
        "CrimsonText-Regular",
        "CrimsonText-Bold",
        "CrimsonText-Italic",
        "CrimsonText-BoldItalic",
    ),
    "ibm_plex_serif": (
        "IBMPlexSerif-Regular",
        "IBMPlexSerif-Bold",
        "IBMPlexSerif-Italic",
        "IBMPlexSerif-BoldItalic",
    ),
    "pt_serif": (
        "PTSerif-Regular",
        "PTSerif-Bold",
        "PTSerif-Italic",
        "PTSerif-BoldItalic",
    ),
    "pt_sans": (
        "PTSans-Regular",
        "PTSans-Bold",
        "PTSans-Italic",
        "PTSans-BoldItalic",
    ),
    "cousine": (
        "Cousine-Regular",
        "Cousine-Bold",
        "Cousine-Italic",
        "Cousine-BoldItalic",
    ),
    "courier_prime": (
        "CourierPrime-Regular",
        "CourierPrime-Bold",
        "CourierPrime-Italic",
        "CourierPrime-BoldItalic",
    ),
    "comic_neue": (
        "ComicNeue-Regular",
        "ComicNeue-Bold",
        "ComicNeue-Italic",
        "ComicNeue-BoldItalic",
    ),
}
_polices_courrier: set[str] = set()


def police_courrier(cle: str) -> str:
    """Nom ReportLab de la police (enregistrée une seule fois) ; DejaVu si fichier absent."""
    if cle not in FICHIERS_POLICES:
        return "Sans"
    nom = f"Courrier-{cle}"
    if cle not in _polices_courrier:
        dossier = STATIQUE / "fonts" / "courrier"
        fichiers = FICHIERS_POLICES[cle]
        if not (dossier / f"{fichiers[0]}.ttf").exists():
            return "Sans"
        noms = (nom, f"{nom}-Gras", f"{nom}-Italique", f"{nom}-GrasItalique")
        for n, f in zip(noms, fichiers, strict=True):
            chemin = dossier / f"{f}.ttf"
            pdfmetrics.registerFont(
                TTFont(n, str(chemin if chemin.exists() else dossier / f"{fichiers[0]}.ttf"))
            )
        registerFontFamily(nom, normal=noms[0], bold=noms[1], italic=noms[2], boldItalic=noms[3])
        _polices_courrier.add(cle)
    return nom


JAUNE = colors.HexColor("#F7D417")
ORANGE = colors.HexColor("#F29A1F")
BORDEAUX = colors.HexColor("#7A1F2B")
MARGE = 18 * mm
HAUT_BANDEAU = 30 * mm
PIED = (
    "SIÈGE SOCIAL : C/N°135 TOKPOTA DAVO — BP : 800 PORTO-NOVO — "
    "Tél : +229-97-12-1321, +229-67-51-6393"
)
LIGNES_FIXES = [
    "CONGREGATION CHRETIENNE DE L'ORDRE SACRE ETERNEL",
    "DES CHERUBINS ET SERAPHINS ‘’MONT SION’’",
    "DU BENIN",
    "COMITE NATIONAL DE COORDINATION",
]


def url_verification(courrier) -> str:
    return settings.SITE_URL.rstrip("/") + reverse("courrier:verifier", args=[courrier.jeton])


def _oblique(c, x, y, texte, police, taille, couleur, centre=True):
    """Texte penché (les polices embarquées n'ont pas d'italique)."""
    c.saveState()
    c.setFillColor(couleur)
    c.setFont(police, taille)
    c.translate(x, y)
    c.skew(0, 12)
    if centre:
        c.drawCentredString(0, 0, texte)
    else:
        c.drawString(0, 0, texte)
    c.restoreState()


def _bandeau(c, larg, haut, derniere_ligne):
    """Bandeau d'en-tête : à gauche, le logo de la Congrégation (triangle et deux anges, sans
    texte) dans une case à sa forme ; à droite, le logo de l'Armée du Salut ; au centre, les
    cinq lignes."""
    from reportlab.pdfbase.pdfmetrics import stringWidth

    y0 = haut - 8 * mm - HAUT_BANDEAU
    c.setFillColor(MARINE)
    c.rect(8 * mm, y0, larg - 16 * mm, HAUT_BANDEAU, stroke=0, fill=1)
    c.setFillColor(OR)
    c.rect(8 * mm, y0 - 2 * mm, larg - 16 * mm, 2 * mm, stroke=0, fill=1)
    cote = HAUT_BANDEAU - 6 * mm
    # Case de gauche élargie à la forme du logo (option choisie par le mainteneur).
    largeur_gauche = cote
    if LOGO_EN_TETE.exists():
        iw, ih = ImageReader(str(LOGO_EN_TETE)).getSize()
        largeur_gauche = min(cote * iw / ih + 2 * mm, 2.2 * cote)
    x_droite = larg - 11 * mm - cote
    for logo, x, largeur in (
        (LOGO_EN_TETE, 11 * mm, largeur_gauche),
        (LOGO_AS, x_droite, cote),
    ):
        c.setFillColor(colors.white)
        c.rect(x, y0 + 3 * mm, largeur, cote, stroke=0, fill=1)
        if logo.exists():
            c.drawImage(
                ImageReader(str(logo)),
                x + 1 * mm,
                y0 + 4 * mm,
                largeur - 2 * mm,
                cote - 2 * mm,
                mask="auto",
                preserveAspectRatio=True,
            )
    gauche, droite = 11 * mm + largeur_gauche + 3 * mm, x_droite - 3 * mm
    centre, largeur_max = (gauche + droite) / 2, droite - gauche
    y = haut - 8 * mm - 6 * mm
    styles = [
        (colors.white, 8.5),
        (JAUNE, 8.5),
        (JAUNE, 8.5),
        (ORANGE, 7),
    ]
    for texte, (couleur, taille) in zip(LIGNES_FIXES, styles, strict=True):
        while taille > 6 and stringWidth(texte, "Sans-Gras", taille) > largeur_max:
            taille -= 0.25
        _oblique(c, centre, y, texte, "Sans-Gras", taille, couleur)
        y -= 4.6 * mm
    taille = 11
    while taille > 6.5 and stringWidth(derniere_ligne, "Sans-Gras", taille) > largeur_max:
        taille -= 0.25
    c.setFillColor(OR)
    c.setFont("Sans-Gras", taille)
    c.drawCentredString(centre, y - 1 * mm, derniere_ligne)


def _pied(c, larg, numero_page):
    c.setStrokeColor(BORDEAUX)
    c.setLineWidth(1.6)
    c.line(MARGE, 15 * mm, larg - MARGE, 15 * mm)
    c.setLineWidth(0.5)
    c.line(MARGE, 14 * mm, larg - MARGE, 14 * mm)
    c.setFillColor(colors.black)
    c.setFont("Sans-Gras", 6.8)
    c.drawCentredString(larg / 2, 10 * mm, PIED)
    c.setFont("Sans", 7)
    c.drawRightString(larg - MARGE, 6 * mm, f"Page {numero_page}")


def _styles(police: str = "Sans", taille: float = 10.5):
    base = ParagraphStyle("base", fontName=police, fontSize=taille, leading=round(taille * 1.4, 1))
    petit = max(7.5, taille - 1.5)
    return {
        "texte": ParagraphStyle(
            "texte", parent=base, alignment=TA_JUSTIFY, spaceAfter=round(taille * 0.6, 1)
        ),
        "petit": ParagraphStyle("petit", parent=base, fontSize=petit, leading=petit * 1.35),
        "gauche": ParagraphStyle("gauche", parent=base, alignment=TA_LEFT),
        "droite": ParagraphStyle("droite", parent=base, alignment=TA_RIGHT),
        "centre": ParagraphStyle("centre", parent=base, alignment=TA_CENTER),
        "titre": ParagraphStyle(
            "titre",
            parent=base,
            fontName=f"{police}-Gras" if police != "Sans" else "Sans-Gras",
            fontSize=taille + 5,
            leading=taille + 9,
            alignment=TA_CENTER,
            textColor=MARINE,
            spaceBefore=4,
            spaceAfter=4,
        ),
        "signature": ParagraphStyle("signature", parent=base, alignment=TA_CENTER),
    }


# Tableaux de mise en page sans marge intérieure : tout s'aligne sur la marge du texte.
SANS_MARGE = [
    ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ("TOPPADDING", (0, 0), (-1, -1), 0),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
]


def _date_fr(courrier) -> str:
    jour = timezone.localtime(courrier.date_envoi).date() if courrier.date_envoi else None
    return formats.date_format(jour, "j F Y") if jour else "……………"


def _paragraphes(texte: str, style) -> list:
    """Paragraphes du texte, avec le gras, l'italique et le souligné demandés par le rédacteur."""
    blocs = [b.strip() for b in (texte or "").replace("\r\n", "\n").split("\n\n")]
    paragraphes = []
    for b in blocs:
        if not b:
            continue
        try:
            paragraphes.append(Paragraph(services.mise_en_forme(b).replace("\n", "<br/>"), style))
        except ValueError:  # par sécurité : jamais d'erreur d'impression à cause d'une marque
            paragraphes.append(Paragraph(escape(b).replace("\n", "<br/>"), style))
    return paragraphes


def _image_courrier(fichier, largeur, hauteur) -> Image:
    fichier.open("rb")
    try:
        donnees = io.BytesIO(fichier.read())
    finally:
        fichier.close()
    lecteur = ImageReader(donnees)
    iw, ih = lecteur.getSize()
    echelle = min(largeur / iw, hauteur / ih)
    donnees.seek(0)
    return Image(donnees, iw * echelle, ih * echelle)


def _signature_reduite(fichier, largeur, hauteur) -> Image:
    """Signature réduite et posée sur fond blanc : le PDF ne contient pas l'image nette et
    transparente d'origine (rangée en stockage privé)."""
    from PIL import Image as PilImage

    fichier.open("rb")
    try:
        image = PilImage.open(io.BytesIO(fichier.read()), formats=["PNG", "JPEG"])
        image.load()
    finally:
        fichier.close()
    image = image.convert("RGBA")
    cadre = image.getchannel("A").getbbox()  # recadrée sur le trait : vraiment centrée
    if cadre:
        image = image.crop(cadre)
    image.thumbnail((320, 130))
    fond = PilImage.new("RGB", image.size, "white")
    fond.paste(image, mask=image.getchannel("A"))
    sortie = io.BytesIO()
    fond.save(sortie, "JPEG", quality=70)
    sortie.seek(0)
    iw, ih = fond.size
    echelle = min(largeur / iw, hauteur / ih)
    return Image(sortie, iw * echelle, ih * echelle)


def _qr(courrier, cote) -> Image:
    tampon = io.BytesIO()
    segno.make(url_verification(courrier), error="m").save(
        tampon, kind="png", scale=6, dark="#14284B", border=1
    )
    tampon.seek(0)
    return Image(tampon, cote, cote)


def _bloc_signature(courrier, st, marge=MARGE) -> list:
    if courrier.qualite == "po":
        qualite = f"P.O. le {courrier.fonction_signataire}"
    elif courrier.fonction_signataire:
        qualite = f"Le {courrier.fonction_signataire}"
    else:
        qualite = "Le signataire"
    droite = [Paragraph(f"<b>{escape(qualite)}</b>", st["signature"])]
    if courrier.envoye and courrier.signature_id:
        try:
            droite.append(_signature_reduite(courrier.signature.image, 55 * mm, 22 * mm))
        except (OSError, ValueError):
            droite.append(Spacer(1, 18 * mm))
        droite.append(Paragraph(escape(courrier.nom_signataire), st["signature"]))
        gauche = [
            _qr(courrier, 24 * mm),
            Paragraph(
                "Authenticité : scannez ce code, ou saisissez le code de vérification "
                f"<b>{afficher_code(courrier.code)}</b> sur {escape(adresse_authentifier())}",
                st["petit"],
            ),
        ]
    else:
        droite.append(Spacer(1, 18 * mm))
        droite.append(Paragraph("<i>(en attente de signature)</i>", st["signature"]))
        gauche = [Paragraph("<b>PROJET — non signé, non envoyé.</b>", st["petit"])]
    largeur = A4[0] - 2 * marge
    t = Table([[gauche, droite]], colWidths=[largeur * 0.45, largeur * 0.55])
    t.setStyle(
        TableStyle(
            [
                *SANS_MARGE,
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("ALIGN", (1, 0), (1, 0), "CENTER"),  # titre, signature et nom alignés au centre
            ]
        )
    )
    return [Spacer(1, 8 * mm), KeepTogether(t)]


def _champ_modele(libelle, valeur, st):
    if not valeur:
        return []
    return [
        Paragraph(f"<b>{escape(libelle)}</b>", st["gauche"]),
        *_paragraphes(valeur, st["texte"]),
    ]


def _pieces(courrier, st):
    pieces = list(courrier.pieces.all()) if courrier.pk else []
    if not pieces:
        return []
    return [
        Spacer(1, 4 * mm),
        Paragraph(
            "<b>Pièces jointes :</b> " + escape(", ".join(p.nom for p in pieces)),
            st["petit"],
        ),
    ]


def _signatures_compte_rendu(courrier, st, largeur, marge):
    gauche = [
        Paragraph("<b>Secrétaire de séance</b>", st["signature"]),
        Spacer(1, 18 * mm),
        Paragraph(escape(courrier.secretaire_seance), st["signature"]),
    ]
    droite = [
        Paragraph("<b>Présidence de séance</b>", st["signature"]),
        Spacer(1, 18 * mm),
        Paragraph(escape(courrier.president_seance), st["signature"]),
    ]
    t = Table([[gauche, droite]], colWidths=[largeur / 2, largeur / 2])
    t.setStyle(
        TableStyle(
            [
                *SANS_MARGE,
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
            ]
        )
    )
    return [Spacer(1, 8 * mm), KeepTogether(t), *_bloc_signature(courrier, st, marge)]


def _contenu_modele(courrier, st, marge):
    largeur = A4[0] - 2 * marge
    nombre = courrier.numero or "Projet — numéro attribué à la signature"
    date_lieu = f"{escape(courrier.lieu)}, le {_date_fr(courrier)}"
    gauche = [
        Paragraph(escape(nombre), st["petit"]),
        Paragraph(f"<b>{escape(courrier.expediteur_libelle)}</b>", st["gauche"]),
    ]
    droite = Paragraph(date_lieu, st["droite"])
    haut = Table([[gauche, droite]], colWidths=[largeur * 0.6, largeur * 0.4])
    haut.setStyle(TableStyle([*SANS_MARGE, ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    flux = [haut, Spacer(1, 6 * mm)]

    if courrier.forme == "lettre_personnelle":
        expediteur = Table(
            [[Paragraph(escape(courrier.adresse_expediteur).replace("\n", "<br/>"), st["droite"])]],
            colWidths=[largeur],
        )
        flux += [expediteur, Spacer(1, 4 * mm)]
        flux += _champ_modele("Références", courrier.references, st)
        flux += [Paragraph(escape(courrier.adresse).replace("\n", "<br/>"), st["gauche"])]
        flux += [
            Spacer(1, 4 * mm),
            Paragraph(f"<b>Objet :</b> {escape(courrier.objet)}", st["gauche"]),
        ]
        flux += [Spacer(1, 5 * mm), Paragraph(escape(courrier.formule_appel), st["gauche"])]
        flux += _paragraphes(courrier.introduction, st["texte"])
        flux += _paragraphes(courrier.developpement, st["texte"])
        flux += _paragraphes(courrier.conclusion, st["texte"])
        flux += _pieces(courrier, st)
        flux += _bloc_signature(courrier, st, marge)
        return flux

    if courrier.forme == "lettre_services":
        flux += _champ_modele("Références", courrier.references, st)
        adresse = escape(courrier.adresse or "").replace("\n", "<br/>")
        flux += [
            Paragraph(adresse, st["gauche"]),
            Spacer(1, 4 * mm),
            Paragraph(f"<b>Objet :</b> {escape(courrier.objet)}", st["gauche"]),
            Spacer(1, 5 * mm),
        ]
        flux += _paragraphes(courrier.texte, st["texte"])
        flux += _pieces(courrier, st)
        flux += _bloc_signature(courrier, st, marge)
        return flux

    if courrier.forme == "note_service":
        flux += [
            Paragraph("NOTE DE SERVICE", st["titre"]),
            Paragraph(escape(courrier.adresse).replace("\n", "<br/>"), st["gauche"]),
            Spacer(1, 4 * mm),
            Paragraph(f"<b>Objet :</b> {escape(courrier.objet)}", st["gauche"]),
            Spacer(1, 5 * mm),
            Paragraph("<b>Directive</b>", st["gauche"]),
            *_paragraphes(courrier.directive, st["texte"]),
            Paragraph(
                f"Date d’effet : {formats.date_format(courrier.date_effet, 'j F Y')}",
                st["gauche"],
            ),
        ]
        flux += _paragraphes(courrier.texte, st["texte"])
        flux += _pieces(courrier, st)
        flux += _bloc_signature(courrier, st, marge)
        if courrier.ampliations:
            flux += [Spacer(1, 5 * mm), Paragraph("<b>Ampliations</b>", st["gauche"])]
            flux += _paragraphes(courrier.ampliations, st["petit"])
        return flux

    if courrier.forme == "compte_rendu":
        flux += [
            Paragraph("COMPTE RENDU DE RÉUNION", st["titre"]),
            Paragraph(f"<b>Objet :</b> {escape(courrier.objet)}", st["gauche"]),
            Spacer(1, 4 * mm),
        ]
        elements = (
            ("Date", formats.date_format(courrier.date_reunion, "j F Y")),
            ("Heure de début", courrier.heure_debut),
            ("Lieu", courrier.lieu_reunion),
            ("Présidence", courrier.president_seance),
        )
        meta = Table(
            [
                [
                    Paragraph(f"<b>{escape(libelle)} :</b>", st["gauche"]),
                    Paragraph(escape(valeur), st["gauche"]),
                ]
                for libelle, valeur in elements
            ],
            colWidths=[35 * mm, largeur - 35 * mm],
        )
        meta.setStyle(TableStyle([*SANS_MARGE, ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        flux.append(meta)
        for libelle, valeur in (
            ("Présents", courrier.presents),
            ("Absents", courrier.absents),
            ("Ordre du jour", courrier.ordre_du_jour),
            ("Décisions", courrier.decisions),
            ("Heure de levée", courrier.heure_levee),
        ):
            flux += [Spacer(1, 3 * mm), Paragraph(f"<b>{libelle}</b>", st["gauche"])]
            flux += _paragraphes(valeur, st["texte"])
        flux += [
            Spacer(1, 4 * mm),
            Paragraph(f"Fait à {escape(courrier.lieu)}, le {_date_fr(courrier)}", st["droite"]),
        ]
        flux += _signatures_compte_rendu(courrier, st, largeur, marge)
        return flux

    return []


def _contenu(courrier, st, avec_membres=True, membre=None, marge=MARGE) -> list:
    if courrier.forme != "standard":
        return _contenu_modele(courrier, st, marge)
    largeur = A4[0] - 2 * marge
    numero = courrier.numero or "Projet — numéro attribué à la signature"
    gauche = [
        Paragraph(escape(numero), st["petit"]),
        Spacer(1, 2 * mm),
        Paragraph(f"<b>{escape(courrier.expediteur_libelle)}</b>", st["gauche"]),
    ]
    droite = Paragraph(f"{escape(courrier.lieu)}, le {_date_fr(courrier)}", st["droite"])
    entete = Table([[gauche, droite]], colWidths=[largeur * 0.6, largeur * 0.4])
    entete.setStyle(TableStyle([*SANS_MARGE, ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    flux = [entete, Spacer(1, 6 * mm)]
    objet = Paragraph(f"<b><u>Objet</u></b> : {escape(courrier.objet)}", st["gauche"])
    adresse = escape(courrier.adresse or "").replace("\n", "<br/>")
    if courrier.communique:
        flux += [
            Paragraph("COMMUNIQUÉ", st["titre"]),
            Paragraph(adresse or services.COMMUNIQUE_ADRESSE, st["centre"]),
            Spacer(1, 5 * mm),
            objet,
        ]
    else:
        if courrier.nature == "autre" and courrier.titre:  # décision, recommandation… (18/11)
            flux += [Paragraph(escape(courrier.titre), st["titre"]), Spacer(1, 4 * mm)]
        # Pas de mot « Destinataire » : la formule d'adresse des lettres (18/11/2026).
        bloc = Table(
            [[objet, Paragraph(adresse, st["gauche"])]],
            colWidths=[largeur * 0.52, largeur * 0.48],
        )
        bloc.setStyle(
            TableStyle(
                [
                    *SANS_MARGE,
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (1, 0), (1, 0), 12),
                ]
            )
        )
        flux.append(bloc)
    flux.append(Spacer(1, 6 * mm))
    flux += _paragraphes(courrier.texte, st["texte"])
    if courrier.mode == "importe" and courrier.fichier:
        if courrier.fichier.name.lower().endswith(".pdf"):
            flux.append(
                Paragraph("<i>Le courrier importé figure aux pages suivantes.</i>", st["texte"])
            )
        else:
            try:
                flux.append(_image_courrier(courrier.fichier, largeur, 150 * mm))
            except (OSError, ValueError):
                flux.append(Paragraph("<i>Image du courrier illisible.</i>", st["texte"]))
    flux += _bloc_signature(courrier, st)
    flux += _pieces(courrier, st)
    directs = (
        list(services.destinataires_directs(courrier)[:2000])
        if avec_membres and courrier.pk
        else []
    )
    if not courrier.communique and len(directs) > 3:
        flux.append(Spacer(1, 4 * mm))
        flux.append(Paragraph("<b>Annexe — liste des destinataires</b>", st["gauche"]))
        flux += [Paragraph("• " + escape(d.libelle), st["petit"]) for d in directs]
    return flux


def _construire(courrier, st, avec_membres, membre) -> tuple[bytes, int]:
    unite = services.unite_expeditrice(courrier)
    derniere = services.ligne_bureau(unite) if unite else courrier.expediteur_libelle.upper()
    larg, haut = A4
    tampon = io.BytesIO()
    doc = BaseDocTemplate(
        tampon,
        pagesize=A4,
        title=f"{courrier.titre or courrier.get_nature_display()} — {courrier.objet}",
        author=courrier.expediteur_libelle,
        creator=CREATEUR,
    )
    marge = 20 * mm if courrier.forme != "standard" else MARGE
    cadre = Frame(
        marge,
        20 * mm,
        larg - 2 * marge,
        haut - 20 * mm - 8 * mm - HAUT_BANDEAU - 8 * mm,
        leftPadding=0,
        rightPadding=0,
    )

    def page(c, d):
        _bandeau(c, larg, haut, derniere)
        _pied(c, larg, d.page)

    doc.addPageTemplates([PageTemplate(id="courrier", frames=[cadre], onPage=page)])
    doc.build(_contenu(courrier, st, avec_membres=avec_membres, membre=membre, marge=marge))
    return tampon.getvalue(), doc.page


def courrier_pdf(courrier, avec_membres: bool = True, membre=None) -> bytes:
    _polices()
    registerFontFamily(
        "Sans", normal="Sans", bold="Sans-Gras", italic="Sans", boldItalic="Sans-Gras"
    )
    police = police_courrier(courrier.police)
    taille = float(courrier.taille or 12)
    # « Tenir sur une page » : le texte se resserre, jusqu'à 9 points au plus petit. La mesure se
    # fait sans l'annexe des destinataires (que seul l'expéditeur voit) : tout le monde reçoit le
    # même courrier, dans la même taille.
    if courrier.une_page and courrier.mode == "redige":
        _, pages = _construire(courrier, _styles(police, taille), False, None)
        while pages > 1 and taille > TAILLE_MIN_UNE_PAGE:
            taille = max(TAILLE_MIN_UNE_PAGE, taille - 0.5)
            _, pages = _construire(courrier, _styles(police, taille), False, None)
    contenu, _ = _construire(courrier, _styles(police, taille), avec_membres, membre)
    if courrier.mode == "importe" and courrier.fichier.name.lower().endswith(".pdf"):
        contenu = _ajouter_pdf_importe(contenu, courrier.fichier)
    return contenu


def _ajouter_pdf_importe(contenu: bytes, fichier) -> bytes:
    from pypdf import PdfReader, PdfWriter

    sortie = PdfWriter()
    sortie.append(PdfReader(io.BytesIO(contenu)))
    try:
        fichier.open("rb")
        try:
            sortie.append(PdfReader(io.BytesIO(fichier.read())))
        finally:
            fichier.close()
    except Exception:  # noqa: BLE001 — un PDF importé abîmé ne doit pas empêcher l'impression
        return contenu
    sortie.add_metadata({"/Creator": CREATEUR})
    tampon = io.BytesIO()
    sortie.write(tampon)
    return tampon.getvalue()
