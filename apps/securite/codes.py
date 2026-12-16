"""Codes de vérification courts des documents (16/12/2026).

Imprimés sous le code QR de chaque document vérifiable (fiche d'identification, autorisation
d'événement, courrier) et saisis sur la page publique /authentifier/ quand le QR est abîmé.
12 caractères tirés au hasard (60 bits) dans l'alphabet de Crockford : chiffres et lettres sans
I, L, O ni U, pour qu'on ne confonde ni à la lecture ni à la saisie.
"""

import re
import secrets

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
LONGUEUR = 12
_CONFUSIONS = str.maketrans({"O": "0", "I": "1", "L": "1"})


def nouveau_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(LONGUEUR))


def afficher_code(code: str) -> str:
    """« AB12CD34EF56 » → « AB12-CD34-EF56 » (plus facile à recopier)."""
    return "-".join(code[i : i + 4] for i in range(0, len(code), 4))


def normaliser_code(saisie: str) -> str:
    """Code saisi → code de 12 caractères, ou « » s'il ne peut pas en être un.

    Majuscules, sans espaces ni tirets ; O lu comme zéro, I et L comme un.
    """
    code = re.sub(r"[^0-9A-Za-z]", "", saisie or "").upper().translate(_CONFUSIONS)
    if len(code) != LONGUEUR or not set(code) <= set(ALPHABET):
        return ""
    return code


def adresse_authentifier() -> str:
    """Adresse de la page à écrire sur les documents, sans « https:// » (plus courte)."""
    from django.conf import settings

    site = settings.SITE_URL.rstrip("/").removeprefix("https://").removeprefix("http://")
    return f"{site}/authentifier/"
