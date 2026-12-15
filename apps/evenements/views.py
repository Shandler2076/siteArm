"""Pages du Bureau National de Commandement : événements, convocations, pointage, exports."""

import datetime
import io

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.bureaux.models import Niveau
from apps.bureaux.perimetre import (
    Unite,
    membres_visibles,
    peut_gerer_avis_evenement,
    unite_par_cle,
    unites_gerees,
)
from apps.evenements.forms import EvenementForm
from apps.evenements.models import (
    AffectationSectionAvis,
    AvisEvenement,
    CandidatureAvis,
    Convocation,
    EtatAvis,
    Evenement,
    Presence,
    RegleSectionAvis,
    Role,
    SelectionAvis,
    Session,
    UniteAvis,
)
from apps.evenements.services import (
    EvenementRefuse,
    affecter_membre_avis,
    annuler_evenement,
    candidats_a_centraliser_avis,
    centraliser_avis,
    changer_date_limite_avis,
    cloturer_repartition_avis,
    completer_avis_bn,
    configurer_regle_section,
    convoquer,
    creer_evenement,
    liste_avis_bn,
    modifier_evenement,
    pointer,
    rechercher_membres,
    renvoyer_avis_unite,
    repartir_quotas,
    retirer,
    rouvrir_repartition_avis,
    soumettre_candidats,
    statistiques_repartition_avis,
    unites_enfants_avis,
    unites_non_transmises,
)
from apps.listes.filtres import FiltreListeForm, membres_filtres

bn = permission_required("evenements.gerer", raise_exception=True)
NATIONAL = Unite(Niveau.NATIONAL, None)
MAX_PROPOSES = 500
# Filtres visibles d'emblée sur la page « Convoquer » ; les autres sont sous « Plus de filtres ».
FILTRES_PRINCIPAUX = ["region", "circuit", "paroisse", "grade", "statut"]


def _pk(valeur) -> int:
    """Identifiant envoyé par un formulaire ; une valeur non numérique donne une page 404."""
    from django.http import Http404

    if not (valeur or "").isdigit():
        raise Http404
    return int(valeur)


@login_required
@bn
def liste(request):
    # Décision du 19/11/2026 : « passés » = réellement tenus (date passée, convocations
    # envoyées) ; « annulés » = annulés après l'envoi des convocations ; le reste (jamais
    # convoqué) est « non abouti », à part.
    from django.db.models import Exists, OuterRef

    from apps.evenements.models import Convocation

    maintenant = timezone.now()
    tous = Evenement.objects.annotate(
        convoque=Exists(Convocation.objects.filter(evenement=OuterRef("pk")))
    )
    return render(
        request,
        "evenements/liste.html",
        {
            "a_venir": tous.filter(debut__gte=maintenant, etat="prevu").order_by("debut"),
            "passes": tous.filter(debut__lt=maintenant, etat="prevu", convoque=True),
            "annules": tous.filter(etat="annule", convoque=True),
            "non_aboutis": tous.filter(convoque=False).exclude(debut__gte=maintenant, etat="prevu"),
        },
    )


def _champs(d, *, creation=False) -> dict:
    champs = {
        "nom": d["nom"],
        "debut": d["debut"],
        "fin": d["fin"],
        "lieu": d["lieu"],
        "description": d["description"],
        "avec_autorisation": d["avec_autorisation"],
        "avec_sections": d["avec_sections"],
        "avec_avis_membres": d["avec_avis_membres"],
        "validite_debut": d["validite_debut"],
        "validite_heures": d["validite_heures"],
    }
    if creation:
        champs["nombre_membres_demandes"] = d["nombre_membres_demandes"]
        champs["date_limite_avis"] = d["date_limite_avis"]
    return champs


@login_required
@bn
def nouveau(request):
    form = EvenementForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            ev = creer_evenement(
                **_champs(form.cleaned_data, creation=True),
                sessions=form.liste_sessions(),
                par=request.user,
            )
        except EvenementRefuse as e:
            form.add_error(None, str(e))
        else:
            messages.success(
                request, "Événement créé. Vous pouvez maintenant convoquer les membres."
            )
            return redirect("evenements:detail", pk=ev.pk)
    return render(request, "evenements/formulaire.html", {"form": form, "ev": None})


