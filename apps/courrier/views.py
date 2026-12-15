"""Pages du courrier. Les droits viennent du gardien des périmètres (`unites_courrier`,
`membres_visibles`, `qualite_signataire`) et de `services.peut_voir`."""

import mimetypes

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Prefetch, Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST

from apps.bureaux.perimetre import (
    Niveau,
    membres_visibles,
    peut_deposer_signature,
    unite_par_cle,
    unites_courrier,
)
from apps.courrier import services
from apps.courrier.models import (
    TAILLES,
    Courrier,
    Destinataire,
    Etat,
    FormeDocument,
    Langue,
    Mode,
    MotClavier,
    Nature,
    OrigineMot,
    PieceJointe,
    Police,
    ReglagesClavier,
    TypeDestinataire,
)
from apps.securite.services import double_verification_active

NIVEAUX = [
    (Niveau.REGION, "Tous les bureaux régionaux de coordination"),
    (Niveau.CIRCUIT, "Tous les bureaux de section circuit"),
    (Niveau.PAROISSE, "Tous les bureaux d'unité paroissiale"),
]

TYPES_DOCUMENT = (
    {
        "cle": "courrier",
        "libelle": "Courrier",
        "description": "Lettre administrative standard.",
        "nature": Nature.LETTRE,
        "forme": FormeDocument.STANDARD,
        "numero": True,
    },
    {
        "cle": "lettre-services",
        "libelle": "Lettre entre services administratifs",
        "description": "Correspondance entre bureaux, avec références.",
        "nature": Nature.LETTRE,
        "forme": FormeDocument.LETTRE_SERVICES,
        "numero": True,
    },
    {
        "cle": "lettre-personnelle",
        "libelle": "Lettre à forme personnelle",
        "description": "Lettre personnelle avec expéditeur et formule d’appel.",
        "nature": Nature.LETTRE,
        "forme": FormeDocument.LETTRE_PERSONNELLE,
        "numero": False,
    },
    {
        "cle": "communique",
        "libelle": "Communiqué",
        "description": "Information diffusée aux bureaux ou aux membres.",
        "nature": Nature.COMMUNIQUE,
        "forme": FormeDocument.STANDARD,
        "numero": True,
    },
    {
        "cle": "note-service",
        "libelle": "Note de service",
        "description": "Directive officielle avec sa date d’effet.",
        "nature": Nature.AUTRE,
        "forme": FormeDocument.NOTE_SERVICE,
        "numero": True,
        "titre": "NOTE DE SERVICE",
    },
    {
        "cle": "compte-rendu",
        "libelle": "Compte rendu de réunion",
        "description": "Réunion, participants, ordre du jour et décisions.",
        "nature": Nature.AUTRE,
        "forme": FormeDocument.COMPTE_RENDU,
        "numero": True,
        "titre": "COMPTE RENDU DE RÉUNION",
    },
    {
        "cle": "autre",
        "libelle": "Autre document",
        "description": "Décision, lettre de recommandation ou autre document.",
        "nature": Nature.AUTRE,
        "forme": FormeDocument.STANDARD,
        "numero": True,
    },
)
TYPES_DOCUMENT_PAR_CLE = {type_document["cle"]: type_document for type_document in TYPES_DOCUMENT}


def _unite(request, cle):
    """Bureau dont le compte tient le courrier ; sinon 404 (même pour le BN)."""
    unite = unite_par_cle(cle)
    if unite is None or unite not in unites_courrier(request.user):
        raise Http404
    return unite


def _gerer_membres(request):
    if not request.user.has_perm("membres.gerer_membres"):
        raise Http404


def _clavier():
    return {"lettres": ReglagesClavier.courant().liste()}


@login_required
def recus(request, cle):
    unite = _unite(request, cle)
    courriers = list(services.courriers_recus(unite)[:200])
    lignes = {
        d.courrier_id: d
        for d in Destinataire.objects.filter(
            courrier__in=courriers,
            type=TypeDestinataire.BUREAU,
            unite_cle=unite.cle,
            actif=True,
        )
    }
    services.marquer_recus(lignes.values(), request.user)  # accusé de réception
    return render(
        request,
        "courrier/recus.html",
        {"unite": unite, "lignes": [(c, lignes.get(c.pk)) for c in courriers]},
    )


