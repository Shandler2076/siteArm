"""Lecture d'un fichier .env (NOM=valeur) : utile chez les hébergeurs où les commandes
(migrations, tâche quotidienne) ne reçoivent pas les variables du site web.
Les variables déjà présentes dans l'environnement gardent la priorité."""

import os
from pathlib import Path


def charger_env(chemin: Path | str) -> list[str]:
    chemin = Path(chemin)
    if not chemin.is_file():
        return []
    lus = []
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        nom, _, valeur = ligne.partition("=")
        nom, valeur = nom.strip(), valeur.strip()
        if len(valeur) >= 2 and valeur[0] == valeur[-1] and valeur[0] in "\"'":
            valeur = valeur[1:-1]
        if nom and nom not in os.environ:
            os.environ[nom] = valeur
            lus.append(nom)
    return lus


def lire_admins(texte: str) -> list[tuple[str, str]]:
    """« Nom <adresse>, autre@adresse » → [(nom, adresse)] pour le réglage ADMINS de Django."""
    from email.utils import parseaddr

    resultat = []
    for morceau in (texte or "").split(","):
        nom, adresse = parseaddr(morceau.strip())
        if adresse and "@" in adresse:
            resultat.append((nom or adresse, adresse))
    return resultat


def configuration_journaux(dossier: str) -> dict:
    """Journal technique (diagnostic du 17/12/2026, S4) : console toujours ; fichier tournant
    `site.log` (5 Mo × 10) si un dossier est donné ; e-mail aux ADMINS sur erreur (hors DEBUG).
    Jamais de mot de passe ni de contenu de formulaire : seulement ce que Django et le site
    écrivent (adresse, erreur, identifiant bloqué)."""
    sorties = ["console"] + (["fichier"] if dossier else [])
    conf = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "simple": {"format": "{asctime} {levelname} {name} : {message}", "style": "{"},
        },
        "filters": {"hors_debug": {"()": "django.utils.log.RequireDebugFalse"}},
        "handlers": {
            "console": {"class": "logging.StreamHandler", "formatter": "simple"},
            "mail_admins": {
                "class": "django.utils.log.AdminEmailHandler",
                "level": "ERROR",
                "filters": ["hors_debug"],
            },
        },
        "loggers": {
            "django": {"handlers": sorties, "level": "WARNING"},
            "django.request": {
                "handlers": [*sorties, "mail_admins"],
                "level": "ERROR",
                "propagate": False,
            },
            "axes": {"handlers": sorties, "level": "WARNING"},
            # Modules du site (logging.getLogger(__name__)) : avertissements et erreurs.
            "apps": {"handlers": [*sorties, "mail_admins"], "level": "WARNING"},
            "siteArm": {"handlers": [*sorties, "mail_admins"], "level": "INFO"},
        },
    }
    if dossier:
        conf["handlers"]["fichier"] = {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(Path(dossier) / "site.log"),
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 10,
            "encoding": "utf-8",
            "formatter": "simple",
        }
    return conf
