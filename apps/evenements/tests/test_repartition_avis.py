import datetime

import pytest
from django.core.exceptions import PermissionDenied
from django.http import QueryDict

from apps.bureaux.models import Niveau
from apps.bureaux.perimetre import Unite
from apps.evenements.models import AffectationSectionAvis, EtatAvis
from apps.evenements.services import (
    EvenementRefuse,
    affecter_membre_avis,
    cloturer_repartition_avis,
    configurer_regle_section,
    statistiques_repartition_avis,
)


@pytest.fixture
def avis_consolide(evenement_avis, monde, compte_technique):
    from apps.evenements.services import (
        centraliser_avis,
        repartir_quotas,
        soumettre_candidats,
    )

    avis = evenement_avis.avis_membres
    repartir_quotas(
        avis,
        None,
        {f"region-{monde['HOULENOU'].pk}": 2, f"region-{monde['WEME'].pk}": 1},
        par=compte_technique,
    )
    for region, allocations in (
        (monde["HOULENOU"], {"Ekpe A": 2, "Ekpe B": 0}),
        (monde["WEME"], {"Dangbo A": 1}),
    ):
        repartir_quotas(
            avis,
            Unite(Niveau.REGION, region),
            {f"circuit-{monde[nom].pk}": quota for nom, quota in allocations.items()},
            par=compte_technique,
        )
    for circuit, paroisses in (
        ("Ekpe A", {"P1": 1, "P2": 1}),
        ("Ekpe B", {"P3": 0}),
        ("Dangbo A", {"P4": 1}),
    ):
        repartir_quotas(
            avis,
            Unite(Niveau.CIRCUIT, monde[circuit]),
            {f"paroisse-{monde[nom].pk}": quota for nom, quota in paroisses.items()},
            par=compte_technique,
        )
    for paroisse, membre in (
        ("P1", monde["m1"]),
        ("P2", monde["m2"]),
        ("P3", None),
        ("P4", monde["m4"]),
    ):
        soumettre_candidats(avis, monde[paroisse], [membre] if membre else [], par=compte_technique)
    for circuit, retenus in (
        ("Ekpe A", [monde["m1"]]),
        ("Ekpe B", []),
        ("Dangbo A", [monde["m4"]]),
    ):
        centraliser_avis(avis, Unite(Niveau.CIRCUIT, monde[circuit]), retenus, par=compte_technique)
    for region, retenus in (
        ("HOULENOU", [monde["m1"]]),
        ("WEME", [monde["m4"]]),
    ):
        centraliser_avis(avis, Unite(Niveau.REGION, monde[region]), retenus, par=compte_technique)
    centraliser_avis(avis, None, [monde["m1"], monde["m4"]], par=compte_technique)
    return avis


def test_criteres_filtrent_et_liste_attente_est_statistique(
    avis_consolide, evenement_avis, monde, compte_technique
):
    from apps.membres.models import Membre

    culte, parking = evenement_avis.sessions.order_by("ordre")
    Membre.objects.filter(pk=monde["m1"].pk).update(
        date_naissance=datetime.date(1990, 1, 1), sexe="M", grade=3
    )
    Membre.objects.filter(pk=monde["m4"].pk).update(
        date_naissance=datetime.date(2010, 1, 1), sexe="F", grade=3
    )
    configurer_regle_section(
        avis_consolide,
        culte,
        par=compte_technique,
        sexes_autorises=["M"],
        age_minimum=18,
        grade_minimum=2,
    )
    configurer_regle_section(
        avis_consolide,
        parking,
        par=compte_technique,
        sexes_autorises=["M"],
        age_minimum=22,
        grade_minimum=2,
    )

    affecter_membre_avis(avis_consolide, monde["m1"], culte, par=compte_technique)
    with pytest.raises(EvenementRefuse, match="éligible"):
        affecter_membre_avis(avis_consolide, monde["m4"], parking, par=compte_technique)

    stats = statistiques_repartition_avis(avis_consolide, par=compte_technique)
    assert stats[culte.pk]["total"] == 1
    assert stats[culte.pk]["hommes"] == 1 and stats[culte.pk]["femmes"] == 0
    assert stats[culte.pk]["regions"] == {"03 — HOULENOU": 1}
    assert stats[parking.pk]["total"] == 0
    assert [c.candidature.membre for c in stats["attente"]] == [monde["m4"]]


def test_liste_definitive_verrouille_les_affectations(
    avis_consolide, evenement_avis, monde, compte_technique
):
    culte, parking = evenement_avis.sessions.order_by("ordre")
    for session in (culte, parking):
        configurer_regle_section(avis_consolide, session, par=compte_technique)
    affecter_membre_avis(avis_consolide, monde["m1"], culte, par=compte_technique)
    cloturer_repartition_avis(avis_consolide, par=compte_technique)
    avis_consolide.refresh_from_db()
    assert avis_consolide.etat == EtatAvis.CLOS
    with pytest.raises(EvenementRefuse, match="clôturée"):
        affecter_membre_avis(avis_consolide, monde["m1"], parking, par=compte_technique)


def test_page_repartition_utilise_cases_et_refuse_plusieurs_sections(
    avis_consolide, evenement_avis, monde, client_technique, compte_technique
):
    culte, parking = evenement_avis.sessions.order_by("ordre")
    for session in (culte, parking):
        configurer_regle_section(avis_consolide, session, par=compte_technique)

    url = f"/evenements/avis/{avis_consolide.pk}/repartition/"
    html = client_technique.get(url).content.decode()
    assert f'name="sections_{monde["m1"].pk}"' in html
    assert "Répartition interactive" in html

    identifiant = str(monde["m1"].pk)
    multiples = QueryDict("", mutable=True)
    multiples["action"] = "affecter"
    multiples.appendlist(f"sections_{identifiant}", str(culte.pk))
    multiples.appendlist(f"sections_{identifiant}", str(parking.pk))
    affectations_initiales = list(
        AffectationSectionAvis.objects.filter(avis=avis_consolide)
        .order_by("candidature_id")
        .values_list("candidature_id", "session_id")
    )
    retour = client_technique.post(
        url,
        multiples.urlencode(),
        content_type="application/x-www-form-urlencoded",
    )
    assert retour.status_code == 302
    assert (
        list(
            AffectationSectionAvis.objects.filter(avis=avis_consolide)
            .order_by("candidature_id")
            .values_list("candidature_id", "session_id")
        )
        == affectations_initiales
    )

    client_technique.post(
        url,
        {"action": "affecter", f"sections_{identifiant}": str(culte.pk)},
    )
    affectations = {
        affectation.candidature.membre_id: affectation
        for affectation in AffectationSectionAvis.objects.filter(avis=avis_consolide)
    }
    assert affectations[monde["m1"].pk].session == culte
    assert affectations[monde["m4"].pk].session is None


def test_seul_le_bn_configure_les_criteres(avis_consolide, evenement_avis, monde):
    culte = evenement_avis.sessions.first()

    with pytest.raises(PermissionDenied):
        configurer_regle_section(avis_consolide, culte, par=monde["sec_p1"].compte)
