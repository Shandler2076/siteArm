"""Événements nationaux, sections, convocations et présences (cahier des charges § 17).

Le modèle `Session` porte les **sections** d'un événement (décision du 13/11/2026 : le mot
affiché est « section »).

Seul `apps/evenements/services.py` écrit dans ces tables. Rien ne s'efface.
"""

import datetime
import secrets

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import models
from django.db.models import Q

from apps.securite.codes import nouveau_code


def _compte(nom):
    return models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=nom,
    )


# Bureau d'organisation de chaque événement (décision du 20/11/2026) : postes proposés d'office,
# tous facultatifs ; d'autres postes peuvent être créés pour un événement précis.
POSTES_BUREAU_PAR_DEFAUT = (
    "Président",
    "Vice-président",
    "Secrétaire",
    "Secrétaire adjoint",
    "Organisateur",
    "Organisateur adjoint",
)


def postes_par_defaut() -> list:
    return list(POSTES_BUREAU_PAR_DEFAUT)


class EtatEvenement(models.TextChoices):
    PREVU = "prevu", "Prévu"
    ANNULE = "annule", "Annulé"


class Evenement(models.Model):
    nom = models.CharField("dénomination", max_length=200)
    debut = models.DateTimeField("début")
    fin = models.DateTimeField("fin", null=True, blank=True)
    lieu = models.CharField("lieu", max_length=200, blank=True)
    description = models.TextField("description", blank=True)
    avec_sections = models.BooleanField("organiser en sections", default=False)
    avec_avis_membres = models.BooleanField("recenser les membres disponibles", default=False)
    postes_bureau = models.JSONField("postes du bureau d'organisation", default=postes_par_defaut)
    avec_autorisation = models.BooleanField("générer une autorisation", default=False)
    validite_debut = models.DateTimeField("autorisation valable à partir du", null=True, blank=True)
    validite_heures = models.PositiveSmallIntegerField(
        "durée de validité de l'autorisation (heures)", default=24
    )
    etat = models.CharField(
        "état", max_length=10, choices=EtatEvenement.choices, default=EtatEvenement.PREVU
    )
    motif_annulation = models.CharField("motif de l'annulation", max_length=300, blank=True)
    cree_par = _compte("créé par")
    date_creation = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "événement"
        ordering = ["-debut"]

    def __str__(self) -> str:
        return f"{self.nom} ({self.debut:%d/%m/%Y})"

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Un événement ne se supprime pas : il s'annule.")

    @property
    def annule(self) -> bool:
        return self.etat == EtatEvenement.ANNULE

    @property
    def debut_validite(self) -> datetime.datetime:
        return self.validite_debut or self.debut

    @property
    def fin_validite(self) -> datetime.datetime:
        return self.debut_validite + datetime.timedelta(hours=self.validite_heures)


class Session(models.Model):
    """Section d'un événement (ex. « Section Mer », « Section Culte »), créée à la main."""

    evenement = models.ForeignKey(Evenement, on_delete=models.PROTECT, related_name="sessions")
    nom = models.CharField("nom", max_length=120)
    ordre = models.PositiveSmallIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "section"
        ordering = ["ordre", "pk"]
        constraints = [models.UniqueConstraint(fields=["evenement", "nom"], name="session_unique")]

    def __str__(self) -> str:
        return self.nom


class Presence(models.TextChoices):
    NON_POINTE = "", "Non pointé"
    PRESENT = "present", "Présent"
    ABSENT = "absent", "Absent"
    EXCUSE = "excuse", "Excusé"


class Role(models.TextChoices):
    """La place de la personne dans l'événement (décisions du 13 et du 20/11/2026) : bureau
    d'organisation, supervision, section (chef ou membre travailleur), invitation d'honneur, ou
    participant (événement sans sections). Officiel et « autre » : anciennes convocations."""

    TRAVAILLEUR = "travailleur", "Membre travailleur"
    CHEF_SECTION = "chef_section", "Chef de section"
    SUPERVISEUR = "superviseur", "Superviseur"
    BUREAU_ORGANISATION = "bureau_organisation", "Bureau d'organisation"
    INVITE_HONNEUR = "invite_honneur", "Invité(e) d'honneur"
    PARTICIPANT = "participant", "Participant(e)"
    OFFICIEL = "officiel", "Officiel"
    AUTRE = "autre", "Autre (à préciser)"


