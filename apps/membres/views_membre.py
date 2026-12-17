from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.membres.forms import FormulaireCoordonnees, FormulairePhoto
from apps.membres.models import EtatPhoto, Membre, PhotoIdentite
from apps.membres.pdf import fiche_identification_pdf


def membre_de(request) -> Membre:
    try:
        return request.user.membre
    except Membre.DoesNotExist as e:
        raise Http404("Ce compte n'est pas rattaché à un membre.") from e


@login_required
def ma_fiche(request):
    membre = membre_de(request)
    parcours = membre.affectations.select_related("paroisse", "circuit_a_date", "region_a_date")
    photo_en_attente = membre.photos.filter(etat="en_attente").first()
    derniere = membre.photos.first()
    photo_refusee = derniere if derniere and derniere.etat == EtatPhoto.REFUSEE else None
    return render(
        request,
        "membres/ma_fiche.html",
        {
            "membre": membre,
            "parcours": parcours,
            "photo_en_attente": photo_en_attente,
            "photo_refusee": photo_refusee,
        },
    )


@login_required
def mon_profil(request):
    """« Mon profil » (17/12/2026), ouvert par l'avatar : l'essentiel et de quoi changer sa
    photo. Seulement le membre connecté ; jamais le NPI."""
    membre = membre_de(request)
    return render(
        request,
        "membres/mon_profil.html",
        {
            "membre": membre,
            "photo": membre.photo_acceptee,
            "photo_en_attente": membre.photos.filter(etat=EtatPhoto.EN_ATTENTE).exists(),
            "affectation": membre.affectation_actuelle,
        },
    )


@login_required
def mes_coordonnees(request):
    membre = membre_de(request)
    form = FormulaireCoordonnees(request.POST or None, instance=membre)
    if request.method == "POST" and form.is_valid():
        # Noms des champs seulement : le journal est immuable, il ne garde pas les valeurs.
        changements = [
            champ
            for champ in form.changed_data
            if str(form.initial.get(champ) or "") != str(form.cleaned_data.get(champ) or "")
        ]
        form.save()
        if changements:
            from apps.journal.models import COORDONNEES
            from apps.journal.services import journaliser

            journaliser(request.user, COORDONNEES, membre=membre.matricule, changements=changements)
        messages.success(request, "Vos coordonnées ont été mises à jour.")
        if "email" in changements and membre.email:
            from apps.membres.courriel import envoyer_confirmation

            envoyer_confirmation(membre)
            messages.info(
                request,
                f"Un lien de confirmation a été envoyé à {membre.email} : ouvrez-le pour "
                "recevoir les notifications par e-mail.",
            )
        return redirect("membres:ma_fiche")
    from apps.membres.courriel import email_confirme

    return render(
        request,
        "membres/mes_coordonnees.html",
        {"form": form, "membre": membre, "email_confirme": email_confirme(membre)},
    )


@login_required
@require_POST
def envoyer_lien_email(request):
    from apps.membres.courriel import envoyer_confirmation

    membre = membre_de(request)
    if envoyer_confirmation(membre):
        messages.success(
            request, f"Un lien de confirmation a été envoyé à {membre.email}. Pensez aux spams."
        )
    else:
        messages.info(
            request,
            "Un lien vient déjà d'être envoyé : patientez deux minutes avant d'en redemander.",
        )
    return redirect("membres:mes_coordonnees")


def confirmer_email(request, jeton):
    """Lien reçu par e-mail : public (on ne demande pas de se connecter pour confirmer)."""
    from apps.membres.courriel import confirmer

    membre = confirmer(jeton)
    reponse = render(request, "membres/confirmer_email.html", {"membre_confirme": membre})
    reponse["Cache-Control"] = "no-store"
    reponse["X-Robots-Tag"] = "noindex"
    return reponse


@login_required
def ma_fiche_pdf(request):
    membre = membre_de(request)
    pdf = fiche_identification_pdf(membre, par=request.user)
    r = HttpResponse(pdf, content_type="application/pdf")
    r["Content-Disposition"] = f'attachment; filename="fiche-{membre.matricule}.pdf"'
    r["Cache-Control"] = "private, no-store"
    return r


@login_required
def ma_photo(request):
    membre = membre_de(request)
    form = FormulairePhoto(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            for ancienne in membre.photos.filter(etat=EtatPhoto.EN_ATTENTE):
                ancienne.fichier.delete(save=False)
                PhotoIdentite.objects.filter(pk=ancienne.pk).delete()
            photo = PhotoIdentite(membre=membre)
            photo.fichier.save(f"{membre.matricule}.jpg", form.cleaned_data["fichier"], save=False)
            photo.save()
        messages.success(request, "Photo envoyée. Elle sera visible après validation par le BN.")
        return redirect("membres:ma_fiche")
    return render(request, "membres/ma_photo.html", {"form": form, "membre": membre})
