"""Seuls points d'écriture des événements (BNC ; cahier des charges § 17).

Les invitations partent directement du Bureau National de Commandement vers la personne convoquée.
"""

import datetime
import re

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.bureaux.models import Niveau
from apps.bureaux.perimetre import Unite, peut_gerer_avis_evenement
from apps.evenements.models import (
    AffectationSectionAvis,
    AvisEvenement,
    CandidatureAvis,
    Convocation,
    EtatAvis,
    EtatEvenement,
    EtatUniteAvis,
    Evenement,
    Formule,
    Presence,
    RegleSectionAvis,
    Role,
    SelectionAvis,
    Session,
    UniteAvis,
)

ACTIONS = {
    "creation": "evenement_cree",
    "modification": "evenement_modifie",
    "annulation": "evenement_annule",
    "convocation": "convocation",
    "retrait": "convocation_retiree",
    "presence": "presence",
    "avis_cree": "avis_membres_cree",
    "quota": "avis_quota_reparti",
    "candidats": "avis_candidats_soumis",
    "centralisation": "avis_centralise",
    "complement": "avis_complete",
    "retour": "avis_unite_renvoyee",
    "eligibilite": "avis_eligibilite_modifiee",
    "repartition": "avis_repartition_modifiee",
    "cloture": "avis_cloture",
    "reouverture": "avis_reouverture",
    "date_limite": "avis_date_limite",
}


JETON = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
SORTIS = {"exclu", "demissionnaire", "decede"}  # plus membres : ni convocation ni carte valable


class EvenementRefuse(Exception):
    """Opération refusée ; le message s'affiche tel quel."""


def _journal(par, action, *, unite="national", **details):
    from apps.journal.services import journaliser

    journaliser(par, ACTIONS[action], unite=unite, **details)


def _notifier(convocations, texte_pour):
    from apps.notifications.services import notifier

    paires = [
        (c.membre.compte, texte_pour(c), f"/evenements/moi/#ev{c.evenement_id}")
        for c in convocations
    ]
    transaction.on_commit(lambda: [notifier([compte], t, lien) for compte, t, lien in paires])


def quand(ev: Evenement) -> str:
    debut = timezone.localtime(ev.debut)
    return f"le {debut:%d/%m/%Y} à {debut:%H:%M}"


def creer_evenement(
    *,
    nom: str,
    debut: datetime.datetime,
    par,
    fin: datetime.datetime | None = None,
    lieu: str = "",
    description: str = "",
    avec_autorisation: bool = False,
    sessions: list[str] | None = None,
    avec_sections: bool | None = None,
    validite_debut: datetime.datetime | None = None,
    validite_heures: int = 24,
    avec_avis_membres: bool = False,
    nombre_membres_demandes: int | None = None,
    date_limite_avis=None,
) -> Evenement:
    """Crée l'événement. Les sections ne sont créées que si l'option « sections » est choisie
    (par défaut : dès qu'une section est donnée)."""
    nom = (nom or "").strip()
    if not nom:
        raise EvenementRefuse("La dénomination de l'événement est obligatoire.")
    if fin and fin < debut:
        raise EvenementRefuse("La fin ne peut pas précéder le début.")
    if avec_avis_membres and (nombre_membres_demandes is None or nombre_membres_demandes < 1):
        raise EvenementRefuse("Indiquez le nombre de membres demandé pour l'avis.")
    sessions = [n for n in (sessions or []) if (n or "").strip()]
    if avec_sections is None:
        avec_sections = bool(sessions)
    with transaction.atomic():
        ev = Evenement.objects.create(
            nom=nom,
            debut=debut,
            fin=fin,
            lieu=lieu.strip(),
            description=description.strip(),
            avec_autorisation=avec_autorisation,
            avec_sections=avec_sections,
            avec_avis_membres=avec_avis_membres,
            validite_debut=validite_debut,
            validite_heures=validite_heures,
            cree_par=par,
        )
        if avec_sections:
            ajouter_sessions(ev, sessions)
        if avec_avis_membres:
            creer_avis(
                ev, nombre_demande=nombre_membres_demandes, date_limite=date_limite_avis, par=par
            )
        _journal(par, "creation", evenement=ev.pk, nom=ev.nom)
    return ev


def ajouter_sessions(ev: Evenement, noms: list[str]) -> None:
    existantes = set(ev.sessions.values_list("nom", flat=True))
    ordre = ev.sessions.count()
    for nom in noms:
        nom = (nom or "").strip()
        if nom and nom not in existantes:
            ordre += 1
            Session.objects.create(evenement=ev, nom=nom, ordre=ordre)
            existantes.add(nom)


def _actives(ev):
    return ev.convocations.filter(active=True).select_related("membre__compte", "session")


def modifier_evenement(ev: Evenement, *, par, sessions: list[str] | None = None, **champs):
    """Modifie l'événement ; un changement de date ou de lieu est notifié aux convoqués."""
    if ev.annule:
        raise EvenementRefuse("Cet événement est annulé.")
    avant = (ev.debut, ev.lieu)
    avant_avis = ev.avec_avis_membres
    for cle, valeur in champs.items():
        if cle not in {
            "nom",
            "debut",
            "fin",
            "lieu",
            "description",
            "avec_autorisation",
            "avec_sections",
            "avec_avis_membres",
            "validite_debut",
            "validite_heures",
        }:
            raise EvenementRefuse(f"Champ inconnu : {cle}.")
        setattr(ev, cle, valeur.strip() if isinstance(valeur, str) else valeur)
    if not ev.nom:
        raise EvenementRefuse("La dénomination de l'événement est obligatoire.")
    if ev.fin and ev.fin < ev.debut:
        raise EvenementRefuse("La fin ne peut pas précéder le début.")
    if "avec_avis_membres" in champs and ev.avec_avis_membres != avant_avis:
        raise EvenementRefuse("L'option « Avis des membres » ne change pas après la création.")
    with transaction.atomic():
        ev.save()
        if sessions is not None and ev.avec_sections:
            ajouter_sessions(ev, sessions)
        _journal(par, "modification", evenement=ev.pk, nom=ev.nom)
        if (ev.debut, ev.lieu) != avant:
            lieu = f", {ev.lieu}" if ev.lieu else ""
            _notifier(
                list(_actives(ev)),
                lambda c: (
                    "Bureau National de Commandement — "
                    f"« {ev.nom} » : nouvelle date {quand(ev)}{lieu}."
                ),
            )
    return ev


