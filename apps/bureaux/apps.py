from django.apps import AppConfig


class BureauxConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.bureaux"
    label = "bureaux"
    verbose_name = "Bureaux et mandats"

    def ready(self):
        from django.db.models.signals import post_delete, post_save

        from apps.bureaux.models import Fonction, Mandat
        from apps.bureaux.perimetre import oublier_mandats_memorises
        from apps.membres.models import Membre

        # Mandats gardés le temps d'une requête (diagnostic du 17/12/2026, P2) : oubliés dès
        # qu'un mandat, une fonction ou un membre change.
        for modele in (Mandat, Fonction, Membre):
            post_save.connect(oublier_mandats_memorises, sender=modele, weak=False)
            post_delete.connect(oublier_mandats_memorises, sender=modele, weak=False)
