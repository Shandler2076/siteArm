"""Pages de la trésorerie : droits, parcours de paiement simulé, confidentialité."""

import io
from html import unescape

import pytest
from django.test import Client

from apps.cotisations.models import Versement
from apps.tresorerie import services as s
from apps.tresorerie.models import Contribution, Paiement


def _c(membre):
    c = Client()
    c.force_login(membre.compte)
    return c


def _h(r):
    return unescape(r.content.decode())


def test_membre_paie_ses_mois_jusqu_au_recu(tresoriers, ouvert):
    m1 = tresoriers["m1"]
    c = _c(m1)
    assert "Payer par mobile money" in _h(c.get("/cotisations/moi/"))
    r = c.post("/tresorerie/payer/", {"nombre": "1"})
    p = Paiement.objects.get()
    assert r.status_code == 302 and r.url == f"/tresorerie/paiement/{p.reference}/"
    assert "simulée" in _h(c.get(r.url))
    c.post(r.url, {"action": "confirmer"})
    assert Versement.objects.filter(membre=m1, mode="mobile_money").count() == 1
    # Un autre membre ne voit pas ce paiement.
    assert _c(tresoriers["m2"]).get(r.url).status_code == 404


def test_payer_pour_un_autre_confirmation_reduite(tresoriers, ouvert):
    m1, m2 = tresoriers["m1"], tresoriers["m2"]
    html = _h(_c(m2).get("/tresorerie/payer-pour/", {"matricule": m1.matricule}))
    assert "Test A." in html  # prénom + initiale du nom
    assert m1.nom_complet not in html and m1.telephone not in html
    r = _c(m2).post(
        "/tresorerie/payer-pour/", {"matricule": m1.matricule, "confirmer": "1", "nombre": "1"}
    )
    assert r.status_code == 302 and Paiement.objects.get().objet["lignes"][0]["membre"] == m1.pk


def test_espace_tresorerie_droits(tresoriers):
    p1 = f"/tresorerie/paroisse-{tresoriers['P1'].pk}/"
    html = _h(_c(tresoriers["tresorier"]).get(p1))
    assert "Payer pour des membres" in html
    html = _h(_c(tresoriers["sec_p1"]).get(p1))
    assert "lecture seule" in html and "Payer pour des membres" not in html
    assert _c(tresoriers["m1"]).get(p1).status_code == 404
    assert _c(tresoriers["sec_p1"]).get(f"{p1}payer-membres/").status_code == 403


def test_tresorier_paie_pour_plusieurs_membres(tresoriers, ouvert):
    t = tresoriers
    c = _c(t["tresorier"])
    url = f"/tresorerie/paroisse-{t['P1'].pk}/payer-membres/"
    r = c.post(url, {f"n{t['m1'].pk}": "1", f"n{t['sec_p1'].pk}": "2"})
    p = Paiement.objects.get()
    assert r.status_code == 302 and p.montant == 300
    c.post(f"/tresorerie/paiement/{p.reference}/", {"action": "confirmer"})
    assert Versement.objects.filter(mode="mobile_money").count() == 2


def test_bn_cree_une_cotisation_et_bureau_paie_en_son_nom(tresoriers, client_technique):
    r = client_technique.post(
        "/tresorerie/bn/speciales/",
        {
            "libelle": "Contribution des paroisses",
            "type_montant": "fixe",
            "montant_fixe": "5000",
            "bureaux": ["paroisse"],
        },
    )
    assert r.status_code == 302
    cs = s.CotisationSpeciale.objects.get()
    c = _c(tresoriers["tresorier"])
    cle = f"paroisse-{tresoriers['P1'].pk}"
    assert "Payer au nom de" in _h(c.get(f"/tresorerie/{cle}/"))
    r = c.post(
        f"/tresorerie/speciale/{cs.pk}/payer/", {"bureau": cle, "type": "bureau", "montant": "5000"}
    )
    p = Paiement.objects.get()
    c.post(f"/tresorerie/paiement/{p.reference}/", {"action": "confirmer"})
    q = Contribution.objects.get()
    assert q.unite_cle == cle
    r = c.get(f"/tresorerie/quittance/{q.pk}.pdf")
    assert r.status_code == 200
    from pypdf import PdfReader

    from apps.membres.tests.test_entete_commun import marques_presentes

    texte = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)
    assert marques_presentes(texte)
    # Le secrétaire d'une autre paroisse ne peut pas payer au nom de P1.
    autre = _c(tresoriers["sec_p1"])
    r = autre.post(f"/tresorerie/speciale/{cs.pk}/payer/", {"bureau": cle, "montant": "1"})
    assert r.status_code == 403
    assert _c(tresoriers["m4"]).get(f"/tresorerie/quittance/{q.pk}.pdf").status_code == 404