def annuler_evenement(ev: Evenement, *, motif: str, par) -> Evenement:
    motif = (motif or "").strip()
    if not motif:
        raise EvenementRefuse("Le motif de l'annulation est obligatoire.")
    with transaction.atomic():
        ev = Evenement.objects.select_for_update().get(pk=ev.pk)
        if ev.annule:
            raise EvenementRefuse("Cet événement est déjà annulé.")
        ev.etat, ev.motif_annulation = EtatEvenement.ANNULE, motif
        ev.save()
        _journal(par, "annulation", evenement=ev.pk, nom=ev.nom, motif=motif)
        _notifier(
            list(_actives(ev)),
            lambda c: (
                "Bureau National de Commandement — "
                f"« {ev.nom} » ({quand(ev)}) est annulé : {motif}."
            ),
        )
    return ev


def _texte_convocation(ev, c) -> str:
    role = f" — {c.texte_role}" if c.role != Role.TRAVAILLEUR or c.session_id else ""
    lieu = f", {ev.lieu}" if ev.lieu else ""
    suite = (
        " Votre autorisation est disponible dans « Mes événements »."
        if ev.avec_autorisation
        else ""
    )
    return (
        "Bureau National de Commandement — "
        f"vous êtes convoqué(e) : « {ev.nom} » {quand(ev)}{lieu}{role}.{suite}"
    )


def ajouter_poste_bureau(ev: Evenement, nom: str, *, par) -> Evenement:
    """Crée un poste du bureau d'organisation propre à cet événement."""
    nom = " ".join((nom or "").split())[:100]
    if not nom:
        raise EvenementRefuse("Écrivez le nom du poste.")
    with transaction.atomic():
        frais = Evenement.objects.select_for_update().get(pk=ev.pk)
        if frais.annule:
            raise EvenementRefuse("Cet événement est annulé.")
        if nom.casefold() in {p.casefold() for p in frais.postes_bureau or []}:
            raise EvenementRefuse(f"Le poste « {nom} » existe déjà.")
        frais.postes_bureau = [*(frais.postes_bureau or []), nom]
        frais.save(update_fields=["postes_bureau"])
        ev.postes_bureau = frais.postes_bureau
    _journal(par, "modification", evenement=ev.pk, nom=ev.nom, poste_ajoute=nom)
    return ev


def convoquer(
    ev: Evenement,
    membres,
    *,
    par,
    session: Session | None = None,
    sans_session: bool = False,
    role: str = Role.TRAVAILLEUR,
    formule: str = "",
    role_autre: str = "",
    poste: str = "",
) -> list[Convocation]:
    """Convoque (ou change de section, de rôle, de formule) ; jamais deux fois le même membre.

    Tout ou rien : un membre qui n'est plus dans le mouvement fait refuser l'ensemble.
    `sans_session=True` remet « sans section » les membres déjà convoqués.
    Rôles (13/11/2026) : travailleur, superviseur, bureau d'organisation, officiel, ou autre rôle
    écrit à la main (`role_autre`). Une section reste possible pour chaque rôle.
    """
    if ev.annule:
        raise EvenementRefuse("Cet événement est annulé.")
    if role not in Role.values:
        raise EvenementRefuse("Rôle inconnu.")
    if formule and formule not in Formule.values:
        raise EvenementRefuse("Formule inconnue.")
    if session is not None and session.evenement_id != ev.pk:
        raise EvenementRefuse("Cette section n'appartient pas à l'événement.")
    # Les quatre blocs (20/11/2026) : bureau d'organisation, supervision et invitations
    # d'honneur sont hors section ; le chef de section et le membre travailleur sont dans une
    # section ; un événement sans section a des participants.
    if role in (
        Role.BUREAU_ORGANISATION,
        Role.SUPERVISEUR,
        Role.INVITE_HONNEUR,
        Role.PARTICIPANT,
    ):
        session, sans_session = None, True
    if role == Role.CHEF_SECTION and session is None:
        raise EvenementRefuse("Choisissez la section dont il sera le chef.")
    poste = (poste or "").strip() if role == Role.BUREAU_ORGANISATION else ""
    if poste and poste not in (ev.postes_bureau or []):
        raise EvenementRefuse(f"Le poste « {poste} » n'existe pas dans le bureau d'organisation.")
    membres = list(membres)
    if poste and len(membres) != 1:
        raise EvenementRefuse("Un poste du bureau d'organisation revient à une seule personne.")
    role_autre = (role_autre or "").strip()[:100] if role == Role.AUTRE else ""
    if role == Role.AUTRE and not role_autre:
        raise EvenementRefuse("Écrivez le rôle (« Autre ») : par exemple « Protocole ».")
    membres = list(membres)
    sortis = [m.nom_complet for m in membres if m.statut in SORTIS]
    if sortis:
        raise EvenementRefuse(
            "Aucune convocation enregistrée : ne sont plus membres du mouvement — "
            + ", ".join(sortis)
            + "."
        )
    resultat, a_notifier = [], []
    with transaction.atomic():
        # Verrou sur l'événement : deux convocations simultanées ne font pas deux chefs ni
        # deux titulaires du même poste.
        Evenement.objects.select_for_update().filter(pk=ev.pk).first()
        # Un seul chef par section, un seul titulaire par poste : l'ancien reste convoqué,
        # comme membre de la section ou du bureau d'organisation.
        if role == Role.CHEF_SECTION:
            ev.convocations.filter(active=True, session=session, role=Role.CHEF_SECTION).exclude(
                membre__in=membres
            ).update(role=Role.TRAVAILLEUR)
        if poste:
            ev.convocations.filter(active=True, poste=poste).exclude(membre__in=membres).update(
                poste=""
            )
        for membre in membres:
            existante = ev.convocations.filter(membre=membre, active=True).first()
            if existante:
                nouvelle = session.pk if session is not None else None
                change_section = (
                    session is not None or sans_session
                ) and existante.session_id != nouvelle
                nouveau = (role, formule, role_autre, poste)
                if (
                    change_section
                    or (
                        existante.role,
                        existante.formule,
                        existante.role_autre,
                        existante.poste,
                    )
                    != nouveau
                ):
                    ancienne = existante.session.nom if existante.session else ""
                    if session is not None or sans_session:
                        existante.session = session
                    (
                        existante.role,
                        existante.formule,
                        existante.role_autre,
                        existante.poste,
                    ) = nouveau
                    existante.save(
                        update_fields=["session", "role", "formule", "role_autre", "poste"]
                    )
                    a_notifier.append(existante)
                    _journal(
                        par,
                        "convocation",
                        evenement=ev.pk,
                        nom=ev.nom,
                        membre=membre.matricule,
                        session=existante.session.nom if existante.session else "",
                        ancienne_session=ancienne,
                        role=role,
                    )
                resultat.append(existante)
                continue
            try:
                with transaction.atomic():
                    c = Convocation.objects.create(
                        evenement=ev,
                        membre=membre,
                        session=session,
                        role=role,
                        formule=formule,
                        role_autre=role_autre,
                        poste=poste,
                        convoque_par=par,
                    )
            except IntegrityError:
                # Convoqué au même instant par une autre requête : déjà notifié et journalisé.
                resultat.append(ev.convocations.get(membre=membre, active=True))
                continue
            resultat.append(c)
            a_notifier.append(c)
            _journal(
                par,
                "convocation",
                evenement=ev.pk,
                nom=ev.nom,
                membre=membre.matricule,
                session=session.nom if session else "",
                role=role,
            )
        _notifier(a_notifier, lambda c: _texte_convocation(ev, c))
    return resultat


