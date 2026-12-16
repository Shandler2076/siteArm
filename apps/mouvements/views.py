import time

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.bureaux.models import Niveau
from apps.bureaux.perimetre import (
    Unite,
    membre_pour_mutation,
    membres_visibles,
    unite_depuis_cle,
    unites_gerees,
)
from apps.membres.models import Statut
from apps.mouvements.forms import AvisForm, NouvelleMutationForm, SignalementForm
from apps.mouvements.models import EtatDemande, Mutation, Signalement, TypeSignalement
from apps.mouvements.services import (
    MouvementRefuse,
    blocage_rehabilitation,
    demander_mutation,
    donner_avis,
    mutations_pour_unite,
    signaler,
)
from apps.mouvements.statuts import STATUTS_AVEC_ACCES

LIBELLES_ACTIONS = {
    TypeSignalement.DECES: "Signaler un décès",
    TypeSignalement.DEMISSION: "Signaler une démission",
    TypeSignalement.REHABILITATION: "Demander une réhabilitation",
    TypeSignalement.CATEGORIE: "Signaler un changement de catégorie",
}
NIVEAUX_STATUT = (Niveau.PAROISSE, Niveau.NATIONAL)


def _mutation_visible(unite: Unite, pk: int) -> Mutation:
    mutation = mutations_pour_unite(unite).filter(pk=pk).first()
    if mutation is None:
        raise Http404
    return mutation


def niveau_avis(unite: Unite, mutation: Mutation, compte) -> str | None:
    """« circuit » ou « region » si cette unité est celle de départ et que son avis manque.

    Seuls les titulaires d'un mandat de cette unité donnent l'avis (pas le BN, matrice 9.1).
    """
    if mutation.etat != EtatDemande.AVIS or unite not in unites_gerees(compte):
        return None
    depart = mutation.paroisse_depart
    if unite.niveau == Niveau.CIRCUIT and unite.objet == depart.circuit:
        niveau = "circuit"
    elif unite.niveau == Niveau.REGION and unite.objet == depart.circuit.region:
        niveau = "region"
    else:
        return None
    return None if mutation.avis.filter(niveau=niveau).exists() else niveau


@login_required
def demandes(request, cle):
    unite = unite_depuis_cle(request.user, cle)
    mutations = list(mutations_pour_unite(unite)[:200])
    mutations.sort(key=lambda m: not m.en_cours)
    signalements = Signalement.objects.filter(unite=cle).select_related("membre")[:200]
    return render(
        request,
        "mouvements/demandes.html",
        {"unite": unite, "mutations": mutations, "signalements": signalements},
    )


@login_required
def nouvelle_mutation(request, cle):
    """Demande de mutation en deux temps : aperçu du membre, puis confirmation.

    Navigation fluide (16/12/2026) : l'aperçu s'affiche après redirection (Post/Redirect/Get),
    à partir de la saisie gardée 15 minutes dans la session ; recharger la page ou y revenir ne
    renvoie pas le formulaire (et la recherche déjà faite n'est pas recomptée)."""
    unite = unite_depuis_cle(request.user, cle)
    if unite.niveau not in (Niveau.PAROISSE, Niveau.NATIONAL):
        raise Http404
    national = unite.niveau == Niveau.NATIONAL
    if request.method == "POST":
        form = NouvelleMutationForm(request.POST, national=national)
    else:
        form = NouvelleMutationForm(_apercu_en_attente(request, cle), national=national)
    apercu = None
    if form.is_bound and form.is_valid():
        from apps.journal.recherches import MESSAGE_LIMITE, chercher

        saisi = form.cleaned_data["matricule"]
        membre, limite = chercher(
            request.user,
            pour="mutation",
            saisi=saisi,
            trouver=membre_pour_mutation,
            illimite=national,
        )
        if limite:
            request.session.pop(CLE_APERCU_MUTATION, None)
            form.add_error("matricule", MESSAGE_LIMITE)
            return render(
                request,
                "mouvements/nouvelle_mutation.html",
                {"unite": unite, "form": form, "apercu": None},
            )
        arrivee = form.cleaned_data["paroisse_arrivee"] if national else unite.objet
        if membre is None:
            form.add_error("matricule", "Aucun membre avec ce matricule.")
        elif request.method == "POST" and request.POST.get("confirmer"):
            try:
                mutation = demander_mutation(
                    membre=membre,
                    paroisse_arrivee=arrivee,
                    par=request.user,
                    motif=form.cleaned_data["motif"],
                )
            except MouvementRefuse as exc:
                form.add_error(None, str(exc))
            else:
                request.session.pop(CLE_APERCU_MUTATION, None)
                messages.success(request, "Demande de mutation enregistrée.")
                return redirect("mouvements:mutation", cle=cle, pk=mutation.pk)
        elif request.method == "POST":
            request.session[CLE_APERCU_MUTATION] = {
                "cle": cle,
                "a": time.time(),
                "donnees": {
                    k: request.POST.get(k, "") for k in ("matricule", "paroisse_arrivee", "motif")
                },
            }
            return redirect(request.path)
        else:
            actuelle = membre.affectation_actuelle
            apercu = {
                "nom": membre.nom_complet,
                "paroisse": actuelle.paroisse.nom if actuelle else "—",
                "arrivee": arrivee,
            }
    return render(
        request,
        "mouvements/nouvelle_mutation.html",
        {"unite": unite, "form": form, "apercu": apercu},
    )


