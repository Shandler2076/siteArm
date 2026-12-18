"""Diagnostic du 17/12/2026, M1 : purge quotidienne des sessions expirées et des anciennes
traces de connexion (axes), pour que les tables ne grossissent pas sans fin."""

import datetime

from axes.models import AccessAttempt, AccessFailureLog, AccessLog
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.utils import timezone


def _trace(modele, age_jours, ip, **extra):
    t = modele.objects.create(username="2015-01AS-0001", ip_address=ip, user_agent="x", **extra)
    modele.objects.filter(pk=t.pk).update(
        attempt_time=timezone.now() - datetime.timedelta(days=age_jours)
    )
    return t


def test_entretien_purge_sessions_et_traces(db):
    maintenant = timezone.now()
    Session.objects.create(
        session_key="vieille", session_data="x", expire_date=maintenant - datetime.timedelta(1)
    )
    Session.objects.create(
        session_key="valide", session_data="x", expire_date=maintenant + datetime.timedelta(1)
    )
    for modele, extra in [
        (AccessLog, {}),
        (AccessFailureLog, {"locked_out": False}),
        (AccessAttempt, {"failures_since_start": 1, "get_data": "", "post_data": ""}),
    ]:
        _trace(modele, 120, "10.0.0.1", **extra)
        _trace(modele, 10, "10.0.0.2", **extra)
    call_command("entretien")
    assert list(Session.objects.values_list("session_key", flat=True)) == ["valide"]
    assert AccessLog.objects.count() == 1
    assert AccessFailureLog.objects.count() == 1
    assert AccessAttempt.objects.count() == 1


def test_taches_quotidiennes_lance_tout(db, monkeypatch):
    lancees = []
    import apps.securite.management.commands.taches_quotidiennes as module

    monkeypatch.setattr(module, "call_command", lambda nom, *a, **k: lancees.append(nom))
    call_command("taches_quotidiennes")
    for nom in [
        "verifier_echeances_mandats",
        "fin_des_sanctions",
        "rappel_cotisations",
        "purger_courriers_abandonnes",
        "envoyer_courriers_programmes",
        "entretien",
    ]:
        assert nom in lancees


def test_resume_de_securite_le_lundi(db, monkeypatch):
    import datetime as dt

    import apps.securite.management.commands.taches_quotidiennes as module

    lancees = []
    monkeypatch.setattr(module, "call_command", lambda nom, *a, **k: lancees.append(nom))
    monkeypatch.setattr("django.utils.timezone.localdate", lambda: dt.date(2026, 12, 21))
    call_command("taches_quotidiennes")
    assert "resume_securite" in lancees
    lancees.clear()
    monkeypatch.setattr("django.utils.timezone.localdate", lambda: dt.date(2026, 12, 22))
    call_command("taches_quotidiennes")
    assert "resume_securite" not in lancees
