"""Lecture du journal : chaque entrée devient une phrase en français, facile à comprendre.

Le journal reste enregistré tel quel (immuable) ; seule sa présentation est traduite ici.
"""

import datetime
from dataclasses import dataclass

from apps.journal import models as j

# Actions réservées au BNC : sans unité enregistrée, elles relèvent du national.
ACTIONS_NATIONALES = {
    j.ENREGISTREMENT,
    j.LOT_VALIDE,
    j.PHOTO_DECISION,
    j.CORRECTION_INTEGRATION,
    j.SANCTION,
    j.SANCTION_LEVEE,
    j.FIN_SANCTION,
    j.MUTATION_DECIDEE,
    j.TRANCHES_AGE,
    j.GRADE_ATTRIBUE,
    j.GRADE_PROMOTION,
    j.GRADE_CORRECTION,
    j.REGLAGE_COTISATIONS,
}
DOUBLE_VERIFICATION = {
    "activation": "A activé sa double vérification.",
    "code_correct": "A saisi un code de double vérification correct.",
    "deconnexion_apres_echecs": "A été déconnecté après trop de codes de double vérification faux.",
    "confirmation_echouee": (
        "Confirmation d'identité refusée (mot de passe ou code faux) avant une action sensible."
    ),
}


@dataclass
class Ligne:
    date: datetime.datetime
    auteur: str
    texte: str
    unite: str
    details: dict


def _libelles(choix) -> dict:
    return {valeur: str(libelle) for valeur, libelle in choix}


def _date(iso) -> str:
    try:
        return datetime.date.fromisoformat(iso).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return str(iso or "")


def _unites(cles: set[str]) -> dict[str, str]:
    from apps.bureaux.perimetre import MODELES, Unite

    noms = {"national": "Bureau National de Commandement"}
    for cle in cles:
        niveau, _, ident = cle.partition("-")
        if niveau in MODELES and ident.isdigit():
            objet = MODELES[niveau].objects.filter(pk=int(ident)).first()
            if objet is not None:
                noms[cle] = Unite(niveau, objet).libelle
    return noms