@login_required
@bn
def modifier(request, pk):
    ev = get_object_or_404(Evenement, pk=pk)
    form = EvenementForm(
        request.POST or None, initial=EvenementForm.initial_depuis(ev), deja_cree=True
    )
    if request.method == "POST" and form.is_valid():
        try:
            modifier_evenement(
                ev, par=request.user, sessions=form.liste_sessions(), **_champs(form.cleaned_data)
            )
        except EvenementRefuse as e:
            form.add_error(None, str(e))
        else:
            messages.success(request, "Événement modifié.")
            return redirect("evenements:detail", pk=ev.pk)
    return render(request, "evenements/formulaire.html", {"form": form, "ev": ev})


def _par_session(ev):
    """Convoqués regroupés par bloc (20/11/2026) : bureau d'organisation, supervision,
    sections, participants, invitations d'honneur."""
    from apps.evenements.blocs import blocs, cle_bloc

    convocations = list(ev.convocations.filter(active=True).select_related("membre", "session"))
    groupes = []
    for b in blocs(ev):
        membres = [c for c in convocations if cle_bloc(c) == b["cle"]]
        if membres:
            groupes.append({"titre": b["titre"], "cle": b["cle"], "convocations": membres})
    presents = sum(1 for c in convocations if c.presence == Presence.PRESENT)
    pointes = sum(1 for c in convocations if c.presence)
    return groupes, len(convocations), presents, pointes