@login_required
def envoyes(request, cle):
    unite = _unite(request, cle)
    courriers = services.courriers_envoyes(unite).annotate(
        nb_destinataires=Count(
            "destinataires",
            filter=Q(destinataires__transmis_par="", destinataires__actif=True),
        )
    )[:300]
    return render(request, "courrier/envoyes.html", {"unite": unite, "courriers": courriers})


def _presentation_contexte() -> dict:
    from apps.courrier.models import POLICE_PAR_LANGUE, POLICES_GOUN

    return {
        "langues": Langue.choices,
        "polices": Police.choices,
        "tailles": TAILLES,
        "formes": FormeDocument.choices,
        "police_par_langue": {k: v for k, v in POLICE_PAR_LANGUE.items()},
        "polices_goun": [str(p) for p in POLICES_GOUN],
        "familles_apercu": FAMILLES_APERCU,
    }


@login_required
def en_correction(request, cle):
    unite = _unite(request, cle)
    courriers = services.courriers_envoyes(unite).filter(etat=Etat.A_CORRIGER)
    return render(request, "courrier/en_correction.html", {"unite": unite, "courriers": courriers})


@login_required
def abandonnes(request, cle):
    unite = _unite(request, cle)
    courriers = services.courriers_envoyes(unite).filter(etat=Etat.ANNULE)
    return render(
        request,
        "courrier/abandonnes.html",
        {"unite": unite, "courriers": courriers, "jours": services.DUREE_ABANDON_JOURS},
    )


def _entiers(valeurs) -> list[int]:
    return [int(v) for v in valeurs if str(v).isdigit()]


def _donnees_formulaire(request, unite) -> dict:
    """Champs du formulaire « Nouveau courrier » (mêmes pour la préparation et l'aperçu)."""
    champs_document = {champ: request.POST.get(champ, "") for champ in services.CHAMPS_DOCUMENT}
    return {
        "nature": request.POST.get("nature", ""),
        "forme": request.POST.get("forme", FormeDocument.STANDARD),
        "titre": request.POST.get("titre", ""),
        "mode": request.POST.get("mode", Mode.REDIGE),
        "objet": request.POST.get("objet", ""),
        "texte": request.POST.get("texte", ""),
        "lieu": request.POST.get("lieu", ""),
        "langue": request.POST.get("langue", Langue.FRANCAIS),
        "adresse": request.POST.get("adresse", ""),
        "police": request.POST.get("police", ""),
        "taille": request.POST.get("taille", 12),
        "une_page": bool(request.POST.get("une_page")),
        **champs_document,
        "champs_document": champs_document,
        "bureaux": request.POST.getlist("bureaux"),
        "niveaux": request.POST.getlist("niveaux"),
        "membres": request.POST.getlist("membres"),
    }


