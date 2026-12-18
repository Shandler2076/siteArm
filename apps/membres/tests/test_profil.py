"""Avatar du membre connecté et page « Mon profil » (17/12/2026).

Comme dans les messageries : un petit rond (photo validée, sinon un avatar par défaut) près du
nom du membre connecté ; un clic ouvre son profil, avec ses informations utiles et de quoi
changer sa photo. Rien d'un autre membre, jamais le NPI."""

import pytest

from apps.membres.models import EtatPhoto, PhotoIdentite

PROFIL = "/membres/mon-profil/"


@pytest.fixture(autouse=True)
def prive(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path


def _photo_acceptee(membre):
    from django.core.files.base import ContentFile

    p = PhotoIdentite(membre=membre, etat=EtatPhoto.ACCEPTEE)
    p.fichier.save("p.jpg", ContentFile(b"x"), save=False)
    p.save()
    return p


def test_avatar_par_defaut_sans_photo(client_membre):
    html = client_membre.get("/").content.decode()
    assert f'class="avatar avatar--defaut" href="{PROFIL}"' in html


def test_avatar_montre_la_photo_validee(client_membre, membre_enregistre):
    p = _photo_acceptee(membre_enregistre.membre)
    html = client_membre.get("/").content.decode()
    assert f'class="avatar" href="{PROFIL}"' in html
    assert f'<img src="/membres/photos/{p.pk}/miniature/"' in html


def test_page_profil(client_membre, membre_enregistre):
    m = membre_enregistre.membre
    r = client_membre.get(PROFIL)
    assert r.status_code == 200
    html = r.content.decode()
    assert m.matricule in html and m.nom_complet in html
    assert 'href="/membres/ma-fiche/photo/"' in html  # changer la photo
    assert "Changer ma photo" in html
    assert "NPI" not in html


def test_profil_photo_en_attente_signalee(client_membre, membre_enregistre):
    from django.core.files.base import ContentFile

    p = PhotoIdentite(membre=membre_enregistre.membre)
    p.fichier.save("p.jpg", ContentFile(b"x"), save=False)
    p.save()
    assert "en attente de validation" in client_membre.get(PROFIL).content.decode()


def test_profil_exige_la_connexion(client):
    assert client.get(PROFIL).status_code == 302


def test_compte_sans_membre_avatar_vers_parametres(admin_client):
    html = admin_client.get("/parametres/").content.decode()
    assert 'class="avatar avatar--defaut" href="/parametres/"' in html