def rechercher_membres(texte: str, limite: int = 20):
    """Recherche d'un membre à convoquer (BN seulement) : matricule ou nom / prénoms."""
    from django.db.models import Q

    from apps.membres.models import Membre

    texte = (texte or "").strip()
    if len(texte) < 2:
        return Membre.objects.none()
    par_nom = Q()
    for mot in texte.split():  # chaque mot doit se trouver dans le nom ou les prénoms
        par_nom &= Q(nom__icontains=mot) | Q(prenoms__icontains=mot)
    filtre = Q(matricule__icontains=texte) | par_nom
    return (
        Membre.objects.filter(filtre).exclude(statut__in=SORTIS).order_by("nom", "prenoms")[:limite]
    )


def retirer(convocation: Convocation, *, motif: str, par) -> Convocation:
    motif = (motif or "").strip()
    if not motif:
        raise EvenementRefuse("Le motif du retrait est obligatoire.")
    with transaction.atomic():
        c = (
            Convocation.objects.select_for_update(of=("self",))
            .select_related("evenement", "membre__compte")
            .get(pk=convocation.pk)
        )
        if not c.active:
            raise EvenementRefuse("Cette convocation est déjà retirée.")
        if c.evenement.annule:  # relu en base : l'annulation est peut-être toute récente
            raise EvenementRefuse("Cet événement est annulé.")
        c.active, c.motif_retrait = False, motif
        c.save(update_fields=["active", "motif_retrait"])
        ev = c.evenement
        _journal(
            par, "retrait", evenement=ev.pk, nom=ev.nom, membre=c.membre.matricule, motif=motif
        )
        _notifier(
            [c],
            lambda c: (
                f"Bureau National de Commandement — votre convocation à « {ev.nom} » est retirée."
            ),
        )
    return c


def pointer(convocation: Convocation, presence: str, *, par) -> Convocation:
    if presence not in (Presence.PRESENT, Presence.ABSENT, Presence.EXCUSE):
        raise EvenementRefuse("Présence inconnue.")
    with transaction.atomic():
        c = (
            Convocation.objects.select_for_update(of=("self",))
            .select_related("evenement", "membre")
            .get(pk=convocation.pk)
        )
        if not c.active:
            raise EvenementRefuse("Ce membre n'est plus convoqué : sa présence ne compte pas.")
        if c.evenement.annule:
            raise EvenementRefuse("Cet événement est annulé.")
        c.presence, c.pointe_par, c.date_pointage = presence, par, timezone.now()
        c.save(update_fields=["presence", "pointe_par", "date_pointage"])
        _journal(
            par,
            "presence",
            evenement=c.evenement_id,
            nom=c.evenement.nom,
            membre=c.membre.matricule,
            presence=presence,
        )
    return c


def convocation_par_jeton(jeton: str) -> Convocation | None:
    if not jeton or not JETON.match(jeton):
        return None
    return (
        Convocation.objects.select_related("evenement", "membre", "session")
        .filter(jeton=jeton)
        .first()
    )


def autorisation_valable(c: Convocation, maintenant: datetime.datetime | None = None) -> bool:
    """Carte téléchargeable et valable (ou bientôt valable) : jusqu'à la fin de sa validité."""
    maintenant = maintenant or timezone.now()
    return bool(
        c.active
        and not c.evenement.annule
        and c.evenement.avec_autorisation
        and c.membre.statut not in SORTIS
        and maintenant < c.evenement.fin_validite
    )


def _date(d: datetime.datetime) -> str:
    return f"{timezone.localtime(d):%d/%m/%Y à %H:%M}"


def etat_scan(c: Convocation | None, maintenant: datetime.datetime) -> tuple[str, str]:
    """(état, explication) lus par le contrôleur : valable, pas_encore, expiree, non_valable."""
    if c is None:
        return "non_valable", "Code inconnu."
    ev = c.evenement
    if not c.active:
        return "non_valable", "Cette convocation a été retirée."
    if ev.annule:
        return "non_valable", "Cet événement est annulé."
    if not ev.avec_autorisation:
        return "non_valable", "Cet événement ne donne pas lieu à une autorisation."
    if c.membre.statut in SORTIS:
        return "non_valable", "Cette personne n'est plus membre du mouvement."
    if maintenant >= ev.fin_validite:
        return "expiree", f"Autorisation expirée depuis le {_date(ev.fin_validite)}."
    if maintenant < ev.debut_validite:
        return "pas_encore", f"Valable à partir du {_date(ev.debut_validite)}."
    return "valable", f"Valable jusqu'au {_date(ev.fin_validite)}."


def _verifier_avis(avis: AvisEvenement) -> None:
    if not avis.evenement.avec_avis_membres:
        raise EvenementRefuse("L'avis des membres n'est pas activé pour cet événement.")
    if avis.evenement.annule:
        raise EvenementRefuse("Cet événement est annulé.")
    if avis.etat != EtatAvis.OUVERT:
        raise EvenementRefuse("La consolidation de cet avis est déjà terminée.")


