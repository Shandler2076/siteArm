"""18/12/2026 : la photo du CIP est retirée du site (décision du mainteneur). Le NPI reste."""

import importlib

import pytest
from django.contrib.auth.models import Permission
from django.core.files.base import ContentFile
from django.urls import NoReverseMatch, reverse

from apps.membres.models import Membre

URL = "/membres/bn/enregistrer/"


def test_plus_de_champ_photo_cip():
    noms = {f.name for f in Membre._meta.get_fields()}
    assert "photo_cip" not in noms and "npi" in noms


def test_plus_d_adresse_cip():
    with pytest.raises(NoReverseMatch):
        reverse("membres:cip", args=["2015-01AS-0157"])


@pytest.mark.django_db
def test_plus_de_permission_voir_cip():
    assert not Permission.objects.filter(codename="voir_cip").exists()


@pytest.mark.django_db
def test_formulaire_d_enregistrement_sans_cip(client, bn):
    html = client.get(URL).content.decode()
    assert "CIP" not in html and 'name="photo_cip"' not in html
    assert 'name="npi"' in html


@pytest.mark.django_db
def test_fiche_bn_et_page_publique_sans_cip(client_bn, membre_enregistre, client):
    m = membre_enregistre.membre
    assert "CIP" not in client_bn.get(f"/membres/bn/{m.matricule}/").content.decode()
    assert "CIP" not in client.get("/protection-des-donnees/").content.decode()


def test_migration_efface_les_fichiers_cip(settings, tmp_path):
    """La migration efface les fichiers du CIP déjà déposés (minimisation des données)."""
    from apps.membres.stockage import stockage_prive

    settings.PRIVATE_MEDIA_ROOT = tmp_path
    nom = stockage_prive.save("cip/cip-ancien.jpg", ContentFile(b"x"))
    garde = stockage_prive.save("photos/garde.jpg", ContentFile(b"y"))
    migration = importlib.import_module("apps.membres.migrations.0010_retrait_cip")
    migration.effacer_fichiers_cip(None, None)
    assert not stockage_prive.exists(nom) and stockage_prive.exists(garde)
