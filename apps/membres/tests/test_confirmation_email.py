"""Confirmation de l'adresse e-mail (16/12/2026, inspirée de service-public.bj).

Une adresse mal tapée fait perdre les notifications. Le membre reçoit un lien de confirmation ;
tant que l'adresse n'est pas confirmée, les notifications restent sur le site (cloche) et ne
partent pas par e-mail. Si l'adresse change, la confirmation tombe d'elle-même.
"""

import datetime
from html import unescape

import pytest
from django.core import mail
from django.test import Client

from apps.membres.courriel import (
    confirmer,
    email_confirme,
    envoyer_confirmation,
    jeton_confirmation,
)


@pytest.fixture
def membre(membre_enregistre):
    m = membre_enregistre.membre
    m.email = "jm@example.org"
    m.save(update_fields=["email"])
    mail.outbox.clear()
    return m


def _lien(corps):
    debut = corps.index("/membres/confirmer-email/")
    return corps[debut:].split()[0]


def _html(r):
    return unescape(r.content.decode())


def _client(m):
    m.compte.doit_changer_mot_de_passe = False
    m.compte.save(update_fields=["doit_changer_mot_de_passe"])
    c = Client()
    c.force_login(m.compte)
    return c


def test_bienvenue_avec_lien_de_confirmation(
    paroisse, compte_bn, django_capture_on_commit_callbacks
):
    from apps.membres.services import enregistrer_membre

    with django_capture_on_commit_callbacks(execute=True):
        res = enregistrer_membre(
            donnees={
                "nom": "Adjovi",
                "prenoms": "Rose",
                "sexe": "F",
                "telephone": "0197000001",
                "date_naissance": datetime.date(1991, 5, 1),
                "categorie": "actif",
                "email": "rose@example.org",
            },
            paroisse_integration=paroisse,
            annee_integration=2015,
            par=compte_bn,
        )
    envoyes = [e for e in mail.outbox if "rose@example.org" in e.to]
    assert len(envoyes) == 1
    assert "/membres/confirmer-email/" in envoyes[0].body
    assert not email_confirme(res.membre)


def test_le_lien_confirme_l_adresse(membre):
    envoyer_confirmation(membre)
    (message,) = mail.outbox
    assert message.to == ["jm@example.org"]
    r = Client().get(_lien(message.body))
    assert r.status_code == 200 and "Adresse e-mail confirmée" in _html(r)
    membre.refresh_from_db()
    assert email_confirme(membre)
    from apps.journal.models import EMAIL_CONFIRME, EntreeJournal

    assert EntreeJournal.objects.filter(action=EMAIL_CONFIRME).exists()


def test_lien_faux_ou_perime(membre, monkeypatch):
    html = _html(Client().get("/membres/confirmer-email/invente/"))
    assert "n'est plus valable" in html
    jeton = jeton_confirmation(membre)
    monkeypatch.setattr("apps.membres.courriel.DUREE_LIEN", datetime.timedelta(seconds=-1))
    assert confirmer(jeton) is None


def test_changer_d_adresse_annule_la_confirmation_et_le_lien(membre):
    jeton = jeton_confirmation(membre)
    membre.email = "autre@example.org"
    membre.save(update_fields=["email"])
    assert confirmer(jeton) is None  # le lien visait l'ancienne adresse
    assert confirmer(jeton_confirmation(membre)) is not None
    membre.refresh_from_db()
    assert email_confirme(membre)
    membre.email = "encore@example.org"
    membre.save(update_fields=["email"])
    assert not email_confirme(membre)


def test_notifications_par_email_seulement_si_confirmee(membre):
    from apps.notifications.services import notifier

    notifier([membre.compte], "Bonjour")
    assert not mail.outbox  # adresse non confirmée : la cloche seulement
    confirmer(jeton_confirmation(membre))
    membre.refresh_from_db()
    notifier([membre.compte], "Bonjour")
    assert [e.to for e in mail.outbox] == [["jm@example.org"]]


def test_nouvelle_adresse_sur_mes_coordonnees_envoie_le_lien(membre):
    c = _client(membre)
    page = c.get("/membres/ma-fiche/coordonnees/")
    donnees = {champ.html_name: champ.value() or "" for champ in page.context["form"]}
    donnees["email"] = "neuve@example.org"
    r = c.post("/membres/ma-fiche/coordonnees/", donnees, follow=True)
    assert r.status_code == 200
    assert [e.to for e in mail.outbox] == [["neuve@example.org"]]
    assert "lien de confirmation" in _html(r)


def test_renvoyer_le_lien_avec_limite(membre):
    c = _client(membre)
    html = _html(c.get("/membres/ma-fiche/coordonnees/"))
    assert "non confirmée" in html and "Recevoir le lien de confirmation" in html
    c.post("/membres/ma-fiche/confirmer-email/")
    c.post("/membres/ma-fiche/confirmer-email/")
    assert len(mail.outbox) == 1  # un envoi toutes les 2 minutes au plus


def test_ma_fiche_signale_l_adresse_non_confirmee(membre):
    html = _html(_client(membre).get("/membres/ma-fiche/"))
    assert "jm@example.org" in html and "non confirmée" in html
