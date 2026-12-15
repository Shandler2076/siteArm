"""Publications du Bureau National de Commandement (décision du mainteneur du 15/12/2026) :
photos du diaporama de l'accueil et « Informations » (actualités) en bas de la page d'accueil.

Qui publie : le Président et le Secrétaire national d'office, et toute fonction nationale dont
la case « Publications » est cochée dans « Fonctions et droits »."""

import datetime
import io
from html import unescape

import pytest
from django.test import Client, RequestFactory
from django.utils import timezone
from PIL import Image

from apps.journal.models import EntreeJournal
from apps.publications import services as s
from apps.publications.models import Information, PhotoAccueil
from apps.publications.tests.conftest import image, pdf


def _client(membre=None):
    c = Client()
    if membre is not None:
        c.force_login(membre.compte)
    return c


def _html(r):
    return unescape(r.content.decode())


# --- Qui publie --------------------------------------------------------------------------------
def test_president_et_secretaire_national_publient_d_office(bnc):
    assert bnc["president"].compte.has_perm("publications.publier")
    assert bnc["sn"].compte.has_perm("publications.publier")
    assert not bnc["tn"].compte.has_perm("publications.publier")
    assert not bnc["m1"].compte.has_perm("publications.publier")


def test_la_case_publications_donne_le_droit(bnc):
    from apps.bureaux.models import Fonction

    Fonction.objects.filter(nom="Trésorier national").update(droit_publications=True)
    compte = type(bnc["tn"].compte).objects.get(pk=bnc["tn"].compte.pk)  # sans cache
    assert compte.has_perm("publications.publier")


def test_la_case_figure_dans_fonctions_et_droits(bnc):
    html = _html(_client(bnc["president"]).get("/bureau/bn/fonctions/"))
    assert "publications" in html.lower()


def test_menu_administration(bnc):
    from apps.bureaux.menu import construire_menu

    def libelles(membre):
        r = RequestFactory().get("/")
        r.user = membre.compte
        return [
            lien.libelle for g in construire_menu(r) for lien in g.liens if hasattr(lien, "url")
        ]

    assert {"Photos de l'accueil", "Informations"} <= set(libelles(bnc["sn"]))
    assert "Photos de l'accueil" not in libelles(bnc["tn"])


# --- Photos de l'accueil -----------------------------------------------------------------------
def test_les_quatre_photos_actuelles_sont_reprises(db):
    photos = list(s.photos_visibles())
    assert len(photos) == 4
    assert all(p.fichier_statique.startswith("img/photos/") for p in photos)
    assert all(p.accord_atteste for p in photos)


def test_ajouter_une_photo_exige_l_accord_des_personnes(bnc):
    with pytest.raises(s.PublicationRefusee, match="accord"):
        s.ajouter_photo(image(), legende="Fête", credit="", accord=False, par=bnc["sn"].compte)


def test_photo_reduite_et_sans_donnees_cachees(bnc):
    p = s.ajouter_photo(
        image(gps=True), legende="Fête 2026", credit="JFK", accord=True, par=bnc["sn"].compte
    )
    with p.fichier.open("rb") as f:
        im = Image.open(io.BytesIO(f.read()))
        assert max(im.size) <= 1920
        exif = im.getexif()
    assert 0x8825 not in exif and 0x010F not in exif  # ni position GPS, ni appareil
    e = EntreeJournal.objects.filter(action="photo_accueil_ajoutee").latest("pk")
    assert e.details["legende"] == "Fête 2026"


def test_seulement_jpeg_ou_png(bnc):
    with pytest.raises(s.PublicationRefusee, match="JPEG ou PNG"):
        s.ajouter_photo(image("GIF"), legende="x", credit="", accord=True, par=bnc["sn"].compte)


def test_refus_sans_le_droit(bnc):
    from django.core.exceptions import PermissionDenied

    with pytest.raises(PermissionDenied):
        s.ajouter_photo(image(), legende="x", credit="", accord=True, par=bnc["tn"].compte)


def test_diaporama_de_l_accueil_suit_l_ordre_et_la_visibilite(bnc):
    for p in PhotoAccueil.objects.all():
        s.modifier_photo(p, visible=False, par=bnc["sn"].compte)
    a = s.ajouter_photo(image(), legende="A", credit="", accord=True, par=bnc["sn"].compte)
    b = s.ajouter_photo(image("PNG"), legende="B", credit="", accord=True, par=bnc["sn"].compte)
    s.modifier_photo(b, ordre=0, par=bnc["sn"].compte)
    s.modifier_photo(a, ordre=1, par=bnc["sn"].compte)
    html = _html(_client().get("/"))
    diapo = html[html.index('class="diaporama"') :]
    assert diapo.index(f"/accueil/photos/{b.pk}/") < diapo.index(f"/accueil/photos/{a.pk}/")
    s.modifier_photo(a, visible=False, par=bnc["sn"].compte)
    assert f"/accueil/photos/{a.pk}/" not in _html(_client().get("/"))


