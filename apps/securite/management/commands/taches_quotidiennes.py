"""Toutes les tâches quotidiennes du site en une commande, pour n'importe quel hébergeur
(cron, minuteur systemd, « tâches planifiées »). Une tâche qui échoue n'empêche pas les
suivantes ; l'échec est écrit dans le journal technique (et envoyé aux ADMINS) et la commande
se termine en erreur pour que le planificateur le signale."""

import logging

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

TACHES = [
    "verifier_echeances_mandats",
    "fin_des_sanctions",
    "rappel_cotisations",
    "purger_courriers_abandonnes",
    "envoyer_courriers_programmes",
    "entretien",
    "appliquer_conservation",
]

journal = logging.getLogger("siteArm.taches")


# Le lundi, en plus : résumé de sécurité de la semaine au BNC (diagnostic du 17/12/2026, S4).
TACHES_DU_LUNDI = ["resume_securite"]


class Command(BaseCommand):
    help = "Lance toutes les tâches quotidiennes du site (et celles du lundi)."

    def handle(self, *args, **options):
        from django.utils import timezone

        echecs = []
        lundi = timezone.localdate().weekday() == 0
        for nom in TACHES + (TACHES_DU_LUNDI if lundi else []):
            try:
                call_command(nom)
            except Exception:  # noqa: BLE001 — chaque tâche est indépendante
                journal.exception("Tâche quotidienne en échec : %s", nom)
                echecs.append(nom)
        if echecs:
            raise CommandError("Tâches en échec : " + ", ".join(echecs))
        self.stdout.write("Tâches quotidiennes terminées.")
