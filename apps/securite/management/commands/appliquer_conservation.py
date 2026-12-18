"""Tâche quotidienne : durées de conservation du dossier APDP (apps/securite/conservation.py)."""

from django.core.management.base import BaseCommand

from apps.securite.conservation import appliquer


class Command(BaseCommand):
    help = "Applique les durées de conservation du dossier APDP (coordonnées, lots, journal)."

    def handle(self, *args, **options):
        r = appliquer()
        self.stdout.write(
            f"Conservation : {r['coordonnees']} fiche(s), {r['lots']} lot(s), "
            f"{r['journal']} entrée(s) du journal."
        )
