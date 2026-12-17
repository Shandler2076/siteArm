"""Entretien quotidien (diagnostic du 17/12/2026, M1) : sessions expirées et traces de connexion
(axes) de plus de `JOURS_TRACES` jours effacées, pour que les tables ne grossissent pas sans fin.
Le journal du site (immuable) n'est jamais touché."""

import datetime

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

JOURS_TRACES = 90


class Command(BaseCommand):
    help = "Efface les sessions expirées et les traces de connexion de plus de 90 jours."

    def handle(self, *args, **options):
        from axes.models import AccessAttempt, AccessFailureLog, AccessLog

        call_command("clearsessions")
        limite = timezone.now() - datetime.timedelta(days=JOURS_TRACES)
        total = 0
        for modele in (AccessLog, AccessFailureLog, AccessAttempt):
            n, _ = modele.objects.filter(attempt_time__lt=limite).delete()
            total += n
        self.stdout.write(f"Entretien : {total} trace(s) de connexion effacée(s).")