def _cle_unite(niveau: str, identifiant: int) -> str:
    return f"{niveau}-{identifiant}"


def _noeud_unite(avis: AvisEvenement, unite: Unite) -> UniteAvis:
    try:
        return UniteAvis.objects.select_for_update().get(avis=avis, **{unite.niveau: unite.objet})
    except UniteAvis.DoesNotExist as exc:
        raise EvenementRefuse("Cette unité ne participe pas à l'avis.") from exc


def _enfants(avis: AvisEvenement, parent: Unite | None):
    if parent is None:
        return list(
            UniteAvis.objects.filter(avis=avis, niveau=Niveau.REGION)
            .select_related("region")
            .order_by("region__code")
        )
    if parent.niveau == Niveau.REGION:
        filtres, ordre = {"circuit__region": parent.objet}, "circuit__nom"
    elif parent.niveau == Niveau.CIRCUIT:
        filtres, ordre = {"paroisse__circuit": parent.objet}, "paroisse__nom"
    else:
        raise EvenementRefuse("Seuls le BNC, les régions et les circuits répartissent les quotas.")
    return list(
        UniteAvis.objects.filter(avis=avis, **filtres)
        .select_related("region", "circuit", "paroisse")
        .order_by(ordre)
    )


def _date_limite_depassee(avis: AvisEvenement) -> bool:
    return bool(avis.date_limite and timezone.now() > avis.date_limite)


def _refuser_si_hors_delai(avis: AvisEvenement) -> None:
    if _date_limite_depassee(avis):
        quand = timezone.localtime(avis.date_limite)
        raise EvenementRefuse(
            f"La date limite d'envoi des listes est dépassée ({quand:%d/%m/%Y à %H:%M})."
        )


def _transmise(enfant: UniteAvis, parent: Unite | None) -> bool:
    """L'unité enfant a-t-elle transmis sa liste au niveau `parent` ?"""
    if parent is not None and parent.niveau == Niveau.CIRCUIT:
        return enfant.etat == EtatUniteAvis.SOUMISE
    return enfant.etat == EtatUniteAvis.CENTRALISEE


def unites_non_transmises(avis: AvisEvenement, parent: Unite | None) -> list[UniteAvis]:
    """Unités enfants qui n'ont pas (encore) transmis : elles ne bloquent plus (15/12/2026)."""
    return [e for e in _enfants(avis, parent) if not _transmise(e, parent)]


def _unite_parente(unite: Unite) -> Unite | None:
    if unite.niveau == Niveau.PAROISSE:
        return Unite(Niveau.CIRCUIT, unite.objet.circuit)
    if unite.niveau == Niveau.CIRCUIT:
        return Unite(Niveau.REGION, unite.objet.region)
    return None  # au-dessus d'une région : le Bureau National de Commandement


def _rouvrir_au_dessus(avis: AvisEvenement, unite: Unite, origine: str) -> list[str]:
    """Une liste arrive après la centralisation du niveau supérieur : on le rouvre (et, en
    remontant, ceux qui avaient déjà centralisé) pour qu'il centralise de nouveau."""
    from apps.notifications.services import notifier_unite

    rouverts = []
    parent = _unite_parente(unite)
    while parent is not None:
        noeud = _noeud_unite(avis, parent)
        if noeud.etat != EtatUniteAvis.CENTRALISEE:
            break
        noeud.etat = EtatUniteAvis.COLLECTE
        noeud.centralise_par = None
        noeud.date_centralisation = None
        noeud.save(update_fields=["etat", "centralise_par", "date_centralisation"])
        rouverts.append(parent.cle)
        message = (
            f"Avis des membres « {avis.evenement.nom} » : une liste est arrivée de {origine} "
            "après votre centralisation. Centralisez de nouveau pour l'inclure."
        )
        lien = f"/evenements/avis/{avis.pk}/{parent.cle}/"
        transaction.on_commit(lambda u=parent, m=message, li=lien: notifier_unite(u, m, li))
        parent = _unite_parente(parent)
    return rouverts


def changer_date_limite_avis(avis: AvisEvenement, date_limite, *, par) -> AvisEvenement:
    """Le BNC repousse ou avance la date limite d'envoi des listes (15/12/2026)."""
    if not peut_gerer_avis_evenement(par):
        raise PermissionDenied
    if date_limite is None:
        raise EvenementRefuse("Indiquez la nouvelle date limite.")
    with transaction.atomic():
        avis = AvisEvenement.objects.select_for_update().select_related("evenement").get(pk=avis.pk)
        _verifier_avis(avis)
        avis.date_limite = date_limite
        avis.save(update_fields=["date_limite"])
        _journal(
            par,
            "date_limite",
            evenement=avis.evenement_id,
            nom=avis.evenement.nom,
            date_limite=f"{timezone.localtime(date_limite):%d/%m/%Y à %H:%M}",
        )
    return avis


def creer_avis(
    evenement: Evenement, *, nombre_demande: int, par, date_limite=None
) -> AvisEvenement:
    """Ouvre le recensement et fige les unités actives concernées à cette date."""
    if not evenement.avec_avis_membres:
        raise EvenementRefuse("Cochez l'option « Avis des membres » à la création.")
    if evenement.annule:
        raise EvenementRefuse("Cet événement est annulé.")
    if (
        not isinstance(nombre_demande, int)
        or isinstance(nombre_demande, bool)
        or nombre_demande < 1
    ):
        raise EvenementRefuse("Le nombre de membres demandé doit être supérieur à zéro.")
    if not peut_gerer_avis_evenement(par):
        raise PermissionDenied
    from apps.organisation.models import Circuit, Paroisse, Region

    with transaction.atomic():
        if AvisEvenement.objects.filter(evenement=evenement).exists():
            raise EvenementRefuse("L'avis des membres existe déjà.")
        avis = AvisEvenement.objects.create(
            evenement=evenement,
            nombre_demande=nombre_demande,
            date_limite=date_limite,
            cree_par=par,
        )
        UniteAvis.objects.bulk_create(
            [
                UniteAvis(avis=avis, niveau=Niveau.REGION, region=region)
                for region in Region.objects.filter(active=True)
            ]
            + [
                UniteAvis(avis=avis, niveau=Niveau.CIRCUIT, circuit=circuit)
                for circuit in Circuit.objects.filter(active=True)
            ]
            + [
                UniteAvis(avis=avis, niveau=Niveau.PAROISSE, paroisse=paroisse)
                for paroisse in Paroisse.objects.filter(active=True)
            ]
        )
        _journal(
            par,
            "avis_cree",
            evenement=evenement.pk,
            nom=evenement.nom,
            nombre_demande=nombre_demande,
        )
    return avis


