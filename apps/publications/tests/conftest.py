# ruff: noqa: F811 — fixtures importées de apps/bureaux/tests/conftest.py
import datetime
import io

import pytest

from apps.bureaux.tests.conftest import (  # noqa: F401
    client_technique,
    compte_technique,
    donner_mandat,
    monde,
    nouveau_membre,
    territoire,
)


@pytest.fixture(autouse=True)
def _stockage_temporaire(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path


@pytest.fixture
def bnc(monde, nouveau_membre, donner_mandat):
    """Président, Secrétaire national et Trésorier national (en plus de `monde`)."""
    d = datetime.date(2025, 1, 1)
    pres = nouveau_membre(monde["P3"], "Pres")
    donner_mandat(pres, "Président", debut=d)
    sn = nouveau_membre(monde["P4"], "Secnat")
    donner_mandat(sn, "Secrétaire national", debut=d)
    tn = nouveau_membre(monde["P2"], "Tresnat")
    donner_mandat(tn, "Trésorier national", debut=d)
    return dict(monde, president=pres, sn=sn, tn=tn)


def image(format_="JPEG", taille=(2400, 1600), gps=False, nom=None):
    """Une image d'essai ; avec `gps`, des données de position cachées (EXIF)."""
    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    im = Image.new("RGB", taille, (200, 30, 40))
    tampon = io.BytesIO()
    options = {}
    if gps:
        exif = Image.Exif()
        exif[0x010F] = "Fabricant d'essai"  # Make
        exif[0x8825] = {1: "N", 2: (6.0, 30.0, 0.0)}  # GPSInfo
        options["exif"] = exif
    im.save(tampon, format_, **options)
    extension = {"JPEG": "jpg", "PNG": "png", "GIF": "gif"}[format_]
    type_ = {"JPEG": "image/jpeg", "PNG": "image/png", "GIF": "image/gif"}[format_]
    return SimpleUploadedFile(nom or f"photo.{extension}", tampon.getvalue(), content_type=type_)


def pdf(nom="annonce.pdf"):
    from django.core.files.uploadedfile import SimpleUploadedFile

    contenu = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
    return SimpleUploadedFile(nom, contenu, content_type="application/pdf")
