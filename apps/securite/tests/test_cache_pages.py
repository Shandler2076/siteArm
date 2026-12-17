"""Diagnostic du 17/12/2026, S3 : sur un ordinateur partagé (cybercafé), rien d'un membre ne
doit se réafficher après la déconnexion."""

# ruff: noqa: F811
import pytest
from django.test import Client

from apps.bureaux.tests.conftest import (  # noqa: F401
    compte_technique,
    donner_mandat,
    monde,
    nouveau_membre,
    territoire,
)


@pytest.fixture(autouse=True)
def _simple(settings):
    settings.DOUBLE_VERIFICATION_BN = False


def _client(membre):
    c = Client()
    c.force_login(membre.compte)
    return c


def test_deconnexion_efface_le_cache_du_navigateur(monde):
    r = _client(monde["m1"]).post("/deconnexion/")
    assert r["Clear-Site-Data"] == '"cache"'


def test_pages_connectees_revalidees(monde):
    r = _client(monde["m1"]).get("/")
    assert r.status_code == 200
    assert "private" in r["Cache-Control"] and "no-cache" in r["Cache-Control"]


@pytest.mark.parametrize(
    "qui,adresse",
    [
        ("sec_p1", "/bureau/verifier/"),
        ("m1", "/membres/ma-fiche/"),
        ("m1", "/membres/mon-profil/"),
    ],
)
def test_pages_sensibles_jamais_gardees(monde, qui, adresse):
    r = _client(monde[qui]).get(adresse)
    assert r.status_code == 200, adresse
    assert "no-store" in r["Cache-Control"]


def test_fiche_d_un_membre_dans_un_bureau(monde):
    c = _client(monde["sec_p1"])
    r = c.get(f"/bureau/paroisse-{monde['P1'].pk}/membres/{monde['m1'].matricule}/")
    assert r.status_code == 200 and "no-store" in r["Cache-Control"]


def test_pages_publiques_sans_changement():
    r = Client().get("/aide/")
    assert "no-store" not in r.get("Cache-Control", "")
