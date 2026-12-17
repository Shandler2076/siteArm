"""Pousser les membres à avoir une photo validée (17/12/2026).

Rappel sur « Ma page » du membre sans photo validée ; pour les bureaux, filtre « Sans photo
validée » dans la liste de leurs membres (leur seul périmètre)."""

import pytest
from django.core.files.base import ContentFile
from django.test import Client

from apps.membres.models import EtatPhoto, PhotoIdentite


@pytest.fixture(autouse=True)
def prive(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path


def _photo(membre, etat=EtatPhoto.ACCEPTEE):
    p = PhotoIdentite(membre=membre, etat=etat)
    p.fichier.save("p.jpg", ContentFile(b"\xff\xd8photo"), save=False)
    p.save()


def _client(membre):
    c = Client()
    c.force_login(membre.compte)
    return c


def test_rappel_sur_ma_page_sans_photo(monde):
    html = _client(monde["m1"]).get("/").content.decode()
    assert "Ma photo d&#x27;identité" in html or "Ma photo d'identité" in html
    assert "À ajouter" in html and 'href="/membres/ma-fiche/photo/"' in html


def test_rappel_photo_en_attente(monde):
    _photo(monde["m1"], EtatPhoto.EN_ATTENTE)
    assert "En attente de validation" in _client(monde["m1"]).get("/").content.decode()


def test_pas_de_rappel_avec_photo_validee(monde):
    _photo(monde["m1"])
    html = _client(monde["m1"]).get("/").content.decode()
    assert "À ajouter" not in html and "En attente de validation" not in html


def test_bureau_filtre_sans_photo(monde):
    _photo(monde["m1"])  # Adjovi a sa photo ; Secretaire et Tresorier (P1) n'en ont pas
    url = f"/bureau/paroisse-{monde['P1'].pk}/membres/"
    c = _client(monde["sec_p1"])
    html = c.get(url).content.decode()
    assert "Sans photo validée (2)" in html and f'href="{url}?sans_photo=1"' in html
    html = c.get(url + "?sans_photo=1").content.decode()
    assert monde["m1"].matricule not in html
    assert monde["tresorier"].matricule in html and monde["sec_p1"].matricule in html
    assert monde["m3"].matricule not in html  # hors périmètre, jamais
