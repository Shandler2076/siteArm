"""Résumé de sécurité de la semaine au Bureau National de Commandement (chaque lundi ;
diagnostic du 17/12/2026, S4). Le détail est sur la page « Santé du site »."""

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Envoie au BNC le résumé de sécurité des 7 derniers jours."

    def handle(self, *args, **options):
        from django.urls import reverse

        from apps.bureaux.perimetre import Niveau, Unite
        from apps.notifications.services import notifier_unite
        from apps.securite.sante import resume_de_la_semaine

        message = resume_de_la_semaine()
        notifier_unite(Unite(Niveau.NATIONAL, None), message, reverse("securite:sante"))
        self.stdout.write(message)
