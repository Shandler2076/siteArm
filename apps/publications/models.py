"""Publications du Bureau National de Commandement (décision du 15/12/2026).

- Photos du diaporama de la page d'accueil, avec l'accord attesté des personnes photographiées.
- Informations (actualités) affichées tout en bas de la page d'accueil, visibles de tous.

Écriture : `apps/publications/services.py` seulement. Les fichiers sont dans le stockage privé
et servis par les vues de ce module (seulement ce qui est publié et visible).
"""

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.membres.stockage import stockage_prive


class PhotoAccueil(models.Model):
    fichier = models.ImageField("photo", storage=stockage_prive, upload_to="accueil/", blank=True)
    # Les quatre photos d'origine du site (dossier static/img/photos/) : reprises telles quelles.
    fichier_statique = models.CharField("photo du site", max_length=200, blank=True)
    legende = models.CharField("légende", max_length=200)
    credit = models.CharField("crédit photo", max_length=120, blank=True)
    accord_atteste = models.BooleanField("accord des personnes photographiées", default=False)
    ordre = models.PositiveIntegerField("ordre", default=100)
    visible = models.BooleanField("visible sur l'accueil", default=True)
    publiee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="publiée par",
    )
    date_publication = models.DateTimeField("publiée le", default=timezone.now)

    class Meta:
        verbose_name = "photo de l'accueil"
        verbose_name_plural = "photos de l'accueil"
        ordering = ["ordre", "pk"]

    def __str__(self) -> str:
        return self.legende


class Information(models.Model):
    titre = models.CharField("titre", max_length=200)
    # Mise en forme du courrier : **gras**, *italique*, __souligné__ ; une ligne vide = paragraphe.
    texte = models.TextField("texte")
    image = models.ImageField(
        "image", storage=stockage_prive, upload_to="informations/", blank=True
    )
    document = models.FileField(
        "document PDF", storage=stockage_prive, upload_to="informations/", blank=True
    )
    epinglee = models.BooleanField("épinglée en tête", default=False)
    visible = models.BooleanField("visible", default=True)
    date_publication = models.DateTimeField("publiée le", default=timezone.now)
    date_fin = models.DateField("visible jusqu'au", null=True, blank=True)
    publiee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="publiée par",
    )
    modifiee_le = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "information"
        verbose_name_plural = "informations"
        ordering = ["-epinglee", "-date_publication", "-pk"]

    def __str__(self) -> str:
        return self.titre

    @property
    def resume(self) -> str:
        """Le texte sans les marques de mise en forme (pour l'aperçu sur l'accueil)."""
        import re

        return re.sub(r"\*\*\*|\*\*|\*|__", "", self.texte)
