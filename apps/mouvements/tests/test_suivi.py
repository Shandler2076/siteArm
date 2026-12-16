"""Suivi des demandes étape par étape (16/12/2026, inspiré de service-public.bj).

Mutation : demande déposée → avis du circuit de départ → avis de la région de départ →
décision du Bureau National de Commandement. Signalement : déposé → décision.
Le bureau voit la frise sur la page de la demande ; le membre voit SES demandes (« Mes
demandes ») avec les étapes et leurs dates, jamais le contenu des avis.
"""

from datetime import date
from html import unescape

import pytest
from django.test import Client

from apps.mouvements.services import (
    decider_mutation,
    demander_mutation,
    donner_avis,
    signaler,
)
from apps.mouvements.suivi import etapes_mutation, etapes_signalement


def _html(r):
    return unescape(r.content.decode())


def _etats(etapes):
    return [(e.libelle, e.etat) for e in etapes]


@pytest.fixture
def mutation(monde, compte_technique):
    return demander_mutation(
        membre=monde["m1"], paroisse_arrivee=monde["P4"], par=compte_technique, motif="Travail"
    )


def _client(membre):
    membre.compte.doit_changer_mot_de_passe = False
    membre.compte.save(update_fields=["doit_changer_mot_de_passe"])
    c = Client()
    c.force_login(membre.compte)
    return c


def test_etapes_d_une_mutation_au_fil_de_l_eau(mutation, compte_technique):
    assert _etats(etapes_mutation(mutation)) == [
        ("Demande déposée", "faite"),
        ("Avis du circuit de départ", "en_cours"),
        ("Avis de la région de départ", "en_cours"),
        ("Décision du Bureau National de Commandement", "a_venir"),
    ]
    donner_avis(
        mutation=mutation, niveau="circuit", favorable=True, commentaire="", par=compte_technique
    )
    donner_avis(
        mutation=mutation, niveau="region", favorable=False, commentaire="", par=compte_technique
    )
    mutation.refresh_from_db()
    etapes = etapes_mutation(mutation)
    assert [e.etat for e in etapes] == ["faite", "faite", "faite", "en_cours"]
    assert all(e.date for e in etapes[:3])
    decider_mutation(mutation=mutation, valider=True, par=compte_technique, jour=date(2026, 12, 1))
    mutation.refresh_from_db()
    derniere = etapes_mutation(mutation)[-1]
    assert derniere.etat == "faite" and derniere.resultat == "Validée"


def test_decision_sans_attendre_les_avis(mutation, compte_technique):
    decider_mutation(mutation=mutation, valider=False, par=compte_technique, commentaire="Non")
    mutation.refresh_from_db()
    assert [e.etat for e in etapes_mutation(mutation)] == [
        "faite",
        "sautee",
        "sautee",
        "refusee",
    ]


def test_etapes_d_un_signalement(monde, compte_technique):
    sig = signaler(
        membre=monde["m3"],
        type="demission",
        par=compte_technique,
        unite="national",
        date_effet=date(2026, 11, 1),
    )
    assert _etats(etapes_signalement(sig)) == [
        ("Signalement transmis", "faite"),
        ("Décision du Bureau National de Commandement", "en_cours"),
    ]


def test_la_frise_sur_la_page_du_bureau(monde, mutation):
    html = _html(
        _client(monde["sec_p1"]).get(f"/bureau/paroisse-{monde['P1'].pk}/mutations/{mutation.pk}/")
    )
    assert 'class="suivi"' in html and "Avis de la région de départ" in html


def test_mes_demandes_pour_le_membre(monde, mutation, compte_technique):
    donner_avis(
        mutation=mutation,
        niveau="circuit",
        favorable=False,
        commentaire="Secret du bureau",
        par=compte_technique,
    )
    c = _client(monde["m1"])
    html = _html(c.get("/membres/ma-fiche/demandes/"))
    assert "Mutation" in html and "P1" in html and "P4" in html
    assert 'class="suivi"' in html and "Avis du circuit de départ" in html
    # Jamais le contenu des avis : ni le sens, ni le commentaire.
    assert "Secret du bureau" not in html and "éfavorable" not in html


def test_mes_demandes_seulement_les_miennes(monde, mutation):
    html = _html(_client(monde["m2"]).get("/membres/ma-fiche/demandes/"))
    assert "Aucune demande" in html and monde["m1"].matricule not in html


def test_lien_mes_demandes_dans_le_menu_si_besoin(monde, mutation):
    assert "/membres/ma-fiche/demandes/" in _html(_client(monde["m1"]).get("/membres/ma-fiche/"))
    assert "/membres/ma-fiche/demandes/" not in _html(
        _client(monde["m2"]).get("/membres/ma-fiche/")
    )
