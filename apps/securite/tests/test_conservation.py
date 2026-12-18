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