# Qualité imprimée en grand sur l'autorisation (20/11/2026) : plus de « Est autorisé(e) à… »,
# le mot AUTORISÉ est déjà en filigrane.
QUALITES = {
    Role.TRAVAILLEUR: "MEMBRE TRAVAILLEUR",
    Role.CHEF_SECTION: "CHEF DE SECTION",
    Role.SUPERVISEUR: "SUPERVISEUR",
    Role.BUREAU_ORGANISATION: "BUREAU D'ORGANISATION",
    Role.INVITE_HONNEUR: "INVITÉ(E) D'HONNEUR",
    Role.PARTICIPANT: "PARTICIPANT(E)",
    Role.OFFICIEL: "OFFICIEL",
}


class Formule(models.TextChoices):
    TRAVAILLER = "travailler", "est autorisé(e) à travailler"
    PARTICIPER = "participer", "est autorisé(e) à participer"


def formule_par_defaut(role: str) -> str:
    return (
        Formule.TRAVAILLER if role in (Role.TRAVAILLEUR, Role.CHEF_SECTION) else Formule.PARTICIPER
    )


def nouveau_jeton() -> str:
    return secrets.token_urlsafe(24)  # 32 caractères, impossible à deviner


class Convocation(models.Model):
    evenement = models.ForeignKey(Evenement, on_delete=models.PROTECT, related_name="convocations")
    membre = models.ForeignKey(
        "membres.Membre", on_delete=models.PROTECT, related_name="convocations"
    )
    session = models.ForeignKey(
        Session,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="convocations",
        verbose_name="section",
    )
    role = models.CharField(
        "invité(e) en tant que", max_length=20, choices=Role.choices, default=Role.TRAVAILLEUR
    )
    role_autre = models.CharField("autre rôle (écrit à la main)", max_length=100, blank=True)
    formule = models.CharField(
        "formule de l'autorisation", max_length=12, choices=Formule.choices, blank=True
    )
    bureau_libelle = models.CharField("bureau représenté", max_length=200, blank=True)
    poste = models.CharField("poste au bureau d'organisation", max_length=100, blank=True)
    active = models.BooleanField("active", default=True)
    jeton = models.CharField("jeton de vérification", max_length=64, unique=True)
    code = models.CharField(
        "code de vérification",
        max_length=12,
        unique=True,
        null=True,
        blank=True,
        default=nouveau_code,
        editable=False,
    )
    presence = models.CharField(
        "présence", max_length=10, choices=Presence.choices, default="", blank=True
    )
    pointe_par = _compte("pointé par")
    date_pointage = models.DateTimeField("pointé le", null=True, blank=True)
    convoque_par = _compte("convoqué par")
    date_convocation = models.DateTimeField("convoqué le", auto_now_add=True)
    motif_retrait = models.CharField("motif du retrait", max_length=300, blank=True)

    class Meta:
        ordering = ["membre__nom", "membre__prenoms"]
        constraints = [
            models.UniqueConstraint(
                fields=["evenement", "membre"],
                condition=Q(active=True),
                name="une_convocation_active",
            )
        ]

    def __str__(self) -> str:
        return f"{self.membre} — {self.evenement}"

    def save(self, *args, **kwargs):
        if not self.jeton:
            self.jeton = nouveau_jeton()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Une convocation ne se supprime pas : elle se retire.")

    @property
    def formule_effective(self) -> str:
        return self.formule or formule_par_defaut(self.role)

    @property
    def texte_formule(self) -> str:
        """« Est autorisé(e) à travailler » ou « Est autorisé(e) à participer »."""
        return (
            Formule(self.formule_effective).label[0].upper()
            + Formule(self.formule_effective).label[1:]
        )

    @property
    def libelle_role(self) -> str:
        """« Superviseur », « Bureau d'organisation », ou le rôle écrit à la main."""
        if self.role == Role.AUTRE:
            return self.role_autre or "Autre"
        if self.role in (Role.BUREAU_ORGANISATION, "bureau"):  # « bureau » : avant le 13/11
            return "Bureau d'organisation" + (f" — {self.poste}" if self.poste else "")
        return self.get_role_display()

    @property
    def qualite_autorisation(self) -> str:
        """En grand dans le bandeau bleu de l'autorisation : « SUPERVISEUR »…"""
        if self.role == Role.AUTRE:
            return (self.role_autre or "Autre").upper()
        if self.role == "bureau":  # ancien rôle (avant le 13/11/2026)
            return QUALITES[Role.BUREAU_ORGANISATION]
        return QUALITES.get(self.role, self.get_role_display().upper())

    @property
    def precision_autorisation(self) -> str:
        """En petit sous la qualité : le poste au bureau, ou la section."""
        if self.role in (Role.BUREAU_ORGANISATION, "bureau"):
            return self.poste
        if self.session_id and self.role in (Role.TRAVAILLEUR, Role.CHEF_SECTION):
            return f"Section {self.session.nom}"
        return self.session.nom if self.session_id else ""

    @property
    def place(self) -> str:
        """Où la personne est placée : « Bureau d'organisation (Président) », « Culte (chef…) »."""
        if self.role in (Role.BUREAU_ORGANISATION, "bureau"):
            return "Bureau d'organisation" + (f" ({self.poste})" if self.poste else "")
        if self.role == Role.SUPERVISEUR:
            return "Supervision"
        if self.role == Role.INVITE_HONNEUR:
            return "Invitations d'honneur"
        if self.session_id:
            suffixe = " (chef de section)" if self.role == Role.CHEF_SECTION else ""
            return f"{self.session.nom}{suffixe}"
        return "Participants"

    @property
    def texte_role(self) -> str:
        """« Invité(e) en tant que superviseur — Section Mer », « … officiel »."""
        texte = f"Invité(e) en tant que {self.libelle_role[0].lower()}{self.libelle_role[1:]}"
        return f"{texte} — {self.session.nom}" if self.session_id else texte