@login_required
def nouveau(request, cle):
    unite = _unite(request, cle)
    annee = timezone.localdate().year
    proposes = services.bureaux_proposes(unite)
    donnees = _donnees_formulaire(request, unite)
    type_id = ""
    etape = "types"
    membres = []
    if request.method == "POST":
        type_id = request.POST.get("nouveau_type") or request.POST.get("type_document", "")
        type_document = TYPES_DOCUMENT_PAR_CLE.get(type_id)
        if type_document is None and not request.POST.get("action_etape"):
            # Compatibilité avec les formulaires déjà ouverts avant cette refonte.
            nature = request.POST.get("nature", Nature.LETTRE)
            forme = request.POST.get("forme", FormeDocument.STANDARD)
            formes_document = {
                FormeDocument.LETTRE_SERVICES: (Nature.LETTRE, "lettre-services"),
                FormeDocument.LETTRE_PERSONNELLE: (Nature.LETTRE, "lettre-personnelle"),
                FormeDocument.NOTE_SERVICE: (Nature.AUTRE, "note-service"),
                FormeDocument.COMPTE_RENDU: (Nature.AUTRE, "compte-rendu"),
            }
            if forme in formes_document and nature == formes_document[forme][0]:
                type_id = formes_document[forme][1]
            elif forme == FormeDocument.STANDARD:
                type_id = {
                    Nature.LETTRE: "courrier",
                    Nature.COMMUNIQUE: "communique",
                    Nature.AUTRE: "autre",
                }.get(nature, "")
            else:
                type_id = ""
            type_document = TYPES_DOCUMENT_PAR_CLE.get(type_id)

        if type_document is None:
            messages.error(request, "Choisissez un type de document valide.")
        else:
            donnees["nature"] = type_document["nature"]
            donnees["forme"] = type_document["forme"]
            if request.POST.get("nouveau_type"):
                titre_predefini = {
                    type_def["titre"] for type_def in TYPES_DOCUMENT if type_def.get("titre")
                }
                if donnees["titre"] in titre_predefini or not donnees["titre"]:
                    donnees["titre"] = type_document.get("titre", "")
            etape = request.POST.get("action_etape")
            if request.POST.get("nouveau_type"):
                etape = "parametres"
            elif not etape:
                etape = "preparer"
            if etape not in {"types", "parametres", "redaction", "preparer"}:
                etape = "parametres"
            if etape == "preparer":
                membres = list(
                    membres_visibles(unite)
                    .filter(pk__in=_entiers(donnees["membres"]))
                    .exclude(statut__in=services.SORTIS)
                )
                try:
                    c = services.preparer(
                        unite=unite,
                        fichier=request.FILES.get("fichier"),
                        pieces=request.FILES.getlist("pieces"),
                        par=request.user,
                        **donnees,
                    )
                except services.CourrierRefuse as e:
                    messages.error(request, str(e))
                    etape = "redaction"
                else:
                    messages.success(request, "Courrier préparé : il attend la signature.")
                    return redirect("courrier:detail", c.pk)
    elif request.GET.get("type") in TYPES_DOCUMENT_PAR_CLE:
        type_id = request.GET["type"]
        type_document = TYPES_DOCUMENT_PAR_CLE[type_id]
        donnees["nature"] = type_document["nature"]
        donnees["forme"] = type_document["forme"]
        donnees["titre"] = type_document.get("titre", "")
        etape = "parametres"

    type_document = TYPES_DOCUMENT_PAR_CLE.get(type_id)
    if type_document:
        donnees["nature"] = type_document["nature"]
        donnees["forme"] = type_document["forme"]
    membres = (
        list(
            membres_visibles(unite)
            .filter(pk__in=_entiers(donnees["membres"]))
            .exclude(statut__in=services.SORTIS)
        )
        if donnees["membres"]
        else []
    )
    choisis = set(donnees["bureaux"])
    return render(
        request,
        "courrier/nouveau.html",
        {
            "unite": unite,
            "etape": etape,
            "type_id": type_id,
            "type_document": type_document,
            "types_document": TYPES_DOCUMENT,
            "bureaux_proposes": [{"cle": u.cle, "libelle": _libelle_choix(u)} for u in proposes],
            "bureaux_choisis": [
                {"cle": u.cle, "libelle": _libelle_choix(u)} for u in proposes if u.cle in choisis
            ],
            "niveaux": NIVEAUX if unite.niveau != Niveau.PAROISSE else [],
            "apercu_numero": services.numero_complet(
                unite, services.proposer_numero(unite, annee), annee
            ),
            "lieu": services.lieu_par_defaut(unite),
            "d": donnees,
            "forme_choisie": donnees["forme"],
            "niveaux_choisis": set(donnees["niveaux"]),
            "membres_choisis": membres,
            "clavier": _clavier(),
            "Nature": Nature,
            "url_apercu": reverse("courrier:apercu", args=[unite.cle]),
            "url_apercu_pdf": reverse("courrier:apercu_pdf", args=[unite.cle]),
            **_presentation_contexte(),
        },
    )


def _libelle_choix(u) -> str:
    return "Bureau National de Commandement" if u.niveau == Niveau.NATIONAL else u.libelle


def _rendu_apercu(request, c) -> HttpResponse:
    from apps.courrier.pdf import LIGNES_FIXES

    unite = services.unite_expeditrice(c)
    return render(
        request,
        "courrier/_apercu.html",
        {
            "c": c,
            "d": request.POST if request.method == "POST" else {},
            "forme_choisie": (
                request.POST.get("forme") or c.forme if request.method == "POST" else c.forme
            ),
            "ligne_bureau": services.ligne_bureau(unite) if unite else "",
            "lignes_fixes": LIGNES_FIXES,
            "texte": mark_safe(services.texte_html(services.texte_document(c))),
            "adresse_expediteur": c.adresse_expediteur,
            "famille": FAMILLES_APERCU.get(c.police, "serif"),
        },
    )


