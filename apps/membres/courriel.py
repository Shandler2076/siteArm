"""Confirmation de l'adresse e-mail d'un membre (16/12/2026, inspirée de service-public.bj).

Le membre reçoit un lien signé (valable 7 jours) qui vise SON adresse du moment. En l'ouvrant,
l'adresse est notée comme confirmée (`Membre.email_confirme`). Si l'adresse change, elle n'est
plus confirmée et l'ancien lien ne vaut plus rien. Les notifications ne partent par e-mail que
vers une adresse confirmée (`notifications/services.py::notifier`).
"""

import datetime
import logging

from django.conf import settings
from django.core import signing
from django.core.cache import cache
from django.core.mail import send_mail
from django.urls import reverse

from apps.membres.models import Membre

SEL = "membres.confirmer-email"
DUREE_LIEN = datetime.timedelta(days=7)
DELAI_RENVOI = 120  # secondes entre deux envois pour un même membre
SUJET = "Armée du Salut — confirmez votre adresse e-mail"
journal = logging.getLogger(__name__)


def email_confirme(membre: Membre) -> bool:
    return membre.email_est_confirme


def jeton_confirmation(membre: Membre) -> str:
    return signing.dumps({"m": membre.pk, "e": membre.email.lower()}, salt=SEL, compress=True)


def lien_confirmation(membre: Membre) -> str:
    chemin = reverse("membres:confirmer_email", args=[jeton_confirmation(membre)])
    return settings.SITE_URL.rstrip("/") + chemin


def envoyer_confirmation(membre: Membre, introduction: str = "") -> bool:
    """Envoie le lien de confirmation. False si pas d'adresse ou si un envoi vient d'avoir lieu."""
    if not membre.email or not cache.add(f"confirmer-email:{membre.pk}", 1, DELAI_RENVOI):
        return False
    corps = (introduction + "\n\n" if introduction else "") + (
        "Pour recevoir les notifications du site par e-mail, confirmez votre adresse en ouvrant "
        f"ce lien (valable 7 jours) :\n{lien_confirmation(membre)}\n\n"
        "Si vous n'êtes pas membre de l'Armée du Salut du Bénin, ignorez ce message."
    )
    try:
        send_mail(SUJET, corps, None, [membre.email])
    except Exception:  # noqa: BLE001 — un e-mail raté ne doit jamais bloquer le site
        journal.exception("Échec de l'envoi du lien de confirmation (membre %s)", membre.pk)
        cache.delete(f"confirmer-email:{membre.pk}")
        return False
    return True


def confirmer(jeton: str) -> Membre | None:
    """Confirme l'adresse visée par le lien ; None si le lien est faux, périmé ou dépassé."""
    try:
        donnees = signing.loads(jeton, salt=SEL, max_age=DUREE_LIEN)
    except (signing.BadSignature, ValueError):
        return None
    membre = Membre.objects.filter(pk=donnees.get("m")).first()
    if membre is None or not membre.email or membre.email.lower() != donnees.get("e"):
        return None
    if not email_confirme(membre):
        from apps.journal.models import EMAIL_CONFIRME
        from apps.journal.services import journaliser

        Membre.objects.filter(pk=membre.pk).update(email_confirme=membre.email)
        membre.email_confirme = membre.email
        journaliser(membre.compte, EMAIL_CONFIRME, membre=membre.matricule)
    return membre