def lire(entrees) -> list[Ligne]:
    """Traduit des entrées du journal en lignes lisibles (quelques requêtes pour toute la page)."""
    from apps.cotisations.services import periode as periode_mois
    from apps.grades.models import ModeGrade
    from apps.membres.models import Membre, Statut
    from apps.mouvements.models import TypeSanction, TypeSignalement

    entrees = list(entrees)
    matricules = set()
    for e in entrees:
        if isinstance(e.details.get("membre"), str):
            matricules.add(e.details["membre"])
        if isinstance(e.details.get("titulaires"), dict):
            matricules.update(v for v in e.details["titulaires"].values() if isinstance(v, str))
    noms = {
        m.matricule: f"{m.nom_complet} ({m.matricule})"
        for m in Membre.objects.filter(matricule__in=matricules)
    }
    unites = _unites({e.unite for e in entrees if e.unite})
    modes = _libelles(ModeGrade.choices)
    sanctions = _libelles(TypeSanction.choices)
    signalements = _libelles(TypeSignalement.choices)
    statuts = _libelles(Statut.choices)

    def qui(matricule) -> str:
        return noms.get(matricule, str(matricule or "?"))

    def phrase(e) -> str:
        d, a = e.details, e.action
        m = qui(d.get("membre"))
        if a == j.ENREGISTREMENT:
            if d.get("paroisse_actuelle"):
                return (
                    f"A enregistré le membre {m}, actuellement à la paroisse "
                    f"{d['paroisse_actuelle']}."
                )
            return f"A enregistré le membre {m}."
        if a == j.GRADE_PROMOTION:
            mode = modes.get(d.get("mode"), d.get("mode", "")).lower()
            return f"A fait passer {m} au grade de {d.get('grade')} ({mode})."
        if a == j.GRADE_CORRECTION:
            return f"A corrigé le grade de {m} : {d.get('grade')}."
        if a == j.GRADE_ATTRIBUE:
            return f"A attribué le grade {d.get('grade')} à {m}."
        if a == j.CONSULTATION_FICHE:
            return f"A consulté la fiche de {m}."
        if a == j.RECHERCHE_MATRICULE:
            pour = {"payer_pour": "payer pour lui", "mutation": "une mutation"}.get(
                d.get("pour"), d.get("pour", "")
            )
            if not d.get("membre"):
                return f"A cherché le matricule « {d.get('saisi', '')} » ({pour}) : introuvable."
            return f"A cherché {m} par son matricule ({pour})."
        if a == j.VERIFICATION_MEMBRE:
            from apps.membres.verification import MOTIFS

            motif = dict(MOTIFS).get(d.get("motif"), d.get("motif", ""))
            precision = f" : {d['precision']}" if d.get("precision") else ""
            if not d.get("membre"):
                return f"A cherché à vérifier le matricule « {d.get('saisi', '')} » (introuvable)."
            sans_photo = ", sans photo pour confirmer" if d.get("sans_photo") else ""
            return f"A vérifié l'identité de {m} (motif : {motif}{precision}{sans_photo})."
        if a == j.VERIFICATION_REFUSEE:
            return (
                f"N'a pas pu vérifier le matricule « {d.get('saisi', '')} » : limite de "
                f"{d.get('limite', '')} vérifications par jour atteinte."
            )
        if a == j.CONSERVATION_APPLIQUEE:
            return (
                "Durées de conservation appliquées : coordonnées effacées pour "
                f"{d.get('coordonnees', 0)} ancien(s) membre(s) (5 ans après la sortie), "
                f"{d.get('lots', 0)} lot(s) vidé(s) de leurs fichiers et valeurs lues (1 an "
                f"après la validation), {d.get('brouillons', 0)} brouillon(s) de lot abandonné(s) "
                f"effacé(s), {d.get('demandes', 0)} demande(s) « deux clés » de plus de 5 ans "
                f"effacée(s), {d.get('photos', 0)} ancienne(s) photo(s) effacée(s) (refusées "
                "après 30 jours, remplacées après 1 an), "
                f"{d.get('journal', 0)} entrée(s) du journal de plus de 5 ans effacée(s)."
            )
        if a == j.COPIE_BNC_RECUE:
            return (
                f"Sauvegarde « {d.get('fichier', '')} » copiée et vérifiée sur le disque du "
                "Bureau National de Commandement."
            )
        if a == j.PHOTO_DECISION:
            if d.get("decision") == "accepter":
                return f"A accepté la photo d'identité de {m}."
            return f"A refusé la photo d'identité de {m} (motif : {d.get('motif', '')})."
        if a == j.CORRECTION_INTEGRATION:
            return f"A corrigé les données d'intégration de {m} (motif : {d.get('motif', '')})."
        if a == j.COORDONNEES:
            champs = ", ".join(d.get("changements", {})) if d.get("changements") else ""
            return f"A modifié les coordonnées de {m}" + (f" ({champs})." if champs else ".")
        if a == j.EMAIL_CONFIRME:
            return f"A confirmé l'adresse e-mail de {m} (lien reçu par e-mail)."
        if a == j.MUTATION_DEMANDEE:
            return f"A demandé la mutation de {m} (demande n° {d.get('mutation')})."
        if a == j.MUTATION_AVIS:
            sens = "favorable" if d.get("favorable") else "défavorable"
            return f"A donné un avis {sens} sur la demande de mutation n° {d.get('mutation')}."
        if a == j.MUTATION_DECIDEE:
            verbe = "validé" if d.get("valider") else "refusé"
            return f"A {verbe} la mutation de {m} (demande n° {d.get('mutation')})."
        if a == j.SIGNALEMENT:
            return f"A signalé : {signalements.get(d.get('type'), d.get('type'))} de {m}."
        if a == j.SIGNALEMENT_DECIDE:
            verbe = "confirmé" if d.get("confirmer") else "refusé"
            quoi = signalements.get(d.get("type"), d.get("type"))
            return f"A {verbe} le signalement ({quoi}) concernant {m}."
        if a == j.SANCTION and "avant" in d:
            return (
                f"Début de la sanction de {m} : statut {statuts.get(d.get('avant'), '')} → "
                f"{statuts.get(d.get('apres'), '')}."
            )
        if a == j.SANCTION:
            periode = f"du {_date(d.get('date_debut'))}"
            if d.get("date_fin"):
                periode += f" au {_date(d.get('date_fin'))}"
            ref = f", référence {d['reference']}" if d.get("reference") else ""
            quoi = sanctions.get(d.get("type"), d.get("type"))
            return (
                f"A inscrit une sanction contre {m} : {quoi} (degré {d.get('degre')}), "
                f"{periode}{ref}."
            )
        if a == j.SANCTION_LEVEE:
            return f"A levé une sanction de {m} (motif : {d.get('motif', '')})."
        if a == j.FIN_SANCTION:
            return (
                f"Fin de la sanction de {m} : statut {statuts.get(d.get('avant'), '')} → "
                f"{statuts.get(d.get('apres'), '')}."
            )
        if a == j.INSTALLATION_BUREAU:
            titulaires = "; ".join(f"{f} : {qui(t)}" for f, t in d.get("titulaires", {}).items())
            return f"A installé le bureau à compter du {_date(d.get('date_debut'))} — {titulaires}."
        if a == j.TITULAIRE_REMPLACE:
            from apps.bureaux.services import MOTIFS_DEPART

            motif = MOTIFS_DEPART.get(d.get("motif"), d.get("motif", "")).lower()
            suite = (
                f", remplacé(e) par {qui(d['remplacant'])}"
                if d.get("remplacant")
                else " (poste vacant)"
            )
            return (
                f"A mis fin au mandat de {d.get('fonction')} de {m} le {_date(d.get('date'))} "
                f"({motif}){suite}."
            )
        if a == j.DEMANDE_PREPAREE:
            n = d.get("demande")
            return f"A préparé, pour validation : {d.get('resume')} (demande n° {n})."
        if a == j.DEMANDE_DECIDEE:
            verbe = {
                "validee": "A validé",
                "refusee": "A refusé",
                "echec": "A validé (sans effet : impossible à appliquer)",
            }.get(d.get("decision"), "A traité")
            return (
                f"{verbe}, en qualité de {d.get('qualite')}, la demande de "
                f"{qui(d.get('auteur', ''))} : {d.get('resume')}."
            )
        if a == j.DELEGATION:
            if d.get("evenement") == "retiree":
                return f"A retiré sa délégation à {qui(d.get('delegataire', ''))}."
            return (
                f"A délégué à {qui(d.get('delegataire', ''))} ({d.get('objet')}) jusqu'au "
                f"{_date(d.get('fin', '')[:10])}."
            )
        if a == j.DROITS_MODIFIES:
            etat = "coché" if d.get("valeur") else "décoché"
            return f"A {etat} le droit « {d.get('case')} » pour la fonction {d.get('fonction')}."
        if a == j.POSTE_POURVU:
            return (
                f"A nommé {m} {d.get('fonction')} à compter du {_date(d.get('date'))} "
                "(poste vacant)."
            )
        if a == j.REINITIALISATION:
            return f"A réinitialisé le mot de passe de {m}."
        if a == j.LOT_VALIDE:
            return (
                f"A validé le lot Excel n° {d.get('lot')} : "
                f"{d.get('membres')} membre(s) enregistré(s)."
            )
        if a in (j.LISTE_PDF, j.LISTE_EXCEL):
            forme = "PDF" if a == j.LISTE_PDF else "Excel"
            return f"A téléchargé une liste de {d.get('lignes')} membre(s) en {forme}."
        if a == j.STATISTIQUES_PDF:
            return "A téléchargé les statistiques en PDF."
        if a == j.TRANCHES_AGE:
            return (
                "A modifié les tranches d'âge des statistiques : "
                f"{d.get('avant')} → {d.get('apres')}."
            )
        if a == j.VERSEMENT_SAISI:
            mois = [datetime.date.fromisoformat(x) for x in d.get("mois", [])]
            quand = periode_mois(mois)
            return f"A enregistré un versement de {d.get('montant')} F pour {m} ({quand})."
        if a == j.CATEGORIE:
            if d.get("correction"):
                return f"A corrigé la catégorie de {m} : {d.get('ancien')} → {d.get('nouveau')}."
            return f"A admis {m} comme membre actif (décision {d.get('reference')})."
        if a == j.SESSION_EPREUVE:
            return f"A créé la session « {d.get('epreuve')} » ({d.get('candidats')} candidat(s))."
        if a == j.RESULTATS_EPREUVE:
            return f"A saisi {d.get('nombre')} résultat(s) de la session « {d.get('epreuve')} »."
        if a == j.ACTE_PROMOTION:
            return f"A pris la décision n° {d.get('numero')} ({d.get('promus')} promotion(s))."
        if a == j.VERSEMENT_MOBILE_MONEY:
            return (
                f"A payé par mobile money {d.get('montant')} F de cotisation pour {m} "
                f"(reçu {d.get('recu')})."
            )
        if a == j.COTISATION_SPECIALE:
            return f"A créé la cotisation spéciale « {d.get('libelle')} »."
        if a == j.CONTRIBUTION:
            pour = d.get("unite_libelle") or m
            return (
                f"A payé {d.get('montant')} F à la cotisation spéciale « {d.get('libelle')} » "
                f"pour {pour} (quittance {d.get('quittance')})."
            )
        if a == j.PAIEMENT_ECHOUE:
            return f"Paiement mobile money {d.get('reference')} non abouti."
        if a == j.NUMERO_TRESORIER:
            return f"A enregistré le numéro mobile money de {d.get('unite_libelle')}."
        if a == j.REVERSEMENTS_PREPARES:
            return f"A préparé l'état des reversements de {d.get('mois')} ({d.get('total')} F)."
        if a == j.REVERSEMENTS_VALIDES:
            return f"A validé l'état des reversements de {d.get('mois')} ({d.get('total')} F)."
        if a == j.REVERSEMENT_ENVOYE:
            return (
                f"A envoyé {d.get('montant')} F à {d.get('unite_libelle')} "
                f"(reversement de {d.get('mois')}, référence {d.get('reference')})."
            )
        if a == j.VERSEMENT_VALIDE:
            return f"A validé le versement de {d.get('montant')} F de {m} (reçu {d.get('recu')})."
        if a == j.VERSEMENT_REFUSE:
            return (
                f"A refusé le versement de {d.get('montant')} F de {m} "
                f"(motif : {d.get('motif', '')})."
            )
        if a == j.VERSEMENT_ANNULE:
            return (
                f"A annulé le versement de {d.get('montant')} F de {m} "
                f"(motif : {d.get('motif', '')})."
            )
        if a == j.PART_RECUE:
            niveau = {"circuit": "du circuit", "region": "de la région"}.get(
                d.get("niveau"), "du Bureau National de Commandement"
            )
            mois = datetime.date.fromisoformat(d["mois"]) if d.get("mois") else None
            quand = periode_mois([mois] if mois else [])
            return (
                f"A marqué comme reçue la part {niveau} : {d.get('montant')} F de la paroisse "
                f"{d.get('paroisse')} (versements validés en {quand})."
            )
        if a == j.REGLAGE_COTISATIONS:
            morceaux = []
            if d.get("mois_depart"):
                depart = datetime.date.fromisoformat(d["mois_depart"])
                morceaux.append(f"a fixé le premier mois suivi à {periode_mois([depart])}")
            t = d.get("tarif") or {}
            if t:
                effet = datetime.date.fromisoformat(t.get("date_effet", "2000-01-01")[:10])
                morceaux.append(
                    f"a fixé le tarif à {t.get('montant')} F par mois à compter de "
                    f"{periode_mois([effet])} (paroisse {t.get('part_paroisse')} %, circuit "
                    f"{t.get('part_circuit')} %, région {t.get('part_region')} %, national "
                    f"{t.get('part_national')} %)"
                )
            texte = " ; ".join(morceaux) or "a modifié les réglages"
            return f"Cotisations mensuelles : {texte}."
        if a == j.EVENEMENT_CREE:
            return f"A créé l'événement « {d.get('nom')} »."
        if a == j.EVENEMENT_MODIFIE:
            return f"A modifié l'événement « {d.get('nom')} »."
        if a == j.EVENEMENT_ANNULE:
            return f"A annulé l'événement « {d.get('nom')} » (motif : {d.get('motif', '')})."
        if a == j.CONVOCATION and "ancienne_session" in d:
            avant = d.get("ancienne_session") or "sans section"
            apres = d.get("session") or "sans section"
            return f"A changé la section de {m} à « {d.get('nom')} » : {avant} → {apres}."
        if a == j.CONVOCATION:
            session = f", {d['session']}" if d.get("session") else ""
            return f"A convoqué {m} à « {d.get('nom')} »{session}."
        if a == j.CONVOCATION_RETIREE:
            return (
                f"A retiré la convocation de {m} à « {d.get('nom')} » "
                f"(motif : {d.get('motif', '')})."
            )
        if a == j.PRESENCE:
            etat = {"present": "présent", "absent": "absent", "excuse": "excusé"}.get(
                d.get("presence"), d.get("presence")
            )
            return f"A pointé {m} : {etat} à « {d.get('nom')} »."
        if a == j.AVIS_MEMBRES_CREE:
            return (
                f"A ouvert l'avis des membres pour « {d.get('nom')} » "
                f"({d.get('nombre_demande')} demandé(s))."
            )
        if a == j.AVIS_QUOTA_REPARTI:
            return f"A réparti le quota de l'avis entre {d.get('nombre_unites')} unité(s)."
        if a == j.AVIS_CANDIDATS_SOUMIS:
            texte = f"A transmis {d.get('nombre')} membre(s) volontaire(s) pour l'avis."
            if d.get("rouverts"):
                texte += " Envoi en retard : le niveau supérieur a été rouvert."
            return texte
        if a == j.AVIS_CENTRALISE:
            texte = (
                f"A centralisé {d.get('nombre')} membre(s) pour l'avis de « {d.get('nom', '')} »."
            )
            if d.get("non_transmises"):
                texte += f" Sans {len(d['non_transmises'])} unité(s) qui n'avaient pas transmis."
            return texte
        if a == j.PHOTO_ACCUEIL_AJOUTEE:
            return f"A publié une photo sur l'accueil : « {d.get('legende', '')} »."
        if a == j.PHOTO_ACCUEIL_MODIFIEE:
            return f"A modifié la photo de l'accueil « {d.get('legende', '')} »."
        if a == j.PHOTO_ACCUEIL_SUPPRIMEE:
            return f"A retiré la photo de l'accueil « {d.get('legende', '')} »."
        if a == j.INFORMATION_PUBLIEE:
            return f"A publié l'information « {d.get('titre', '')} »."
        if a == j.INFORMATION_MODIFIEE:
            return f"A modifié l'information « {d.get('titre', '')} »."
        if a == j.AVIS_DATE_LIMITE:
            return f"A fixé la date limite d'envoi des listes de l'avis au {d.get('date_limite')}."
        if a == j.AVIS_COMPLETE:
            return f"A ajouté {m} à la liste consolidée de l'avis."
        if a == j.AVIS_UNITE_RENVOYEE:
            return (
                f"A renvoyé l'étape {d.get('enfant')} pour correction "
                f"(motif : {d.get('motif', '')})."
            )
        if a == j.AVIS_ELIGIBILITE_MODIFIEE:
            return f"A modifié les critères d'éligibilité de la section « {d.get('session')} »."
        if a == j.AVIS_REPARTITION_MODIFIEE:
            return f"A affecté {m} à « {d.get('session')} »."
        if a == j.AVIS_CLOTURE:
            return (
                f"A clôturé la répartition définitive de l'événement ({d.get('nombre')} membre(s))."
            )
        if a == j.AVIS_REOUVERTURE:
            return "A rouvert la répartition de l'événement."
        if a == j.COURRIER_PREPARE:
            return f"A préparé le courrier « {d.get('objet', '')} » (en attente de signature)."
        if a == j.COURRIER_MODIFIE:
            return f"A modifié le courrier « {d.get('objet', '')} » avant signature."
        if a == j.COURRIER_ABANDONNE:
            return f"A abandonné le courrier « {d.get('objet', '')} » (jamais envoyé)."
        if a == j.COURRIER_RENVOYE:
            return f"A demandé une correction au secrétaire (motif : {d.get('motif', '')})."
        if a == j.COURRIER_EN_CORRECTION:
            objet = d.get("objet", "")
            return f"A mis en correction le courrier « {objet} » (signature suspendue)."
        if a == j.COURRIER_SOUMIS:
            return f"A soumis à la signature le courrier « {d.get('objet', '')} »."
        if a == j.COURRIER_REPRIS:
            return f"A repris le courrier abandonné « {d.get('objet', '')} »."
        if a == j.COURRIER_SUPPRIME:
            return f"A supprimé le courrier abandonné « {d.get('objet', '')} » (jamais envoyé)."
        if a == j.COURRIERS_PURGES:
            return f"A effacé {d.get('nombre', 0)} courrier(s) abandonné(s) depuis plus d'un mois."
        if a == j.COURRIER_PROGRAMME:
            objet = d.get("objet", "")
            return f"A programmé l’envoi du courrier « {objet} » pour le {d.get('quand', '')}."
        if a == j.COURRIER_PROGRAMMATION_ANNULEE:
            return f"A annulé l’envoi différé du courrier « {d.get('objet', '')} »."
        if a == j.COURRIER_PROGRAMME_ECHEC:
            objet = d.get("objet", "")
            return f"Envoi différé non effectué pour « {objet} » : {d.get('motif', '')}"
        if a == j.COURRIER_ENVOYE:
            return f"A signé et envoyé le courrier n° {d.get('numero')} « {d.get('objet', '')} »."
        if a == j.COURRIER_ACCUSE:
            return "A confirmé la réception d'un courrier (« Courrier reçu »)."
        if a == j.COURRIER_TRANSMIS:
            return f"A transmis un communiqué à {d.get('nombre', 0)} membre(s) de la paroisse."
        if a == j.COURRIER_TRANSFERE:
            bureau = unites.get(e.unite, e.unite or "un bureau")
            return (
                f"A transmis le courrier « {d.get('objet', '')} » à "
                f"{d.get('nombre', 0)} membre(s) depuis {bureau}."
            )
        if a == j.COURRIER_DESTINATAIRES_MODIFIES:
            ajoutes, retires = len(d.get("ajoutes", [])), len(d.get("retires", []))
            return (
                f"A modifié les destinataires du courrier « {d.get('objet', '')} » avant "
                f"signature ({ajoutes} ajouté(s), {retires} retiré(s))."
            )
        if a == j.SIGNATURE_DEPOSEE:
            if d.get("remplacement"):
                return "A remplacé l'image de sa signature."
            return "A déposé l'image de sa signature."
        if a == j.CLAVIER_MODIFIE:
            if d.get("masque"):
                return f"A retiré le mot « {d['masque']} » des propositions du clavier goun."
            if d.get("lettres"):
                return f"A modifié les lettres du clavier goun : {d['lettres']}."
            return f"A enregistré la liste des mots du clavier goun ({d.get('mots', 0)} mots)."
        if a == j.CONNEXION:
            return "S'est connecté au site."
        if a == j.CONNEXION_ECHOUEE:
            return (
                f"Tentative de connexion refusée avec l'identifiant « {d.get('identifiant', '')} »."
            )
        if a == j.DOUBLE_VERIFICATION:
            ev = d.get("evenement")
            if ev == "code_faux":
                return f"A saisi un code de double vérification faux (essai n° {d.get('essai')})."
            if ev == "reinitialisation":
                return (
                    f"Double vérification réinitialisée pour le compte {d.get('compte')} "
                    "(commande technique)."
                )
            return DOUBLE_VERIFICATION.get(ev, j.LIBELLES[a])
        return j.LIBELLES.get(a, a)

    def auteur(e) -> str:
        if e.auteur_id or getattr(e, "auteur", None):
            return str(e.auteur)
        if e.action == j.CONNEXION_ECHOUEE:
            return "Inconnu"
        return "Le site (tâche automatique)"

    def unite(e) -> str:
        if e.unite:
            return unites.get(e.unite, e.unite)
        return "Bureau National de Commandement" if e.action in ACTIONS_NATIONALES else "—"

    return [Ligne(e.date, auteur(e), phrase(e), unite(e), e.details) for e in entrees]
