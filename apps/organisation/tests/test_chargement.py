import json

import pytest
from django.core.management import CommandError, call_command

from apps.organisation.models import Circuit, Paroisse, Region


def test_chargement_complet(db):
    call_command("charger_territoire")
    # Répertoire des paroisses 2027 (reçu le 26/12/2026), sans le Togo ni la Côte d'Ivoire-Gabon.
    assert Region.objects.count() == 16
    assert Circuit.objects.count() == 113
    assert Paroisse.objects.count() == 388
    assert Region.objects.get(code="01").nom == "PORTO-NOVO"
    assert Region.objects.get(code="07").nom == "WEME ADJOHOUN"
    assert Region.objects.get(code="14").nom == "NORD"
    assert Region.objects.get(code="16").nom == "IFESOWOPO DU NIGERIA"
    assert not Region.objects.filter(nom__icontains="TOGO").exists()
    assert not Region.objects.filter(nom__icontains="IVOIRE").exists()
    assert Region.objects.get(code="03").circuits.filter(nom="PK 10 MARINA").exists()


def test_deux_circuits_tatonnonkon_distincts(db):
    """Le répertoire 2027 nomme deux circuits « Tatonnonkon » (Plateau II, C et D)."""
    call_command("charger_territoire")
    noms = set(Region.objects.get(code="09").circuits.values_list("nom", flat=True))
    assert {"TATONNONKON 1", "TATONNONKON 2"} <= noms


def test_aucun_nom_ni_telephone_de_responsable(db):
    """Seule la structure est reprise : jamais les responsables ni leurs numéros."""
    import re

    from apps.organisation.management.commands.charger_territoire import FICHIER_PAR_DEFAUT

    texte = FICHIER_PAR_DEFAUT.read_text(encoding="utf-8")
    assert not re.search(r"\d{2} \d{2} \d{2} \d{2}", texte)
    assert "Apôtre" not in texte and "Mère Apostolique" not in texte


def test_caracteres_speciaux_conserves(db):
    call_command("charger_territoire")
    assert Circuit.objects.filter(nom="SÔ-TCHANHOUE").exists()
    assert Paroisse.objects.filter(nom="Paroisse Imọlẹ Otito de WOKON").exists()
    assert Paroisse.objects.filter(nom='Paroisse "La Voie du Salut" de BOHICON').exists()


def test_idempotent(db):
    call_command("charger_territoire")
    call_command("charger_territoire")
    assert (Region.objects.count(), Circuit.objects.count(), Paroisse.objects.count()) == (
        16,
        113,
        388,
    )


def test_conflit_de_code_refuse_sans_rien_ecrire(db, tmp_path):
    Region.objects.create(code="01", nom="AUTRE NOM")
    f = tmp_path / "t.json"
    f.write_text(
        json.dumps(
            {
                "regions": [
                    {
                        "code": "01",
                        "nom": "PORTO-NOVO",
                        "circuits": [{"nom": "Davo", "paroisses": ["P1"]}],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(CommandError, match="déjà utilisé"):
        call_command("charger_territoire", fichier=str(f))
    assert Circuit.objects.count() == 0
