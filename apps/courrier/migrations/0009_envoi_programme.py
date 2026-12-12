from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("courrier", "0008_remove_destinataire_membre_destinataire_unique_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="courrier",
            name="date_envoi_programmee",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="envoi différé prévu",
            ),
        ),
        migrations.AddField(
            model_name="courrier",
            name="programme_par",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
                verbose_name="envoi différé demandé par",
            ),
        ),
        migrations.AddField(
            model_name="courrier",
            name="derniere_tentative_envoi",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="dernière tentative d'envoi différé",
            ),
        ),
    ]