def repartir_quotas(
    avis: AvisEvenement, parent: Unite | None, quotas: dict[str, int], *, par
) -> list[UniteAvis]:
    """Attribue aux unités enfants un quota dont le total ne dépasse pas celui reçu."""
    if not peut_gerer_avis_evenement(par, parent):
        raise PermissionDenied
    with transaction.atomic():
        avis = AvisEvenement.objects.select_for_update().select_related("evenement").get(pk=avis.pk)
        _verifier_avis(avis)
        enfants = _enfants(avis, parent)
        attendus = {enfant.cle for enfant in enfants}
        if set(quotas) != attendus:
            raise EvenementRefuse(
                "Répartissez le quota entre toutes les unités actives de votre zone."
            )
        if any(not isinstance(n, int) or isinstance(n, bool) or n < 0 for n in quotas.values()):
            raise EvenementRefuse("Chaque quota doit être un nombre entier positif ou nul.")
        noeud = _noeud_unite(avis, parent) if parent else None
        quota_parent = noeud.quota if noeud else avis.nombre_demande
        if quota_parent is None or sum(quotas.values()) > quota_parent:
            raise EvenementRefuse("La somme des quotas dépasse le quota reçu.")
        if any(
            enfant.etat in (EtatUniteAvis.SOUMISE, EtatUniteAvis.CENTRALISEE) for enfant in enfants
        ):
            raise EvenementRefuse("Les quotas ne changent plus après une transmission.")
        for enfant in enfants:
            enfant.quota = quotas[enfant.cle]
            enfant.etat = EtatUniteAvis.COLLECTE
            enfant.save(update_fields=["quota", "etat"])
        _journal(
            par,
            "quota",
            evenement=avis.evenement_id,
            unite=parent.cle if parent else "national",
            nombre_unites=len(enfants),
        )
    return enfants


def soumettre_candidats(avis: AvisEvenement, paroisse, membres, *, par) -> list[CandidatureAvis]:
    """Enregistre les volontaires proposés par leur paroisse sans les convoquer ni les notifier."""
    from apps.bureaux.perimetre import membres_visibles

    unite = Unite(Niveau.PAROISSE, paroisse)
    if not peut_gerer_avis_evenement(par, unite):
        raise PermissionDenied
    ids = [m.pk if hasattr(m, "pk") else int(m) for m in membres]
    if len(ids) != len(set(ids)):
        raise EvenementRefuse("Un même membre ne peut être proposé deux fois.")
    with transaction.atomic():
        avis = AvisEvenement.objects.select_for_update().select_related("evenement").get(pk=avis.pk)
        _verifier_avis(avis)
        _refuser_si_hors_delai(avis)
        noeud = _noeud_unite(avis, unite)
        if (
            noeud.etat not in (EtatUniteAvis.COLLECTE, EtatUniteAvis.RETOURNEE)
            or noeud.quota is None
        ):
            raise EvenementRefuse("Le quota de cette paroisse n'a pas encore été transmis.")
        if len(ids) > noeud.quota:
            raise EvenementRefuse("Le nombre de membres dépasse le quota reçu.")
        visibles = membres_visibles(unite).filter(pk__in=ids).exclude(statut__in=SORTIS)
        trouves = {m.pk: m for m in visibles}
        if set(ids) != set(trouves):
            raise PermissionDenied
        existants = {
            c.membre_id: c for c in CandidatureAvis.objects.filter(avis=avis, membre_id__in=ids)
        }
        if any(c.paroisse_id != paroisse.pk for c in existants.values()):
            raise EvenementRefuse(
                "Un membre déjà proposé ne peut pas être déplacé entre paroisses."
            )
        CandidatureAvis.objects.filter(avis=avis, paroisse=paroisse).exclude(
            membre_id__in=ids
        ).update(retenue_paroisse=False)
        resultats = []
        for identifiant in ids:
            candidature, _ = CandidatureAvis.objects.update_or_create(
                avis=avis,
                membre=trouves[identifiant],
                defaults={
                    "paroisse": paroisse,
                    "retenue_paroisse": True,
                    "ajoutee_bn": False,
                    "cree_par": par,
                },
            )
            resultats.append(candidature)
        noeud.etat, noeud.soumis_par, noeud.date_soumission = (
            EtatUniteAvis.SOUMISE,
            par,
            timezone.now(),
        )
        noeud.save(update_fields=["etat", "soumis_par", "date_soumission"])
        rouverts = _rouvrir_au_dessus(avis, unite, unite.libelle)
        _journal(
            par,
            "candidats",
            evenement=avis.evenement_id,
            unite=unite.cle,
            nombre=len(resultats),
            rouverts=rouverts,
        )
    return resultats


def _candidatures_a_centraliser(avis: AvisEvenement, unite: Unite | None):
    from apps.organisation.models import Circuit, Paroisse

    if unite is None:
        cles = [
            _cle_unite(Niveau.REGION, pk)
            for pk in UniteAvis.objects.filter(
                avis=avis, niveau=Niveau.REGION, etat=EtatUniteAvis.CENTRALISEE
            ).values_list("region_id", flat=True)
        ]
        return CandidatureAvis.objects.filter(
            decisions__avis=avis,
            decisions__niveau=SelectionAvis.Niveau.REGION,
            decisions__unite_cle__in=cles,
            decisions__retenue=True,
        ).distinct()
    if unite.niveau == Niveau.CIRCUIT:
        paroisse_ids = Paroisse.objects.filter(circuit=unite.objet).values_list("pk", flat=True)
        return CandidatureAvis.objects.filter(
            avis=avis,
            paroisse_id__in=paroisse_ids,
            retenue_paroisse=True,
        )
    if unite.niveau == Niveau.REGION:
        cles = [
            _cle_unite(Niveau.CIRCUIT, pk)
            for pk in Circuit.objects.filter(region=unite.objet).values_list("pk", flat=True)
        ]
        return CandidatureAvis.objects.filter(
            decisions__avis=avis,
            decisions__niveau=SelectionAvis.Niveau.CIRCUIT,
            decisions__unite_cle__in=cles,
            decisions__retenue=True,
        ).distinct()
    raise EvenementRefuse("La centralisation est réservée au circuit, à la région et au BNC.")