CLE_APERCU_MUTATION = "apercu_mutation"
DUREE_APERCU_MUTATION = 15 * 60  # secondes


def _apercu_en_attente(request, cle):
    """Saisie de l'aperçu gardée en session pour ce bureau, ou None (absente ou trop ancienne)."""
    attente = request.session.get(CLE_APERCU_MUTATION)
    if not attente or attente.get("cle") != cle:
        return None
    if time.time() - attente.get("a", 0) > DUREE_APERCU_MUTATION:
        request.session.pop(CLE_APERCU_MUTATION, None)
        return None
    return attente["donnees"]


@login_required
def mutation(request, cle, pk):
    unite = unite_depuis_cle(request.user, cle)
    mut = _mutation_visible(unite, pk)
    niveau = niveau_avis(unite, mut, request.user)
    return render(
        request,
        "mouvements/mutation.html",
        {
            "unite": unite,
            "mutation": mut,
            "avis": mut.avis.select_related("par"),
            "form_avis": AvisForm() if niveau else None,
        },
    )


@login_required
@require_POST
def avis(request, cle, pk):
    unite = unite_depuis_cle(request.user, cle)
    mut = _mutation_visible(unite, pk)
    niveau = niveau_avis(unite, mut, request.user)
    gere = unite in unites_gerees(request.user)
    if niveau is None and gere and unite.niveau in (Niveau.CIRCUIT, Niveau.REGION):
        depart = mut.paroisse_depart
        if unite.objet in (depart.circuit, depart.circuit.region):
            messages.error(request, "L'avis a déjà été donné ou n'est plus attendu.")
            return redirect("mouvements:mutation", cle=cle, pk=pk)
    if niveau is None:
        raise Http404
    form = AvisForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choisissez un avis favorable ou défavorable.")
        return redirect("mouvements:mutation", cle=cle, pk=pk)
    try:
        donner_avis(
            mutation=mut,
            niveau=niveau,
            favorable=form.cleaned_data["favorable"],
            commentaire=form.cleaned_data["commentaire"],
            par=request.user,
        )
        messages.success(request, "Avis enregistré.")
    except MouvementRefuse as exc:
        messages.error(request, str(exc))
    return redirect("mouvements:mutation", cle=cle, pk=pk)


@login_required
def mutation_aiguillage(request, pk):
    """Lien commun des notifications : renvoie vers la page de la mutation pour ce compte."""
    mut = get_object_or_404(Mutation.objects.select_related("membre"), pk=pk)
    if request.user.has_perm("membres.gerer_membres"):
        return redirect("mouvements:bn_mutation", pk=pk)
    for unite in unites_gerees(request.user):
        if mutations_pour_unite(unite).filter(pk=pk).exists():
            return redirect(reverse("mouvements:mutation", args=[unite.cle, pk]))
    if mut.membre.compte_id == request.user.pk:  # le membre muté : son parcours est sur sa fiche
        return redirect("membres:ma_fiche")
    raise Http404


