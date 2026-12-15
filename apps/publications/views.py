"""Publications : pages publiques (photos du diaporama, informations) et pages de gestion
(Bureau National de Commandement, droit « publications.publier »)."""

import datetime

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.staticfiles import finders
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.courrier.services import texte_html
from apps.publications import services as s
from apps.publications.models import Information, PhotoAccueil


def _fichier(champ, type_mime: str, nom: str | None = None) -> FileResponse:
    try:
        flux = champ.open("rb")
    except (FileNotFoundError, OSError) as exc:
        raise Http404 from exc
    reponse = FileResponse(flux, content_type=type_mime, filename=nom, as_attachment=False)
    reponse["Cache-Control"] = "public, max-age=3600"
    return reponse


# --- Pages publiques ---------------------------------------------------------------------------
def photo(request, pk):
    p = get_object_or_404(PhotoAccueil, pk=pk)
    if not p.visible and not s.peut_publier(request.user):
        raise Http404
    if p.fichier:
        return _fichier(p.fichier, "image/jpeg")
    chemin = finders.find(p.fichier_statique) if p.fichier_statique else None
    if not chemin and p.fichier_statique:
        candidat = settings.BASE_DIR / "static" / p.fichier_statique
        chemin = str(candidat) if candidat.exists() else None
    if not chemin:
        raise Http404
    reponse = FileResponse(open(chemin, "rb"), content_type="image/jpeg")  # noqa: SIM115
    reponse["Cache-Control"] = "public, max-age=3600"
    return reponse


def _information_visible(request, pk) -> Information:
    info = get_object_or_404(Information, pk=pk)
    if s.informations_publiques().filter(pk=info.pk).exists() or s.peut_publier(request.user):
        return info
    raise Http404


def informations(request):
    page = Paginator(s.informations_publiques(), 20).get_page(request.GET.get("page"))
    return render(request, "publications/informations.html", {"page": page})


def information(request, pk):
    info = _information_visible(request, pk)
    return render(
        request,
        "publications/information.html",
        {"info": info, "texte": texte_html(info.texte)},
    )


def information_image(request, pk):
    info = _information_visible(request, pk)
    if not info.image:
        raise Http404
    return _fichier(info.image, "image/jpeg")


def information_document(request, pk):
    info = _information_visible(request, pk)
    if not info.document:
        raise Http404
    return _fichier(info.document, "application/pdf", "information.pdf")


# --- Gestion -----------------------------------------------------------------------------------
def _publieur(vue):
    @login_required
    def emballe(request, *args, **kwargs):
        if not s.peut_publier(request.user):
            raise PermissionDenied
        return vue(request, *args, **kwargs)

    emballe.__name__ = vue.__name__
    emballe.__doc__ = vue.__doc__
    return emballe


def _date(valeur: str):
    valeur = (valeur or "").strip()
    if not valeur:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.datetime.strptime(valeur, fmt).date()
        except ValueError:
            continue
    raise s.PublicationRefusee("Date de fin illisible : choisissez-la dans le calendrier.")


@_publieur
def gestion_photos(request):
    """Photos du diaporama de l'accueil : ajouter, légender, ordonner, montrer ou masquer."""
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "ajouter":
                fichier = request.FILES.get("fichier")
                if not fichier:
                    raise s.PublicationRefusee("Choisissez une photo.")
                s.ajouter_photo(
                    fichier,
                    legende=request.POST.get("legende", ""),
                    credit=request.POST.get("credit", ""),
                    accord=request.POST.get("accord") == "on",
                    par=request.user,
                )
                messages.success(request, "La photo est publiée sur la page d'accueil.")
            elif action in ("modifier", "supprimer"):
                p = get_object_or_404(PhotoAccueil, pk=request.POST.get("photo"))
                if action == "supprimer":
                    s.supprimer_photo(p, par=request.user)
                    messages.success(request, "La photo est retirée.")
                else:
                    ordre = request.POST.get("ordre", "")
                    s.modifier_photo(
                        p,
                        legende=request.POST.get("legende", p.legende),
                        credit=request.POST.get("credit", p.credit),
                        ordre=int(ordre) if ordre.isdigit() else None,
                        visible=request.POST.get("visible") == "on",
                        par=request.user,
                    )
                    messages.success(request, "La photo est enregistrée.")
        except s.PublicationRefusee as e:
            messages.error(request, str(e))
        return redirect("publications:gestion_photos")
    return render(
        request, "publications/gestion_photos.html", {"photos": PhotoAccueil.objects.all()}
    )


@_publieur
def gestion_informations(request):
    """Liste des informations publiées et formulaire d'une nouvelle information."""
    valeurs = {}
    if request.method == "POST":
        valeurs = request.POST
        try:
            s.publier_information(
                titre=request.POST.get("titre", ""),
                texte=request.POST.get("texte", ""),
                epinglee=request.POST.get("epinglee") == "on",
                date_fin=_date(request.POST.get("date_fin")),
                image=request.FILES.get("image"),
                document=request.FILES.get("document"),
                par=request.user,
            )
        except s.PublicationRefusee as e:
            messages.error(request, str(e))
        else:
            messages.success(request, "L'information est publiée en bas de la page d'accueil.")
            return redirect("publications:gestion_informations")
    return render(
        request,
        "publications/gestion_informations.html",
        {
            "informations": Information.objects.all(),
            "v": valeurs,
            "aujourdhui": timezone.localdate(),
        },
    )


@_publieur
def gestion_information(request, pk):
    """Modifier, masquer ou épingler une information."""
    info = get_object_or_404(Information, pk=pk)
    if request.method == "POST":
        try:
            s.modifier_information(
                info,
                titre=request.POST.get("titre", ""),
                texte=request.POST.get("texte", ""),
                epinglee=request.POST.get("epinglee") == "on",
                visible=request.POST.get("visible") == "on",
                date_fin=_date(request.POST.get("date_fin")),
                image=request.FILES.get("image"),
                document=request.FILES.get("document"),
                retirer_image=request.POST.get("retirer_image") == "on",
                retirer_document=request.POST.get("retirer_document") == "on",
                par=request.user,
            )
        except s.PublicationRefusee as e:
            messages.error(request, str(e))
        else:
            messages.success(request, "L'information est enregistrée.")
            return redirect("publications:gestion_informations")
    return render(request, "publications/gestion_information.html", {"info": info})
