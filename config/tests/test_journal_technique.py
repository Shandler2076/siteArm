"""Diagnostic du 17/12/2026, S4 : journal technique (fichier tournant) et e-mail aux ADMINS en
cas d'erreur 500, réglés par variables d'environnement (chez tout hébergeur)."""

import logging.config

import pytest
from django.conf import settings as reglages

from config.env import configuration_journaux, lire_admins


@pytest.fixture(autouse=True)
def _remettre_les_journaux():
    yield
    logging.config.dictConfig(reglages.LOGGING)


def test_lire_admins():
    assert lire_admins("") == []
    assert lire_admins("Marc <marc@exemple.bj>, bnc@exemple.bj") == [
        ("Marc", "marc@exemple.bj"),
        ("bnc@exemple.bj", "bnc@exemple.bj"),
    ]


def test_journaux_sans_dossier_console_seulement():
    conf = configuration_journaux("")
    assert "fichier" not in conf["handlers"]
    assert "mail_admins" in conf["loggers"]["django.request"]["handlers"]
    logging.config.dictConfig(conf)


def test_journaux_dans_un_dossier(tmp_path):
    conf = configuration_journaux(str(tmp_path))
    h = conf["handlers"]["fichier"]
    assert h["class"] == "logging.handlers.RotatingFileHandler"
    assert h["filename"] == str(tmp_path / "site.log")
    assert h["maxBytes"] == 5 * 1024 * 1024 and h["backupCount"] == 10
    logging.config.dictConfig(conf)
    logging.getLogger("siteArm.securite").warning("essai")
    for gestionnaire in logging.getLogger("siteArm").handlers:
        gestionnaire.flush()
    assert "essai" in (tmp_path / "site.log").read_text(encoding="utf-8")


def test_reglages_charges(settings):
    assert settings.LOGGING["loggers"]["siteArm"]["level"] == "INFO"
