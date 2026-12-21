"""Fonctions des bureaux (règlement intérieur) et mandats des membres."""

import datetime

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.bureaux.memo import OubliMandatsQuerySet
from apps.membres.models import Membre
from apps.organisation.models import Circuit, Paroisse, Region


class Niveau(models.TextChoices):
    PAROISSE = "paroisse", "Unité paroissiale"
    CIRCUIT = "circuit", "Section de Circuit"
    REGION = "region", "Bureau Régional de Coordination"
    NATIONAL = "national", "Bureau National de Commandement"


UNITES = ("paroisse", "circuit", "region")


class Fonction(models.Model):
    nom = models.CharField("nom", max_length=150)
    niveau = models.CharField("niveau", max_length=10, choices=Niveau.choices)
    droit_gerer = models.BooleanField("gestion des membres", default=False)
    # Au Bureau National de Commandement, des cases séparées (décision du 19/11/2026).
    droit_evenements = models.BooleanField("événements nationaux", default=False)
    droit_grades = models.BooleanField("grades", default=False)
    droit_journal = models.BooleanField("journal", default=False)
    # 15/12/2026 : photos de l'accueil et informations publiques (Président et Secrétaire
    # national d'office ; d'autres fonctions nationales par cette case).
    droit_publications = models.BooleanField("publications", default=False)
    duree_mandat_annees = models.PositiveSmallIntegerField("durée du mandat (années)", default=2)
    membre_du_bureau = models.BooleanField("membre du bureau", default=True)
    ordre = models.PositiveSmallIntegerField("ordre", default=0)

    objects = OubliMandatsQuerySet.as_manager()  # N4 : changements en masse

    class Meta:
        verbose_name = "fonction"
        verbose_name_plural = "fonctions"
        ordering = ["niveau", "ordre"]
        constraints = [
            models.UniqueConstraint(fields=["niveau", "nom"], name="fonction_unique_par_niveau")
        ]

    def __str__(self) -> str:
        return self.nom


def _ajouter_annees(jour: datetime.date, annees: int) -> datetime.date:
    try:
        return jour.replace(year=jour.year + annees)
    except ValueError:  # 29 février
        return jour.replace(year=jour.year + annees, day=28)


class MandatQuerySet(OubliMandatsQuerySet):
    def en_cours(self, jour: datetime.date | None = None):
        j = jour or timezone.localdate()
        return self.filter(date_debut__lte=j).filter(Q(date_fin__isnull=True) | Q(date_fin__gt=j))


class Mandat(models.Model):
    membre = models.ForeignKey(Membre, on_delete=models.PROTECT, related_name="mandats")
    fonction = models.ForeignKey(Fonction, on_delete=models.PROTECT, related_name="mandats")
    paroisse = models.ForeignKey(
        Paroisse, null=True, blank=True, on_delete=models.PROTECT, related_name="mandats"
    )
    circuit = models.ForeignKey(
        Circuit, null=True, blank=True, on_delete=models.PROTECT, related_name="mandats"
    )
    region = models.ForeignKey(
        Region,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="mandats",
        verbose_name="région",
    )
    date_debut = models.DateField("date de début")
    date_fin_prevue = models.DateField("date de fin prévue", blank=True)
    date_fin = models.DateField("date de fin", null=True, blank=True)
    alerte_echeance_le = models.DateField("alerte d'échéance envoyée le", null=True, blank=True)
    alerte_echu_le = models.DateField("alerte de mandat échu envoyée le", null=True, blank=True)
    installe_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="installé par",
    )

    objects = MandatQuerySet.as_manager()

    class Meta:
        verbose_name = "mandat"
        verbose_name_plural = "mandats"
        ordering = ["-date_debut"]

    def __str__(self) -> str:
        unite = self.unite
        return f"{self.fonction} — {unite or 'national'} — {self.membre.nom_complet}"

    @property
    def unite(self):
        return getattr(self, self.fonction.niveau, None) if self.fonction.niveau in UNITES else None

    def clean(self):
        if not self.fonction_id:
            return
        niveau = self.fonction.niveau
        renseignees = {u for u in UNITES if getattr(self, f"{u}_id")}
        attendu = {niveau} if niveau in UNITES else set()
        if renseignees != attendu:
            raise ValidationError("L'unité ne correspond pas au niveau de la fonction.")
        if self.date_fin and self.date_debut and self.date_fin <= self.date_debut:
            raise ValidationError({"date_fin": "La date de fin doit suivre la date de début."})

    def save(self, *args, **kwargs):
        if not self.date_fin_prevue:
            self.date_fin_prevue = _ajouter_annees(
                self.date_debut, self.fonction.duree_mandat_annees
            )
        super().save(*args, **kwargs)

    def est_en_cours(self, jour: datetime.date | None = None) -> bool:
        j = jour or timezone.localdate()
        return self.date_debut <= j and (self.date_fin is None or self.date_fin > j)