def unites_enfants_avis(avis: AvisEvenement, parent: Unite | None, *, par) -> list[UniteAvis]:
    if not peut_gerer_avis_evenement(par, parent):
        raise PermissionDenied
    return _enfants(avis, parent)


def candidats_a_centraliser_avis(
    avis: AvisEvenement, unite: Unite | None, *, par
) -> list[CandidatureAvis]:
    if not peut_gerer_avis_evenement(par, unite):
        raise PermissionDenied
    # 15/12/2026 : ce qui est arrivé, sans attendre les unités en retard.
    return list(
        _candidatures_a_centraliser(avis, unite)
        .select_related("membre")
        .order_by("membre__nom", "membre__prenoms")
    )


def centraliser_avis(
    avis: AvisEvenement, unite: Unite | None, membres_retenus, *, par
) -> list[CandidatureAvis]:
    """Centralise les propositions d'un périmètre et transmet la sélection au niveau supérieur."""
    if not peut_gerer_avis_evenement(par, unite):
        raise PermissionDenied
    with transaction.atomic():
        avis = AvisEvenement.objects.select_for_update().select_related("evenement").get(pk=avis.pk)
        _verifier_avis(avis)
        if unite is None:
            noeud = None
            enfants = _enfants(avis, None)
            palier, cle = SelectionAvis.Niveau.NATIONAL, "national"
            quota = avis.nombre_demande
        else:
            noeud = _noeud_unite(avis, unite)
            if noeud.etat != EtatUniteAvis.COLLECTE or noeud.quota is None:
                raise EvenementRefuse("Cette unité n'est pas prête pour la centralisation.")
            enfants = _enfants(avis, unite)
            palier, cle = (
                (SelectionAvis.Niveau.CIRCUIT, noeud.cle)
                if unite.niveau == Niveau.CIRCUIT
                else (SelectionAvis.Niveau.REGION, noeud.cle)
            )
            quota = noeud.quota
        # 15/12/2026 : on centralise avec ce qui est arrivé ; les unités en retard peuvent
        # encore envoyer jusqu'à la date limite (le niveau sera alors rouvert).
        transmises = [e for e in enfants if _transmise(e, unite)]
        if not transmises:
            raise EvenementRefuse("Aucune unité n'a encore transmis sa liste : rien à centraliser.")
        if unite is not None:
            deja_transmis = SelectionAvis.objects.filter(
                avis=avis, niveau=palier, unite_cle=cle
            ).exists()
            if not deja_transmis:
                _refuser_si_hors_delai(avis)  # un niveau en retard ne transmet plus après
        non_transmises = [e for e in enfants if not _transmise(e, unite)]
        pool = list(_candidatures_a_centraliser(avis, unite).select_related("membre"))
        pool_par_id = {c.membre_id: c for c in pool}
        ids = [m.pk if hasattr(m, "pk") else int(m) for m in membres_retenus]
        if len(ids) != len(set(ids)):
            raise EvenementRefuse("Un membre ne peut être sélectionné qu'une seule fois.")
        if not set(ids).issubset(pool_par_id):
            raise EvenementRefuse(
                "La sélection contient un membre non transmis par le niveau inférieur."
            )
        if len(ids) > quota:
            raise EvenementRefuse("La sélection dépasse le quota reçu.")
        retenus = set(ids)
        for candidature in pool:
            SelectionAvis.objects.update_or_create(
                avis=avis,
                candidature=candidature,
                niveau=palier,
                unite_cle=cle,
                defaults={"retenue": candidature.membre_id in retenus, "modifie_par": par},
            )
        rouverts = []
        if noeud:
            noeud.etat = EtatUniteAvis.CENTRALISEE
            noeud.centralise_par = par
            noeud.date_centralisation = timezone.now()
            noeud.save(update_fields=["etat", "centralise_par", "date_centralisation"])
            rouverts = _rouvrir_au_dessus(avis, unite, unite.libelle)
        else:
            avis.etat = EtatAvis.CONSOLIDE
            avis.save(update_fields=["etat"])
            if avis.evenement.avec_sections:
                AffectationSectionAvis.objects.bulk_create(
                    [
                        AffectationSectionAvis(
                            avis=avis, candidature=pool_par_id[i], modifie_par=par
                        )
                        for i in ids
                    ],
                    ignore_conflicts=True,
                )
        _journal(
            par,
            "centralisation",
            evenement=avis.evenement_id,
            nom=avis.evenement.nom,
            unite=cle,
            nombre=len(ids),
            non_transmises=[e.cle for e in non_transmises],
            rouverts=rouverts,
        )
        if non_transmises and avis.etat == EtatAvis.OUVERT:
            _prevenir_non_transmises(avis, non_transmises)
    return [pool_par_id[i] for i in ids]


def _prevenir_non_transmises(avis: AvisEvenement, enfants: list[UniteAvis]) -> None:
    from apps.notifications.services import notifier_unite

    if avis.date_limite:
        quand = timezone.localtime(avis.date_limite)
        suite = f"Vous pouvez encore l'envoyer jusqu'au {quand:%d/%m/%Y à %H:%M}."
    else:
        suite = "Vous pouvez encore l'envoyer tant que l'avis reste ouvert."
    message = (
        f"Avis des membres « {avis.evenement.nom} » : votre niveau supérieur a centralisé sans "
        f"votre liste. {suite}"
    )
    for enfant in enfants:
        lien = f"/evenements/avis/{avis.pk}/{enfant.cle}/"
        transaction.on_commit(lambda u=enfant.unite, li=lien: notifier_unite(u, message, li))


