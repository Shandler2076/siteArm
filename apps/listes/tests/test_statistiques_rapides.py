"""N3 (diagnostic du 17/12/2026) : page Statistiques plus rapide, chiffres inchangés.

Les trois chiffres « Cotisations » partagent la même base : la situation de chaque membre n'est
calculée qu'une fois par page ; le tarif d'un mois n'est cherché qu'une fois par calcul."""

from datetime import date

import pytest

from apps.bureaux.models import Niveau
from apps.bureaux.perimetre import Unite
from apps.cotisations import models as modeles_cotisations
from apps.cotisations import regles
from apps.listes.statistiques import calculer_statistiques

J = date(2026, 11, 10)


@pytest.mark.django_db
def test_situations_calculees_une_seule_fois_par_page(monde, monkeypatch):
    appels = []
    original = regles.situations

    def compte(qs, mois):
        appels.append(1)
        return original(qs, mois)

    monkeypatch.setattr(regles, "situations", compte)
    sections = {s.titre: s for s in calculer_statistiques(Unite(Niveau.NATIONAL, None), [], J)}
    assert len(sections["Cotisations"].cellules) == 3
    assert len(appels) == 1


@pytest.mark.django_db
def test_tarif_cherche_une_fois_par_mois(monde, monkeypatch):
    from apps.cotisations.models import ParametresCotisations
    from apps.membres.models import Membre

    p = ParametresCotisations.courant()
    p.mois_depart = date(2024, 1, 1)
    p.save()
    appels = []
    original = modeles_cotisations.tarif_parmi

    def compte(liste, mois):
        appels.append(mois)
        return original(liste, mois)

    monkeypatch.setattr(regles, "tarif_parmi", compte)
    sits = regles.situations(Membre.objects.all(), J)
    assert len(sits) > 1 and any(s.retard for s in sits.values())
    assert len(appels) == len(set(appels))  # un seul appel par mois, quel que soit le nombre
