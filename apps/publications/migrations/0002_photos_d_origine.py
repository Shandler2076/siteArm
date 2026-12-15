"""Reprise des quatre photos d'origine de l'accueil (static/img/photos/), publiées avec
l'accord des personnes photographiées (dossier APDP, finalité 10)."""

from django.db import migrations

PHOTOS = [
    (
        "img/photos/fete-groupe.jpg",
        "Des membres de l'Armée du Salut en tenue blanche à liseré bleu, souriants, "
        "lors de la fête annuelle",
    ),
    (
        "img/photos/fete-equipe-1.jpg",
        "Un groupe de membres en tenue, accroupis et debout, pendant la fête annuelle",
    ),
    (
        "img/photos/fete-trois.jpg",
        "Trois sœurs en tenue et un enfant portant le calot des Chérubins",
    ),
    (
        "img/photos/tenues-dehors.jpg",
        "Des membres en tenue blanche dans la cour d'une paroisse",
    ),
]
CREDIT = "1re édition de la fête annuelle — Région Toffin (photo JFK Photographie)"


def reprendre(apps, schema_editor):
    PhotoAccueil = apps.get_model("publications", "PhotoAccueil")
    for ordre, (chemin, legende) in enumerate(PHOTOS):
        PhotoAccueil.objects.get_or_create(
            fichier_statique=chemin,
            defaults={
                "legende": legende,
                "credit": CREDIT,
                "accord_atteste": True,
                "ordre": ordre,
            },
        )


def annuler(apps, schema_editor):
    apps.get_model("publications", "PhotoAccueil").objects.filter(
        fichier_statique__in=[p for p, _ in PHOTOS]
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("publications", "0001_initial")]
    operations = [migrations.RunPython(reprendre, annuler)]
