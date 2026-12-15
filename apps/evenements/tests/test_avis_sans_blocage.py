"""Avis des membres sans blocage (décision du mainteneur du 15/12/2026).

Un niveau (circuit, région, Bureau National de Commandement) centralise avec ce qui est arrivé,
sans attendre toutes les unités en dessous. Une unité en retard peut encore envoyer jusqu'à la
date limite fixée pour l'avis : son niveau supérieur est alors rouvert pour centraliser de
nouveau (et, en remontant, ceux au-dessus), tant que l'avis n'est pas consolidé."""

import datetime

import pytest
from django.utils import timezone

from apps.bureaux.models import Niveau
from apps.bureaux.perimetre import Unite
from apps.evenements.models import EtatUniteAvis, UniteAvis
from apps.evenements.services import (
    EvenementRefuse,
    candidats_a_centraliser_avis,
    centraliser_avis,
    repartir_quotas,
    soumettre_candidats,
)


def _quotas(avis, monde, par):
    repartir_quotas(
        avis,
        None,
        {f"region-{monde['HOULENOU'].pk}": 2, f"region-{monde['WEME'].pk}": 1},
        par=par,
    )
    repartir_quotas(
        avis,
        Unite(Niveau.REGION, monde["HOULENOU"]),
        {f"circuit-{monde['Ekpe A'].pk}": 2, f"circuit-{monde['Ekpe B'].pk}": 0},
        par=par,
    )
    repartir_quotas(
        avis,
        Unite(Niveau.CIRCUIT, monde["Ekpe A"]),
        {f"paroisse-{monde['P1'].pk}": 1, f"paroisse-{monde['P2'].pk}": 1},
        par=par,
    )


def _etat(avis, **unite):
    return UniteAvis.objects.get(avis=avis, **unite).etat


@pytest.fixture
def avis(evenement_avis, monde, compte_technique):
    a = evenement_avis.avis_membres
    a.date_limite = timezone.now() + datetime.timedelta(days=7)
    a.save(update_fields=["date_limite"])
    _quotas(a, monde, compte_technique)
    return a


def test_le_circuit_centralise_sans_attendre_toutes_ses_paroisses(avis, monde, compte_technique):
    ekpe_a = Unite(Niveau.CIRCUIT, monde["Ekpe A"])
    soumettre_candidats(avis, monde["P1"], [monde["m1"]], par=compte_technique)
    # P2 n'a rien envoyé : la liste à centraliser montre déjà ce qui est arrivé.
    pool = candidats_a_centraliser_avis(avis, ekpe_a, par=compte_technique)
    assert [c.membre for c in pool] == [monde["m1"]]
    centraliser_avis(avis, ekpe_a, [monde["m1"]], par=compte_technique)
    assert _etat(avis, circuit=monde["Ekpe A"]) == EtatUniteAvis.CENTRALISEE


def test_la_region_et_le_bnc_centralisent_aussi_sans_tout_attendre(avis, monde, compte_technique):
    soumettre_candidats(avis, monde["P1"], [monde["m1"]], par=compte_technique)
    centraliser_avis(
        avis, Unite(Niveau.CIRCUIT, monde["Ekpe A"]), [monde["m1"]], par=compte_technique
    )
    # Ekpe B n'a pas centralisé, WEME non plus : la région et le BNC avancent quand même.
    centraliser_avis(
        avis, Unite(Niveau.REGION, monde["HOULENOU"]), [monde["m1"]], par=compte_technique
    )
    centraliser_avis(avis, None, [monde["m1"]], par=compte_technique)
    avis.refresh_from_db()
    assert avis.etat == "consolide"


def test_rien_a_centraliser_si_aucune_unite_n_a_envoye(avis, monde, compte_technique):
    with pytest.raises(EvenementRefuse, match="Aucune unité"):
        centraliser_avis(avis, Unite(Niveau.CIRCUIT, monde["Ekpe A"]), [], par=compte_technique)


def test_une_paroisse_en_retard_envoie_avant_la_date_limite_et_rouvre_les_niveaux(
    avis, monde, compte_technique
):
    ekpe_a = Unite(Niveau.CIRCUIT, monde["Ekpe A"])
    soumettre_candidats(avis, monde["P1"], [monde["m1"]], par=compte_technique)
    centraliser_avis(avis, ekpe_a, [monde["m1"]], par=compte_technique)
    centraliser_avis(
        avis, Unite(Niveau.REGION, monde["HOULENOU"]), [monde["m1"]], par=compte_technique
    )
    # P2 envoie en retard, avant la date limite.
    soumettre_candidats(avis, monde["P2"], [monde["m2"]], par=compte_technique)
    assert _etat(avis, circuit=monde["Ekpe A"]) == EtatUniteAvis.COLLECTE
    assert _etat(avis, region=monde["HOULENOU"]) == EtatUniteAvis.COLLECTE
    # Le circuit centralise de nouveau, avec le nouveau venu.
    pool = candidats_a_centraliser_avis(avis, ekpe_a, par=compte_technique)
    assert {c.membre for c in pool} == {monde["m1"], monde["m2"]}
    centraliser_avis(avis, ekpe_a, [monde["m1"], monde["m2"]], par=compte_technique)


