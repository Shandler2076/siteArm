"""« Vérifier un membre » hors de son périmètre (décision du 13/11/2026)."""

from html import unescape

import pytest
from django.test import Client

from apps.journal.models import EntreeJournal

URL = "/bureau/verifier/"


@pytest.fixture
def scene(monde, nouveau_membre, donner_mandat):
    t = monde
    sec_p4 = nouveau_membre(t["P4"], "SecWeme")
    donner_mandat(sec_p4, "Secrétaire paroissial", t["P4"])
    tres_p4 = nouveau_membre(t["P4"], "TresWeme")
    donner_mandat(tres_p4, "Trésorier paroissial", t["P4"])
    return dict(t, sec_p4=sec_p4, tres_p4=tres_p4)


def _client(membre):
    c = Client()
    c.force_login(membre.compte)
    return c


def test_secretaire_verifie_un_membre_d_ailleurs(scene):
    c = _client(scene["sec_p4"])  # Secrétaire d'une paroisse de WEME
    m1 = scene["m1"]  # membre de P1 (HOULENOU) : hors de son périmètre
    r = c.post(URL, {"matricule": m1.matricule, "motif": "visite"}, follow=True)
    html = unescape(r.content.decode())
    assert r.status_code == 200
    assert m1.nom_complet in html and "P1" in html and "Actif" in html
    # Le contact de sa paroisse : le Secrétaire paroissial de P1.
    assert scene["sec_p1"].nom_complet in html
    # Jamais le téléphone du membre ni son NPI.
    assert "0197000000" not in html.replace(scene["sec_p1"].telephone, "")
    e = EntreeJournal.objects.filter(action="verification_membre").latest("pk")
    assert e.details["membre"] == m1.matricule and e.details["motif"] == "visite"


def test_motif_obligatoire_et_autre_a_preciser(scene):
    c = _client(scene["sec_p4"])
    m1 = scene["m1"]
    html = unescape(c.post(URL, {"matricule": m1.matricule}, follow=True).content.decode())
    assert m1.nom_complet not in html
    html = unescape(
        c.post(URL, {"matricule": m1.matricule, "motif": "autre"}, follow=True).content.decode()
    )
    assert m1.nom_complet not in html and "Précisez le motif" in html
    html = unescape(
        c.post(
            URL,
            {"matricule": m1.matricule, "motif": "autre", "precision": "Baptême"},
            follow=True,
        ).content.decode()
    )
    assert m1.nom_complet in html


def test_pas_de_recherche_par_nom(scene):
    c = _client(scene["sec_p4"])
    html = unescape(
        c.post(URL, {"matricule": "ADJOVI", "motif": "visite"}, follow=True).content.decode()
    )
    assert "Aucun membre ne porte ce matricule" in html
    assert scene["m1"].nom_complet not in html


@pytest.mark.parametrize("qui", ["tres_p4", "m1"])
def test_reserve_au_chef_et_au_secretaire(scene, qui):
    c = _client(scene[qui])
    assert c.get(URL).status_code == 403
    r = c.post(URL, {"matricule": scene["m2"].matricule, "motif": "visite"})
    assert r.status_code == 403


def test_chef_de_circuit_peut_verifier(scene):
    c = _client(scene["chef"])
    r = c.post(URL, {"matricule": scene["m4"].matricule, "motif": "faute"}, follow=True)
    assert scene["m4"].nom_complet in unescape(r.content.decode())


def test_resultat_affiche_apres_redirection_sans_renvoi(scene):
    """Navigation fluide (16/12/2026) : le résultat s'affiche sur une page normale (GET) ;
    revenir dessus ou la recharger ne renvoie pas le formulaire et ne rejournalise pas."""
    c = _client(scene["sec_p4"])
    m1 = scene["m1"]
    r = c.post(URL, {"matricule": m1.matricule, "motif": "visite"})
    assert r.status_code == 302 and r.url == URL
    for _ in range(2):
        assert m1.nom_complet in unescape(c.get(URL).content.decode())
    assert EntreeJournal.objects.filter(action="verification_membre").count() == 1
    # Un autre compte ne voit pas ce résultat (il reste dans la session de son auteur).
    assert m1.nom_complet not in unescape(_client(scene["chef"]).get(URL).content.decode())


