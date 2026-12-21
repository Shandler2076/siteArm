"""Réglages du site. Les valeurs sensibles viennent des variables d'environnement."""

import os
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

from config.env import charger_env, configuration_journaux, lire_admins

BASE_DIR = Path(__file__).resolve().parent.parent
# Fichier .env facultatif (hébergeur) ; les variables d'environnement ont la priorité.
charger_env(os.environ.get("DJANGO_ENV_FILE") or BASE_DIR / ".env")


def _bool(nom: str, defaut: bool = False) -> bool:
    return os.environ.get(nom, str(defaut)).strip().lower() in {"1", "true", "vrai", "oui"}


def _liste(nom: str) -> list[str]:
    return [v.strip() for v in os.environ.get(nom, "").split(",") if v.strip()]


DEBUG = _bool("DJANGO_DEBUG", False)
EN_TEST = "pytest" in sys.modules

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG or EN_TEST:
        SECRET_KEY = "cle-de-developpement-non-secrete"
    else:
        raise ImproperlyConfigured("La variable DJANGO_SECRET_KEY est obligatoire en production.")

ALLOWED_HOSTS = _liste("DJANGO_ALLOWED_HOSTS") or (["localhost", "127.0.0.1"] if DEBUG else [])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.comptes",
    "apps.organisation",
    "apps.membres",
    "apps.bureaux",
    "apps.notifications",
    "apps.lots",
    "apps.journal",
    "apps.listes",
    "apps.mouvements",
    "apps.securite",
    "apps.grades",
    "apps.cotisations",
    "apps.evenements",
    "apps.tresorerie",
    "apps.courrier",
    "apps.publications",
    "axes",
]

MIDDLEWARE = [
    "apps.securite.envois.TailleDesEnvois",
    "apps.securite.envois.EntetesDeSecurite",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.comptes.middleware.ChangementMotDePasseObligatoire",
    "apps.securite.middleware.DoubleVerificationObligatoire",
    "apps.bureaux.middleware.DureeSessionBureau",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]

# Taille maximale d'un envoi (toutes pièces comprises) : un courrier importé (10 Mo) et ses
# 5 pièces jointes (10 Mo chacune) tiennent dedans. Au-delà, refus avant réception.
TAILLE_MAX_ENVOI = int(os.environ.get("DJANGO_TAILLE_MAX_ENVOI_MO", "64")) * 1024 * 1024

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.notifications.context_processors.notifications",
                "apps.bureaux.context_processors.bureaux",
                "apps.comptes.context_processors.site",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}", conn_max_age=600
    )
}

AUTH_USER_MODEL = "comptes.Compte"

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "apps.comptes.backends.IdentifiantNormaliseBackend",
    "apps.bureaux.backends.MandatBackend",
]

# Blocage après 5 échecs, pendant 15 minutes, par identifiant.
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 0.25
AXES_LOCKOUT_PARAMETERS = ["username"]
AXES_USERNAME_FORM_FIELD = "username"
AXES_USERNAME_CALLABLE = "apps.comptes.securite.identifiant_pour_blocage"
AXES_LOCKOUT_TEMPLATE = "comptes/compte_bloque.html"
AXES_HTTP_RESPONSE_CODE = 429
AXES_RESET_ON_SUCCESS = True
# Derrière le relais d'alwaysdata, l'adresse du visiteur est la dernière de X-Forwarded-For.
DERRIERE_RELAIS = _bool("DJANGO_DERRIERE_RELAIS", False)
AXES_CLIENT_IP_CALLABLE = "apps.comptes.securite.adresse_ip"
# Recherches d'un membre par matricule (« payer pour », aperçu de mutation) par compte et par jour.
LIMITE_RECHERCHES_MATRICULE = int(os.environ.get("DJANGO_LIMITE_RECHERCHES_MATRICULE", "30"))
# « Vérifier un membre » : matricules différents par compte et par jour (diagnostic du 17/12/2026,
# décision du mainteneur : 5). Au-delà : refus et alerte au Bureau National de Commandement.
LIMITE_VERIFICATIONS_JOUR = int(os.environ.get("DJANGO_LIMITE_VERIFICATIONS_JOUR", "5"))
# axes bloque par identifiant (5 échecs). En plus, une adresse IP est bloquée après
# LIMITE_ECHECS_PAR_IP échecs, tous identifiants confondus : seuil large, car au Bénin beaucoup
# d'abonnés mobiles (et les cybercafés) partagent une même adresse.
LIMITE_ECHECS_PAR_IP = int(os.environ.get("DJANGO_LIMITE_ECHECS_PAR_IP", "30"))
SILENCED_SYSTEM_CHECKS = [
    "axes.W006",
    # Pas d'inscription à la liste HSTS « preload » : engagement difficile à annuler.
    "security.W021",
]

# Session : déconnexion après 2 h d'inactivité.
SESSION_COOKIE_AGE = 7200
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
    {"NAME": "apps.comptes.validators.DifferentDeLIdentifiantValidator"},
]

LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Porto-Novo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
# Fichiers privés (photos, signatures, lots) : servis seulement par des vues contrôlées.
PRIVATE_MEDIA_ROOT = Path(os.environ.get("DJANGO_PRIVATE_MEDIA_ROOT") or BASE_DIR / "prive")

# Adresse publique du site (imprimée sur les fiches d'identification).
SITE_URL = os.environ.get("DJANGO_SITE_URL", "")
if not SITE_URL:
    if DEBUG or EN_TEST:
        SITE_URL = "http://127.0.0.1:8000"
    else:
        raise ImproperlyConfigured("La variable DJANGO_SITE_URL est obligatoire en production.")
