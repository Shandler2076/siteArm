# ruff: noqa: F811 — fixtures importées de apps/bureaux/tests/conftest.py
import datetime

import pytest

from apps.bureaux.tests.conftest import (  # noqa: F401
    client_technique,
    compte_technique,
    donner_mandat,
    monde,
    nouveau_membre,
    territoire,
)

# Date figée (15/12/2026) : on ne paie pas d'avance les mois de l'année suivante, si bien
# qu'en décembre il ne reste qu'un mois payable. Sans date fixe, ces tests échouaient chaque
# mois de décembre. Mi-juin laisse plusieurs mois payables et 40 jours de marge dans l'année.
AUJOURD_HUI = datetime.datetime(2026, 6, 15, 10, 0, tzinfo=datetime.UTC)


@pytest.fixture(autouse=True)
def date_figee(monkeypatch):
    from django.utils import timezone

    # timezone.localdate() et localtime() passent par timezone.now() : tout reste cohérent.
    monkeypatch.setattr(timezone, "now", lambda: AUJOURD_HUI)
    return AUJOURD_HUI


@pytest.fixture
def ouvert(db):
    """Cotisations ouvertes depuis le mois en cours (100 F par mois, 30/20/20/30)."""
    from django.utils import timezone

    from apps.cotisations.models import ParametresCotisations

    p = ParametresCotisations.courant()
    p.mois_depart = timezone.localdate().replace(day=1)
    p.save()
    return p


@pytest.fixture
def tresoriers(monde, nouveau_membre, donner_mandat):
    """Trésorier de P1 (déjà dans `monde`), Trésorier national, Président."""
    d = datetime.date(2025, 1, 1)
    tn = nouveau_membre(monde["P2"], "TresNat")
    donner_mandat(tn, "Trésorier national", debut=d)
    pres = nouveau_membre(monde["P3"], "Pres")
    donner_mandat(pres, "Président", debut=d)
    return dict(monde, tresorier_national=tn, president=pres)