@pytest.mark.parametrize("qui", ["m1", "tresorier", "sec_p1"])
def test_pages_bn_reservees(tresoriers, qui):
    c = _c(tresoriers[qui])
    for url in (
        "/tresorerie/bn/speciales/",
        "/tresorerie/bn/numeros/",
        "/tresorerie/bn/reversements/",
    ):
        assert c.get(url).status_code == 403, url


def test_reversements_roles(tresoriers, ouvert):
    import datetime

    from django.utils import timezone

    t = tresoriers
    s.confirmer_paiement(s.initier_paiement_mensuel(t["m1"].compte, [(t["m1"], 1)]))
    mois_dernier = (timezone.localdate().replace(day=1) - datetime.timedelta(days=1)).replace(day=1)
    Versement.objects.update(date_versement=mois_dernier + datetime.timedelta(days=3))
    url = f"/tresorerie/bn/reversements/?mois={mois_dernier:%Y-%m}"
    html = _h(_c(t["tresorier_national"]).get(url))
    assert "Aperçu des parts dues" in html and "Préparer l'état des reversements" in html
    assert "En attente de préparation par le Trésorier national" in html
    _c(t["tresorier_national"]).post(url, {"action": "preparer", "mois": f"{mois_dernier:%Y-%m}"})
    html = _h(_c(t["president"]).get(url))
    assert "Valider l'état préparé" in html and "Préparer l'état" not in html
    assert "En attente de validation" in html
    html = _h(_c(t["president"]).get("/tresorerie/bn/reversements/?mois=2020-01"))
    assert "Rien à reverser pour ce mois" in html


def test_payer_pour_ne_revele_pas_les_cotisations_ciblees(tresoriers, compte_technique):
    m1, m2 = tresoriers["m1"], tresoriers["m2"]
    s.creer_cotisation_speciale(
        libelle="Réservée aux Capitaines",
        type_montant="fixe",
        montant=1000,
        pour_membres="certains",
        criteres={"region": str(tresoriers["HOULENOU"].pk)},
        par=compte_technique,
    )
    s.creer_cotisation_speciale(
        libelle="Pour tous", type_montant="fixe", montant=500, par=compte_technique
    )
    html = _h(_c(m2).get("/tresorerie/payer-pour/", {"matricule": m1.matricule}))
    assert "Pour tous" in html and "Réservée aux Capitaines" not in html and "reste" not in html


def test_formulaire_bn_montant_devant_son_type_et_cibles(tresoriers, client_technique):
    html = _h(client_technique.get("/tresorerie/bn/speciales/"))
    for nom in ("montant_fixe", "montant_minimum", "montant_suggere", "unites", "bureaux"):
        assert f'name="{nom}"' in html
    assert "Membres désignés" in html and "Unités paroissiales" in html
    client_technique.post(
        "/tresorerie/bn/speciales/",
        {
            "libelle": "Pour une personne",
            "type_montant": "libre",
            "montant_suggere": "1000",
            "certains": "1",
            "membres": [str(tresoriers["m4"].pk)],
        },
    )
    cs = s.CotisationSpeciale.objects.get(libelle="Pour une personne")
    assert cs.membres_designes == [tresoriers["m4"].pk] and cs.montant_suggere == 1000
    assert s.concerne_membre(cs, tresoriers["m4"]) and not s.concerne_membre(cs, tresoriers["m1"])


# --- Corrections de la relecture (13/11/2026) ------------------------------------------------