def renvoyer_avis_unite(
    avis: AvisEvenement,
    parent: Unite | None,
    enfant: Unite,
    *,
    motif: str,
    par,
) -> UniteAvis:
    """Rouvre une étape en aval et laisse une trace du motif demandé par le niveau supérieur."""
    motif = (motif or "").strip()
    if not motif:
        raise EvenementRefuse("Le motif du retour est obligatoire.")
    if not peut_gerer_avis_evenement(par, parent):
        raise PermissionDenied
    expected = {
        None: Niveau.REGION,
        Niveau.REGION: Niveau.CIRCUIT,
        Niveau.CIRCUIT: Niveau.PAROISSE,
    }
    if enfant.niveau != expected.get(parent.niveau if parent else None):
        raise EvenementRefuse("Cette unité ne dépend pas du bureau sélectionné.")
    if parent and enfant.niveau == Niveau.CIRCUIT and enfant.objet.region_id != parent.objet.pk:
        raise PermissionDenied
    if parent and enfant.niveau == Niveau.PAROISSE and enfant.objet.circuit_id != parent.objet.pk:
        raise PermissionDenied
    with transaction.atomic():
        avis = AvisEvenement.objects.select_for_update().get(pk=avis.pk)
        _verifier_avis(avis)
        noeud = _noeud_unite(avis, enfant)
        etats_transmis = (EtatUniteAvis.SOUMISE, EtatUniteAvis.CENTRALISEE)
        if noeud.etat not in etats_transmis:
            raise EvenementRefuse("Cette unité n'a pas encore transmis sa sélection.")
        noeud.etat = EtatUniteAvis.RETOURNEE
        noeud.motif_retour = motif[:400]
        noeud.soumis_par = None
        noeud.date_soumission = None
        noeud.centralise_par = None
        noeud.date_centralisation = None
        noeud.save(
            update_fields=[
                "etat",
                "motif_retour",
                "soumis_par",
                "date_soumission",
                "centralise_par",
                "date_centralisation",
            ]
        )
        if parent:
            parent_node = _noeud_unite(avis, parent)
            parent_node.etat = EtatUniteAvis.COLLECTE
            parent_node.centralise_par = None
            parent_node.date_centralisation = None
            parent_node.save(update_fields=["etat", "centralise_par", "date_centralisation"])
        _journal(
            par,
            "retour",
            evenement=avis.evenement_id,
            unite=parent.cle if parent else "national",
            enfant=enfant.cle,
            motif=motif[:400],
        )
    return noeud


def liste_avis_bn(avis: AvisEvenement, *, par) -> list[CandidatureAvis]:
    """Liste nationale consolidée, triée par région puis par nom et prénoms."""
    if not peut_gerer_avis_evenement(par):
        raise PermissionDenied
    selection = list(
        CandidatureAvis.objects.filter(
            avis=avis,
            decisions__niveau=SelectionAvis.Niveau.NATIONAL,
            decisions__unite_cle="national",
            decisions__retenue=True,
        )
        .select_related("membre")
        .distinct()
    )

    def cle(candidature):
        affectation = candidature.membre.affectation_actuelle
        region = affectation.paroisse.circuit.region if affectation is not None else None
        return (
            region.code if region else "99",
            candidature.membre.nom.casefold(),
            candidature.membre.prenoms.casefold(),
            candidature.membre.matricule,
        )

    return sorted(selection, key=cle)


def completer_avis_bn(avis: AvisEvenement, membre, *, par) -> CandidatureAvis:
    """Ajoute un membre à la liste nationale sans créer de convocation."""
    from apps.membres.models import Membre

    if not peut_gerer_avis_evenement(par):
        raise PermissionDenied
    with transaction.atomic():
        avis = AvisEvenement.objects.select_for_update().get(pk=avis.pk)
        if avis.etat != EtatAvis.CONSOLIDE:
            raise EvenementRefuse("La liste doit être consolidée avant de la compléter.")
        identifiant = membre.pk if hasattr(membre, "pk") else int(membre)
        membre = Membre.objects.get(pk=identifiant)
        if membre.statut in SORTIS:
            raise EvenementRefuse("Ce membre ne peut pas être ajouté à la liste.")
        candidature, _ = CandidatureAvis.objects.get_or_create(
            avis=avis,
            membre=membre,
            defaults={"paroisse": None, "ajoutee_bn": True, "cree_par": par},
        )
        if candidature.paroisse_id is not None:
            candidature.ajoutee_bn = False
        SelectionAvis.objects.update_or_create(
            avis=avis,
            candidature=candidature,
            niveau=SelectionAvis.Niveau.NATIONAL,
            unite_cle="national",
            defaults={"retenue": True, "modifie_par": par},
        )
        if avis.evenement.avec_sections:
            AffectationSectionAvis.objects.get_or_create(
                avis=avis,
                candidature=candidature,
                defaults={"session": None, "modifie_par": par},
            )
        _journal(
            par,
            "complement",
            evenement=avis.evenement_id,
            membre=membre.matricule,
        )
    return candidature


def _selections_nationales(avis):
    return (
        CandidatureAvis.objects.filter(
            avis=avis,
            decisions__niveau=SelectionAvis.Niveau.NATIONAL,
            decisions__unite_cle="national",
            decisions__retenue=True,
        )
        .select_related("membre")
        .distinct()
    )


def configurer_regle_section(
    avis: AvisEvenement,
    session: Session,
    *,
    par,
    age_minimum=None,
    age_maximum=None,
    sexes_autorises=None,
    grade_minimum=None,
    grade_maximum=None,
):
    """Enregistre les critères d'une section avant ou pendant la répartition."""
    from django.core.exceptions import ValidationError

    from apps.evenements.models import RegleSectionAvis

    if not peut_gerer_avis_evenement(par):
        raise PermissionDenied
    with transaction.atomic():
        avis = AvisEvenement.objects.select_for_update().get(pk=avis.pk)
        if avis.etat == EtatAvis.CLOS:
            raise EvenementRefuse("La répartition est clôturée.")
        if not avis.evenement.avec_sections or session.evenement_id != avis.evenement_id:
            raise EvenementRefuse("Cette section ne correspond pas à l'événement.")
        defaults = {
            "age_minimum": age_minimum,
            "age_maximum": age_maximum,
            "sexes_autorises": sexes_autorises or [],
            "grade_minimum": grade_minimum,
            "grade_maximum": grade_maximum,
        }
        try:
            regle = session.regle_avis
        except RegleSectionAvis.DoesNotExist:
            regle = RegleSectionAvis(session=session, **defaults)
        if regle.pk:
            for champ, valeur in defaults.items():
                setattr(regle, champ, valeur)
        try:
            regle.full_clean()
        except ValidationError as exc:
            raise EvenementRefuse("; ".join(exc.messages)) from exc
        existantes = AffectationSectionAvis.objects.filter(
            avis=avis, session=session
        ).select_related("candidature__membre")
        if any(not regle.est_eligible(a.candidature.membre) for a in existantes):
            raise EvenementRefuse(
                "Retirez d'abord les membres qui ne respectent pas les nouveaux critères."
            )
        regle.save()
        _journal(
            par,
            "eligibilite",
            evenement=avis.evenement_id,
            session=session.nom,
        )
    return regle


