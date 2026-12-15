"""Publications : SEUL point d'écriture des photos de l'accueil et des informations.

Droit : `publications.publier` (Président et Secrétaire national d'office ; case « Publications »
de « Fonctions et droits » pour d'autres fonctions nationales). Toute action est journalisée.
"""

import io
import uuid

from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.journal import models as journal
from apps.journal.services import journaliser
from apps.publications.models import Information, PhotoAccueil

COTE_MAX = 1920  # pixels : assez pour un grand écran, léger pour un téléphone


class PublicationRefusee(Exception):
    """Opération refusée ; le message s'affiche tel quel."""


def peut_publier(compte) -> bool:
    return bool(
        getattr(compte, "is_authenticated", False) and compte.has_perm("publications.publier")
    )


def _exiger(par) -> None:
    if not peut_publier(par):
        raise PermissionDenied


def image_nettoyee(fichier) -> ContentFile:
    """JPEG ou PNG seulement ; remise droite, réduite à COTE_MAX et SANS les données cachées
    (position GPS, appareil, date) : on enregistre une image neuve, sans EXIF."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        fichier.seek(0)
        source = Image.open(fichier, formats=["JPEG", "PNG"])
        source.load()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise PublicationRefusee("Envoyez une photo au format JPEG ou PNG.") from exc
    image = ImageOps.exif_transpose(source)
    if image.mode in ("RGBA", "LA", "P"):
        fond = Image.new("RGB", image.size, (255, 255, 255))
        rgba = image.convert("RGBA")
        fond.paste(rgba, mask=rgba.split()[-1])
        image = fond
    else:
        image = image.convert("RGB")
    image.thumbnail((COTE_MAX, COTE_MAX))
    propre = Image.new("RGB", image.size)
    propre.paste(image)
    tampon = io.BytesIO()
    propre.save(tampon, "JPEG", quality=85, optimize=True)
    return ContentFile(tampon.getvalue(), name=f"{uuid.uuid4().hex}.jpg")


def _document_pdf(fichier) -> ContentFile:
    fichier.seek(0)
    contenu = fichier.read()
    if not contenu.startswith(b"%PDF-"):
        raise PublicationRefusee("Le document doit être un fichier PDF.")
    return ContentFile(contenu, name=f"{uuid.uuid4().hex}.pdf")


# --- Photos de l'accueil -----------------------------------------------------------------------
def photos_visibles():
    return PhotoAccueil.objects.filter(visible=True).order_by("ordre", "pk")


def ajouter_photo(fichier, *, legende: str, credit: str, accord: bool, par) -> PhotoAccueil:
    _exiger(par)
    legende = (legende or "").strip()
    if not accord:
        raise PublicationRefusee(
            "Cochez « J'atteste avoir l'accord des personnes photographiées » : sans leur "
            "accord, une photo ne se publie pas (protection des données)."
        )
    if not legende:
        raise PublicationRefusee("Écrivez une courte légende : elle décrit la photo.")
    contenu = image_nettoyee(fichier)
    with transaction.atomic():
        dernier = PhotoAccueil.objects.order_by("-ordre").values_list("ordre", flat=True).first()
        photo = PhotoAccueil(
            legende=legende[:200],
            credit=(credit or "").strip()[:120],
            accord_atteste=True,
            ordre=(dernier or 0) + 1,
            publiee_par=par,
        )
        photo.fichier.save(contenu.name, contenu, save=False)
        photo.save()
        journaliser(par, journal.PHOTO_ACCUEIL_AJOUTEE, legende=photo.legende)
    return photo


def modifier_photo(
    photo: PhotoAccueil, *, par, legende=None, credit=None, ordre=None, visible=None
) -> PhotoAccueil:
    _exiger(par)
    if legende is not None:
        if not legende.strip():
            raise PublicationRefusee("La légende ne peut pas être vide.")
        photo.legende = legende.strip()[:200]
    if credit is not None:
        photo.credit = credit.strip()[:120]
    if ordre is not None:
        photo.ordre = max(0, int(ordre))
    if visible is not None:
        photo.visible = bool(visible)
    photo.save()
    journaliser(par, journal.PHOTO_ACCUEIL_MODIFIEE, legende=photo.legende, visible=photo.visible)
    return photo


def supprimer_photo(photo: PhotoAccueil, *, par) -> None:
    _exiger(par)
    legende = photo.legende
    with transaction.atomic():
        if photo.fichier:
            photo.fichier.delete(save=False)
        photo.delete()
        journaliser(par, journal.PHOTO_ACCUEIL_SUPPRIMEE, legende=legende)


# --- Informations ------------------------------------------------------------------------------
def informations_publiques(aujourdhui=None):
    """Visibles et pas encore finies : épinglées d'abord, puis les plus récentes."""
    jour = aujourdhui or timezone.localdate()
    return (
        Information.objects.filter(visible=True, date_publication__lte=timezone.now())
        .filter(Q(date_fin__isnull=True) | Q(date_fin__gte=jour))
        .order_by("-epinglee", "-date_publication", "-pk")
    )


def _verifier_texte(titre: str, texte: str) -> tuple[str, str]:
    titre, texte = (titre or "").strip(), (texte or "").strip()
    if not titre:
        raise PublicationRefusee("Le titre est obligatoire.")
    if not texte:
        raise PublicationRefusee("Le texte est obligatoire.")
    return titre[:200], texte


def publier_information(
    *, titre, texte, par, epinglee=False, date_fin=None, image=None, document=None
) -> Information:
    _exiger(par)
    titre, texte = _verifier_texte(titre, texte)
    image_propre = image_nettoyee(image) if image else None
    document_propre = _document_pdf(document) if document else None
    with transaction.atomic():
        info = Information(
            titre=titre, texte=texte, epinglee=bool(epinglee), date_fin=date_fin, publiee_par=par
        )
        if image_propre:
            info.image.save(image_propre.name, image_propre, save=False)
        if document_propre:
            info.document.save(document_propre.name, document_propre, save=False)
        info.save()
        journaliser(par, journal.INFORMATION_PUBLIEE, titre=info.titre)
    return info


def modifier_information(
    info: Information,
    *,
    par,
    titre=None,
    texte=None,
    epinglee=None,
    date_fin=...,
    visible=None,
    image=None,
    document=None,
    retirer_image=False,
    retirer_document=False,
) -> Information:
    _exiger(par)
    if titre is not None or texte is not None:
        info.titre, info.texte = _verifier_texte(
            info.titre if titre is None else titre, info.texte if texte is None else texte
        )
    if epinglee is not None:
        info.epinglee = bool(epinglee)
    if date_fin is not ...:
        info.date_fin = date_fin
    if visible is not None:
        info.visible = bool(visible)
    image_propre = image_nettoyee(image) if image else None
    document_propre = _document_pdf(document) if document else None
    with transaction.atomic():
        if (retirer_image or image_propre) and info.image:
            info.image.delete(save=False)
        if (retirer_document or document_propre) and info.document:
            info.document.delete(save=False)
        if image_propre:
            info.image.save(image_propre.name, image_propre, save=False)
        if document_propre:
            info.document.save(document_propre.name, document_propre, save=False)
        info.save()
        journaliser(par, journal.INFORMATION_MODIFIEE, titre=info.titre, visible=info.visible)
    return info