WHITENOISE_USE_FINDERS = DEBUG or EN_TEST
WHITENOISE_AUTOREFRESH = DEBUG or EN_TEST
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG or EN_TEST
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}

LOGIN_URL = "connexion"
LOGIN_REDIRECT_URL = "accueil"
LOGOUT_REDIRECT_URL = "accueil"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Sécurité HTTPS en production (l'hébergeur termine le HTTPS devant le site).
CSRF_TRUSTED_ORIGINS = _liste("DJANGO_CSRF_TRUSTED_ORIGINS")
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
if not DEBUG:
    # À désactiver seulement si l'hébergeur redirige déjà vers HTTPS (boucle de redirections).
    SECURE_SSL_REDIRECT = not EN_TEST and _bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True

# Emails (notifications). En développement, les emails s'affichent dans le terminal.
DEFAULT_FROM_EMAIL = os.environ.get(
    "DJANGO_DEFAULT_FROM_EMAIL", "Armée du Salut <noreply@localhost>"
)
EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = _bool("DJANGO_EMAIL_USE_TLS", False)
EMAIL_USE_SSL = _bool("DJANGO_EMAIL_USE_SSL", False)
EMAIL_TIMEOUT = 10  # secondes : un serveur lent ne bloque pas les pages
# Journal technique et alertes (diagnostic du 17/12/2026, S4). DJANGO_ADMINS : « Nom <adresse>,
# … » prévenus par e-mail de chaque erreur 500 ; DJANGO_DOSSIER_JOURNAUX : dossier du fichier
# tournant site.log (vide = console seulement, ce que lit le gestionnaire de l'hébergeur).
ADMINS = lire_admins(os.environ.get("DJANGO_ADMINS", ""))
SERVER_EMAIL = os.environ.get("DJANGO_SERVER_EMAIL", DEFAULT_FROM_EMAIL)
EMAIL_SUBJECT_PREFIX = "[Armée du Salut — site] "
# Fichier écrit par chaque sauvegarde (deploiement/serveur/sauvegarder.sh), lu par la page
# « Santé du site » et le résumé du lundi ; vide = sauvegarde non suivie sur ce serveur.
FICHIER_ETAT_SAUVEGARDE = os.environ.get("DJANGO_ETAT_SAUVEGARDE", "")
# Durées de conservation du dossier APDP, appliquées chaque jour (appliquer_conservation).
CONSERVATION_COORDONNEES_ANS = int(os.environ.get("DJANGO_CONSERVATION_COORDONNEES_ANS", "5"))
CONSERVATION_LOTS_JOURS = int(os.environ.get("DJANGO_CONSERVATION_LOTS_JOURS", "365"))
CONSERVATION_JOURNAL_ANS = int(os.environ.get("DJANGO_CONSERVATION_JOURNAL_ANS", "5"))
# Anciennes photos d'identité (décision du 19/12/2026) : refusées 30 jours, remplacées 1 an.
CONSERVATION_PHOTOS_REFUSEES_JOURS = int(
    os.environ.get("DJANGO_CONSERVATION_PHOTOS_REFUSEES_JOURS", "30")
)
CONSERVATION_PHOTOS_REMPLACEES_JOURS = int(
    os.environ.get("DJANGO_CONSERVATION_PHOTOS_REMPLACEES_JOURS", "365")
)
# Jeton du programme Windows du BNC qui signale « copie reçue » (vide = fonction coupée).
JETON_COPIE_BNC = os.environ.get("DJANGO_JETON_COPIE_BNC", "")
LOGGING = configuration_journaux(os.environ.get("DJANGO_DOSSIER_JOURNAUX", ""))
if DEBUG and not os.environ.get("DJANGO_EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Clé de chiffrement des clés de double vérification (facultative ; sinon : clé secrète).
CLE_DOUBLE_VERIFICATION = os.environ.get("DJANGO_CLE_DOUBLE_VERIFICATION", "")
# Double vérification (code à 6 chiffres) obligatoire pour les comptes ayant un mandat national.
DOUBLE_VERIFICATION_BN = os.environ.get("DJANGO_DOUBLE_VERIFICATION_BN", "True") == "True"

# Site d'essai : bandeau « données fictives » et commande peupler_demo autorisée.
SITE_DEMO = _bool("DJANGO_SITE_DEMO", False)
# Paiement mobile money SIMULÉ (aucun argent réel) : seulement sur le site d'essai ou en
# développement. Sur le vrai site, il reste fermé tant qu'aucune plateforme réelle n'est branchée.
PAIEMENT_SIMULE = _bool("DJANGO_PAIEMENT_SIMULE", SITE_DEMO or DEBUG)
if PAIEMENT_SIMULE and not (SITE_DEMO or DEBUG or EN_TEST):
    raise ImproperlyConfigured(
        "DJANGO_PAIEMENT_SIMULE=True est interdit sur le vrai site : le paiement simulé "
        "n'encaisse aucun argent. Il n'est permis qu'avec DJANGO_SITE_DEMO=True."
    )

# Gestion technique (/gestion/) en lecture seule sur le vrai site (apps/securite/admin_lecture.py).
ADMIN_LECTURE_SEULE = _bool("DJANGO_ADMIN_LECTURE_SEULE", not (SITE_DEMO or DEBUG or EN_TEST))

# Contact pour les questions sur les données personnelles (page « Protection de vos données »).
CONTACT_DONNEES = os.environ.get("DJANGO_CONTACT_DONNEES", "")