FAMILLES_APERCU = {
    "liberation_serif": "CourrierLiberationSerif",
    "liberation_sans": "CourrierLiberationSans",
    "charis": "CourrierCharis",
    "gentium": "CourrierGentium",
    "noto_serif": "CourrierNotoSerif",
    "andika": "CourrierAndika",
    "lato": "CourrierLato",
    "carlito": "CourrierCarlito",
    "caladea": "CourrierCaladea",
    "crimson_text": "CourrierCrimsonText",
    "ibm_plex_serif": "CourrierIBMPlexSerif",
    "pt_serif": "CourrierPTSerif",
    "pt_sans": "CourrierPTSans",
    "cousine": "CourrierCousine",
    "courier_prime": "CourrierCourierPrime",
    "comic_neue": "CourrierComicNeue",
}


def _pdf_apercu(c) -> HttpResponse:
    from apps.courrier.pdf import courrier_pdf

    r = HttpResponse(courrier_pdf(c, avec_membres=False), content_type="application/pdf")
    r["Content-Disposition"] = 'inline; filename="apercu-courrier.pdf"'
    r["Cache-Control"] = "private, no-store"
    return r


def _erreur_apercu(request, message) -> HttpResponse:
    return render(request, "courrier/_apercu_erreur.html", {"message": message})


@login_required
@require_POST
def apercu(request, cle, en_pdf=False):
    """Aperçu du nouveau courrier, sans rien enregistrer (décision du 18/11/2026)."""
    unite = _unite(request, cle)
    try:
        c = services.apercu(unite=unite, par=request.user, **_donnees_formulaire(request, unite))
    except services.CourrierRefuse as e:
        return _erreur_apercu(request, str(e))
    return _pdf_apercu(c) if en_pdf else _rendu_apercu(request, c)


@login_required
@require_POST
def apercu_modification(request, pk, en_pdf=False):
    """Aperçu d'un courrier en correction, avec les modifications non encore enregistrées."""
    c = _courrier_visible(request, pk)
    unite = services.unite_expeditrice(c)
    if unite is None or unite not in unites_courrier(request.user):
        raise Http404
    try:
        apercu_c = services.apercu_modification(
            c,
            par=request.user,
            objet=request.POST.get("objet", ""),
            texte=request.POST.get("texte", ""),
            lieu=request.POST.get("lieu", ""),
            adresse=request.POST.get("adresse", ""),
            titre=request.POST.get("titre"),
            langue=request.POST.get("langue") or None,
            police=request.POST.get("police") or None,
            taille=request.POST.get("taille") or None,
            une_page=bool(request.POST.get("une_page")),
            forme=request.POST.get("forme") or None,
            champs_document={
                champ: request.POST.get(champ, "") for champ in services.CHAMPS_DOCUMENT
            },
        )
    except services.CourrierRefuse as e:
        return _erreur_apercu(request, str(e))
    return _pdf_apercu(apercu_c) if en_pdf else _rendu_apercu(request, apercu_c)


@login_required
def mots(request):
    """Mots proposés par le clavier goun pendant la frappe (rédacteurs de courrier seulement)."""
    if not (unites_courrier(request.user) or request.user.has_perm("membres.gerer_membres")):
        raise Http404
    r = JsonResponse({"mots": services.proposer_mots(request.GET.get("debut", "")[:60])})
    r["Cache-Control"] = "private, max-age=600"
    return r


@login_required
def recherche(request, cle):
    """Recherche d'un membre du périmètre du bureau (matricule ou nom), réponse JSON."""
    from django.db.models import Q

    unite = _unite(request, cle)
    texte = request.GET.get("q", "").strip()
    resultats = []
    if len(texte) >= 2:
        filtre = Q()
        for mot in texte.split():
            filtre &= Q(nom__icontains=mot) | Q(prenoms__icontains=mot)
        membres = (
            membres_visibles(unite)
            .filter(Q(matricule__icontains=texte) | filtre)
            .exclude(statut__in=services.SORTIS)
            .order_by("nom", "prenoms")[:20]
        )
        resultats = [{"pk": m.pk, "nom": m.nom_complet, "matricule": m.matricule} for m in membres]
    return JsonResponse({"resultats": resultats})


