"""Fiches « Comment faire… » (16/12/2026, inspirées de service-public.bj).

Une fiche courte par démarche, toujours présentée de la même façon : pour qui, qui fait la
démarche, ce qu'il faut, les étapes, qui décide, le délai. Visibles de tous (sans connexion).
"""

from html import unescape

import pytest
from django.test import Client

from apps.comptes.aide import FICHES, fiche_par_slug


def _html(r):
    return unescape(r.content.decode())


def test_chaque_fiche_est_complete():
    assert len(FICHES) >= 8
    slugs = [f.slug for f in FICHES]
    assert len(set(slugs)) == len(slugs)
    for f in FICHES:
        assert f.titre and f.resume and f.pour_qui and f.qui_fait and f.decide and f.delai
        assert f.etapes, f.slug
    assert fiche_par_slug("demander-une-mutation").titre.startswith("Demander une mutation")
    assert fiche_par_slug("inconnue") is None


def test_index_sans_connexion(db):
    r = Client().get("/aide/")
    assert r.status_code == 200
    html = _html(r)
    assert "Comment faire" in html
    for f in FICHES:
        assert f"/aide/{f.slug}/" in html


@pytest.mark.parametrize("fiche", FICHES, ids=lambda f: f.slug)
def test_chaque_fiche_s_affiche(db, fiche):
    html = _html(Client().get(f"/aide/{fiche.slug}/"))
    for rubrique in ("Pour qui", "Qui fait la démarche", "Étapes", "Qui décide", "Délai"):
        assert rubrique in html
    assert fiche.titre in html


def test_fiche_inconnue(db):
    assert Client().get("/aide/nimporte-quoi/").status_code == 404


def test_liens_vers_l_aide(db):
    assert 'href="/aide/"' in _html(Client().get("/site/"))
