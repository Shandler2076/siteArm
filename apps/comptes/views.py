from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.urls import reverse_lazy

from apps.comptes.forms import FormulaireConnexion
from apps.securite.services import doit_verifier


class Connexion(auth_views.LoginView):
    template_name = "comptes/connexion.html"
    authentication_form = FormulaireConnexion
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        from apps.comptes.securite import adresse_bloquee

        if adresse_bloquee(request):
            return render(request, "comptes/compte_bloque.html", status=429)
        return super().post(request, *args, **kwargs)


def _vitrine(request):
    from apps.organisation.models import Circuit, Paroisse, Region

    chiffres = {
        "regions": Region.objects.filter(active=True).count(),
        "circuits": Circuit.objects.filter(active=True).count(),
        "paroisses": Paroisse.objects.filter(active=True).count(),
    }
    from apps.publications.services import informations_publiques, photos_visibles

    infos = informations_publiques()
    return render(
        request,
        "vitrine.html",
        {
            "chiffres": chiffres,
            "photos": photos_visibles(),
            # Informations en bas de l'accueil (15/12/2026) : les 5 premières, puis « toutes ».
            "informations": infos[:5],
            "autres_informations": infos.count() > 5,
        },
    )


def accueil(request):
    """Page d'accueil publique (présentation du mouvement) ; tableau de bord une fois connecté."""
    if not request.user.is_authenticated:
        return _vitrine(request)
    from apps.bureaux.menu import nom_bureau
    from apps.bureaux.perimetre import unites_gerees
    from apps.comptes.tableau import tuiles

    # Bureaux locaux seulement : le national a sa propre carte (décision du 19/11/2026).
    bureaux_locaux = [
        (nom_bureau(u), u.cle) for u in unites_gerees(request.user) if u.niveau != "national"
    ]
    return render(
        request,
        "accueil.html",
        {"tuiles": tuiles(request.user), "bureaux_locaux": bureaux_locaux},
    )


def accueil_du_site(request):
    """La page d'accueil du site elle-même, aussi une fois connecté (décision du 19/11/2026)."""
    return _vitrine(request)


class ChangerMotDePasse(auth_views.PasswordChangeView):
    template_name = "comptes/changer_mot_de_passe.html"
    success_url = reverse_lazy("accueil")

    def form_valid(self, form):
        reponse = super().form_valid(form)
        self.request.user.doit_changer_mot_de_passe = False
        self.request.user.save(update_fields=["doit_changer_mot_de_passe"])
        messages.success(self.request, "Votre mot de passe a été changé.")
        return reponse


def a_propos(request):
    """Page publique « À propos du site » (28/12/2026) : pourquoi le site, qui l'a conçu."""
    from apps.comptes.conception import CONCEPTEUR, DEBUT_DU_PROJET

    return render(
        request,
        "a_propos.html",
        {"concepteur": CONCEPTEUR, "debut": DEBUT_DU_PROJET},
    )


def protection_donnees(request):
    """Page publique « Protection de vos données » (Code du numérique, APDP)."""
    from django.conf import settings

    return render(
        request,
        "protection_donnees.html",
        {"contact": getattr(settings, "CONTACT_DONNEES", "")},
    )


@login_required
def parametres(request):
    """Paramètres personnels (15/12/2026) : thème du site, mot de passe, double vérification."""
    double_verification = None
    if doit_verifier(request.user):
        from apps.securite.models import DoubleVerification

        double_verification = (
            DoubleVerification.objects.filter(compte=request.user, active=True).first() or False
        )
    return render(request, "comptes/parametres.html", {"double_verification": double_verification})


def aide(request):
    """Fiches « Comment faire… » (16/12/2026) : visibles de tous, sans connexion."""
    from apps.comptes.aide import FICHES

    return render(request, "comptes/aide.html", {"fiches": FICHES})


def fiche_aide(request, slug):
    from django.http import Http404

    from apps.comptes.aide import fiche_par_slug

    fiche = fiche_par_slug(slug)
    if fiche is None:
        raise Http404("Fiche inconnue.")
    return render(request, "comptes/fiche_aide.html", {"fiche": fiche})
