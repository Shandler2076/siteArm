"""Durées de conservation du dossier APDP (§ durées), appliquées chaque jour (18/12/2026).

- Coordonnées et personne à contacter : effacées N ans (5) après la perte de la qualité de
  membre (décès, démission, exclusion). La fiche d'archives reste : identité, matricule, parcours,
  fonctions. Un membre réhabilité (statut redevenu actif) n'est pas concerné.
- Lots Excel : fichiers et valeurs lues ligne par ligne effacés N jours (365) après la
  validation (le lien ligne → membre créé reste) ; brouillon jamais validé effacé N jours après
  son dépôt.
- Journal et demandes « deux clés » décidées : effacés après N ans (5).
- Photos d'identité (19/12/2026) : fichier d'une photo refusée effacé 30 jours après le refus,
  d'une photo remplacée 1 an après son remplacement (validation de la suivante). La trace de la
  décision reste (état, date, auteur).
Seul point d'écriture de ces effacements ; trace au journal (nombres seulement, aucun nom).
"""

import datetime

from django.conf import settings
from django.db import models, transaction
from django.db.models import OuterRef, Subquery
from django.utils import timezone

CHAMPS_COORDONNEES = (
    "telephone",
    "whatsapp",
    "email",
    "email_confirme",
    "quartier",
    "ville",
    "urgence_nom",
    "urgence_telephone",
)


def _ans_avant(jour: datetime.date, ans: int) -> datetime.date:
    try:
        return jour.replace(year=jour.year - ans)
    except ValueError:  # 29 février
        return jour.replace(year=jour.year - ans, day=28)


def effacer_coordonnees(aujourdhui: datetime.date | None = None) -> int:
    from apps.membres.models import Membre
    from apps.mouvements.models import HistoriqueMembre, TypeHistorique
    from apps.mouvements.statuts import STATUTS_SORTIE

    aujourdhui = aujourdhui or timezone.localdate()
    limite = _ans_avant(aujourdhui, settings.CONSERVATION_COORDONNEES_ANS)
    derniere_sortie = (
        HistoriqueMembre.objects.filter(
            membre=OuterRef("pk"), type=TypeHistorique.STATUT, nouveau=OuterRef("statut")
        )
        .order_by("-date_effet", "-pk")
        .values("date_effet")[:1]
    )
    cibles = (
        Membre.objects.filter(statut__in=STATUTS_SORTIE)
        .annotate(sortie=Subquery(derniere_sortie))
        .filter(sortie__lte=limite)
    )
    deja_vides = {f"{c}": "" for c in CHAMPS_COORDONNEES}
    cibles = cibles.exclude(**deja_vides)
    pks = list(cibles.values_list("pk", flat=True))
    if pks:
        Membre.objects.filter(pk__in=pks).update(**dict.fromkeys(CHAMPS_COORDONNEES, ""))
    return len(pks)


def _chemins_du_lot(lot) -> set[str]:
    chemins = {f.get("chemin") for f in lot.fichiers if f.get("chemin")}
    if lot.fichier:
        chemins.add(lot.fichier.name)
    return chemins


def effacer_fichiers_lots(maintenant: datetime.datetime | None = None) -> int:
    """Lots validés depuis plus d'un an : fichiers et valeurs lues effacés. Nombre de lots."""
    from apps.lots.models import EtatLot, LigneLot, Lot
    from apps.membres.stockage import stockage_prive

    maintenant = maintenant or timezone.now()
    limite = maintenant - datetime.timedelta(days=settings.CONSERVATION_LOTS_JOURS)
    nombre = 0
    for lot in Lot.objects.filter(etat=EtatLot.VALIDE, date_validation__lte=limite):
        chemins = _chemins_du_lot(lot)
        lignes = LigneLot.objects.filter(lot=lot).exclude(
            brutes={}, donnees={}, erreurs=[], doublons=[]
        )
        if not chemins and not lignes.exists():
            continue
        for chemin in chemins:
            stockage_prive.delete(chemin)
        if chemins:
            lot.fichiers = [{**f, "chemin": ""} for f in lot.fichiers]
            lot.fichier = ""
            lot.save(update_fields=["fichier", "fichiers"])
        lignes.update(brutes={}, donnees={}, erreurs=[], doublons=[])
        nombre += 1
    return nombre