class AlerteBureau(models.Model):
    """Alerte d'échéance déjà envoyée pour un bureau (décision du 19/11/2026 : une alerte par
    bureau, à 30, 14 et 7 jours, puis à l'échéance ; jamais une par personne)."""

    unite_cle = models.CharField("bureau", max_length=30)
    date_fin = models.DateField("fin du mandat")
    palier = models.PositiveSmallIntegerField("jours avant la fin (0 : échu)")
    envoyee_le = models.DateField("envoyée le")

    class Meta:
        verbose_name = "alerte d'échéance d'un bureau"
        constraints = [
            models.UniqueConstraint(
                fields=["unite_cle", "date_fin", "palier"], name="une_alerte_par_palier"
            )
        ]


class DemandeValidation(models.Model):
    """« Deux clés » (décision du 19/11/2026) : ce que prépare le Secrétaire national (bureaux,
    droits, sanctions) attend la validation du Président (ou du Vice-président si le poste est
    vacant ou sans réponse depuis 7 jours, ou d'un délégué du Président)."""

    class Etat(models.TextChoices):
        ATTENTE = "attente", "En attente de validation"
        VALIDEE = "validee", "Validée et appliquée"
        REFUSEE = "refusee", "Refusée"
        ANNULEE = "annulee", "Annulée par son auteur"
        EXPIREE = "expiree", "Expirée (30 jours sans réponse)"
        ECHEC = "echec", "Validée mais impossible à appliquer"

    action = models.CharField("action", max_length=20)
    resume = models.CharField("résumé", max_length=400)
    donnees = models.JSONField("données", default=dict)
    preparee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name="préparée par",
    )
    date = models.DateTimeField("préparée le", auto_now_add=True)
    etat = models.CharField("état", max_length=10, choices=Etat.choices, default=Etat.ATTENTE)
    decidee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name="décidée par",
    )
    qualite = models.CharField("en qualité de", max_length=120, blank=True)
    date_decision = models.DateTimeField("décidée le", null=True, blank=True)
    motif = models.CharField("motif du refus ou de l'échec", max_length=400, blank=True)

    class Meta:
        verbose_name = "demande de validation"
        verbose_name_plural = "demandes de validation"
        ordering = ["-date"]

    def __str__(self) -> str:
        return f"{self.resume} ({self.get_etat_display()})"


class Delegation(models.Model):
    """Le Président délègue une validation précise, à une personne, pour une durée limitée."""

    class Objet(models.TextChoices):
        DEUX_CLES = "deux_cles", "Valider les actions préparées (bureaux, droits, sanctions)"
        REVERSEMENTS = "reversements", "Valider les reversements mensuels"

    delegant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name="délégant",
    )
    delegataire = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="delegations_recues",
        verbose_name="délégataire",
    )
    objet = models.CharField("objet", max_length=20, choices=Objet.choices)
    debut = models.DateTimeField("début", auto_now_add=True)
    fin = models.DateTimeField("fin")
    retiree_le = models.DateTimeField("retirée le", null=True, blank=True)

    class Meta:
        verbose_name = "délégation"
        verbose_name_plural = "délégations"
        ordering = ["-debut"]

    def __str__(self) -> str:
        return f"{self.get_objet_display()} → {self.delegataire}"

    def active(self, maintenant=None) -> bool:
        maintenant = maintenant or timezone.now()
        return self.retiree_le is None and self.debut <= maintenant < self.fin
