"""Journal des actions (minimal à l'étape 5 ; complété à l'étape 7)."""

from django.conf import settings
from django.db import models

LISTE_PDF = "liste_pdf"
LISTE_EXCEL = "liste_excel"
STATISTIQUES_PDF = "statistiques_pdf"
TRANCHES_AGE = "tranches_age"
MUTATION_DEMANDEE = "mutation_demandee"
MUTATION_AVIS = "mutation_avis"
MUTATION_DECIDEE = "mutation_decidee"
SIGNALEMENT = "signalement"
SIGNALEMENT_DECIDE = "signalement_decide"
CONNEXION = "connexion"
CONNEXION_ECHOUEE = "connexion_echouee"
CONSULTATION_FICHE = "consultation_fiche"
VERIFICATION_MEMBRE = "verification_membre"
VERIFICATION_REFUSEE = "verification_refusee"  # limite du jour atteinte (17/12/2026)
COPIE_BNC_RECUE = "copie_bnc_recue"  # sauvegarde copiée sur le disque du BNC (18/12/2026)
CONSERVATION_APPLIQUEE = "conservation_appliquee"  # durées APDP appliquées (18/12/2026)
REINITIALISATION = "reinitialisation"
PHOTO_DECISION = "photo_decision"
ENREGISTREMENT = "enregistrement"
LOT_VALIDE = "lot_valide"
INSTALLATION_BUREAU = "installation_bureau"
COORDONNEES = "coordonnees"
EMAIL_CONFIRME = "email_confirme"
SANCTION = "sanction"
SANCTION_LEVEE = "sanction_levee"
FIN_SANCTION = "fin_sanction"
CORRECTION_INTEGRATION = "correction_integration"
DOUBLE_VERIFICATION = "double_verification"
GRADE_ATTRIBUE = "grade_attribue"
GRADE_PROMOTION = "grade_promotion"
GRADE_CORRECTION = "grade_correction"
VERSEMENT_SAISI = "versement_saisi"
VERSEMENT_VALIDE = "versement_valide"
VERSEMENT_REFUSE = "versement_refuse"
VERSEMENT_ANNULE = "versement_annule"
PART_RECUE = "part_recue"
REGLAGE_COTISATIONS = "reglage_cotisations"
EVENEMENT_CREE = "evenement_cree"
EVENEMENT_MODIFIE = "evenement_modifie"
EVENEMENT_ANNULE = "evenement_annule"
CONVOCATION = "convocation"
CONVOCATION_RETIREE = "convocation_retiree"
PRESENCE = "presence"
AVIS_MEMBRES_CREE = "avis_membres_cree"
AVIS_QUOTA_REPARTI = "avis_quota_reparti"
AVIS_CANDIDATS_SOUMIS = "avis_candidats_soumis"
AVIS_CENTRALISE = "avis_centralise"
AVIS_COMPLETE = "avis_complete"
AVIS_UNITE_RENVOYEE = "avis_unite_renvoyee"
AVIS_ELIGIBILITE_MODIFIEE = "avis_eligibilite_modifiee"
AVIS_REPARTITION_MODIFIEE = "avis_repartition_modifiee"
AVIS_CLOTURE = "avis_cloture"
AVIS_REOUVERTURE = "avis_reouverture"
AVIS_DATE_LIMITE = "avis_date_limite"
PHOTO_ACCUEIL_AJOUTEE = "photo_accueil_ajoutee"
PHOTO_ACCUEIL_MODIFIEE = "photo_accueil_modifiee"
PHOTO_ACCUEIL_SUPPRIMEE = "photo_accueil_supprimee"
INFORMATION_PUBLIEE = "information_publiee"
INFORMATION_MODIFIEE = "information_modifiee"
VERSEMENT_MOBILE_MONEY = "versement_mobile_money"
COTISATION_SPECIALE = "cotisation_speciale"
CONTRIBUTION = "contribution"
PAIEMENT_ECHOUE = "paiement_echoue"
NUMERO_TRESORIER = "numero_tresorier"
REVERSEMENTS_PREPARES = "reversements_prepares"
REVERSEMENTS_VALIDES = "reversements_valides"
REVERSEMENT_ENVOYE = "reversement_envoye"
SESSION_EPREUVE = "session_epreuve"
RESULTATS_EPREUVE = "resultats_epreuve"
ACTE_PROMOTION = "acte_promotion"
CATEGORIE = "categorie_membre"
COURRIER_PREPARE = "courrier_prepare"
COURRIER_MODIFIE = "courrier_modifie"
COURRIER_ABANDONNE = "courrier_abandonne"
COURRIER_RENVOYE = "courrier_renvoye"
COURRIER_ENVOYE = "courrier_envoye"
COURRIER_ACCUSE = "courrier_accuse"
COURRIER_TRANSMIS = "courrier_transmis"
COURRIER_TRANSFERE = "courrier_transfere"
COURRIER_DESTINATAIRES_MODIFIES = "courrier_destinataires_modifies"
SIGNATURE_DEPOSEE = "signature_deposee"
CLAVIER_MODIFIE = "clavier_modifie"
COURRIER_EN_CORRECTION = "courrier_en_correction"
COURRIER_SOUMIS = "courrier_soumis"
COURRIER_REPRIS = "courrier_repris"
COURRIER_SUPPRIME = "courrier_supprime"
COURRIERS_PURGES = "courriers_purges"
COURRIER_PROGRAMME = "courrier_programme"
COURRIER_PROGRAMMATION_ANNULEE = "courrier_programmation_annulee"
COURRIER_PROGRAMME_ECHEC = "courrier_programme_echec"
RECHERCHE_MATRICULE = "recherche_matricule"
TITULAIRE_REMPLACE = "titulaire_remplace"
POSTE_POURVU = "poste_pourvu"
DROITS_MODIFIES = "droits_modifies"
DEMANDE_PREPAREE = "demande_preparee"
DEMANDE_DECIDEE = "demande_decidee"
DELEGATION = "delegation"

