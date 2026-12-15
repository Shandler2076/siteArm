import datetime

import pytest
from django.utils import timezone

from apps.bureaux.tests.conftest import (  # noqa: F401
    client_technique,
    compte_technique,
    donner_mandat,
    monde,
    nouveau_membre,
    territoire,
)
from apps.lots.tests.conftest import classeur  # noqa: F401


@pytest.fixture
def evenement_avis(db, compte_technique, monde):  # noqa: F811
    from apps.evenements.services import creer_evenement

    return creer_evenement(
        nom="Rassemblement",
        debut=timezone.make_aware(datetime.datetime(2027, 1, 15, 8)),
        avec_sections=True,
        avec_avis_membres=True,
        nombre_membres_demandes=3,
        sessions=["Culte", "Parking"],
        par=compte_technique,
    )
