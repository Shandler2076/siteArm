"""Diagnostic du 17/12/2026, P2 : les mandats du compte sont lus une fois par requête, et
oubliés dès qu'un mandat change (les règles du gardien des périmètres ne changent pas)."""

from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.bureaux.perimetre import est_bn, unites_cotisations, unites_gerees, unites_verification


def test_une_seule_lecture_des_mandats(monde):
    compte = monde["sec_p1"].compte
    with CaptureQueriesContext(connection) as q:
        unites_gerees(compte)
        est_bn(compte)
        unites_cotisations(compte)
        unites_verification(compte)
    assert sum("bureaux_mandat" in x["sql"] for x in q.captured_queries) == 1


def test_un_nouveau_mandat_est_vu_tout_de_suite(monde, donner_mandat):
    compte = monde["m1"].compte
    assert unites_gerees(compte) == [] and not est_bn(compte)
    donner_mandat(monde["m1"], "Président")
    assert est_bn(compte)


def test_ma_page_d_un_bureau_reste_legere(monde):
    c = Client()
    c.force_login(monde["sec_p1"].compte)
    c.get("/")
    with CaptureQueriesContext(connection) as q:
        assert c.get("/").status_code == 200
    mandats = sum("bureaux_mandat" in x["sql"] for x in q.captured_queries)
    assert mandats <= 6, mandats