LIBELLES = {
    COURRIER_PREPARE: "Courrier préparé",
    COURRIER_MODIFIE: "Courrier modifié",
    COURRIER_ABANDONNE: "Courrier abandonné",
    COURRIER_RENVOYE: "Courrier renvoyé pour correction",
    COURRIER_ENVOYE: "Courrier signé et envoyé",
    COURRIER_ACCUSE: "Courrier reçu (accusé)",
    COURRIER_TRANSMIS: "Communiqué transmis aux membres",
    COURRIER_TRANSFERE: "Courrier transmis à des membres ciblés",
    COURRIER_DESTINATAIRES_MODIFIES: "Destinataires du courrier modifiés avant signature",
    SIGNATURE_DEPOSEE: "Signature déposée",
    CLAVIER_MODIFIE: "Clavier goun modifié",
    COURRIER_EN_CORRECTION: "Courrier mis en correction",
    COURRIER_SOUMIS: "Courrier soumis à la signature",
    COURRIER_REPRIS: "Courrier abandonné repris",
    COURRIER_SUPPRIME: "Courrier abandonné supprimé",
    COURRIERS_PURGES: "Courriers abandonnés effacés (après un mois)",
    CATEGORIE: "Catégorie d'un membre",
    SESSION_EPREUVE: "Session de test ou d'examen créée",
    RESULTATS_EPREUVE: "Résultats d'un test ou examen",
    ACTE_PROMOTION: "Acte de promotion",
    VERSEMENT_MOBILE_MONEY: "Cotisation payée par mobile money",
    COTISATION_SPECIALE: "Cotisation spéciale créée",
    CONTRIBUTION: "Cotisation spéciale payée",
    PAIEMENT_ECHOUE: "Paiement mobile money échoué",
    NUMERO_TRESORIER: "Numéro mobile money d'un bureau",
    REVERSEMENTS_PREPARES: "Reversements préparés",
    REVERSEMENTS_VALIDES: "Reversements validés",
    REVERSEMENT_ENVOYE: "Reversement envoyé",
    LISTE_PDF: "Liste téléchargée (PDF)",
    LISTE_EXCEL: "Liste téléchargée (Excel)",
    STATISTIQUES_PDF: "Statistiques téléchargées (PDF)",
    TRANCHES_AGE: "Tranches d'âge modifiées",
    MUTATION_DEMANDEE: "Mutation demandée",
    MUTATION_AVIS: "Avis de mutation",
    MUTATION_DECIDEE: "Mutation décidée",
    SIGNALEMENT: "Signalement",
    SIGNALEMENT_DECIDE: "Signalement décidé",
    CONNEXION: "Connexion",
    CONNEXION_ECHOUEE: "Connexion échouée",
    CONSULTATION_FICHE: "Consultation d'une fiche",
    VERIFICATION_MEMBRE: "Vérification d'un membre (hors périmètre)",
    VERIFICATION_REFUSEE: "Vérification refusée (limite du jour atteinte)",
    COPIE_BNC_RECUE: "Sauvegarde copiée sur le disque du BNC",
    CONSERVATION_APPLIQUEE: "Durées de conservation appliquées (APDP)",
    RECHERCHE_MATRICULE: "Recherche d'un membre par matricule",
    TITULAIRE_REMPLACE: "Titulaire d'un bureau remplacé ou retiré",
    POSTE_POURVU: "Poste vacant d'un bureau pourvu",
    DROITS_MODIFIES: "Droits d'une fonction modifiés",
    DEMANDE_PREPAREE: "Action préparée, en attente de validation",
    DEMANDE_DECIDEE: "Action validée ou refusée (deux clés)",
    DELEGATION: "Délégation du Président",
    REINITIALISATION: "Mot de passe réinitialisé",
    PHOTO_DECISION: "Décision sur une photo",
    ENREGISTREMENT: "Membre enregistré",
    LOT_VALIDE: "Lot validé",
    INSTALLATION_BUREAU: "Bureau installé",
    COORDONNEES: "Coordonnées modifiées",
    EMAIL_CONFIRME: "Adresse e-mail confirmée",
    SANCTION: "Sanction inscrite",
    SANCTION_LEVEE: "Sanction levée",
    FIN_SANCTION: "Fin de sanction",
    CORRECTION_INTEGRATION: "Correction exceptionnelle",
    DOUBLE_VERIFICATION: "Double vérification",
    GRADE_ATTRIBUE: "Grade attribué",
    GRADE_PROMOTION: "Promotion de grade",
    GRADE_CORRECTION: "Correction de grade",
    VERSEMENT_SAISI: "Cotisation : versement enregistré",
    VERSEMENT_VALIDE: "Cotisation : versement validé",
    VERSEMENT_REFUSE: "Cotisation : versement refusé",
    VERSEMENT_ANNULE: "Cotisation : versement annulé",
    PART_RECUE: "Cotisation : part reçue",
    REGLAGE_COTISATIONS: "Cotisations : réglages modifiés",
    EVENEMENT_CREE: "Événement créé",
    EVENEMENT_MODIFIE: "Événement modifié",
    EVENEMENT_ANNULE: "Événement annulé",
    CONVOCATION: "Convocation",
    CONVOCATION_RETIREE: "Convocation retirée",
    PRESENCE: "Présence pointée",
    AVIS_MEMBRES_CREE: "Avis des membres ouvert",
    AVIS_QUOTA_REPARTI: "Quota de l'avis réparti",
    AVIS_CANDIDATS_SOUMIS: "Membres volontaires soumis",
    AVIS_CENTRALISE: "Avis centralisé",
    AVIS_COMPLETE: "Liste de l'avis complétée par le BNC",
    AVIS_UNITE_RENVOYEE: "Étape de l'avis renvoyée pour correction",
    AVIS_ELIGIBILITE_MODIFIEE: "Critères d'éligibilité modifiés",
    AVIS_REPARTITION_MODIFIEE: "Répartition des membres modifiée",
    AVIS_CLOTURE: "Répartition définitive clôturée",
    AVIS_REOUVERTURE: "Répartition rouverte par le BNC",
    AVIS_DATE_LIMITE: "Date limite de l'avis modifiée",
    PHOTO_ACCUEIL_AJOUTEE: "Photo de l'accueil publiée",
    PHOTO_ACCUEIL_MODIFIEE: "Photo de l'accueil modifiée",
    PHOTO_ACCUEIL_SUPPRIMEE: "Photo de l'accueil retirée",
    INFORMATION_PUBLIEE: "Information publiée",
    INFORMATION_MODIFIEE: "Information modifiée",
}


