"""18/12/2026 : la photo du CIP est retirée du site (décision du mainteneur, minimisation des
données). Les fichiers déjà déposés sont effacés du stockage privé, puis le champ et la
permission « voir_cip » disparaissent. Le NPI reste."""

from django.db import migrations


def effacer_fichiers_cip(apps, schema_editor):
    from apps.membres.stockage import stockage_prive

    try:
        _dossiers, fichiers = stockage_prive.listdir("cip")
    except FileNotFoundError:
        return
    for nom in fichiers:
        stockage_prive.delete(f"cip/{nom}")


def retirer_permission(apps, schema_editor):
    Permission = apps.get_model("auth", "Permission")
    Permission.objects.filter(content_type__app_label="membres", codename="voir_cip").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("membres", "0009_miniature_photo"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(effacer_fichiers_cip, migrations.RunPython.noop),
        migrations.RemoveField(model_name="membre", name="photo_cip"),
        migrations.AlterModelOptions(
            name="membre",
            options={
                "ordering": ["matricule"],
                "permissions": [
                    ("gerer_membres", "Gérer les membres (Bureau National de Commandement)"),
                    ("enregistrer", "Enregistrer des membres (Bureau National de Commandement)"),
                ],
                "verbose_name": "membre",
                "verbose_name_plural": "membres",
            },
        ),
        migrations.RunPython(retirer_permission, migrations.RunPython.noop),
    ]
