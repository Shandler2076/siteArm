from django.utils.functional import SimpleLazyObject

from apps.bureaux.menu import a_faire, construire_menu
from apps.bureaux.perimetre import est_bn, unites_cotisations, unites_gerees


def bureaux(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    contexte = {
        "mes_unites": SimpleLazyObject(lambda: unites_gerees(user)),
        "mes_unites_cotisations": SimpleLazyObject(lambda: unites_cotisations(user)),
        "est_bn": SimpleLazyObject(lambda: user.has_perm("membres.gerer_membres")),
        # Espace national du gardien des périmètres (mandat national ou superutilisateur).
        "espace_national": SimpleLazyObject(lambda: est_bn(user)),
        "nb_decisions": SimpleLazyObject(lambda: _nb_decisions(user)),
        "mes_fonctions": SimpleLazyObject(lambda: _fonctions(user)),
        "mon_avatar": SimpleLazyObject(lambda: _avatar(user)),
    }
    menu = SimpleLazyObject(lambda: construire_menu(request))
    contexte["menu"] = menu
    # « À faire » en tête du menu : seulement ce qui attend, avec son nombre (15/12/2026).
    contexte["menu_a_faire"] = SimpleLazyObject(lambda: a_faire(menu))
    return contexte


def _nb_decisions(user) -> int:
    from apps.mouvements.models import EN_COURS, EtatDemande, Mutation, Signalement

    if not user.has_perm("membres.gerer_membres"):
        return 0
    return (
        Mutation.objects.filter(etat__in=EN_COURS).count()
        + Signalement.objects.filter(etat=EtatDemande.BN).count()
    )


def _avatar(user) -> dict:
    """Petit rond du membre connecté (17/12/2026) : sa photo validée, sinon l'avatar par
    défaut ; un clic mène à « Mon profil » (ou aux Paramètres pour un compte sans membre)."""
    from django.urls import reverse

    membre = getattr(user, "membre", None)
    if membre is None:
        return {"lien": reverse("parametres"), "photo": ""}
    photo = membre.photo_acceptee
    return {
        "lien": reverse("membres:mon_profil"),
        "photo": reverse("membres:miniature", args=[photo.pk]) if photo else "",
    }


def _fonctions(user) -> list[str]:
    from apps.bureaux.services import libelles_fonctions

    return libelles_fonctions(user)
