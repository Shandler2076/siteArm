from django.core.management.base import BaseCommand

from apps.courrier.services import executer_envois_programmes


class Command(BaseCommand):
    help = "Envoie une fois les courriers dont l'échéance différée est atteinte."

    def handle(self, *args, **options):
        nombre = executer_envois_programmes()
        self.stdout.write(f"{nombre} courrier(s) différé(s) envoyé(s).")
