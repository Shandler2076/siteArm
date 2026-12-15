import pytest
from django.core.exceptions import PermissionDenied

from apps.bureaux.models import Niveau
from apps.bureaux.perimetre import Unite
from apps.evenements.services import (
    EvenementRefuse,
    centraliser_avis,
    liste_avis_bn,
    repartir_quotas,
    soumettre_candidats,
)


def _unite(niveau, objet):
    return Unite(niveau, objet)


def test_avis_suit_la_chaine_et_centralise_les_propositions(
    evenement_avis, monde, compte_technique
):
    avis = evenement_avis.avis_membres
    repartir_quotas(
        avis,
        None,
        {
            f"region-{monde['HOULENOU'].pk}": 2,
            f"region-{monde['WEME'].pk}": 1,
        },
        par=compte_technique,
    )
    repartir_quotas(
        avis,
        _unite(Niveau.REGION, monde["HOULENOU"]),
        {
            f"circuit-{monde['Ekpe A'].pk}": 2,
            f"circuit-{monde['Ekpe B'].pk}": 0,
        },
        par=compte_technique,
    )
    repartir_quotas(
        avis,
        _unite(Niveau.REGION, monde["WEME"]),
        {f"circuit-{monde['Dangbo A'].pk}": 1},
        par=compte_technique,
    )
    for circuit, paroisses in (
        (monde["Ekpe A"], [monde["P1"], monde["P2"]]),
        (monde["Ekpe B"], [monde["P3"]]),
        (monde["Dangbo A"], [monde["P4"]]),
    ):
        repartir_quotas(
            avis,
            _unite(Niveau.CIRCUIT, circuit),
            {f"paroisse-{p.pk}": 1 if p != monde["P3"] else 0 for p in paroisses},
            par=compte_technique,
        )
    for paroisse, membre in (
        (monde["P1"], monde["m1"]),
        (monde["P2"], monde["m2"]),
        (monde["P3"], None),
        (monde["P4"], monde["m4"]),
    ):
        soumettre_candidats(avis, paroisse, [membre] if membre else [], par=compte_technique)

    centraliser_avis(
        avis, _unite(Niveau.CIRCUIT, monde["Ekpe A"]), [monde["m1"]], par=compte_technique
    )
    centraliser_avis(avis, _unite(Niveau.CIRCUIT, monde["Ekpe B"]), [], par=compte_technique)
    centraliser_avis(
        avis, _unite(Niveau.CIRCUIT, monde["Dangbo A"]), [monde["m4"]], par=compte_technique
    )
    centraliser_avis(
        avis, _unite(Niveau.REGION, monde["HOULENOU"]), [monde["m1"]], par=compte_technique
    )
    centraliser_avis(
        avis, _unite(Niveau.REGION, monde["WEME"]), [monde["m4"]], par=compte_technique
    )
    centraliser_avis(avis, None, [monde["m1"], monde["m4"]], par=compte_technique)

    assert [c.membre for c in liste_avis_bn(avis, par=compte_technique)] == [
        monde["m1"],
        monde["m4"],
    ]
    assert not evenement_avis.convocations.exists()


def test_un_bureau_ne_peut_pas_soumettre_un_membre_hors_perimetre(
    evenement_avis, monde, compte_technique
):
    avis = evenement_avis.avis_membres

    with pytest.raises(PermissionDenied):
        soumettre_candidats(avis, monde["P2"], [monde["m2"]], par=monde["sec_p1"].compte)


def test_quota_enfant_ne_peut_pas_depasser_le_quota_parent(evenement_avis, monde, compte_technique):
    avis = evenement_avis.avis_membres

    with pytest.raises(EvenementRefuse, match="quota"):
        repartir_quotas(
            avis,
            None,
            {
                f"region-{monde['HOULENOU'].pk}": 2,
                f"region-{monde['WEME'].pk}": 2,
            },
            par=compte_technique,
        )
