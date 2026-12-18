"""Durées de conservation du dossier APDP (§ durées), appliquées chaque jour (18/12/2026).

- Coordonnées et personne à contacter : effacées N ans (5) après la perte de la qualité de
  membre (décès, démission, exclusion). La fiche d'archives reste : identité, matricule, parcours,
  fonctions. Un membre réhabilité (statut redevenu actif) n'est pas concerné.
- Fichiers Excel des lots : effacés N jours (365) après la validation du lot.
- Journal : entrées de plus de N ans (5) effacées.
Seul point d'écriture de ces effacements ; trace au journal (nombres seulement, aucun nom).
"""

import datetime

from django.conf import settings
from django.db import transaction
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


def effacer_fichiers_lots(maintenant: datetime.datetime | None = None) -> int:
    from apps.lots.models import EtatLot, Lot
    from apps.membres.stockage import stockage_prive

    maintenant = maintenant or timezone.now()
    limite = maintenant - datetime.timedelta(days=settings.CONSERVATION_LOTS_JOURS)
    nombre = 0
    for lot in Lot.objects.filter(etat=EtatLot.VALIDE, date_validation__lte=limite):
        chemins = {f.get("chemin") for f in lot.fichiers if f.get("chemin")}
        if lot.fichier:
            chemins.add(lot.fichier.name)
        if not chemins:
            continue
        for chemin in chemins:
            stockage_prive.delete(chemin)
        lot.fichiers = [{**f, "chemin": ""} for f in lot.fichiers]
        lot.fichier = ""
        lot.save(update_fields=["fichier", "fichiers"])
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
        "journal": purger_journal(),
    }
    if any(resultat.values()):
        journaliser(None, CONSERVATION_APPLIQUEE, **resultat)
    return resultat
