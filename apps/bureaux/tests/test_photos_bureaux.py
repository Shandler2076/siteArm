"""Photos d'identité dans la recherche des bureaux (17/12/2026).

Un bureau voit la photo VALIDÉE des membres de son seul périmètre (liste, recherche, fiche) ;
jamais une photo en attente ou refusée, jamais celle d'un membre hors périmètre."""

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
    return p


def _client(membre):
    c = Client()
    c.force_login(membre.compte)
    return c


def test_recherche_du_bureau_montre_les_photos(monde):
    p = _photo(monde["m1"])
    c = _client(monde["sec_p1"])
    html = c.get(f"/bureau/paroisse-{monde['P1'].pk}/membres/?q=Adjovi").content.decode()
    assert f'src="/membres/photos/{p.pk}/"' in html
    assert 'class="vignette' in html


def test_sans_photo_une_silhouette(monde):
    c = _client(monde["sec_p1"])
    html = c.get(f"/bureau/paroisse-{monde['P1'].pk}/membres/?q=Adjovi").content.decode()
    assert 'class="vignette vignette--defaut"' in html


def test_fiche_du_bureau_montre_la_photo_agrandissable(monde):
    p = _photo(monde["m1"])
    c = _client(monde["sec_p1"])
    html = c.get(
        f"/bureau/paroisse-{monde['P1'].pk}/membres/{monde['m1'].matricule}/"
    ).content.decode()
    assert f'href="/membres/photos/{p.pk}/" data-agrandir' in html


def test_bureau_ouvre_la_photo_validee_de_son_perimetre(monde):
    p = _photo(monde["m1"])
    assert _client(monde["sec_p1"]).get(f"/membres/photos/{p.pk}/").status_code == 200


def test_bureau_ne_voit_pas_hors_perimetre(monde):
    p = _photo(monde["m3"])  # P3 : hors de la paroisse P1
    assert _client(monde["sec_p1"]).get(f"/membres/photos/{p.pk}/").status_code == 404


def test_bureau_ne_voit_pas_une_photo_non_validee(monde):
    for etat in (EtatPhoto.EN_ATTENTE, EtatPhoto.REFUSEE):
        p = _photo(monde["m1"], etat)
        assert _client(monde["sec_p1"]).get(f"/membres/photos/{p.pk}/").status_code == 404


def test_membre_simple_ne_voit_pas_la_photo_d_un_autre(monde):
    p = _photo(monde["m1"])
    assert _client(monde["m2"]).get(f"/membres/photos/{p.pk}/").status_code == 404
