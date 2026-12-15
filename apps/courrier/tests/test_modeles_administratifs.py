import datetime
import io
from html import unescape
from zipfile import ZipFile

from django.test import Client
from docx import Document
from pypdf import PdfReader

from apps.bureaux.perimetre import Niveau, Unite
from apps.courrier import services
from apps.courrier.models import FormeDocument

NATIONAL = Unite(Niveau.NATIONAL, None)


def _client(membre):
    client = Client()
    client.force_login(membre.compte)
    return client


def _texte_pdf(contenu):
    return " ".join(
        " ".join(page.extract_text() for page in PdfReader(io.BytesIO(contenu)).pages).split()
    )


def _texte_docx(contenu):
    document = Document(io.BytesIO(contenu))
    paragraphes = list(document.paragraphs)
    tableaux = list(document.tables)
    for section in document.sections:
        paragraphes.extend(section.header.paragraphs)
        tableaux.extend(section.header.tables)
        paragraphes.extend(section.footer.paragraphs)
        tableaux.extend(section.footer.tables)
    textes = [p.text for p in paragraphes]
    for tableau in tableaux:
        textes.extend(cell.text for ligne in tableau.rows for cell in ligne.cells)
    return " ".join(" ".join(textes).split())


def test_exports_word_et_pdf_des_quatre_formes_administratives(bn):
    p1 = f"paroisse-{bn['P1'].pk}"
    expediteur = bn["sn"].compte
    formes = [
        (
            services.preparer(
                unite=NATIONAL,
                nature="lettre",
                forme=FormeDocument.LETTRE_SERVICES,
                objet="Organisation du pèlerinage",
                references="Réf. : BNC/2026/12",
                texte=(
                    "La réunion préparatoire aura lieu le 18 décembre. "
                    "**Cette consigne est importante**, *fraternelle* et __nécessaire__."
                ),
                bureaux=[p1],
                par=expediteur,
            ),
            "La réunion préparatoire",
        ),
        (
            services.preparer(
                unite=NATIONAL,
                nature="lettre",
                forme=FormeDocument.LETTRE_PERSONNELLE,
                objet="Remerciements",
                adresse_expediteur="Porto-Novo\nBureau National de Commandement",
                formule_appel="Monsieur le Chef,",
                introduction="Je vous remercie pour votre accueil.",
                developpement="Votre aide a facilité la rencontre.",
                conclusion="Recevez mes salutations fraternelles.",
                bureaux=[p1],
                par=expediteur,
            ),
            "salutations fraternelles",
        ),
        (
            services.preparer(
                unite=NATIONAL,
                nature="autre",
                titre="NOTE DE SERVICE",
                forme=FormeDocument.NOTE_SERVICE,
                objet="Réunion des responsables",
                adresse="Aux responsables des bureaux",
                directive="Chaque responsable transmettra la liste des participants.",
                date_effet=datetime.date(2026, 12, 15),
                texte="Présence obligatoire.",
                ampliations="Président\nSecrétaire national",
                bureaux=[p1],
                par=expediteur,
            ),
            "15 décembre 2026",
        ),
        (
            services.preparer(
                unite=NATIONAL,
                nature="autre",
                titre="COMPTE RENDU DE RÉUNION",
                forme=FormeDocument.COMPTE_RENDU,
                objet="Séance du comité",
                date_reunion=datetime.date(2026, 12, 10),
                heure_debut="09 h 00",
                lieu_reunion="Porto-Novo",
                president_seance="Président du comité",
                secretaire_seance="Secrétaire de séance",
                presents="Afi\nKossi",
                absents="Yao",
                ordre_du_jour="Préparation de la fête",
                decisions="Valider le programme.",
                heure_levee="11 h 30",
                bureaux=[p1],
                par=expediteur,
            ),
            "Préparation de la fête",
        ),
    ]

    client = _client(bn["sn"])
    for courrier, attendu in formes:
        docx = client.get(f"/courrier/c/{courrier.pk}.docx")
        assert docx.status_code == 200
        assert docx["Content-Type"] == (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        assert "attachment" in docx["Content-Disposition"]
        texte = _texte_docx(docx.content)
        assert attendu in texte
        assert "BUREAU NATIONAL DE COMMANDEMENT" in texte.upper()
        assert "CONGREGATION CHRETIENNE DE L'ORDRE SACRE ETERNEL" in texte
        assert "COMITE NATIONAL DE COORDINATION" in texte
        assert "République du Bénin" not in texte

        detail = client.get(f"/courrier/c/{courrier.pk}/")
        assert detail.status_code == 200
        assert f"/courrier/c/{courrier.pk}.docx" in detail.content.decode()
        document = Document(io.BytesIO(docx.content))
        if courrier.forme == FormeDocument.LETTRE_SERVICES:
            runs = [run for paragraphe in document.paragraphs for run in paragraphe.runs]
            assert any(run.text == "Cette consigne est importante" and run.bold for run in runs)
            assert any(run.text == "fraternelle" and run.italic for run in runs)
            assert any(run.text == "nécessaire" and run.underline for run in runs)
        assert document.styles["Normal"].font.size.pt == 12
        assert abs(document.sections[0].left_margin.cm - 2.5) < 0.01

        with ZipFile(io.BytesIO(docx.content)) as archive:
            images = [
                archive.read(nom)
                for nom in archive.namelist()
                if nom.startswith("word/media/")
            ]
        from apps.courrier.pdf import LOGO_AS, LOGO_EN_TETE

        assert LOGO_EN_TETE.read_bytes() in images
        assert LOGO_AS.read_bytes() in images

        pdf = client.get(f"/courrier/c/{courrier.pk}.pdf")
        assert pdf.status_code == 200 and pdf["Content-Type"] == "application/pdf"
        assert attendu in _texte_pdf(pdf.content)

def test_lettre_administrative_garde_l_entete_de_l_eglise(bn):
    courrier = services.preparer(
        unite=NATIONAL,
        nature="lettre",
        forme=FormeDocument.LETTRE_SERVICES,
        objet="Organisation du pèlerinage",
        references="Réf. : BNC/2026/12",
        texte="La réunion préparatoire aura lieu le 18 décembre.",
        bureaux=[f"paroisse-{bn['P1'].pk}"],
        par=bn["sn"].compte,
    )

    from apps.courrier.pdf import courrier_pdf

    rendu = _texte_pdf(courrier_pdf(courrier))
    assert "BUREAU NATIONAL DE COMMANDEMENT" in rendu
    assert "CONGREGATION CHRETIENNE DE L'ORDRE SACRE ETERNEL" in rendu
    assert "COMITE NATIONAL DE COORDINATION" in rendu
    assert "Réf. : BNC/2026/12" in rendu
    assert "La réunion préparatoire" in rendu
    assert "République du Bénin" not in rendu


def test_lettre_personnelle_et_note_de_service_affichent_leurs_champs(bn):
    personnelle = services.preparer(
        unite=NATIONAL,
        nature="lettre",
        forme=FormeDocument.LETTRE_PERSONNELLE,
        objet="Remerciements",
        adresse_expediteur="Porto-Novo\nBureau National de Commandement",
        formule_appel="Monsieur le Chef,",
        introduction="Je vous remercie pour votre accueil.",
        developpement="Votre aide a facilité la rencontre.",
        conclusion="Recevez mes salutations fraternelles.",
        bureaux=[f"paroisse-{bn['P1'].pk}"],
        par=bn["sn"].compte,
    )
    note = services.preparer(
        unite=NATIONAL,
        nature="autre",
        titre="NOTE DE SERVICE",
        forme=FormeDocument.NOTE_SERVICE,
        objet="Réunion des responsables",
        adresse="Aux responsables des bureaux",
        directive="Chaque responsable transmettra la liste des participants.",
        date_effet=datetime.date(2026, 12, 15),
        texte="Présence obligatoire.",
        ampliations="Président\nSecrétaire national",
        bureaux=[f"paroisse-{bn['P1'].pk}"],
        par=bn["sn"].compte,
    )

    from apps.courrier.pdf import courrier_pdf

    texte_personnelle = _texte_pdf(courrier_pdf(personnelle))
    texte_note = _texte_pdf(courrier_pdf(note))
    assert "Bureau National de Commandement" in texte_personnelle
    assert "Monsieur le Chef" in texte_personnelle
    assert "salutations fraternelles" in texte_personnelle
    assert "NOTE DE SERVICE" in texte_note
    assert "15 décembre 2026" in texte_note
    assert "liste des participants" in texte_note
    assert "Ampliations" in texte_note


def test_compte_rendu_presente_les_informations_et_les_deux_signataires(bn):
    compte_rendu = services.preparer(
        unite=NATIONAL,
        nature="autre",
        titre="COMPTE RENDU DE RÉUNION",
        forme=FormeDocument.COMPTE_RENDU,
        objet="Séance du comité",
        date_reunion=datetime.date(2026, 12, 10),
        heure_debut="09 h 00",
        lieu_reunion="Porto-Novo",
        president_seance="Président du comité",
        secretaire_seance="Secrétaire de séance",
        presents="Afi\nKossi",
        absents="Yao",
        ordre_du_jour="Préparation de la fête",
        decisions="Valider le programme.",
        heure_levee="11 h 30",
        bureaux=[f"paroisse-{bn['P1'].pk}"],
        par=bn["sn"].compte,
    )

    from apps.courrier.pdf import courrier_pdf

    rendu = _texte_pdf(courrier_pdf(compte_rendu))
    assert "COMPTE RENDU DE RÉUNION" in rendu
    assert "10 décembre 2026" in rendu
    assert "09 h 00" in rendu and "11 h 30" in rendu
    assert "Président du comité" in rendu
    assert "Secrétaire de séance" in rendu
    assert "Préparation de la fête" in rendu


def test_formulaire_nouveau_propose_les_modeles_normes(bn):
    html = unescape(_client(bn["sn"]).get("/courrier/national/nouveau/").content.decode())
    for valeur in (
        "lettre-services",
        "lettre-personnelle",
        "note-service",
        "compte-rendu",
    ):
        assert f'name="nouveau_type" value="{valeur}"' in html
