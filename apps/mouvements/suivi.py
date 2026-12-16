"""Suivi des demandes étape par étape (16/12/2026, inspiré de service-public.bj).

Lecture seule : décrit où en est une mutation ou un signalement, pour la frise affichée au
bureau (page de la demande) et au membre (« Mes demandes »). Le membre ne voit que les étapes et
leurs dates, jamais le contenu des avis.

États d'une étape : « faite », « en_cours », « a_venir », « sautee » (avis non donné avant la
décision), « refusee », « annulee ».
"""

from dataclasses import dataclass
from datetime import datetime

from apps.mouvements.models import EtatDemande, Mutation, Signalement

DECISION = "Décision du Bureau National de Commandement"
LIBELLES_ETATS = {
    "faite": "Fait",
    "en_cours": "En cours",
    "a_venir": "À venir",
    "sautee": "Non donné (décision prise avant)",
    "refusee": "Refusée",
    "annulee": "Annulée",
}


@dataclass(frozen=True)
class Etape:
    libelle: str
    etat: str
    date: datetime | None = None
    resultat: str = ""

    @property
    def libelle_etat(self) -> str:
        return LIBELLES_ETATS[self.etat]


def _decision(etat: str, date, attend_decision: bool) -> Etape:
    if etat == EtatDemande.VALIDEE:
        return Etape(DECISION, "faite", date, "Validée")
    if etat == EtatDemande.REFUSEE:
        return Etape(DECISION, "refusee", date, "Refusée")
    if etat == EtatDemande.ANNULEE:
        return Etape(DECISION, "annulee", date, "Annulée")
    return Etape(DECISION, "en_cours" if attend_decision else "a_venir")


def etapes_mutation(mutation: Mutation) -> list[Etape]:
    avis = {a.niveau: a for a in mutation.avis.all()}
    decidee = mutation.etat not in (EtatDemande.AVIS, EtatDemande.BN)
    etapes = [Etape("Demande déposée", "faite", mutation.date_demande)]
    for niveau, libelle in (
        ("circuit", "Avis du circuit de départ"),
        ("region", "Avis de la région de départ"),
    ):
        if niveau in avis:
            etapes.append(Etape(libelle, "faite", avis[niveau].date))
        else:
            etapes.append(Etape(libelle, "sautee" if decidee else "en_cours"))
    etapes.append(_decision(mutation.etat, mutation.date_decision, mutation.etat == EtatDemande.BN))
    return etapes


def etapes_signalement(signalement: Signalement) -> list[Etape]:
    return [
        Etape("Signalement transmis", "faite", signalement.date_demande),
        _decision(signalement.etat, signalement.date_decision, True),
    ]