def test_lien_dans_le_menu(scene):
    from django.test import RequestFactory

    from apps.bureaux.menu import construire_menu

    req = RequestFactory().get("/")
    req.user = scene["sec_p4"].compte
    libelles = [lien.libelle for g in construire_menu(req) for lien in g.liens]
    assert "Vérifier un membre" in libelles
    req.user = scene["tres_p4"].compte
    libelles = [lien.libelle for g in construire_menu(req) for lien in g.liens]
    assert "Vérifier un membre" not in libelles


def test_fonctions_sous_la_photo(scene, donner_mandat):
    """Demande du 20/11/2026 : les fonctions en cours de la personne, sous sa photo."""
    import datetime

    t = scene
    m1 = t["m1"]
    donner_mandat(m1, "Trésorier national")
    donner_mandat(m1, "Président")
    donner_mandat(m1, "Chef de Section de Circuit", t["C1"] if "C1" in t else t["P1"].circuit)
    # Un mandat terminé n'apparaît pas.
    donner_mandat(m1, "Secrétaire paroissial", t["P1"], fin=datetime.date(2025, 6, 1))
    c = _client(t["sec_p4"])
    html = unescape(
        c.post(URL, {"matricule": m1.matricule, "motif": "visite"}, follow=True).content.decode()
    )
    assert 'class="carte-identite__fonctions"' in html
    assert "Trésorier national" in html
    assert "Président — Bureau National de Commandement" in html
    circuit = t["P1"].circuit.nom
    assert f"Chef de Section de Circuit — {circuit}" in html
    assert f"Secrétaire paroissial — {t['P1'].nom}" not in html


def test_sans_fonction_rien_sous_la_photo(scene):
    c = _client(scene["sec_p4"])
    m2 = scene["m2"]
    html = unescape(
        c.post(URL, {"matricule": m2.matricule, "motif": "visite"}, follow=True).content.decode()
    )
    assert m2.nom_complet in html
    assert 'class="carte-identite__fonctions"' not in html


# --- 17/12/2026 : identité non confirmée sans photo ; sexe et âge pour recouper ---


@pytest.fixture
def prive(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path


def _photo_validee(membre):
    from django.core.files.base import ContentFile

    from apps.membres.models import EtatPhoto, PhotoIdentite

    p = PhotoIdentite(membre=membre, etat=EtatPhoto.ACCEPTEE)
    p.fichier.save("p.jpg", ContentFile(b"\xff\xd8photo"), save=False)
    p.save()


def test_sans_photo_alerte_identite_non_confirmee(scene, prive):
    m1 = scene["m1"]
    r = _client(scene["sec_p4"]).post(
        URL, {"matricule": m1.matricule, "motif": "visite"}, follow=True
    )
    html = unescape(r.content.decode())
    assert "Identité NON confirmée par photo" in html
    assert "appelez le Secrétaire de sa paroisse" in html
    e = EntreeJournal.objects.filter(action="verification_membre").latest("pk")
    assert e.details["sans_photo"] is True


def test_avec_photo_pas_d_alerte(scene, prive):
    m1 = scene["m1"]
    _photo_validee(m1)
    r = _client(scene["sec_p4"]).post(
        URL, {"matricule": m1.matricule, "motif": "visite"}, follow=True
    )
    assert "Identité NON confirmée" not in unescape(r.content.decode())
    e = EntreeJournal.objects.filter(action="verification_membre").latest("pk")
    assert "sans_photo" not in e.details


def test_journal_lisible_signale_sans_photo(scene, prive):
    from apps.journal.lecture import lire

    _client(scene["sec_p4"]).post(URL, {"matricule": scene["m1"].matricule, "motif": "visite"})
    e = EntreeJournal.objects.filter(action="verification_membre").latest("pk")
    assert "sans photo" in lire([e])[0].texte


def test_sexe_et_age_sur_la_carte(scene, prive):
    import datetime

    m1 = scene["m1"]
    m1.date_naissance = datetime.date(1980, 1, 1)
    m1.save()
    r = _client(scene["sec_p4"]).post(
        URL, {"matricule": m1.matricule, "motif": "visite"}, follow=True
    )
    html = unescape(r.content.decode())
    assert "Masculin" in html
    age = (datetime.date.today() - datetime.date(1980, 1, 1)).days // 365
    assert f"{age - 1} ans" in html or f"{age} ans" in html
    assert "01/01/1980" not in html  # jamais la date de naissance complète


def test_age_inconnu(scene, prive):
    r = _client(scene["sec_p4"]).post(
        URL, {"matricule": scene["m1"].matricule, "motif": "visite"}, follow=True
    )
    assert "Âge" in unescape(r.content.decode()) and "inconnu" in r.content.decode()
