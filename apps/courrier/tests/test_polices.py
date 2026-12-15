"""Polices du courrier (décision du 15/12/2026) : beaucoup plus de choix, « comme dans Word ».

Les polices de Word appartiennent à Microsoft : on ajoute des polices libres (licence OFL), dont
des équivalents (Carlito pour Calibri, Caladea pour Cambria). En français, toutes sont proposées ;
en goun, seulement celles qui posent correctement ẹ ọ ṣ et les tons (vérifié à l'œil, dans un
vrai PDF, le 15/12/2026) : Charis SIL, Gentium Plus, Noto Serif, Andika, Lato."""

from html import unescape
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client

from apps.courrier.models import POLICES_GOUN, Langue, Police

DOSSIER = Path(settings.BASE_DIR) / "static/fonts/courrier"
GOUN = "ẹẸọỌṣṢ́̀̃̂"


def test_seize_polices_en_quatre_styles():
    from apps.courrier.pdf import FICHIERS_POLICES

    assert len(Police.values) == 16
    assert set(FICHIERS_POLICES) == set(Police.values)
    for cle, fichiers in FICHIERS_POLICES.items():
        assert len(fichiers) == 4, cle
        for nom in fichiers:
            assert (DOSSIER / f"{nom}.ttf").exists(), nom
    licences = (DOSSIER / "LICENCES.txt").read_text(encoding="utf-8")
    for famille in ("Andika", "Lato", "Carlito", "Caladea", "Comic Neue", "Courier Prime"):
        assert famille in licences


def test_polices_du_goun():
    assert set(POLICES_GOUN) == {"charis", "gentium", "noto_serif", "andika", "lato"}
    # Chaque police du goun a bien les lettres et les tons (dans ses quatre styles).
    from reportlab.pdfbase.ttfonts import TTFontFace

    from apps.courrier.pdf import FICHIERS_POLICES

    for cle in POLICES_GOUN:
        for nom in FICHIERS_POLICES[cle]:
            face = TTFontFace(str(DOSSIER / f"{nom}.ttf"))
            assert all(ord(c) in face.charToGlyph for c in GOUN), nom


def test_chaque_police_s_installe_pour_le_pdf():
    from apps.courrier.pdf import police_courrier

    for cle in Police.values:
        assert police_courrier(cle)


def test_le_goun_refuse_une_police_qui_ne_pose_pas_les_tons():
    from apps.courrier.services import CourrierRefuse, _presentation

    with pytest.raises(CourrierRefuse, match="goun"):
        _presentation(Langue.GOUN, "liberation_serif", 12, False)
    assert _presentation(Langue.GOUN, "andika", 12, False)["police"] == "andika"
    assert _presentation(Langue.FRANCAIS, "comic_neue", 12, False)["police"] == "comic_neue"


def test_apercu_a_l_ecran_pour_toutes_les_polices():
    from apps.courrier.views import FAMILLES_APERCU

    assert set(FAMILLES_APERCU) == set(Police.values)
    css = (Path(settings.BASE_DIR) / "static/css/site.css").read_text(encoding="utf-8")
    for famille in FAMILLES_APERCU.values():
        assert f'font-family: "{famille}"; src:' in css, famille


def test_le_formulaire_marque_les_polices_du_goun(bn):
    c = Client()
    c.force_login(bn["sn"].compte)
    donnees = {
        "type_document": "courrier",
        "mode": "redige",
        "lieu": "Porto-Novo",
        "bureaux": [f"paroisse-{bn['P1'].pk}"],
        "action_etape": "redaction",
    }
    html = unescape(c.post("/courrier/national/nouveau/", donnees).content.decode())
    for cle in Police.values:
        assert f'value="{cle}"' in html
    for cle in POLICES_GOUN:
        assert f'value="{cle}" data-goun' in html
    assert 'value="liberation_serif" data-goun' not in html
    # Les correspondances de l'aperçu viennent du serveur (une seule liste à tenir).
    assert "familles-apercu" in html
