"""Retrait du territoire Ifesowopo du Nigeria (décision du mainteneur, 28/12/2026).

Le territoire 2027 ne compte plus que les 15 régions du Bénin. Sur un site qui avait déjà chargé
la région 16, on la FERME avec ses circuits et ses paroisses : rien n'est effacé et le code 16
n'est jamais réattribué. Sans effet si la région n'existe pas ou est déjà fermée.
"""

import django.utils.timezone
from django.db import migrations


def fermer_ifesowopo(apps, schema_editor):
    Region = apps.get_model("organisation", "Region")
    Circuit = apps.get_model("organisation", "Circuit")
    Paroisse = apps.get_model("organisation", "Paroisse")
    region = Region.objects.filter(code="16", nom="IFESOWOPO DU NIGERIA").first()
    if region is None:
        return
    jour = django.utils.timezone.localdate()
    ouverts = {"active": True}
    ferme = {"active": False, "date_fermeture": jour}
    Paroisse.objects.filter(circuit__region=region, **ouverts).update(**ferme)
    Circuit.objects.filter(region=region, **ouverts).update(**ferme)
    Region.objects.filter(pk=region.pk, **ouverts).update(**ferme)


class Migration(migrations.Migration):
    dependencies = [("organisation", "0001_initial")]

    operations = [migrations.RunPython(fermer_ifesowopo, migrations.RunPython.noop)]