@login_required
@bn
def detail(request, pk):
    ev = get_object_or_404(Evenement, pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "retirer":
                c = get_object_or_404(ev.convocations, pk=_pk(request.POST.get("convocation")))
                retirer(c, motif=request.POST.get("motif", ""), par=request.user)
                messages.success(request, f"Convocation de {c.membre.nom_complet} retirée.")
            elif action == "annuler":
                annuler_evenement(ev, motif=request.POST.get("motif", ""), par=request.user)
                messages.success(request, "Événement annulé ; les convoqués sont avertis.")
            else:
                raise EvenementRefuse("Action inconnue.")
        except EvenementRefuse as e:
            messages.error(request, str(e))
        return redirect("evenements:detail", pk=ev.pk)
    groupes, total, presents, pointes = _par_session(ev)
    retires = ev.convocations.filter(active=False).select_related("membre")
    return render(
        request,
        "evenements/detail.html",
        {
            "ev": ev,
            "groupes": groupes,
            "total": total,
            "presents": presents,
            "pointes": pointes,
            "taux": round(100 * presents / pointes) if pointes else None,
            "retires": retires,
        },
    )


def _convoquer_bloc(request, ev, cle, session, membres) -> list:
    """Convoque les membres choisis dans le bloc ouvert (à appeler dans une transaction)."""
    from apps.evenements.blocs import BUREAU, ROLES_FIXES

    faites = []
    if cle == BUREAU:
        sans_poste = []
        for mpk, m in membres.items():
            poste = request.POST.get(f"poste_{mpk}", "")
            if poste:
                faites += convoquer(
                    ev, [m], role=ROLES_FIXES[BUREAU], poste=poste, par=request.user
                )
            else:
                sans_poste.append(m)
        if sans_poste:
            faites += convoquer(ev, sans_poste, role=ROLES_FIXES[BUREAU], par=request.user)
    elif session is not None:
        chef = request.POST.get("chef", "")
        autres = [m for mpk, m in membres.items() if str(mpk) != chef]
        if chef.isdigit() and int(chef) in membres:
            faites += convoquer(
                ev, [membres[int(chef)]], session=session, role=Role.CHEF_SECTION, par=request.user
            )
        if autres:
            faites += convoquer(
                ev, autres, session=session, role=Role.TRAVAILLEUR, par=request.user
            )
    else:
        faites += convoquer(ev, list(membres.values()), role=ROLES_FIXES[cle], par=request.user)
    return faites


@login_required
@bn
def convoquer_vue(request, pk):
    """Convocation par blocs (20/11/2026) : bureau d'organisation, supervision, sections (chef
    puis membres), invitations d'honneur ; recherche à gauche, sélection à droite."""
    from apps.evenements.blocs import (
        BUREAU,
        blocs,
        convocations_du_bloc,
    )
    from apps.evenements.services import ajouter_poste_bureau
    from apps.membres.models import Membre

    ev = get_object_or_404(Evenement, pk=pk)
    liste_blocs = blocs(ev)
    cles = [b["cle"] for b in liste_blocs]
    source = request.POST if request.method == "POST" else request.GET
    if request.method == "POST" and source.get("bloc") not in cles:
        # Jamais de repli silencieux (ex. on convoquerait au bureau d'organisation).
        messages.error(request, "Ce bloc n'existe plus : rechargez la page.")
        return redirect(request.path)
    cle = source.get("bloc") if source.get("bloc") in cles else cles[0]
    session = None
    if cle.startswith("section-"):
        session = get_object_or_404(Session, pk=int(cle.split("-", 1)[1]), evenement=ev)
    retour = f"{request.path}?bloc={cle}"
    if request.method == "POST":
        action = request.POST.get("action", "convoquer")
        try:
            if action == "poste":
                ajouter_poste_bureau(ev, request.POST.get("nom_poste", ""), par=request.user)
                messages.success(request, "Poste ajouté au bureau d'organisation.")
                return redirect(retour)
            if action == "retirer":
                c = get_object_or_404(
                    Convocation, pk=_pk(request.POST.get("convocation")), evenement=ev
                )
                retirer(c, motif="Retiré(e) de la liste de convocation", par=request.user)
                messages.success(request, f"{c.membre.nom_complet} retiré(e).")
                return redirect(retour)
            pks = [int(x) for x in request.POST.getlist("membres") if x.isdigit()]
            membres = {m.pk: m for m in Membre.objects.filter(pk__in=pks).select_related("compte")}
            if not membres:
                raise EvenementRefuse("Choisissez au moins un membre.")
            if cle == BUREAU:
                choisis = [p for p in (request.POST.get(f"poste_{k}", "") for k in membres) if p]
                doubles = sorted({p for p in choisis if choisis.count(p) > 1})
                if doubles:
                    raise EvenementRefuse(
                        f"Le poste « {doubles[0]} » est choisi pour plusieurs personnes : "
                        "un seul titulaire par poste."
                    )
            # Tout ou rien : si une partie est refusée, rien n'est enregistré (ni notifié).
            with transaction.atomic():
                faites = _convoquer_bloc(request, ev, cle, session, membres)
        except EvenementRefuse as e:
            messages.error(request, str(e))
            return redirect(retour)
        messages.success(request, f"{len(faites)} membre(s) convoqué(s) ; ils sont notifiés.")
        return redirect(retour)
    form = FiltreListeForm(NATIONAL, request.GET or QueryDict(""))
    proposes, trop = [], False
    if request.GET.get("envoye") and form.is_valid():
        qs = membres_filtres(NATIONAL, form.cleaned_data, timezone.localdate())
        proposes = list(qs.select_related("compte")[: MAX_PROPOSES + 1])
        trop = len(proposes) > MAX_PROPOSES
        proposes = proposes[:MAX_PROPOSES]
    places = {
        c.membre_id: c.place for c in ev.convocations.filter(active=True).select_related("session")
    }
    for m in proposes:
        m.place = places.get(m.pk, "")
    principaux = [n for n in FILTRES_PRINCIPAUX if n in form.fields]
    bloc = next(b for b in liste_blocs if b["cle"] == cle)
    # Le chef de section en tête, puis les membres par nom.
    presents = sorted(
        convocations_du_bloc(ev, cle),
        key=lambda c: (c.role != Role.CHEF_SECTION, c.membre.nom, c.membre.prenoms),
    )
    postes = []
    if cle == BUREAU:
        par_poste = {c.poste: c for c in presents if c.poste}
        postes = [(p, par_poste.get(p)) for p in ev.postes_bureau]
    return render(
        request,
        "evenements/convoquer.html",
        {
            "ev": ev,
            "blocs": liste_blocs,
            "bloc": bloc,
            "session": session,
            "est_bureau": cle == BUREAU,
            "presents": presents,
            "postes": postes,
            "sans_poste": [c for c in presents if cle == BUREAU and not c.poste],
            "chef": next((c for c in presents if c.role == Role.CHEF_SECTION), None),
            "form": form,
            "principaux": [form[n] for n in principaux],
            "autres": [
                form[n]
                for n in form.fields
                if n not in principaux and n not in ("envoye", "colonnes")
            ],
            "proposes": proposes,
            "trop": trop,
        },
    )


@login_required
@bn
def recherche_membres(request, pk):
    """Recherche d'un membre à convoquer, par matricule ou par nom (réponse JSON, BN seulement)."""
    from django.http import JsonResponse

    ev = get_object_or_404(Evenement, pk=pk)
    from apps.evenements.blocs import cle_bloc

    actives = {
        c.membre_id: c for c in ev.convocations.filter(active=True).select_related("session")
    }
    resultats = []
    for m in rechercher_membres(request.GET.get("q", "")):
        a = m.affectation_actuelle
        resultats.append(
            {
                "pk": m.pk,
                "nom": m.nom_complet,
                "matricule": m.matricule,
                "paroisse": a.paroisse.nom if a else "",
                "deja": m.pk in actives,
                # Pour l'alerte « déjà placé(e) ailleurs » (20/11/2026) : la clé du bloc, pas
                # son libellé (« Culte » et « Culte du soir » ne se confondent pas).
                "place": actives[m.pk].place if m.pk in actives else "",
                "bloc": cle_bloc(actives[m.pk]) if m.pk in actives else "",
                "poste": actives[m.pk].poste if m.pk in actives else "",
            }
        )
    return JsonResponse({"resultats": resultats})


@login_required
@bn
def pointage(request, pk):
    ev = get_object_or_404(Evenement, pk=pk)
    if request.method == "POST":
        c = get_object_or_404(ev.convocations, pk=_pk(request.POST.get("convocation")))
        try:
            pointer(c, request.POST.get("presence", ""), par=request.user)
        except EvenementRefuse as e:
            messages.error(request, str(e))
        return redirect(f"{request.get_full_path()}#c{c.pk}")
    q = request.GET.get("q", "").strip()
    convocations = ev.convocations.filter(active=True).select_related("membre", "session")
    if q:
        from django.db.models import Q

        convocations = convocations.filter(
            Q(membre__nom__icontains=q)
            | Q(membre__prenoms__icontains=q)
            | Q(membre__matricule__icontains=q)
        )
    return render(
        request,
        "evenements/pointage.html",
        {"ev": ev, "convocations": convocations, "q": q, "presences": Presence.choices[1:]},
    )


def _lignes(ev):
    for c in ev.convocations.filter(active=True).select_related("membre", "session"):
        m = c.membre
        yield [
            m.matricule,
            m.get_grade_display() if m.grade is not None else "",
            m.nom.upper(),
            m.prenoms,
            c.libelle_role,
            c.session.nom if c.session else "",
            c.get_presence_display() if c.presence else "Non pointé",
        ]


ENTETES = ["Matricule", "Grade", "Nom", "Prénoms", "Rôle", "Section", "Présence"]


@login_required
@bn
def export_excel(request, pk):
    from openpyxl import Workbook

    ev = get_object_or_404(Evenement, pk=pk)
    wb = Workbook()
    ws = wb.active
    ws.title = "Convoqués"
    # En-tête commun de l'Église (20/11/2026), puis le tableau.
    from apps.membres.entete import entete_excel

    ligne = entete_excel(ws, f"Convoqués — {ev.nom}", [], len(ENTETES))
    for i, titre in enumerate(ENTETES, start=1):
        ws.cell(row=ligne, column=i, value=titre)
    for ligne in _lignes(ev):
        ws.append(ligne)
        for cellule in ws[ws.max_row]:
            cellule.data_type = "s"
    tampon = io.BytesIO()
    wb.save(tampon)
    r = HttpResponse(
        tampon.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    r["Content-Disposition"] = f'attachment; filename="convoques-{ev.pk}.xlsx"'
    return r


@login_required
@bn
def export_pdf(request, pk):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    from apps.listes.exports import MARGE, entete_officiel, pied_de_page
    from apps.membres.pdf import MARINE, _ajuste, _polices

    ev = get_object_or_404(Evenement, pk=pk)
    _polices()
    larg, haut = A4
    tampon = io.BytesIO()
    c = canvas.Canvas(tampon, pagesize=A4)
    debut = timezone.localtime(ev.debut)
    sous = [f"{debut:%d/%m/%Y à %H:%M}" + (f" — {ev.lieu}" if ev.lieu else "")]
    largeurs = [27, 27, 30, 34, 20, 26, 20]
    numero = 1

    def entete():
        y = entete_officiel(c, f"Convoqués — {ev.nom}", sous, larg, haut)
        c.setFont("Sans-Gras", 8.5)
        c.setFillColor(MARINE)
        x = MARGE
        for t, w in zip(ENTETES, largeurs, strict=True):
            c.drawString(x, y, t)
            x += w * mm
        return y - 6 * mm

    y = entete()
    for ligne in _lignes(ev):
        if y < 18 * mm:
            pied_de_page(c, numero, larg)
            c.showPage()
            numero += 1
            y = entete()
        c.setFont("Sans", 8.5)
        x = MARGE
        for v, w in zip(ligne, largeurs, strict=True):
            c.drawString(x, y, _ajuste(str(v), "Sans", 8.5, w * mm - 2 * mm))
            x += w * mm
        y -= 5.5 * mm
    pied_de_page(c, numero, larg)
    c.showPage()
    c.save()
    r = HttpResponse(tampon.getvalue(), content_type="application/pdf")
    r["Content-Disposition"] = f'attachment; filename="convoques-{ev.pk}.pdf"'
    return r


@login_required
@bn
def autorisations_pdf(request, pk):
    """Toutes les autorisations valables d'un événement (Task 3)."""
    from apps.evenements.pdf import autorisations_pdf as fabriquer

    ev = get_object_or_404(Evenement, pk=pk, avec_autorisation=True)
    r = HttpResponse(fabriquer(ev), content_type="application/pdf")
    r["Content-Disposition"] = f'inline; filename="autorisations-{ev.pk}.pdf"'
    return r


@login_required
def mes_evenements(request):
    from apps.evenements.services import autorisation_valable
    from apps.membres.models import Membre

    try:
        membre = request.user.membre
    except Membre.DoesNotExist:
        membre = None
    convocations = []
    if membre is not None:
        for c in membre.convocations.filter(active=True).select_related("evenement", "session"):
            c.valable = autorisation_valable(c)
            convocations.append(c)
    return render(request, "evenements/mes_evenements.html", {"convocations": convocations})


@login_required
def autorisation(request, pk):
    from django.http import Http404

    from apps.bureaux.perimetre import peut_imprimer_autorisation
    from apps.evenements.pdf import autorisation_pdf
    from apps.evenements.services import autorisation_valable

    c = get_object_or_404(
        Convocation.objects.select_related("evenement", "membre", "session"), pk=pk
    )
    if not autorisation_valable(c) or not peut_imprimer_autorisation(request.user, c):
        raise Http404
    r = HttpResponse(autorisation_pdf(c), content_type="application/pdf")
    r["Content-Disposition"] = f'inline; filename="autorisation-{c.membre.matricule}.pdf"'
    r["Cache-Control"] = "private, no-store"
    return r


def maintenant():
    return timezone.now()


def verifier(request, jeton):
    """Page publique du QR code : valable, pas encore valable, expirée ou non valable."""
    import base64

    from apps.evenements.services import convocation_par_jeton, etat_scan

    c = convocation_par_jeton(jeton)
    etat, raison = etat_scan(c, maintenant())
    photo = None
    if etat in ("valable", "pas_encore") and c.membre.photo_acceptee:
        try:
            with c.membre.photo_acceptee.fichier.open("rb") as f:
                photo = base64.b64encode(f.read()).decode()
        except OSError:
            photo = None  # fichier introuvable (restauration incomplète…) : pas de photo
    reponse = render(
        request,
        "evenements/verifier.html",
        {
            "c": c,
            "etat": etat,
            "valable": etat == "valable",
            "photo": photo,
            "raison": raison,
            "peut_pointer": etat == "valable" and request.user.has_perm("evenements.gerer"),
        },
    )
    reponse["Cache-Control"] = "no-store"
    reponse["X-Robots-Tag"] = "noindex"
    return reponse


def _ids_post(request, champ: str) -> list[int]:
    valeurs = request.POST.getlist(champ)
    if any(not valeur.isdigit() for valeur in valeurs):
        raise EvenementRefuse("Une sélection contient un identifiant invalide.")
    return [int(valeur) for valeur in valeurs]


def _entier_optionnel(request, champ: str):
    valeur = request.POST.get(champ, "").strip()
    if not valeur:
        return None
    if not valeur.isdigit():
        raise EvenementRefuse("Un critère doit être un nombre entier positif.")
    return int(valeur)


@login_required
def avis_liste(request):
    """Tableau des avis disponibles dans les périmètres explicitement autorisés."""
    user = request.user
    if peut_gerer_avis_evenement(user):
        lignes = [
            {"avis": avis, "unite": None, "cle": "national"}
            for avis in AvisEvenement.objects.select_related("evenement").order_by(
                "-evenement__debut"
            )
        ]
    else:
        unites = [
            unite
            for unite in unites_gerees(user)
            if unite.niveau != Niveau.NATIONAL and peut_gerer_avis_evenement(user, unite)
        ]
        if not unites:
            from django.http import Http404

            raise Http404
        filtres = Q()
        for unite in unites:
            filtres |= Q(**{unite.niveau: unite.objet})
        noeuds = (
            UniteAvis.objects.filter(filtres)
            .select_related("avis__evenement", "region", "circuit", "paroisse")
            .order_by("-avis__evenement__debut")
        )
        lignes = [{"avis": noeud.avis, "unite": noeud, "cle": noeud.cle} for noeud in noeuds]
    return render(request, "evenements/avis_liste.html", {"lignes": lignes})


@login_required
def avis_unite(request, pk, cle):
    return _avis_unite(request, pk, cle)


@login_required
def avis_repartition(request, pk):
    return _avis_unite(request, pk, "national", repartition=True)


def _avis_unite(request, pk, cle, *, repartition=False):
    """Page de gestion limitée au bureau dont le compte détient le mandat autorisé."""
    from django.http import Http404

    avis = get_object_or_404(AvisEvenement.objects.select_related("evenement"), pk=pk)
    national = cle == "national"
    if national:
        unite = None
        if not peut_gerer_avis_evenement(request.user):
            raise Http404
        noeud = None
        perimetre = NATIONAL
    else:
        unite = unite_par_cle(cle)
        if unite is None or not peut_gerer_avis_evenement(request.user, unite):
            raise Http404
        noeud = get_object_or_404(UniteAvis, avis=avis, **{unite.niveau: unite.objet})
        perimetre = unite

    if not avis.evenement.avec_avis_membres:
        raise Http404
    if repartition and (
        not national
        or not avis.evenement.avec_sections
        or avis.etat not in (EtatAvis.CONSOLIDE, EtatAvis.CLOS)
    ):
        raise Http404

    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action == "quotas":
                enfants = unites_enfants_avis(avis, unite, par=request.user)
                quotas = {}
                for enfant in enfants:
                    valeur = request.POST.get(f"quota_{enfant.cle}", "")
                    if not valeur.isdigit():
                        raise EvenementRefuse("Indiquez un quota entier pour chaque unité enfant.")
                    quotas[enfant.cle] = int(valeur)
                repartir_quotas(avis, unite, quotas, par=request.user)
                messages.success(request, "Les quotas ont été transmis aux unités enfants.")
            elif action == "soumettre" and unite and unite.niveau == Niveau.PAROISSE:
                soumettre_candidats(
                    avis,
                    unite.objet,
                    _ids_post(request, "membres"),
                    par=request.user,
                )
                messages.success(request, "La liste des membres volontaires a été transmise.")
            elif action == "centraliser":
                centraliser_avis(
                    avis,
                    unite,
                    _ids_post(request, "candidatures"),
                    par=request.user,
                )
                messages.success(request, "La sélection a été centralisée et transmise.")
            elif action == "retour":
                cle_enfant = request.POST.get("enfant", "")
                enfant = unite_par_cle(cle_enfant)
                if enfant is None:
                    raise EvenementRefuse("L'unité à retourner n'existe pas.")
                renvoyer_avis_unite(
                    avis,
                    unite,
                    enfant,
                    motif=request.POST.get("motif", ""),
                    par=request.user,
                )
                messages.success(request, "L'étape a été renvoyée pour correction.")
            elif action == "completer" and national:
                completer_avis_bn(
                    avis,
                    _pk(request.POST.get("membre")),
                    par=request.user,
                )
                messages.success(request, "Le membre a été ajouté à la liste consolidée.")
            elif action == "regle" and national:
                session = get_object_or_404(
                    Session, pk=_pk(request.POST.get("section")), evenement=avis.evenement
                )
                configurer_regle_section(
                    avis,
                    session,
                    par=request.user,
                    age_minimum=_entier_optionnel(request, f"age_min_{session.pk}"),
                    age_maximum=_entier_optionnel(request, f"age_max_{session.pk}"),
                    sexes_autorises=request.POST.getlist(f"sexes_{session.pk}"),
                    grade_minimum=_entier_optionnel(request, f"grade_min_{session.pk}"),
                    grade_maximum=_entier_optionnel(request, f"grade_max_{session.pk}"),
                )
                messages.success(request, f"Les critères de « {session.nom} » ont été enregistrés.")
            elif action == "affecter" and national:
                with transaction.atomic():
                    for candidature in liste_avis_bn(avis, par=request.user):
                        valeurs = request.POST.getlist(f"sections_{candidature.membre_id}")
                        if len(valeurs) > 1:
                            raise EvenementRefuse(
                                "Un membre ne peut être affecté qu'à une seule section."
                            )
                        valeur = valeurs[0] if valeurs else ""
                        session = (
                            get_object_or_404(Session, pk=_pk(valeur), evenement=avis.evenement)
                            if valeur
                            else None
                        )
                        affecter_membre_avis(avis, candidature.membre, session, par=request.user)
                messages.success(request, "La répartition provisoire a été enregistrée.")
            elif action == "date_limite" and national:
                from apps.evenements.forms import FORMATS_DATE

                limite = None
                for fmt in FORMATS_DATE:
                    try:
                        jour = datetime.datetime.strptime(
                            request.POST.get("date_limite_date", ""), fmt
                        ).date()
                    except ValueError:
                        continue
                    heure = datetime.datetime.strptime(
                        request.POST.get("date_limite_heure") or "23:59", "%H:%M"
                    ).time()
                    limite = timezone.make_aware(datetime.datetime.combine(jour, heure))
                    break
                changer_date_limite_avis(avis, limite, par=request.user)
                messages.success(request, "La date limite d'envoi des listes est enregistrée.")
            elif action == "cloturer" and national:
                cloturer_repartition_avis(avis, par=request.user)
                messages.success(request, "Les listes définitives ont été clôturées.")
            elif action == "rouvrir" and national:
                rouvrir_repartition_avis(avis, par=request.user)
                messages.success(request, "La répartition est rouverte.")
            else:
                raise EvenementRefuse("Action inconnue ou non autorisée.")
        except EvenementRefuse as exc:
            messages.error(request, str(exc))
        except ValueError:
            messages.error(request, "La sélection contient une valeur numérique invalide.")
        return redirect(request.path)

    enfants = (
        unites_enfants_avis(avis, unite, par=request.user)
        if (national or unite.niveau in (Niveau.REGION, Niveau.CIRCUIT))
        else []
    )
    pool = (
        candidats_a_centraliser_avis(avis, unite, par=request.user)
        if avis.etat == EtatAvis.OUVERT
        and (national or unite.niveau in (Niveau.REGION, Niveau.CIRCUIT))
        else []
    )
    candidats_paroisse = (
        CandidatureAvis.objects.filter(avis=avis, paroisse=unite.objet)
        .select_related("membre")
        .order_by("membre__nom", "membre__prenoms")
        if unite and unite.niveau == Niveau.PAROISSE
        else []
    )
    if avis.etat in (EtatAvis.CONSOLIDE, EtatAvis.CLOS) and national:
        liste_bn = liste_avis_bn(avis, par=request.user)
    else:
        liste_bn = []

    formulaire = FiltreListeForm(perimetre, request.GET or QueryDict(""))
    membres_proposes = []
    trop = False
    if request.GET.get("envoye") and formulaire.is_valid():
        visibles = membres_visibles(perimetre)
        candidats = membres_filtres(
            perimetre, formulaire.cleaned_data, timezone.localdate()
        ).filter(pk__in=visibles.values("pk"))
        if national and avis.etat == EtatAvis.CONSOLIDE:
            deja = _selectionnes_bn_ids(avis)
            candidats = candidats.exclude(pk__in=deja)
        if unite and unite.niveau == Niveau.PAROISSE:
            deja_proposes = CandidatureAvis.objects.filter(
                avis=avis, paroisse=unite.objet
            ).values_list("membre_id", flat=True)
            candidats = candidats.exclude(pk__in=deja_proposes)
        membres_proposes = list(
            candidats.select_related("compte").order_by("nom", "prenoms")[: MAX_PROPOSES + 1]
        )
        trop = len(membres_proposes) > MAX_PROPOSES
        membres_proposes = membres_proposes[:MAX_PROPOSES]

    ids_retenus = set()
    if noeud and noeud.niveau in (Niveau.CIRCUIT, Niveau.REGION):
        niveau_selection = (
            SelectionAvis.Niveau.CIRCUIT
            if noeud.niveau == Niveau.CIRCUIT
            else SelectionAvis.Niveau.REGION
        )
        ids_retenus = set(
            SelectionAvis.objects.filter(
                avis=avis,
                niveau=niveau_selection,
                unite_cle=noeud.cle,
                retenue=True,
            ).values_list("candidature__membre_id", flat=True)
        )
    elif national and avis.etat == EtatAvis.CONSOLIDE:
        ids_retenus = {c.membre_id for c in liste_bn}

    sessions = list(avis.evenement.sessions.all()) if national else []
    regles = {
        regle.session_id: regle for regle in RegleSectionAvis.objects.filter(session__in=sessions)
    }
    for session in sessions:
        session.regle_avis_context = regles.get(session.pk)
        if session.regle_avis_context is None:
            session.regle_avis_context = RegleSectionAvis(session=session)
    stats = (
        statistiques_repartition_avis(avis, par=request.user)
        if national
        and avis.etat in (EtatAvis.CONSOLIDE, EtatAvis.CLOS)
        and avis.evenement.avec_sections
        else {}
    )
    lignes_stats = [stats[session.pk] for session in sessions if session.pk in stats]
    liste_attente = stats.get("attente", [])
    if liste_bn:
        for candidature in liste_bn:
            affectation = getattr(candidature, "affectation_section", None)
            candidature.section_affectee = affectation.session_id if affectation else None
            candidature.sections_eligibles = [
                session
                for session in sessions
                if session.pk in regles and regles[session.pk].est_eligible(candidature.membre)
            ]
    peut_gerer_quotas = national or (
        unite is not None and unite.niveau in (Niveau.REGION, Niveau.CIRCUIT)
    )
    # 15/12/2026 : on centralise avec ce qui est arrivé, sans attendre les unités en retard.
    centralise_ici = national or (
        unite is not None and unite.niveau in (Niveau.REGION, Niveau.CIRCUIT)
    )
    non_transmises = unites_non_transmises(avis, unite) if centralise_ici else []
    pret_centraliser = bool(centralise_ici and len(non_transmises) < len(enfants))

    return render(
        request,
        "evenements/avis_repartition.html" if repartition else "evenements/avis_unite.html",
        {
            "avis": avis,
            "ev": avis.evenement,
            "national": national,
            "unite": unite,
            "noeud": noeud,
            "cle": cle,
            "enfants": enfants,
            "peut_gerer_quotas": peut_gerer_quotas,
            "pret_centraliser": pret_centraliser,
            "non_transmises": non_transmises,
            "date_limite_depassee": bool(avis.date_limite and timezone.now() > avis.date_limite),
            "pool": pool,
            "candidats_paroisse": candidats_paroisse,
            "formulaire": formulaire,
            "membres_proposes": membres_proposes,
            "trop": trop,
            "ids_retenus": ids_retenus,
            "liste_bn": liste_bn,
            "sessions": sessions,
            "regles": regles,
            "lignes_stats": lignes_stats,
            "liste_attente": liste_attente,
            "max_proposes": MAX_PROPOSES,
            "peut_affecter": national and avis.etat == EtatAvis.CONSOLIDE,
        },
    )


def _selectionnes_bn_ids(avis):
    return SelectionAvis.objects.filter(
        avis=avis,
        niveau=SelectionAvis.Niveau.NATIONAL,
        unite_cle="national",
        retenue=True,
    ).values_list("candidature__membre_id", flat=True)


@login_required
def avis_apercu(request, pk):
    """Aperçu HTML des listes avant impression, réservé aux fonctions nationales autorisées."""
    from django.http import Http404

    if not peut_gerer_avis_evenement(request.user):
        raise Http404
    avis = get_object_or_404(AvisEvenement.objects.select_related("evenement"), pk=pk)
    if avis.etat not in (EtatAvis.CONSOLIDE, EtatAvis.CLOS):
        raise Http404
    selection = liste_avis_bn(avis, par=request.user)
    if avis.evenement.avec_sections:
        affectations = {
            a.candidature_id: a
            for a in AffectationSectionAvis.objects.filter(avis=avis).select_related(
                "session", "candidature__membre"
            )
        }
        groupes = [
            {
                "titre": session.nom,
                "membres": [
                    candidature
                    for candidature in selection
                    if affectations.get(candidature.pk)
                    and affectations[candidature.pk].session_id == session.pk
                ],
            }
            for session in avis.evenement.sessions.all()
        ]
        groupes.append(
            {
                "titre": "Liste d'attente",
                "membres": [
                    candidature
                    for candidature in selection
                    if not affectations.get(candidature.pk)
                    or affectations[candidature.pk].session_id is None
                ],
            }
        )
    else:
        groupes = [{"titre": "Liste générale", "membres": selection}]
    return render(
        request,
        "evenements/avis_apercu.html",
        {
            "avis": avis,
            "ev": avis.evenement,
            "groupes": groupes,
            "definitif": avis.etat == EtatAvis.CLOS,
        },
    )


@login_required
def avis_pdf(request, pk):
    from django.http import Http404

    from apps.evenements.pdf import avis_membres_pdf

    if not peut_gerer_avis_evenement(request.user):
        raise Http404
    avis = get_object_or_404(AvisEvenement.objects.select_related("evenement"), pk=pk)
    if avis.etat not in (EtatAvis.CONSOLIDE, EtatAvis.CLOS):
        raise Http404
    response = HttpResponse(
        avis_membres_pdf(avis, par=request.user), content_type="application/pdf"
    )
    response["Content-Disposition"] = f'inline; filename="avis-membres-{avis.evenement_id}.pdf"'
    response["Cache-Control"] = "private, no-store"
    return response


__all__ = ["Convocation"]