def vue_complete(request, c: Courrier) -> bool:
    """Seul l'expéditeur voit les noms de tous les destinataires et leur suivi."""
    unite = services.unite_expeditrice(c)
    return unite is not None and unite in unites_courrier(request.user)


def _rubrique(request, c: Courrier, mes_lignes=()) -> str | None:
    """Rubrique du menu à marquer sur les pages d'un courrier (on sait toujours où l'on est)."""
    unite = services.unite_expeditrice(c)
    signe = c.etat == Etat.A_SIGNER and services.peut_signer(request.user, c)
    if signe:
        return reverse("courrier:a_signer")
    if unite is not None and unite in unites_courrier(request.user):
        nom = {
            Etat.A_CORRIGER: "courrier:en_correction",
            Etat.ANNULE: "courrier:abandonnes",
        }.get(c.etat, "courrier:envoyes")
        return reverse(nom, args=[unite.cle])
    for d in mes_lignes:
        if d.type == TypeDestinataire.BUREAU:
            return reverse("courrier:recus", args=[d.unite_cle])
    return reverse("courrier:moi") if mes_lignes else None


def _courrier_visible(request, pk) -> Courrier:
    c = get_object_or_404(Courrier, pk=pk)
    if not services.peut_voir(request.user, c):
        raise Http404
    return c


@login_required
def detail(request, pk):
    c = _courrier_visible(request, pk)
    mes_lignes = services.destinataires_du_compte(request.user, c)
    for d in mes_lignes:
        services.ouvrir(d, request.user)  # accusé de lecture
    unite = services.unite_expeditrice(c)
    expediteur = unite is not None and unite in unites_courrier(request.user)
    voit_suivi = vue_complete(request, c)
    request.rubrique_menu = _rubrique(request, c, mes_lignes)
    transmis = (
        c.destinataires.filter(actif=True)
        .exclude(transmis_par="")
        .values("transmis_par")
        .annotate(n=Count("pk"), lus=Count("lu_le"))
        .order_by("transmis_par")
        if voit_suivi
        else []
    )
    cles_bureaux = {d.unite_cle for d in mes_lignes if d.type == TypeDestinataire.BUREAU}
    bureaux_transmetteurs = [u for u in unites_courrier(request.user) if u.cle in cles_bureaux]
    return render(
        request,
        "courrier/detail.html",
        {
            "c": c,
            "mes_lignes": [Destinataire.objects.get(pk=d.pk) for d in mes_lignes],
            "expediteur": expediteur,
            "suivi": list(services.destinataires_directs(c).select_related("lu_par", "accuse_par"))
            if voit_suivi
            else [],
            "transmis": [(unite_par_cle(t["transmis_par"]), t["n"], t["lus"]) for t in transmis],
            "qualite": services.peut_signer(request.user, c),
            "a_signature": services.signature_active(request.user) is not None,
            "transmettre": bureaux_transmetteurs if c.envoye else [],
            "texte_html": mark_safe(services.texte_html(services.texte_document(c))),
            "destinataire_texte": services.libelle_destinataires(
                c, avec_membres=voit_suivi, membre=getattr(request.user, "membre", None)
            ),
        },
    )