class JournalImmuable(Exception):
    """Le journal ne se modifie pas et ne s'efface pas."""


class JournalQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise JournalImmuable("Le journal ne peut pas être modifié.")

    def delete(self):
        raise JournalImmuable("Le journal ne peut pas être effacé.")

    def purger_avant(self, limite) -> int:
        """SEULE exception à l'immuabilité : la durée de conservation du dossier APDP (5 ans),
        appliquée chaque jour par apps/securite/conservation.py. Rien d'autre ne l'appelle."""
        nombre, _ = models.QuerySet.delete(self.filter(date__lt=limite))
        return nombre


class EntreeJournal(models.Model):
    date = models.DateTimeField("date", auto_now_add=True, db_index=True)
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,  # un compte cité au journal ne se supprime pas
        related_name="+",
        verbose_name="auteur",
    )
    auteur_identifiant = models.CharField("identifiant de l'auteur", max_length=150, blank=True)
    action = models.CharField("action", max_length=60, db_index=True)
    unite = models.CharField("unité", max_length=40, blank=True)
    details = models.JSONField("détails", default=dict, blank=True)

    objects = JournalQuerySet.as_manager()

    class Meta:
        verbose_name = "entrée du journal"
        verbose_name_plural = "journal"
        ordering = ["-date"]
        base_manager_name = "objects"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise JournalImmuable("Le journal ne peut pas être modifié.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise JournalImmuable("Le journal ne peut pas être effacé.")

    @property
    def libelle(self) -> str:
        return LIBELLES.get(self.action, self.action)

    def __str__(self) -> str:
        return f"{self.date:%d/%m/%Y %H:%M} — {self.action}"
