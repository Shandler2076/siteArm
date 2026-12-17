# ruff: noqa: F811 — fixtures des bureaux importées pour ce fichier
"""Diagnostic du 17/12/2026, P1 : les vignettes (listes, avatar) sont de vraies miniatures
légères, gardées en cache privé une heure, avec les mêmes droits que la photo."""

import io

import pytest
from django.core.files.base import ContentFile
from django.test import Client
from PIL import Image

from apps.bureaux.tests.conftest import (  # noqa: F401
    compte_technique,
    donner_mandat,
    monde,
    nouveau_membre,
    territoire,
)
from apps.membres.models import EtatPhoto, PhotoIdentite


@pytest.fixture(autouse=True)
def prive(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path


def _jpeg(larg=640, haut=800):
    sortie = io.BytesIO()
    Image.new("RGB", (larg, haut), (20, 40, 75)).save(sortie, "JPEG", quality=95)
    return sortie.getvalue()


def _photo(membre, etat=EtatPhoto.ACCEPTEE, contenu=None):
    p = PhotoIdentite(membre=membre, etat=etat)
    p.fichier.save("p.jpg", ContentFile(contenu or _jpeg()), save=False)
    p.save()
    return p


def _client(membre):
    c = Client()
    c.force_login(membre.compte)
    return c


def _url(p):
    return f"/membres/photos/{p.pk}/miniature/"


def test_miniature_legere_et_en_cache_prive(monde):
    p = _photo(monde["m1"])
    r = _client(monde["sec_p1"]).get(_url(p))
    assert r.status_code == 200 and r["Content-Type"] == "image/jpeg"
    contenu = b"".join(r.streaming_content) if r.streaming else r.content
    image = Image.open(io.BytesIO(contenu))
    assert max(image.size) <= 160
    assert len(contenu) < 15_000
    assert "private" in r["Cache-Control"] and "max-age=3600" in r["Cache-Control"]
    assert r["ETag"]


def test_meme_etag_donne_304(monde):
    p = _photo(monde["m1"])
    c = _client(monde["sec_p1"])
    etag = c.get(_url(p))["ETag"]
    assert c.get(_url(p), HTTP_IF_NONE_MATCH=etag).status_code == 304


def test_miniature_gardee_apres_la_premiere_fois(monde):
    p = _photo(monde["m1"])
    _client(monde["sec_p1"]).get(_url(p))
    p.refresh_from_db()
    assert p.miniature.name.startswith("photos/miniatures/")


@pytest.mark.parametrize(
    "qui,etat,attendu",
    [
        ("m1", EtatPhoto.EN_ATTENTE, 200),  # le membre lui-même
        ("sec_p1", EtatPhoto.ACCEPTEE, 200),  # son bureau
        ("sec_p1", EtatPhoto.EN_ATTENTE, 404),  # jamais une photo non validée pour un bureau
        ("m2", EtatPhoto.ACCEPTEE, 404),  # jamais un autre membre
    ],
)
def test_memes_droits_que_la_photo(monde, qui, etat, attendu):
    p = _photo(monde["m1"], etat)
    assert _client(monde[qui]).get(_url(p)).status_code == attendu


def test_hors_perimetre_404(monde):
    p = _photo(monde["m3"])
    assert _client(monde["sec_p1"]).get(_url(p)).status_code == 404


def test_fichier_illisible_sert_la_photo_telle_quelle(monde):
    p = _photo(monde["m1"], contenu=b"\xff\xd8pas une image")
    assert _client(monde["sec_p1"]).get(_url(p)).status_code == 200


def test_validation_cree_la_miniature(monde, compte_technique):
    p = _photo(monde["m1"], EtatPhoto.EN_ATTENTE)
    c = Client()
    c.force_login(compte_technique)
    c.post("/membres/bn/photos/", {"photo": p.pk, "decision": "accepter"})
    p.refresh_from_db()
    assert p.etat == EtatPhoto.ACCEPTEE and p.miniature


def test_liste_du_bureau_et_avatar_utilisent_la_miniature(monde):
    p = _photo(monde["m1"])
    html = (
        _client(monde["sec_p1"])
        .get(f"/bureau/paroisse-{monde['P1'].pk}/membres/?q=Adjovi")
        .content.decode()
    )
    assert f'src="{_url(p)}"' in html
    html = _client(monde["m1"]).get("/membres/mon-profil/").content.decode()
    assert f'<img src="{_url(p)}" alt="">' in html  # l'avatar de l'en-tête