@login_required
@require_POST
def action(request, pk):
    c = _courrier_visible(request, pk)
    quoi = request.POST.get("action", "")
    try:
        if quoi == "valider":
            version = request.POST.get("version", "")
            services.valider(c, par=request.user, version=int(version) if version.isdigit() else -1)
            messages.success(request, "Courrier signé et envoyé.")
        elif quoi == "renvoyer":
            services.renvoyer(c, motif=request.POST.get("motif", ""), par=request.user)
            messages.success(request, "Correction demandée au secrétaire.")
        elif quoi == "corriger":
            services.mettre_en_correction(c, par=request.user)
            return redirect("courrier:modifier", c.pk)
        elif quoi == "soumettre":
            services.soumettre_a_la_signature(c, par=request.user)
            messages.success(request, "Courrier soumis à la signature.")
        elif quoi == "planifier":
            quand = parse_datetime(request.POST.get("date_envoi_programmee", "").strip())
            services.planifier_envoi(c, quand=quand, par=request.user)
            messages.success(request, "Envoi différé programmé.")
        elif quoi == "annuler_programmation":
            services.annuler_programmation(c, par=request.user)
            messages.success(request, "Envoi différé annulé.")
        elif quoi == "reprendre":
            services.reprendre(c, par=request.user)
            messages.success(request, "Courrier repris : il est en correction.")
            return redirect("courrier:modifier", c.pk)
        elif quoi == "supprimer":
            cle = c.expediteur_cle
            services.supprimer(c, par=request.user)
            messages.success(request, "Courrier supprimé.")
            return redirect("courrier:abandonnes", cle)
        elif quoi == "abandonner":
            services.annuler(c, par=request.user)
            messages.success(request, "Courrier abandonné.")
        elif quoi == "accuser":
            ligne = get_object_or_404(Destinataire, pk=request.POST.get("ligne", ""), courrier=c)
            services.accuser(ligne, par=request.user)
            messages.success(request, "Merci : l'expéditeur voit que vous avez reçu le courrier.")
        elif quoi == "transmettre":
            unite = unite_par_cle(request.POST.get("unite", ""))
            if unite is None:
                raise Http404
            n = services.transmettre_aux_membres(c, unite, par=request.user)
            messages.success(request, f"Communiqué transmis à {n} membre(s).")
        elif quoi == "transmettre_cibles":
            unite = unite_par_cle(request.POST.get("unite", ""))
            if unite is None:
                raise Http404
            n = services.transmettre_aux_membres(
                c, unite, membres=request.POST.getlist("membres"), par=request.user
            )
            messages.success(request, f"Courrier transmis à {n} membre(s).")
        else:
            raise Http404
    except services.CourrierRefuse as e:
        messages.error(request, str(e))
    return redirect("courrier:detail", c.pk)


@login_required
def modifier(request, pk):
    c = _courrier_visible(request, pk)
    unite = services.unite_expeditrice(c)
    if unite is None or unite not in unites_courrier(request.user):
        raise Http404
    if c.etat != Etat.A_CORRIGER:  # « Modifier » met d'abord le courrier en correction
        return redirect("courrier:detail", c.pk)
    request.rubrique_menu = reverse("courrier:en_correction", args=[unite.cle])
    membres_choisis = list(
        c.destinataires.filter(type=TypeDestinataire.MEMBRE, actif=True, transmis_par="")
        .select_related("membre")
        .values_list("membre", flat=True)
    )
    if request.method == "POST":
        ids_membres = _entiers(request.POST.getlist("membres"))
        membres_choisis = list(
            membres_visibles(unite).filter(pk__in=ids_membres).exclude(statut__in=services.SORTIS)
        )
        soumettre = "soumettre" in request.POST
        try:
            services.modifier(
                c,
                objet=request.POST.get("objet", ""),
                texte=request.POST.get("texte", ""),
                fichier=request.FILES.get("fichier"),
                lieu=request.POST.get("lieu", ""),
                adresse=request.POST.get("adresse", ""),
                titre=request.POST.get("titre"),
                langue=request.POST.get("langue") or None,
                police=request.POST.get("police") or None,
                taille=request.POST.get("taille") or None,
                une_page=bool(request.POST.get("une_page")),
                forme=request.POST.get("forme") or None,
                champs_document={
                    champ: request.POST.get(champ, "") for champ in services.CHAMPS_DOCUMENT
                },
                membres=request.POST.getlist("membres"),
                soumettre=soumettre,
                par=request.user,
            )
        except services.CourrierRefuse as e:
            messages.error(request, str(e))
        else:
            if soumettre:
                messages.success(request, "Courrier corrigé et soumis à la signature.")
                return redirect("courrier:detail", c.pk)
            messages.success(request, "Modifications enregistrées (toujours en correction).")
            return redirect("courrier:modifier", c.pk)
        c.refresh_from_db()
    return render(
        request,
        "courrier/modifier.html",
        {
            "c": c,
            "d": request.POST if request.method == "POST" else {},
            "forme_choisie": (
                request.POST.get("forme") or c.forme if request.method == "POST" else c.forme
            ),
            "unite": unite,
            "membres_choisis": (
                membres_choisis
                if request.method == "POST"
                else [
                    d.membre
                    for d in c.destinataires.filter(
                        type=TypeDestinataire.MEMBRE, actif=True, transmis_par=""
                    ).select_related("membre")
                ]
            ),
            "clavier": _clavier(),
            "url_apercu": reverse("courrier:apercu_modification", args=[c.pk]),
            "url_apercu_pdf": reverse("courrier:apercu_modification_pdf", args=[c.pk]),
            **_presentation_contexte(),
            "formes": [
                (valeur, libelle)
                for valeur, libelle in FormeDocument.choices
                if valeur == FormeDocument.STANDARD
                or (
                    c.nature == Nature.LETTRE
                    and valeur in (FormeDocument.LETTRE_SERVICES, FormeDocument.LETTRE_PERSONNELLE)
                )
                or (
                    c.nature == Nature.AUTRE
                    and valeur in (FormeDocument.NOTE_SERVICE, FormeDocument.COMPTE_RENDU)
                )
            ],
        },
    )