class EtatAvis(models.TextChoices):
    OUVERT = "ouvert", "Avis en cours"
    CONSOLIDE = "consolide", "Liste consolidée"
    CLOS = "clos", "Liste définitive"


class EtatUniteAvis(models.TextChoices):
    ATTENTE = "attente", "En attente de quota"
    COLLECTE = "collecte", "Recensement en cours"
    SOUMISE = "soumise", "Transmise au niveau supérieur"
    CENTRALISEE = "centralisee", "Centralisée"
    RETOURNEE = "retournee", "À corriger"


class AvisEvenement(models.Model):
    """Recensement interne des membres disponibles pour un événement, séparé des convocations."""

    evenement = models.OneToOneField(
        Evenement, on_delete=models.PROTECT, related_name="avis_membres"
    )
    nombre_demande = models.PositiveIntegerField("nombre total demandé")
    etat = models.CharField(
        "état", max_length=12, choices=EtatAvis.choices, default=EtatAvis.OUVERT
    )
    cree_par = _compte("créé par")
    date_creation = models.DateTimeField("créé le", auto_now_add=True)
    date_cloture = models.DateTimeField("clôturé le", null=True, blank=True)
    # 15/12/2026 : on centralise sans attendre toutes les unités ; une unité en retard peut
    # encore envoyer jusqu'à cette date (vide : jusqu'à la consolidation par le BNC).
    date_limite = models.DateTimeField("date limite d'envoi des listes", null=True, blank=True)
    cloture_par = _compte("clôturé par")

    class Meta:
        verbose_name = "avis des membres"
        verbose_name_plural = "avis des membres"

    def __str__(self) -> str:
        return f"Avis des membres — {self.evenement}"

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Un avis enregistré ne se supprime pas.")


