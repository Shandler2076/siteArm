"""Service des fichiers privés : chaque accès vérifie les droits. Sinon : 404."""

import mimetypes
from pathlib import PurePath

from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from apps.membres.models import Membre, PhotoIdentite


def _fichier(champ, nom):
    if not champ:
        raise Http404
    type_contenu = mimetypes.guess_type(champ.name)[0] or "application/octet-stream"
    r = FileResponse(champ.open("rb"), content_type=type_contenu, filename=nom)
    r["Cache-Control"] = "private, no-store"
    return r


@login_required
def photo(request, pk):
    p = get_object_or_404(PhotoIdentite.objects.select_related("membre"), pk=pk)
    proprietaire = p.membre.compte_id == request.user.pk
    if not (
        proprietaire or request.user.has_perm("membres.gerer_membres") or _bureau_voit(request, p)
    ):
        raise Http404
    return _fichier(p.fichier, f"photo-{p.membre.matricule}.jpg")


def _bureau_voit(request, p) -> bool:
    """17/12/2026 : un bureau voit la photo VALIDÉE des membres de son périmètre (gardien des
    périmètres) ; jamais une photo en attente ou refusée."""
    from apps.bureaux.perimetre import peut_voir_membre
    from apps.membres.models import EtatPhoto

    return p.etat == EtatPhoto.ACCEPTEE and peut_voir_membre(request.user, p.membre)


@login_required
def cip(request, matricule):
    if not request.user.has_perm("membres.voir_cip"):
        raise Http404
    m = get_object_or_404(Membre, matricule=matricule)
    return _fichier(m.photo_cip, f"cip-{m.matricule}{PurePath(m.photo_cip.name).suffix}")