def test_paiement_d_unite_visible_et_quittance_ouverte(tresoriers, compte_technique, donner_mandat):
    from apps.bureaux.perimetre import Unite

    cs = s.creer_cotisation_speciale(
        libelle="Unités",
        type_montant="fixe",
        montant=5000,
        pour_membres="aucun",
        pour_unites=["paroisse"],
        par=compte_technique,
    )
    p1 = Unite("paroisse", tresoriers["P1"])
    tres = tresoriers["tresorier"]
    s.confirmer_paiement(
        s.initier_paiement_special(tres.compte, cs, 5000, unite=p1, type_payeur="unite")
    )
    q = Contribution.objects.get()
    html = _h(_c(tresoriers["sec_p1"]).get(f"/tresorerie/{p1.cle}/"))
    assert q.quittance in html
    assert _c(tresoriers["sec_p1"]).get(f"/tresorerie/quittance/{q.pk}.pdf").status_code == 200


def test_amende_neutre_pour_un_tiers(tresoriers, compte_technique):
    from apps.mouvements.sanctions import enregistrer_sanction

    m1, m2 = tresoriers["m1"], tresoriers["m2"]
    import datetime as _d

    enregistrer_sanction(
        membre=m1,
        degre=1,
        type="amende",
        date_debut=_d.date(2026, 11, 1),
        motif="Faute X",
        reference="BNC-9",
        par=compte_technique,
        amende=2000,
    )
    amende = s.CotisationSpeciale.objects.get(sanction__isnull=False)
    p = s.initier_paiement_special(m2.compte, amende, 2000, membre=m1)
    assert "01/11/2026" not in p.description and "Faute" not in p.description


def test_pas_d_amende_avec_une_exclusion(tresoriers, compte_technique):
    import datetime as _d

    import pytest as _pytest

    from apps.mouvements.sanctions import MouvementRefuse, enregistrer_sanction

    with _pytest.raises(MouvementRefuse):
        enregistrer_sanction(
            membre=tresoriers["m1"],
            degre=3,
            type="exclusion_definitive",
            date_debut=_d.date(2026, 11, 1),
            motif="Faute",
            reference="BNC-10",
            par=compte_technique,
            amende=1000,
        )
    assert not s.CotisationSpeciale.objects.exists()


def test_quittance_simulee_porte_la_mention(tresoriers, compte_technique):
    """Une quittance de la plateforme simulée ne doit pas pouvoir passer pour un vrai reçu."""
    import io

    from pypdf import PdfReader

    from apps.tresorerie.pdf import quittance_pdf

    cs = s.creer_cotisation_speciale(
        libelle="Essai", type_montant="fixe", montant=1000, par=compte_technique
    )
    m1 = tresoriers["m1"]
    s.confirmer_paiement(s.initier_paiement_special(m1.compte, cs, 1000, membre=m1))
    texte = PdfReader(io.BytesIO(quittance_pdf(Contribution.objects.get()))).pages[0].extract_text()
    assert "SIMULÉ" in texte and "aucun argent" in texte


def _amende(membre, par):
    import datetime as _d

    from apps.mouvements.sanctions import enregistrer_sanction

    enregistrer_sanction(
        membre=membre,
        degre=1,
        type="amende",
        date_debut=_d.date(2026, 11, 1),
        motif="Faute X",
        reference="BNC-9",
        par=par,
        amende=2000,
    )
    return s.CotisationSpeciale.objects.get(sanction__isnull=False)


def test_payer_pour_ne_montre_pas_l_amende_d_un_tiers(tresoriers, compte_technique, ouvert):
    """Faille M3 : voir l'amende d'un autre membre révèle qu'il est sanctionné."""
    m1, m2 = tresoriers["m1"], tresoriers["m2"]
    _amende(m1, compte_technique)
    html = _h(_c(m2).get("/tresorerie/payer-pour/", {"matricule": m1.matricule}))
    assert "Amende" not in html
    # Le membre lui-même la voit toujours.
    html = _h(_c(m1).get("/tresorerie/payer-pour/", {"matricule": m1.matricule}))
    assert "Amende — 2000 F" in html


