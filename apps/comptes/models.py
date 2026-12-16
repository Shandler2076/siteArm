import re

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models

from apps.comptes.managers import CompteManager


def normaliser_identifiant(valeur: str) -> str:
    """Identifiant sans espaces autour et en majuscules (ex. 2015-01AS-0157).

    Saisie simplifiée (16/12/2026) : un matricule tapé sans tirets ni « AS »
    (« 2015010157 », « 2015 01 0157 ») est remis au format AAAA-RRAS-NNNN."""
    valeur = valeur.strip().upper()
    m = re.fullmatch(r"(\d{4})[\s-]*(\d{2})[\s-]*(?:AS)?[\s-]*(\d{4})", valeur)
    return f"{m[1]}-{m[2]}AS-{m[3]}" if m else valeur


class Compte(AbstractBaseUser, PermissionsMixin):
    identifiant = models.CharField("identifiant", max_length=20, unique=True)
    nom_affiche = models.CharField("nom affiché", max_length=150, blank=True)
    doit_changer_mot_de_passe = models.BooleanField("doit changer son mot de passe", default=True)
    is_active = models.BooleanField("actif", default=True)
    is_staff = models.BooleanField("accès à la gestion", default=False)
    date_creation = models.DateTimeField("date de création", auto_now_add=True)

    objects = CompteManager()

    USERNAME_FIELD = "identifiant"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "compte"
        verbose_name_plural = "comptes"

    def __str__(self) -> str:
        return self.nom_affiche or self.identifiant

    def save(self, *args, **kwargs):
        self.identifiant = normaliser_identifiant(self.identifiant or "")
        super().save(*args, **kwargs)