def types_permis(unite: Unite, membre) -> list[str]:
    """Signalements que ce bureau peut faire pour ce membre, selon le niveau et le statut."""
    types = []
    if unite.niveau in NIVEAUX_STATUT:
        if membre.statut in STATUTS_AVEC_ACCES:
            types += [TypeSignalement.DECES, TypeSignalement.DEMISSION]
        if membre.statut in (Statut.DEMISSIONNAIRE, Statut.EXCLU):
            types.append(TypeSignalement.REHABILITATION)
    # Plus de « changement de catégorie » demandé par les bureaux (décision du 13/11/2026).
    return types


def contexte_fiche(unite: Unite, membre) -> dict:
    """Actions de signalement et demandes en attente, pour la fiche du membre (espace bureau)."""
    actions, blocage = [], None
    for t in types_permis(unite, membre):
        if t == TypeSignalement.REHABILITATION:
            blocage = blocage_rehabilitation(membre, timezone.localdate())
            if blocage:
                continue
        actions.append((t, LIBELLES_ACTIONS[t]))
    return {
        "actions_signalement": actions,
        "blocage_rehabilitation": blocage,
        "signalements_en_attente": membre.signalements.filter(etat=EtatDemande.BN),
    }


@login_required
def signaler_vue(request, cle, matricule, type_signalement):
    unite = unite_depuis_cle(request.user, cle)
    membre = membres_visibles(unite).filter(matricule=matricule).first()
    if membre is None or type_signalement not in types_permis(unite, membre):
        raise Http404
    form = SignalementForm(request.POST or None, type_signalement=type_signalement, membre=membre)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            signaler(
                membre=membre,
                type=type_signalement,
                par=request.user,
                unite=cle,
                date_effet=d.get("date_effet"),
                reference=d.get("reference", ""),
                nouvelle_categorie=d.get("nouvelle_categorie", ""),
                commentaire=d.get("commentaire", ""),
            )
        except MouvementRefuse as exc:
            form.add_error(None, str(exc))
        else:
            messages.success(request, "Signalement transmis au Bureau National de Commandement.")
            return redirect("bureaux:fiche_membre", cle=cle, matricule=matricule)
    return render(
        request,
        "mouvements/signaler.html",
        {
            "unite": unite,
            "membre": membre,
            "form": form,
            "titre": LIBELLES_ACTIONS[type_signalement],
        },
    )


def demandes_du_membre(membre):
    """Demandes qui concernent le membre lui-même (16/12/2026) : ses mutations, et ses
    signalements de démission ou de réhabilitation (jamais un signalement de décès)."""
    mutations = membre.mutations.select_related("paroisse_depart", "paroisse_arrivee")
    signalements = membre.signalements.exclude(type=TypeSignalement.DECES)
    return mutations.prefetch_related("avis"), signalements


def a_des_demandes(membre) -> bool:
    """Une demande concerne-t-elle le membre ? (une seule requête : le menu l'appelle partout)"""
    from django.db.models import Exists, OuterRef

    from apps.membres.models import Membre

    mutations = Mutation.objects.filter(membre=OuterRef("pk"))
    signalements = Signalement.objects.filter(membre=OuterRef("pk")).exclude(
        type=TypeSignalement.DECES
    )
    return (
        Membre.objects.filter(pk=membre.pk)
        .filter(Exists(mutations) | Exists(signalements))
        .exists()
    )


@login_required
def mes_demandes(request):
    """« Mes demandes » : où en sont les demandes qui me concernent, étape par étape.
    Les dates seulement : ni le sens ni le commentaire des avis des bureaux."""
    from apps.membres.views_membre import membre_de

    mutations, signalements = demandes_du_membre(membre_de(request))
    return render(
        request,
        "mouvements/mes_demandes.html",
        {"mutations": mutations, "signalements": signalements},
    )
