"""Qualité des fiches (diagnostic du 17/12/2026, D1) : ce qui manque aux fiches des membres
ACTIFS. Un seul filtre par manque, utilisé à la fois pour compter (page « Santé du site ») et
pour lister (liste des membres d'un bureau) : chaque chiffre = nombre de lignes de la liste
qu'il ouvre (règle des statistiques)."""

from django.db.models import Count, Q, QuerySet
from django.db.models.functions import Upper

from apps.membres.models import EtatPhoto, Membre, Statut

MANQUES = {
    "photo": "sans photo validée",
    "naissance": "sans date de naissance",
    "telephone": "sans téléphone",
    "affectation": "sans paroisse actuelle",
}


def filtrer_manque(qs: QuerySet[Membre], manque: str) -> QuerySet[Membre]:
    qs = qs.filter(statut=Statut.ACTIF)
    if manque == "photo":
        return qs.exclude(photos__etat=EtatPhoto.ACCEPTEE)
    if manque == "naissance":
        return qs.filter(date_naissance__isnull=True)
    if manque == "telephone":
        return qs.filter(Q(telephone="") | Q(telephone__isnull=True))
    if manque == "affectation":
        return qs.exclude(affectations__date_fin__isnull=True)
    raise ValueError(manque)


def doublons_probables(qs: QuerySet[Membre]) -> list[list[Membre]]:
    """Membres de même NOM, mêmes prénoms et même date de naissance (date connue)."""
    groupes = (
        qs.exclude(date_naissance__isnull=True)
        .annotate(n=Upper("nom"), p=Upper("prenoms"))
        .values("n", "p", "date_naissance")
        .annotate(nb=Count("pk"))
        .filter(nb__gt=1)
        .order_by("n", "p")
    )
    resultat = []
    for g in groupes[:50]:
        resultat.append(
            list(
                qs.annotate(n=Upper("nom"), p=Upper("prenoms"))
                .filter(n=g["n"], p=g["p"], date_naissance=g["date_naissance"])
                .order_by("matricule")
            )
        )
    return resultat
