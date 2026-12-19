"""Durées de conservation du dossier APDP appliquées chaque jour (18/12/2026) :
- coordonnées et personne à contacter effacées 5 ans après la perte de la qualité de membre ;
- fichiers Excel des lots effacés 1 an après la validation du lot ;
- journal gardé 5 ans."""

# ruff: noqa: F811
import datetime

import pytest
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.db import models, transaction
from django.utils import timezone

from apps.bureaux.tests.conftest import (  # noqa: F401
    compte_technique,
    donner_mandat,
    monde,
    nouveau_membre,
    territoire,
)
from apps.journal.models import CONSERVATION_APPLIQUEE, EntreeJournal, JournalImmuable
from apps.membres.models import Statut
from apps.mouvements.statuts import changer_statut
from apps.securite import conservation

AUJOURDHUI = datetime.date(2032, 6, 1)


@pytest.fixture(autouse=True)
def _prive(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path
    settings.DOUBLE_VERIFICATION_BN = False


def _entree_ancienne(jours):
    """Insère une entrée datée du passé (la base refuse toute modification du journal)."""
    from django.db import connection

    date = timezone.now() - datetime.timedelta(days=jours)
    if connection.vendor == "sqlite":
        date = date.astimezone(datetime.UTC).replace(tzinfo=None)
    with connection.cursor() as c:
        c.execute(
            "INSERT INTO journal_entreejournal (date, auteur_identifiant, action, unite, details)"
            " VALUES (%s, '', 'connexion', '', '{}')",
            [date],
        )
    return EntreeJournal.objects.order_by("-pk").first()


def _sortie(membre, statut, il_y_a_jours, depuis=AUJOURDHUI):
    changer_statut(
        membre,
        statut,
        par=None,
        date_effet=depuis - datetime.timedelta(days=il_y_a_jours),
        motif="essai",
    )


def _coordonnees(m):
    m.telephone, m.whatsapp, m.email = "0197000001", "0197000002", "a@exemple.bj"
    m.quartier, m.ville = "Zogbo", "Cotonou"
    m.urgence_nom, m.urgence_telephone = "Parent", "0197000003"
    m.save()


@pytest.mark.django_db
def test_coordonnees_effacees_cinq_ans_apres_la_sortie(monde, nouveau_membre):
    vieux, recent, actif = (nouveau_membre(monde["P1"], n) for n in ("Vieux", "Recent", "Actif"))
    for m in (vieux, recent, actif):
        _coordonnees(m)
    _sortie(vieux, Statut.DECEDE, 5 * 366)
    _sortie(recent, Statut.DEMISSIONNAIRE, 4 * 365)
    assert conservation.effacer_coordonnees(AUJOURDHUI) == 1
    for m in (vieux, recent, actif):
        m.refresh_from_db()
    assert vieux.telephone == vieux.whatsapp == vieux.email == vieux.quartier == ""
    assert vieux.ville == vieux.urgence_nom == vieux.urgence_telephone == ""
    # la fiche d'archives reste : identité, matricule, statut
    assert vieux.nom == "Vieux" and vieux.matricule and vieux.statut == Statut.DECEDE
    assert recent.telephone == "0197000001" and actif.telephone == "0197000001"
    assert conservation.effacer_coordonnees(AUJOURDHUI) == 0  # déjà fait


@pytest.mark.django_db
def test_membre_rehabilite_garde_ses_coordonnees(monde, nouveau_membre):
    m = nouveau_membre(monde["P1"], "Revenu")
    _coordonnees(m)
    _sortie(m, Statut.DEMISSIONNAIRE, 7 * 365)
    _sortie(m, Statut.ACTIF, 6 * 365)
    assert conservation.effacer_coordonnees(AUJOURDHUI) == 0


@pytest.mark.django_db
def test_fichiers_des_lots_effaces_un_an_apres_validation(monde, compte_technique):
    from apps.lots.models import EtatLot, Lot
    from apps.membres.stockage import stockage_prive

    def lot(jours, etat=EtatLot.VALIDE):
        lot = Lot.objects.create(region=monde["P1"].region, etat=etat)
        lot.fichier.save(f"lot-{lot.pk}-0.xlsx", ContentFile(b"x"), save=False)
        lot.fichiers = [{"nom": "liste.xlsx", "chemin": lot.fichier.name, "date": ""}]
        if etat == EtatLot.VALIDE:
            lot.date_validation = timezone.now() - datetime.timedelta(days=jours)
        lot.save()
        return lot

    ancien, recent, brouillon = lot(400), lot(100), lot(0, EtatLot.BROUILLON)
    chemin_ancien = ancien.fichier.name
    assert conservation.effacer_fichiers_lots(timezone.now()) == 1
    for x in (ancien, recent, brouillon):
        x.refresh_from_db()
    assert not stockage_prive.exists(chemin_ancien)
    assert not ancien.fichier and ancien.fichiers[0]["chemin"] == ""
    assert recent.fichier and brouillon.fichier
    assert conservation.effacer_fichiers_lots(timezone.now()) == 0


@pytest.mark.django_db
def test_fichier_de_lot_efface_n_est_plus_servi(client, monde, compte_technique):
    from apps.lots.models import EtatLot, Lot

    lot = Lot.objects.create(
        region=monde["P1"].region,
        etat=EtatLot.VALIDE,
        fichiers=[{"nom": "liste.xlsx", "chemin": "", "date": ""}],
    )
    client.force_login(compte_technique)
    assert client.get(f"/lots/{lot.pk}/fichiers/0/").status_code == 404


@pytest.mark.django_db
def test_journal_garde_cinq_ans():
    ancienne = _entree_ancienne(5 * 366)
    presque = _entree_ancienne(5 * 365 - 10)
    recente = EntreeJournal.objects.create(action="connexion")
    assert conservation.purger_journal(timezone.now()) == 1
    assert not EntreeJournal.objects.filter(pk=ancienne.pk).exists()
    assert EntreeJournal.objects.filter(pk__in=[recente.pk, presque.pk]).count() == 2
    with pytest.raises(JournalImmuable):  # le reste du site ne peut toujours rien effacer
        EntreeJournal.objects.all().delete()
    with pytest.raises(Exception, match="effacé"):  # et la base refuse même un appel direct
        with transaction.atomic():
            models.QuerySet.delete(EntreeJournal.objects.filter(pk=recente.pk))


@pytest.mark.django_db
def test_commande_quotidienne_et_trace_au_journal(monde, nouveau_membre):
    from apps.securite.management.commands.taches_quotidiennes import TACHES

    assert "appliquer_conservation" in TACHES
    m = nouveau_membre(monde["P1"], "Vieux")
    _coordonnees(m)
    _sortie(m, Statut.EXCLU, 6 * 365, depuis=timezone.localdate())
    call_command("appliquer_conservation")
    e = EntreeJournal.objects.get(action=CONSERVATION_APPLIQUEE)
    assert e.details["coordonnees"] == 1 and "Vieux" not in str(e.details)
    from apps.journal.lecture import lire

    assert "5 ans" in lire([e])[0].texte


# --- N10, N11 (18/12/2026) ---


@pytest.mark.django_db
def test_demandes_deux_cles_effacees_apres_cinq_ans(monde, compte_technique):
    from apps.bureaux.models import DemandeValidation

    def demande(jours, etat=DemandeValidation.Etat.VALIDEE):
        d = DemandeValidation.objects.create(
            action="essai", resume="Essai", preparee_par=compte_technique, etat=etat
        )
        quand = timezone.now() - datetime.timedelta(days=jours)
        DemandeValidation.objects.filter(pk=d.pk).update(date=quand, date_decision=quand)
        return d

    vieille, recente = demande(5 * 366), demande(5 * 365 - 10)
    en_attente = demande(5 * 366, DemandeValidation.Etat.ATTENTE)
    assert conservation.effacer_demandes_deux_cles(timezone.now()) == 1
    assert not DemandeValidation.objects.filter(pk=vieille.pk).exists()
    assert DemandeValidation.objects.filter(pk__in=[recente.pk, en_attente.pk]).count() == 2


@pytest.mark.django_db
def test_lignes_brutes_des_lots_effacees_un_an_apres_validation(monde, nouveau_membre):
    from apps.lots.models import EtatLigne, EtatLot, LigneLot, Lot

    m = nouveau_membre(monde["P1"], "Cree")
    ancien = Lot.objects.create(
        region=monde["P1"].region,
        etat=EtatLot.VALIDE,
        date_validation=timezone.now() - datetime.timedelta(days=400),
    )
    recent = Lot.objects.create(
        region=monde["P1"].region,
        etat=EtatLot.VALIDE,
        date_validation=timezone.now() - datetime.timedelta(days=100),
    )
    donnees = {"brutes": {"Nom*": "Cree"}, "donnees": {"nom": "Cree"}}
    creee = LigneLot.objects.create(lot=ancien, numero=2, membre=m, **donnees)
    ecartee = LigneLot.objects.create(
        lot=ancien, numero=3, etat=EtatLigne.ECARTEE, erreurs=["x"], doublons=[1], **donnees
    )
    gardee = LigneLot.objects.create(lot=recent, numero=2, **donnees)
    assert conservation.effacer_fichiers_lots(timezone.now()) == 1
    for x in (creee, ecartee, gardee):
        x.refresh_from_db()
    assert creee.brutes == creee.donnees == {} and creee.membre == m  # le lien reste
    assert ecartee.brutes == {} and ecartee.erreurs == [] and ecartee.doublons == []
    assert gardee.brutes == {"Nom*": "Cree"}
    assert conservation.effacer_fichiers_lots(timezone.now()) == 0


@pytest.mark.django_db
def test_brouillon_abandonne_efface_apres_un_an(monde):
    from apps.lots.models import LigneLot, Lot
    from apps.membres.stockage import stockage_prive

    vieux = Lot.objects.create(region=monde["P1"].region)
    vieux.fichier.save("lot-vieux.xlsx", ContentFile(b"x"), save=False)
    vieux.fichiers = [{"nom": "a.xlsx", "chemin": vieux.fichier.name, "date": ""}]
    vieux.save()
    Lot.objects.filter(pk=vieux.pk).update(
        date_creation=timezone.now() - datetime.timedelta(days=400)
    )
    LigneLot.objects.create(lot=vieux, numero=2, brutes={"Nom*": "X"})
    actuel = Lot.objects.create(region=monde["P1"].region)
    chemin = vieux.fichier.name
    assert conservation.effacer_brouillons_abandonnes(timezone.now()) == 1
    assert not Lot.objects.filter(pk=vieux.pk).exists() and not stockage_prive.exists(chemin)
    assert Lot.objects.filter(pk=actuel.pk).exists()


# --- Anciennes photos d'identité (19/12/2026) : refusées 30 jours, remplacées 1 an ---


def _photo(membre, etat, il_y_a_jours):
    from apps.membres.models import PhotoIdentite

    p = PhotoIdentite(membre=membre, etat=etat)
    p.fichier.save(f"p-{membre.pk}-{etat}-{il_y_a_jours}.jpg", ContentFile(b"jpeg"), save=False)
    p.miniature.save(f"m-{membre.pk}-{etat}-{il_y_a_jours}.jpg", ContentFile(b"m"), save=False)
    p.save()
    quand = timezone.now() - datetime.timedelta(days=il_y_a_jours)
    PhotoIdentite.objects.filter(pk=p.pk).update(date_decision=quand, date_depot=quand)
    p.refresh_from_db()
    return p


@pytest.mark.django_db
def test_photos_refusees_effacees_apres_30_jours(monde, nouveau_membre):
    from apps.membres.models import EtatPhoto
    from apps.membres.stockage import stockage_prive

    m = nouveau_membre(monde["P1"], "Photo")
    vieille, recente = _photo(m, EtatPhoto.REFUSEE, 31), _photo(m, EtatPhoto.REFUSEE, 20)
    chemins = (vieille.fichier.name, vieille.miniature.name)
    assert conservation.effacer_anciennes_photos(timezone.now()) == 1
    vieille.refresh_from_db()
    recente.refresh_from_db()
    assert not vieille.fichier and not vieille.miniature
    assert not any(stockage_prive.exists(c) for c in chemins)
    assert vieille.etat == EtatPhoto.REFUSEE and vieille.date_decision  # la décision reste
    assert recente.fichier and stockage_prive.exists(recente.fichier.name)
    assert conservation.effacer_anciennes_photos(timezone.now()) == 0


@pytest.mark.django_db
def test_photo_remplacee_effacee_un_an_apres_le_remplacement(monde, nouveau_membre):
    from apps.membres.models import EtatPhoto

    m = nouveau_membre(monde["P1"], "Photo")
    # validée il y a 3 ans, remplacée il y a 400 jours (validation de la suivante)
    tres_vieille = _photo(m, EtatPhoto.REMPLACEE, 3 * 365)
    vieille = _photo(m, EtatPhoto.REMPLACEE, 400)
    # validée il y a 2 ans mais remplacée il y a 100 jours seulement : gardée
    autre = nouveau_membre(monde["P1"], "Autre")
    gardee = _photo(autre, EtatPhoto.REMPLACEE, 2 * 365)
    actuelle_autre = _photo(autre, EtatPhoto.ACCEPTEE, 100)
    actuelle = _photo(m, EtatPhoto.ACCEPTEE, 10)
    assert conservation.effacer_anciennes_photos(timezone.now()) == 1
    for p in (tres_vieille, vieille, gardee, actuelle_autre, actuelle):
        p.refresh_from_db()
    assert not tres_vieille.fichier  # remplacée il y a 400 jours (par « vieille »)
    assert vieille.fichier  # remplacée il y a 10 jours seulement
    assert gardee.fichier and actuelle_autre.fichier and actuelle.fichier


@pytest.mark.django_db
def test_photo_effacee_n_est_plus_servie(client, monde, nouveau_membre):
    from apps.membres.models import EtatPhoto

    m = nouveau_membre(monde["P1"], "Photo")
    p = _photo(m, EtatPhoto.REFUSEE, 40)
    conservation.effacer_anciennes_photos(timezone.now())
    client.force_login(m.compte)
    assert client.get(f"/membres/photos/{p.pk}/").status_code == 404
    assert client.get(f"/membres/photos/{p.pk}/miniature/").status_code == 404