def test_apres_la_date_limite_une_unite_en_retard_ne_peut_plus_envoyer(
    avis, monde, compte_technique
):
    avis.date_limite = timezone.now() - datetime.timedelta(minutes=1)
    avis.save(update_fields=["date_limite"])
    with pytest.raises(EvenementRefuse, match="date limite"):
        soumettre_candidats(avis, monde["P1"], [monde["m1"]], par=compte_technique)


def test_un_niveau_rouvert_peut_recentraliser_apres_la_date_limite(avis, monde, compte_technique):
    """Un circuit qui avait déjà transmis, puis rouvert par un envoi en retard arrivé à temps,
    doit pouvoir centraliser de nouveau même si la date limite vient de passer."""
    ekpe_a = Unite(Niveau.CIRCUIT, monde["Ekpe A"])
    soumettre_candidats(avis, monde["P1"], [monde["m1"]], par=compte_technique)
    centraliser_avis(avis, ekpe_a, [monde["m1"]], par=compte_technique)
    soumettre_candidats(avis, monde["P2"], [monde["m2"]], par=compte_technique)
    avis.date_limite = timezone.now() - datetime.timedelta(minutes=1)
    avis.save(update_fields=["date_limite"])
    centraliser_avis(avis, ekpe_a, [monde["m1"], monde["m2"]], par=compte_technique)
    assert _etat(avis, circuit=monde["Ekpe A"]) == EtatUniteAvis.CENTRALISEE


def test_un_niveau_en_retard_ne_transmet_plus_apres_la_date_limite(avis, monde, compte_technique):
    soumettre_candidats(avis, monde["P1"], [monde["m1"]], par=compte_technique)
    avis.date_limite = timezone.now() - datetime.timedelta(minutes=1)
    avis.save(update_fields=["date_limite"])
    with pytest.raises(EvenementRefuse, match="date limite"):
        centraliser_avis(
            avis, Unite(Niveau.CIRCUIT, monde["Ekpe A"]), [monde["m1"]], par=compte_technique
        )


def test_sans_date_limite_l_envoi_reste_possible_tant_que_l_avis_est_ouvert(
    evenement_avis, monde, compte_technique
):
    a = evenement_avis.avis_membres
    assert a.date_limite is None  # avis créés avant le 15/12/2026
    _quotas(a, monde, compte_technique)
    soumettre_candidats(a, monde["P1"], [monde["m1"]], par=compte_technique)


def test_date_limite_fixee_a_la_creation(db, compte_technique, monde):
    from apps.evenements.services import creer_evenement

    limite = timezone.make_aware(datetime.datetime(2027, 1, 10, 18))
    ev = creer_evenement(
        nom="Rassemblement",
        debut=timezone.make_aware(datetime.datetime(2027, 1, 15, 8)),
        avec_avis_membres=True,
        nombre_membres_demandes=3,
        date_limite_avis=limite,
        par=compte_technique,
    )
    assert ev.avis_membres.date_limite == limite


# --- Écrans -------------------------------------------------------------------------------------
def _page(client_technique, avis, cle):
    from html import unescape

    r = client_technique.get(f"/evenements/avis/{avis.pk}/{cle}/")
    assert r.status_code == 200
    return unescape(r.content.decode())


def test_page_propose_de_centraliser_et_nomme_les_unites_en_retard(
    avis, monde, compte_technique, client_technique
):
    soumettre_candidats(avis, monde["P1"], [monde["m1"]], par=compte_technique)
    html = _page(client_technique, avis, f"circuit-{monde['Ekpe A'].pk}")
    assert 'name="action" value="centraliser"' in html
    assert "Pas encore transmis" in html and "P2" in html.split("Pas encore transmis", 1)[1]
    assert "date limite" in html.lower()
    assert "après transmission de toutes les unités" not in html


def test_le_bnc_change_la_date_limite(avis, client_technique):
    r = client_technique.post(
        f"/evenements/avis/{avis.pk}/national/",
        {"action": "date_limite", "date_limite_date": "2027-01-12", "date_limite_heure": "20:00"},
    )
    assert r.status_code == 302
    avis.refresh_from_db()
    limite = timezone.localtime(avis.date_limite)
    assert (limite.date(), limite.hour, limite.minute) == (datetime.date(2027, 1, 12), 20, 0)


def test_champ_date_limite_a_la_creation_de_l_evenement(client_technique):
    from html import unescape

    html = unescape(client_technique.get("/evenements/nouveau/").content.decode())
    assert 'name="date_limite_avis_date"' in html and 'name="date_limite_avis_heure"' in html
