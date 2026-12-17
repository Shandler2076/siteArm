"""Contrôle et préparation des photos d'identité déposées par les membres."""

import io
import math
import warnings

from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

TAILLE_MAX = 5 * 1024 * 1024
COTE_MIN = 300
COTE_MAX_STOCKE = 800
COTE_AVANT_CADRAGE = 2000
FORMATS = {"JPEG", "PNG"}
# Pillow ne doit même pas essayer de lire un autre format (moins de surface d'attaque).
FORMATS_IMAGES = ("JPEG", "PNG")


class PhotoInvalide(ValueError):
    pass


# Cadrage choisi par le membre (16/12/2026) : on garde au moins ceci en pixels.
LARGEUR_MIN_CADRE, HAUTEUR_MIN_CADRE = 240, 300


def lire_cadrage(texte: str) -> tuple[float, float, float, float] | None:
    """« gauche,haut,largeur,hauteur » en fractions de l'image (0 à 1). "" → None.

    Lève PhotoInvalide si le texte n'est pas un cadrage possible."""
    texte = (texte or "").strip()
    if not texte:
        return None
    try:
        g, h, larg, haut = (float(x) for x in texte.split(","))
    except ValueError as e:
        raise PhotoInvalide("Cadrage invalide : choisissez de nouveau la photo.") from e
    # 17/12/2026 : le cadre peut déborder de la photo (visage près d'un bord), mais son centre
    # reste sur la photo ; la partie hors photo est remplie de blanc.
    if not (
        all(math.isfinite(v) for v in (g, h, larg, haut))
        and 0 < larg <= 2
        and 0 < haut <= 2
        and 0 <= g + larg / 2 <= 1
        and 0 <= h + haut / 2 <= 1
    ):
        raise PhotoInvalide("Cadrage invalide : choisissez de nouveau la photo.")
    return g, h, larg, haut


def _decouper(image, cadrage):
    """Garde la zone choisie ; ce qui dépasse de la photo devient blanc."""
    g, h, larg, haut = cadrage
    w, ht = image.size
    boite = (round(g * w), round(h * ht), round((g + larg) * w), round((h + haut) * ht))
    largeur, hauteur = boite[2] - boite[0], boite[3] - boite[1]
    if largeur < LARGEUR_MIN_CADRE or hauteur < HAUTEUR_MIN_CADRE:
        raise PhotoInvalide(
            "Le cadrage est trop serré : zoomez un peu moins (ou envoyez une photo plus grande)."
        )
    if boite[0] >= 0 and boite[1] >= 0 and boite[2] <= w and boite[3] <= ht:
        return image.crop(boite)
    fond = Image.new("RGB", (largeur, hauteur), (255, 255, 255))
    dedans = (max(0, boite[0]), max(0, boite[1]), min(w, boite[2]), min(ht, boite[3]))
    if dedans[0] < dedans[2] and dedans[1] < dedans[3]:
        fond.paste(image.crop(dedans), (dedans[0] - boite[0], dedans[1] - boite[1]))
    return fond


def verifier_et_preparer_photo(fichier, cadrage=None) -> ContentFile:
    """Refuse ce qui n'est pas une vraie photo JPEG/PNG correcte ; renvoie un JPEG nettoyé.

    `cadrage` (gauche, haut, largeur, hauteur en fractions) : la zone choisie par le membre
    pour centrer son visage ; elle est découpée ici, sur la photo remise à l'endroit."""
    if fichier.size > TAILLE_MAX:
        raise PhotoInvalide("La photo dépasse 5 Mo.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            fichier.seek(0)
            Image.open(fichier, formats=FORMATS_IMAGES).verify()
            fichier.seek(0)
            image = Image.open(fichier, formats=FORMATS_IMAGES)
            image.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as e:
        raise PhotoInvalide("La photo est trop grande (dimensions démesurées).") from e
    except (UnidentifiedImageError, OSError, SyntaxError) as e:
        raise PhotoInvalide("Format refusé : envoyez une photo JPEG ou PNG.") from e
    if image.format not in FORMATS:
        raise PhotoInvalide("Format refusé : envoyez une photo JPEG ou PNG.")
    if min(image.size) < COTE_MIN:
        raise PhotoInvalide("La photo est trop petite (300 × 300 pixels minimum).")
    image = ImageOps.exif_transpose(image).convert("RGB")
    if cadrage:
        # Réduite d'abord : un cadre qui déborde ne crée jamais une image démesurée.
        image.thumbnail((COTE_AVANT_CADRAGE, COTE_AVANT_CADRAGE))
        image = _decouper(image, cadrage)
    image.thumbnail((COTE_MAX_STOCKE, COTE_MAX_STOCKE))
    sortie = io.BytesIO()
    image.save(sortie, "JPEG", quality=85)  # sans métadonnées (exif non recopié)
    return ContentFile(sortie.getvalue(), name="photo.jpg")


COTE_MINIATURE = (128, 160)  # 4:5, comme le cadre de la photo


def faire_miniature(fichier) -> ContentFile:
    """Vignette JPEG légère (128 × 160 au plus, quelques Ko) d'une photo déjà nettoyée."""
    fichier.seek(0)
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        image = Image.open(fichier, formats=FORMATS_IMAGES)
        image.load()
    image = image.convert("RGB")
    image.thumbnail(COTE_MINIATURE)
    sortie = io.BytesIO()
    image.save(sortie, "JPEG", quality=80, optimize=True)
    return ContentFile(sortie.getvalue(), name="miniature.jpg")


def assurer_miniature(photo) -> bool:
    """Crée la miniature d'une PhotoIdentite si elle manque. Faux si la photo est illisible."""
    if photo.miniature:
        return True
    try:
        with photo.fichier.open("rb") as f:
            contenu = faire_miniature(f)
    except (
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        return False
    photo.miniature.save(f"{photo.pk}.jpg", contenu, save=False)
    type(photo).objects.filter(pk=photo.pk).update(miniature=photo.miniature.name)
    return True


MESSAGE_CIP = (
    "Format refusé : la photo du CIP doit être un fichier JPEG, PNG ou PDF (5 Mo au plus)."
)


def type_piece_cip(fichier) -> str:
    """Renvoie l'extension (jpg, png, pdf) d'une pièce CIP valide, sinon lève PhotoInvalide."""
    if fichier.size > TAILLE_MAX:
        raise PhotoInvalide(MESSAGE_CIP)
    fichier.seek(0)
    debut = fichier.read(5)
    fichier.seek(0)
    if debut.startswith(b"%PDF"):
        return "pdf"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(fichier, formats=FORMATS_IMAGES)
            image.verify()
    except Exception as e:  # noqa: BLE001 — tout fichier illisible est refusé
        raise PhotoInvalide(MESSAGE_CIP) from e
    finally:
        fichier.seek(0)
    formats = {"JPEG": "jpg", "PNG": "png"}
    if image.format not in formats:
        raise PhotoInvalide(MESSAGE_CIP)
    return formats[image.format]