class UniteAvis(models.Model):
    """État de recensement et quota d'une région, d'un circuit ou d'une paroisse."""

    avis = models.ForeignKey(AvisEvenement, on_delete=models.PROTECT, related_name="unites")
    niveau = models.CharField(
        "niveau",
        max_length=10,
        choices=[
            ("region", "Bureau Régional de Coordination"),
            ("circuit", "Section de Circuit"),
            ("paroisse", "Unité paroissiale"),
        ],
    )
    region = models.ForeignKey(
        "organisation.Region",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    circuit = models.ForeignKey(
        "organisation.Circuit",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    paroisse = models.ForeignKey(
        "organisation.Paroisse",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    quota = models.PositiveIntegerField("nombre demandé", null=True, blank=True)
    etat = models.CharField(
        "état", max_length=12, choices=EtatUniteAvis.choices, default=EtatUniteAvis.ATTENTE
    )
    soumis_par = _compte("transmis par")
    date_soumission = models.DateTimeField("transmis le", null=True, blank=True)
    centralise_par = _compte("centralisé par")
    date_centralisation = models.DateTimeField("centralisé le", null=True, blank=True)
    motif_retour = models.CharField("motif du retour", max_length=400, blank=True)

    class Meta:
        verbose_name = "unité de recensement"
        verbose_name_plural = "unités de recensement"
        constraints = [
            models.UniqueConstraint(
                fields=["avis", "region"],
                condition=Q(region__isnull=False),
                name="avis_unique_region",
            ),
            models.UniqueConstraint(
                fields=["avis", "circuit"],
                condition=Q(circuit__isnull=False),
                name="avis_unique_circuit",
            ),
            models.UniqueConstraint(
                fields=["avis", "paroisse"],
                condition=Q(paroisse__isnull=False),
                name="avis_unique_paroisse",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        niveau="region",
                        region__isnull=False,
                        circuit__isnull=True,
                        paroisse__isnull=True,
                    )
                    | Q(
                        niveau="circuit",
                        region__isnull=True,
                        circuit__isnull=False,
                        paroisse__isnull=True,
                    )
                    | Q(
                        niveau="paroisse",
                        region__isnull=True,
                        circuit__isnull=True,
                        paroisse__isnull=False,
                    )
                ),
                name="avis_unite_niveau_coherent",
            ),
        ]

    @property
    def cle(self) -> str:
        objet = getattr(self, self.niveau)
        return f"{self.niveau}-{objet.pk}"

    @property
    def unite(self):
        from apps.bureaux.perimetre import Unite

        return Unite(self.niveau, getattr(self, self.niveau))

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Une étape de recensement ne se supprime pas.")


class CandidatureAvis(models.Model):
    """Membre proposé par son unité paroissiale, ou ajouté à la liste par le BNC."""

    avis = models.ForeignKey(AvisEvenement, on_delete=models.PROTECT, related_name="candidatures")
    membre = models.ForeignKey(
        "membres.Membre", on_delete=models.PROTECT, related_name="candidatures_avis"
    )
    paroisse = models.ForeignKey(
        "organisation.Paroisse",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    ajoutee_bn = models.BooleanField("ajoutée par le BNC", default=False)
    retenue_paroisse = models.BooleanField("retenue par l'unité paroissiale", default=True)
    cree_par = _compte("proposée par")
    date_creation = models.DateTimeField("proposée le", auto_now_add=True)

    class Meta:
        verbose_name = "membre proposé pour un événement"
        verbose_name_plural = "membres proposés pour un événement"
        constraints = [
            models.UniqueConstraint(fields=["avis", "membre"], name="avis_candidature_unique"),
            models.CheckConstraint(
                condition=(
                    Q(ajoutee_bn=True, paroisse__isnull=True)
                    | Q(ajoutee_bn=False, paroisse__isnull=False)
                ),
                name="avis_origine_candidature_coherente",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Une proposition enregistrée ne se supprime pas.")


class SelectionAvis(models.Model):
    """Décision conservée à chaque palier de centralisation."""

    class Niveau(models.TextChoices):
        CIRCUIT = "circuit", "Circuit"
        REGION = "region", "Région"
        NATIONAL = "national", "National"

    avis = models.ForeignKey(AvisEvenement, on_delete=models.PROTECT, related_name="selections")
    candidature = models.ForeignKey(
        CandidatureAvis, on_delete=models.PROTECT, related_name="decisions"
    )
    niveau = models.CharField("palier", max_length=10, choices=Niveau.choices)
    unite_cle = models.CharField("unité", max_length=30)
    retenue = models.BooleanField("retenue", default=True)
    modifie_par = _compte("modifiée par")
    date_modification = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "décision de centralisation"
        verbose_name_plural = "décisions de centralisation"
        constraints = [
            models.UniqueConstraint(
                fields=["avis", "candidature", "niveau", "unite_cle"],
                name="avis_selection_unique_par_palier",
            )
        ]

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Une décision de centralisation ne se supprime pas.")


class RegleSectionAvis(models.Model):
    """Critères d'affectation paramétrés pour une section d'un événement."""

    session = models.OneToOneField(Session, on_delete=models.PROTECT, related_name="regle_avis")
    age_minimum = models.PositiveSmallIntegerField("âge minimum", null=True, blank=True)
    age_maximum = models.PositiveSmallIntegerField("âge maximum", null=True, blank=True)
    sexes_autorises = models.JSONField("sexes autorisés", default=list, blank=True)
    grade_minimum = models.PositiveSmallIntegerField("grade minimum", null=True, blank=True)
    grade_maximum = models.PositiveSmallIntegerField("grade maximum", null=True, blank=True)

    class Meta:
        verbose_name = "critère d'éligibilité de section"
        verbose_name_plural = "critères d'éligibilité des sections"

    def clean(self):
        from apps.membres.models import Sexe

        erreurs = {}
        if (
            self.age_minimum is not None
            and self.age_maximum is not None
            and self.age_minimum > self.age_maximum
        ):
            erreurs["age_maximum"] = "L'âge maximum doit être supérieur ou égal à l'âge minimum."
        if (
            self.grade_minimum is not None
            and self.grade_maximum is not None
            and self.grade_minimum > self.grade_maximum
        ):
            erreurs["grade_maximum"] = "Le grade maximum doit être supérieur ou égal au minimum."
        if any(sexe not in Sexe.values for sexe in self.sexes_autorises):
            erreurs["sexes_autorises"] = "Choisissez un sexe autorisé valide."
        if erreurs:
            from django.core.exceptions import ValidationError

            raise ValidationError(erreurs)

    def est_eligible(self, membre, aujourdhui=None) -> bool:
        age = membre.age(aujourdhui)
        if (self.age_minimum is not None or self.age_maximum is not None) and age is None:
            return False
        if self.age_minimum is not None and age < self.age_minimum:
            return False
        if self.age_maximum is not None and age > self.age_maximum:
            return False
        if self.sexes_autorises and membre.sexe not in self.sexes_autorises:
            return False
        if self.grade_minimum is not None and membre.grade is None:
            return False
        if self.grade_maximum is not None and membre.grade is None:
            return False
        if self.grade_minimum is not None and membre.grade < self.grade_minimum:
            return False
        return not (self.grade_maximum is not None and membre.grade > self.grade_maximum)


class AffectationSectionAvis(models.Model):
    """Affectation modifiable jusqu'à la clôture, section nulle = liste d'attente."""

    avis = models.ForeignKey(AvisEvenement, on_delete=models.PROTECT, related_name="affectations")
    candidature = models.OneToOneField(
        CandidatureAvis, on_delete=models.PROTECT, related_name="affectation_section"
    )
    session = models.ForeignKey(
        Session,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="affectations_avis",
        verbose_name="section",
    )
    modifie_par = _compte("modifiée par")
    date_modification = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "répartition de membre"
        verbose_name_plural = "répartitions de membres"

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Une affectation enregistrée ne se supprime pas.")