def affecter_membre_avis(
    avis: AvisEvenement, membre, session: Session | None, *, par
) -> AffectationSectionAvis:
    """Affecte un membre sélectionné à une section admissible ou à la liste d'attente."""
    if not peut_gerer_avis_evenement(par):
        raise PermissionDenied
    with transaction.atomic():
        avis = AvisEvenement.objects.select_for_update().get(pk=avis.pk)
        if avis.etat == EtatAvis.CLOS:
            raise EvenementRefuse("La répartition est clôturée.")
        if avis.etat != EtatAvis.CONSOLIDE or not avis.evenement.avec_sections:
            raise EvenementRefuse("La liste BNC doit être consolidée pour répartir les sections.")
        identifiant = membre.pk if hasattr(membre, "pk") else int(membre)
        candidature = _selections_nationales(avis).filter(membre_id=identifiant).first()
        if candidature is None:
            raise EvenementRefuse("Ce membre ne figure pas sur la liste consolidée du BNC.")
        if session is not None:
            if session.evenement_id != avis.evenement_id:
                raise EvenementRefuse("Cette section n'appartient pas à l'événement.")
            regle = getattr(session, "regle_avis", None)
            if regle is None:
                raise EvenementRefuse(
                    "Configurez les critères de cette section avant l'affectation."
                )
            if not regle.est_eligible(candidature.membre):
                raise EvenementRefuse("Ce membre n'est pas éligible à cette section.")
        affectation, _ = AffectationSectionAvis.objects.update_or_create(
            avis=avis,
            candidature=candidature,
            defaults={"session": session, "modifie_par": par},
        )
        _journal(
            par,
            "repartition",
            evenement=avis.evenement_id,
            membre=candidature.membre.matricule,
            session=session.nom if session else "attente",
        )
    return affectation


def statistiques_repartition_avis(avis: AvisEvenement, *, par) -> dict:
    """Totaux calculés à partir des mêmes affectations que les listes par section."""
    from apps.membres.models import Sexe

    if not peut_gerer_avis_evenement(par):
        raise PermissionDenied
    resultat = {}
    for session in avis.evenement.sessions.all():
        membres = list(
            AffectationSectionAvis.objects.filter(avis=avis, session=session).select_related(
                "candidature__membre"
            )
        )
        regions = {}
        for affectation in membres:
            membre = affectation.candidature.membre
            courante = membre.affectation_actuelle
            region = courante.paroisse.circuit.region if courante else None
            libelle = f"{region.code} — {region.nom}" if region else "Sans région actuelle"
            regions[libelle] = regions.get(libelle, 0) + 1
        resultat[session.pk] = {
            "section": session,
            "total": len(membres),
            "hommes": sum(a.candidature.membre.sexe == Sexe.MASCULIN for a in membres),
            "femmes": sum(a.candidature.membre.sexe == Sexe.FEMININ for a in membres),
            "regions": dict(sorted(regions.items())),
            "membres": sorted(
                membres, key=lambda a: (a.candidature.membre.nom, a.candidature.membre.prenoms)
            ),
        }
    attente = list(
        AffectationSectionAvis.objects.filter(avis=avis, session__isnull=True)
        .select_related("candidature__membre")
        .order_by("candidature__membre__nom", "candidature__membre__prenoms")
    )
    resultat["attente"] = attente
    return resultat


def cloturer_repartition_avis(avis: AvisEvenement, *, par) -> AvisEvenement:
    """Fige la liste définitive après configuration et répartition de toutes les sections."""
    if not peut_gerer_avis_evenement(par):
        raise PermissionDenied
    with transaction.atomic():
        avis = AvisEvenement.objects.select_for_update().get(pk=avis.pk)
        if avis.etat != EtatAvis.CONSOLIDE or not avis.evenement.avec_sections:
            raise EvenementRefuse("Une liste consolidée avec sections est nécessaire.")
        sessions = list(avis.evenement.sessions.all())
        if any(
            not RegleSectionAvis.objects.filter(session=session).exists() for session in sessions
        ):
            raise EvenementRefuse("Configurez les critères de toutes les sections.")
        selectionnes = {c.pk: c for c in _selections_nationales(avis)}
        affectations = {
            a.candidature_id: a
            for a in AffectationSectionAvis.objects.filter(avis=avis).select_related(
                "session", "candidature__membre"
            )
        }
        if selectionnes.keys() != affectations.keys():
            raise EvenementRefuse("Chaque membre consolidé doit être réparti ou placé en attente.")
        for affectation in affectations.values():
            if affectation.session_id and not affectation.session.regle_avis.est_eligible(
                affectation.candidature.membre
            ):
                raise EvenementRefuse("La liste contient une affectation non éligible.")
        avis.etat = EtatAvis.CLOS
        avis.date_cloture = timezone.now()
        avis.cloture_par = par
        avis.save(update_fields=["etat", "date_cloture", "cloture_par"])
        _journal(par, "cloture", evenement=avis.evenement_id, nombre=len(selectionnes))
    return avis


def rouvrir_repartition_avis(avis: AvisEvenement, *, par) -> AvisEvenement:
    """Rouvre explicitement une répartition close; l'action est journalisée."""
    if not peut_gerer_avis_evenement(par):
        raise PermissionDenied
    with transaction.atomic():
        avis = AvisEvenement.objects.select_for_update().get(pk=avis.pk)
        if avis.etat != EtatAvis.CLOS:
            raise EvenementRefuse("Seule une répartition clôturée peut être rouverte.")
        avis.etat, avis.date_cloture, avis.cloture_par = EtatAvis.CONSOLIDE, None, None
        avis.save(update_fields=["etat", "date_cloture", "cloture_par"])
        _journal(par, "reouverture", evenement=avis.evenement_id)
    return avis
