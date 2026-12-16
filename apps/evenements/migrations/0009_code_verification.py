"""Code de vérification court sous le QR (16/12/2026) : un code pour chaque document déjà émis."""

from django.db import migrations, models

import apps.securite.codes


def donner_des_codes(apps_, schema_editor):
    from apps.securite.codes import nouveau_code

    Modele = apps_.get_model("evenements", "Convocation")
    pris = set(Modele.objects.exclude(code__isnull=True).values_list("code", flat=True))
    for objet in Modele.objects.filter(code__isnull=True).only("pk"):
        code = nouveau_code()
        while code in pris:
            code = nouveau_code()
        pris.add(code)
        Modele.objects.filter(pk=objet.pk).update(code=code)


class Migration(migrations.Migration):
    dependencies = [("evenements", "0008_avis_date_limite")]

    operations = [
        migrations.AddField(
            model_name="convocation",
            name="code",
            field=models.CharField(
                blank=True,
                editable=False,
                max_length=12,
                null=True,
                unique=True,
                verbose_name="code de vérification",
            ),
        ),
        migrations.RunPython(donner_des_codes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="convocation",
            name="code",
            field=models.CharField(
                blank=True,
                default=apps.securite.codes.nouveau_code,
                editable=False,
                max_length=12,
                null=True,
                unique=True,
                verbose_name="code de vérification",
            ),
        ),
    ]