def effacer_brouillons_abandonnes(maintenant: datetime.datetime | None = None) -> int:
    """Lot jamais validé, déposé depuis plus d'un an : effacé avec ses lignes et fichiers."""
    from apps.lots.models import EtatLot, Lot
    from apps.membres.stockage import stockage_prive

    maintenant = maintenant or timezone.now()
    limite = maintenant - datetime.timedelta(days=settings.CONSERVATION_LOTS_JOURS)
    nombre = 0
    for lot in Lot.objects.filter(etat=EtatLot.BROUILLON, date_creation__lte=limite):
        for chemin in _chemins_du_lot(lot):
            stockage_prive.delete(chemin)
        lot.delete()
        nombre += 1
    return nombre


def effacer_demandes_deux_cles(maintenant: datetime.datetime | None = None) -> int:
    """Demandes « deux clés » décidées depuis plus de N ans (comme le journal)."""
    from apps.bureaux.models import DemandeValidation

    maintenant = maintenant or timezone.now()
    jour = _ans_avant(maintenant.date(), settings.CONSERVATION_JOURNAL_ANS)
    limite = maintenant.replace(year=jour.year, day=jour.day)
    nombre, _ = (
        DemandeValidation.objects.exclude(etat=DemandeValidation.Etat.ATTENTE)
        .filter(date__lt=limite)
        .filter(models.Q(date_decision__isnull=True) | models.Q(date_decision__lt=limite))
        .delete()
    )
    return nombre


def effacer_anciennes_photos(maintenant: datetime.datetime | None = None) -> int:
    """Fichiers (photo + miniature) des photos refusées ou remplacées trop anciennes."""
    from apps.membres.models import EtatPhoto, PhotoIdentite
    from apps.membres.stockage import stockage_prive

    maintenant = maintenant or timezone.now()
    limite_refus = maintenant - datetime.timedelta(days=settings.CONSERVATION_PHOTOS_REFUSEES_JOURS)
    limite_remplacement = maintenant - datetime.timedelta(
        days=settings.CONSERVATION_PHOTOS_REMPLACEES_JOURS
    )
    # Date du remplacement = validation de la photo suivante du même membre.
    remplacee_le = (
        PhotoIdentite.objects.filter(
            membre=OuterRef("membre"),
            etat__in=[EtatPhoto.ACCEPTEE, EtatPhoto.REMPLACEE],
            date_decision__gt=OuterRef("date_decision"),
        )
        .order_by("date_decision")
        .values("date_decision")[:1]
    )
    refusees = PhotoIdentite.objects.filter(etat=EtatPhoto.REFUSEE, date_decision__lte=limite_refus)
    remplacees = (
        PhotoIdentite.objects.filter(etat=EtatPhoto.REMPLACEE)
        .annotate(remplacee_le=Subquery(remplacee_le))
        .filter(remplacee_le__lte=limite_remplacement)
    )
    nombre = 0
    for photo in [*refusees.exclude(fichier=""), *remplacees.exclude(fichier="")]:
        for champ in (photo.fichier, photo.miniature):
            if champ:
                stockage_prive.delete(champ.name)
        PhotoIdentite.objects.filter(pk=photo.pk).update(fichier="", miniature="")
        nombre += 1
    return nombre


def purger_journal(maintenant: datetime.datetime | None = None) -> int:
    from apps.journal.models import EntreeJournal

    maintenant = maintenant or timezone.now()
    limite = maintenant.replace(
        year=_ans_avant(maintenant.date(), settings.CONSERVATION_JOURNAL_ANS).year,
        day=_ans_avant(maintenant.date(), settings.CONSERVATION_JOURNAL_ANS).day,
    )
    return EntreeJournal.objects.purger_avant(limite)


@transaction.atomic
def appliquer() -> dict:
    from apps.journal.models import CONSERVATION_APPLIQUEE
    from apps.journal.services import journaliser

    resultat = {
        "coordonnees": effacer_coordonnees(),
        "lots": effacer_fichiers_lots(),
        "brouillons": effacer_brouillons_abandonnes(),
        "demandes": effacer_demandes_deux_cles(),
        "photos": effacer_anciennes_photos(),
        "journal": purger_journal(),
    }
    if any(resultat.values()):
        journaliser(None, CONSERVATION_APPLIQUEE, **resultat)
    return resultat