def _fichier(champ, nom, *, telecharger=True):
    """Fichier privé. Ce qui a été importé vient de l'extérieur : proposé au téléchargement, pas
    ouvert dans le navigateur sous l'adresse du site."""
    if not champ:
        raise Http404
    type_contenu = mimetypes.guess_type(champ.name)[0] or "application/octet-stream"
    r = FileResponse(
        champ.open("rb"), content_type=type_contenu, filename=nom, as_attachment=telecharger
    )
    r["Cache-Control"] = "private, no-store"
    return r


@login_required
def pdf(request, pk):
    from apps.courrier.pdf import courrier_pdf

    c = _courrier_visible(request, pk)
    complet = vue_complete(request, c)
    membre = getattr(request.user, "membre", None)
    r = HttpResponse(
        courrier_pdf(c, avec_membres=complet, membre=membre), content_type="application/pdf"
    )
    nom = f"courrier-{c.annee}-{c.numero_ordre:03d}.pdf"
    r["Content-Disposition"] = f'inline; filename="{nom}"'
    r["Cache-Control"] = "private, no-store"
    return r


@login_required
def docx(request, pk):
    c = _courrier_visible(request, pk)
    if c.forme not in {
        FormeDocument.LETTRE_SERVICES,
        FormeDocument.LETTRE_PERSONNELLE,
        FormeDocument.NOTE_SERVICE,
        FormeDocument.COMPTE_RENDU,
    }:
        raise Http404
    from apps.courrier.docx import courrier_docx

    r = HttpResponse(
        courrier_docx(c),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    nom = f"courrier-{c.annee}-{c.numero_ordre:03d}.docx"
    r["Content-Disposition"] = f'attachment; filename="{nom}"'
    r["Cache-Control"] = "private, no-store"
    return r


@login_required
def original(request, pk):
    c = _courrier_visible(request, pk)
    return _fichier(c.fichier, c.fichier.name.rsplit("/", 1)[-1] if c.fichier else "")


@login_required
def piece(request, pk, piece_pk):
    c = _courrier_visible(request, pk)
    p = get_object_or_404(PieceJointe, pk=piece_pk, courrier=c)
    return _fichier(p.fichier, p.fichier.name.rsplit("/", 1)[-1])


@login_required
def a_signer(request):
    return render(
        request,
        "courrier/a_signer.html",
        {
            "courriers": services.courriers_a_signer(request.user),
            "a_signature": services.signature_active(request.user) is not None,
        },
    )


@login_required
def moi(request):
    membre = getattr(request.user, "membre", None)
    if membre is None:
        raise Http404
    courriers = list(services.courriers_du_membre(membre)[:200])
    return render(request, "courrier/moi.html", {"courriers": courriers})


@login_required
def ma_signature(request):
    if not peut_deposer_signature(request.user):
        raise Http404
    if request.method == "POST":
        fichier = request.FILES.get("image")
        if fichier is None:
            messages.error(request, "Choisissez l'image de votre signature.")
        else:
            try:
                services.deposer_signature(
                    request.user,
                    fichier,
                    mot_de_passe=request.POST.get("mot_de_passe", ""),
                    code=request.POST.get("code", ""),
                )
            except services.CourrierRefuse as e:
                messages.error(request, str(e))
            else:
                messages.success(request, "Votre signature est enregistrée.")
                return redirect("courrier:ma_signature")
    return render(
        request,
        "courrier/ma_signature.html",
        {
            "signature": services.signature_active(request.user),
            "avec_code": double_verification_active(request.user),
        },
    )


@login_required
def ma_signature_image(request):
    """L'image n'est montrée qu'à son propriétaire (pas même au BN)."""
    sig = services.signature_active(request.user)
    if sig is None:
        raise Http404
    return _fichier(sig.image, "signature.png", telecharger=False)  # image produite par le site


def verifier(request, jeton):
    """Page publique ouverte par le QR code : authentique ou non, sans le texte du courrier."""
    if not services.JETON.match(jeton or ""):
        c = None
    else:
        c = Courrier.objects.filter(jeton=jeton, etat=Etat.ENVOYE).first()
    reponse = render(request, "courrier/verifier.html", {"c": c})
    reponse["Cache-Control"] = "no-store"
    reponse["X-Robots-Tag"] = "noindex"
    return reponse


@login_required
def bn_registre(request):
    _gerer_membres(request)
    # Registre du national seulement (décision du 18/11/2026) : courriers envoyés par le BN et
    # courriers adressés au BN. Chaque région, circuit, paroisse tient le sien.
    national = Q(expediteur_cle="national") | Q(
        destinataires__type=TypeDestinataire.BUREAU,
        destinataires__unite_cle="national",
        destinataires__actif=True,
    )
    courriers = (
        Courrier.objects.filter(national, etat=Etat.ENVOYE)
        .distinct()
        .prefetch_related(
            Prefetch(
                "destinataires",
                queryset=Destinataire.objects.filter(
                    actif=True, transmis_par="", type=TypeDestinataire.BUREAU
                ),
            )
        )
    )
    bureau = request.GET.get("bureau", "")
    if bureau == "envoyes":
        courriers = courriers.filter(expediteur_cle="national")
    elif bureau == "recus":
        courriers = courriers.exclude(expediteur_cle="national")
    annee = request.GET.get("annee", "")
    if annee.isdigit():
        courriers = courriers.filter(annee=int(annee))
    expediteurs = [
        ("envoyes", "Envoyés par le Bureau National de Commandement"),
        ("recus", "Reçus des bureaux"),
    ]
    return render(
        request,
        "courrier/bn_registre.html",
        {
            "courriers": courriers.order_by("-date_envoi")[:500],
            "expediteurs": expediteurs,
            "bureau": bureau,
            "annee": annee,
        },
    )


@login_required
def bn_clavier(request):
    _gerer_membres(request)
    if request.method == "POST":
        quoi = request.POST.get("action")
        try:
            if quoi == "lettres":
                services.enregistrer_lettres(request.POST.get("lettres", ""), par=request.user)
                messages.success(request, "Lettres du clavier enregistrées.")
            elif quoi == "mots":
                n = services.enregistrer_mots_bn(request.POST.get("mots", ""), par=request.user)
                messages.success(request, f"{n} mot(s) enregistré(s).")
            elif quoi == "masquer":
                services.masquer_mot(request.POST.get("mot", ""), par=request.user)
                messages.success(request, "Mot retiré des propositions.")
        except services.CourrierRefuse as e:
            messages.error(request, str(e))
        return redirect("courrier:bn_clavier")
    return render(
        request,
        "courrier/bn_clavier.html",
        {
            "lettres": ReglagesClavier.courant().lettres,
            "mots_bn": "\n".join(
                MotClavier.objects.filter(origine=OrigineMot.BN, actif=True)
                .order_by("mot")
                .values_list("mot", flat=True)
            ),
            "appris": services.mots_appris_proposes(),
            "nb_lexique": MotClavier.objects.filter(origine=OrigineMot.LEXIQUE, actif=True).count(),
            "clavier": _clavier(),
        },
    )