def test_payer_pour_recherche_journalisee_et_limitee(tresoriers, settings, ouvert):
    from apps.journal.models import RECHERCHE_MATRICULE, EntreeJournal
    from apps.tresorerie.views import confirmation_reduite

    settings.LIMITE_RECHERCHES_MATRICULE = 3
    m1, m2, m3 = tresoriers["m1"], tresoriers["m2"], tresoriers["m3"]
    c = _c(m2)
    vu = confirmation_reduite(m1)
    for _ in range(3):  # la même personne, recherchée trois fois : comptée une fois
        assert vu in _h(c.get("/tresorerie/payer-pour/", {"matricule": m1.matricule}))
    entrees = EntreeJournal.objects.filter(action=RECHERCHE_MATRICULE, auteur=m2.compte)
    assert entrees.count() == 1 and entrees.first().details["saisi"] == m1.matricule
    c.get("/tresorerie/payer-pour/", {"matricule": m3.matricule})
    c.get("/tresorerie/payer-pour/", {"matricule": "2015-01AS-9999"})
    assert entrees.count() == 3
    html = _h(c.get("/tresorerie/payer-pour/", {"matricule": tresoriers["m4"].matricule}))
    assert confirmation_reduite(tresoriers["m4"]) not in html
    assert "trop de recherches" in html.lower()


def test_payer_pour_confirmer_ne_contourne_pas_la_limite(tresoriers, settings, ouvert):
    """Relecture : une confirmation sans recherche préalable du même matricule est comptée."""
    from apps.journal.models import RECHERCHE_MATRICULE, EntreeJournal
    from apps.tresorerie.views import confirmation_reduite

    settings.LIMITE_RECHERCHES_MATRICULE = 2
    m1, m2, m3 = tresoriers["m1"], tresoriers["m2"], tresoriers["m3"]
    c = _c(m2)
    for m in (m1, m3):
        c.post("/tresorerie/payer-pour/", {"matricule": m.matricule, "confirmer": "1"})
    assert EntreeJournal.objects.filter(action=RECHERCHE_MATRICULE).count() == 2
    html = _h(
        c.post(
            "/tresorerie/payer-pour/",
            {"matricule": "2015-01AS-9999", "confirmer": "1"},
            follow=True,
        )
    )
    assert "trop de recherches" in html.lower()
    # Mais la personne déjà cherchée aujourd'hui peut toujours être payée (pas recomptée).
    html = _h(c.get("/tresorerie/payer-pour/", {"matricule": m1.matricule}))
    assert confirmation_reduite(m1) in html


def test_payer_pour_refuse_une_cotisation_non_proposee(tresoriers, compte_technique, ouvert):
    """Relecture : l'amende d'un tiers ne se devine pas en la « payant » par POST."""
    m1, m2 = tresoriers["m1"], tresoriers["m2"]
    amende = _amende(m1, compte_technique)
    c = _c(m2)
    c.get("/tresorerie/payer-pour/", {"matricule": m1.matricule})
    r = c.post(
        "/tresorerie/payer-pour/",
        {"matricule": m1.matricule, "confirmer": "1", "speciale": amende.pk, "montant": "2000"},
    )
    assert not Paiement.objects.exists()
    # Navigation fluide (16/12/2026) : retour à la page de recherche (GET), sans renvoi.
    assert r.status_code == 302 and r.url == f"/tresorerie/payer-pour/?matricule={m1.matricule}"
    assert "pas possible pour ce membre" in _h(c.get(r.url))


def test_quittance_porte_le_filigrane_paye(tresoriers, compte_technique):
    """Décision du 19/11/2026 : logo en filigrane et « PAYÉ » en grand, en bleu."""
    import io

    from pypdf import PdfReader

    from apps.tresorerie.pdf import quittance_pdf

    cs = s.creer_cotisation_speciale(
        libelle="Essai", type_montant="fixe", montant=1000, par=compte_technique
    )
    m1 = tresoriers["m1"]
    s.confirmer_paiement(s.initier_paiement_special(m1.compte, cs, 1000, membre=m1))
    page = PdfReader(io.BytesIO(quittance_pdf(Contribution.objects.get()))).pages[0]
    assert "PAYÉ" in page.extract_text() and "/XObject" in str(page["/Resources"])