def test_image_publique_seulement_si_visible(bnc):
    p = s.ajouter_photo(image(), legende="A", credit="", accord=True, par=bnc["sn"].compte)
    r = _client().get(f"/accueil/photos/{p.pk}/")
    assert r.status_code == 200 and r["Content-Type"] == "image/jpeg"
    s.modifier_photo(p, visible=False, par=bnc["sn"].compte)
    assert _client().get(f"/accueil/photos/{p.pk}/").status_code == 404
    # Celui qui publie la voit encore (pour la remettre).
    assert _client(bnc["sn"]).get(f"/accueil/photos/{p.pk}/").status_code == 200


def test_photo_reprise_servie_depuis_le_site(db):
    p = s.photos_visibles().first()
    r = _client().get(f"/accueil/photos/{p.pk}/")
    assert r.status_code == 200 and r["Content-Type"] == "image/jpeg"


def test_page_de_gestion_des_photos(bnc):
    url = "/publications/photos/"
    assert _client(bnc["tn"]).get(url).status_code == 403
    sn = _client(bnc["sn"])
    r = sn.post(
        url,
        {
            "action": "ajouter",
            "legende": "Culte",
            "credit": "BN",
            "accord": "on",
            "fichier": image(),
        },
    )
    assert r.status_code == 302
    assert "Culte" in _html(sn.get(url))


# --- Informations ------------------------------------------------------------------------------
def test_publier_et_lire_une_information(bnc):
    info = s.publier_information(
        titre="Fête annuelle",
        texte="Rendez-vous **samedi** à Porto-Novo.\n\n<script>alert(1)</script>",
        par=bnc["sn"].compte,
    )
    html = _html(_client().get("/"))
    bloc = html[html.index('id="informations"') :]
    assert "Fête annuelle" in bloc and f"/informations/{info.pk}/" in bloc
    brut = _client().get(f"/informations/{info.pk}/").content.decode()
    assert "<b>samedi</b>" in brut
    assert "<script>alert(1)</script>" not in brut  # texte échappé, jamais exécuté
    assert "&lt;script&gt;" in brut
    e = EntreeJournal.objects.filter(action="information_publiee").latest("pk")
    assert e.details["titre"] == "Fête annuelle"


def test_informations_en_bas_de_l_accueil(bnc):
    s.publier_information(titre="Annonce", texte="Texte", par=bnc["sn"].compte)
    html = _html(_client().get("/"))
    assert html.index('id="espace-membres"') < html.index('id="informations"')
    assert html.index('id="informations"') < html.index("</main>")


def test_ordre_epinglee_puis_recentes_et_date_de_fin(bnc):
    par = bnc["sn"].compte
    vieille = s.publier_information(titre="Vieille", texte="x", par=par)
    Information.objects.filter(pk=vieille.pk).update(
        date_publication=timezone.now() - datetime.timedelta(days=5)
    )
    recente = s.publier_information(titre="Récente", texte="x", par=par)
    epinglee = s.publier_information(titre="Épinglée", texte="x", epinglee=True, par=par)
    Information.objects.filter(pk=epinglee.pk).update(
        date_publication=timezone.now() - datetime.timedelta(days=9)
    )
    finie = s.publier_information(
        titre="Finie",
        texte="x",
        date_fin=timezone.localdate() - datetime.timedelta(days=1),
        par=par,
    )
    masquee = s.publier_information(titre="Masquée", texte="x", par=par)
    s.modifier_information(masquee, visible=False, par=par)
    titres = [i.titre for i in s.informations_publiques()]
    assert titres == ["Épinglée", "Récente", "Vieille"]
    assert _client().get(f"/informations/{finie.pk}/").status_code == 404
    assert _client().get(f"/informations/{masquee.pk}/").status_code == 404
    assert recente.pk


def test_information_avec_image_et_document_pdf(bnc):
    info = s.publier_information(
        titre="Programme",
        texte="Voir le document.",
        image=image(gps=True),
        document=pdf(),
        par=bnc["sn"].compte,
    )
    r = _client().get(f"/informations/{info.pk}/document/")
    assert r.status_code == 200 and r["Content-Type"] == "application/pdf"
    r = _client().get(f"/informations/{info.pk}/image/")
    assert r.status_code == 200 and r["Content-Type"] == "image/jpeg"
    with pytest.raises(s.PublicationRefusee, match="PDF"):
        s.publier_information(
            titre="x", texte="x", document=image(nom="faux.pdf"), par=bnc["sn"].compte
        )


def test_toutes_les_informations(bnc):
    for n in range(8):
        s.publier_information(titre=f"Info {n}", texte="x", par=bnc["sn"].compte)
    accueil = _html(_client().get("/"))
    assert accueil.count('class="information"') <= 5 and "/informations/" in accueil
    assert all(f"Info {n}" in _html(_client().get("/informations/")) for n in range(8))


def test_page_de_gestion_des_informations(bnc):
    url = "/publications/informations/"
    assert _client(bnc["m1"]).get(url).status_code == 403
    sn = _client(bnc["sn"])
    r = sn.post(url, {"titre": "Avis", "texte": "Bonjour", "date_fin": ""})
    assert r.status_code == 302
    info = Information.objects.get(titre="Avis")
    r = sn.post(
        f"/publications/informations/{info.pk}/",
        {"titre": "Avis modifié", "texte": "Bonjour", "visible": "on"},
    )
    assert r.status_code == 302
    info.refresh_from_db()
    assert info.titre == "Avis modifié"
