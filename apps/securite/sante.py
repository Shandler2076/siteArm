"""« Santé du site » (diagnostic du 17/12/2026, S4 et D1) : ce que le Bureau National de
Commandement doit surveiller, sur une page et dans un résumé chaque lundi.

- la dernière sauvegarde automatique (fichier écrit par deploiement/serveur/sauvegarder.sh) ;
- la sécurité des 7 derniers jours : échecs de connexion, comptes bloqués, adresses les plus
  insistantes, vérifications de membres par compte et refus ;
- la qualité des fiches des membres actifs, au national et par région (bureaux/qualite.py) :
  chaque chiffre ouvre la liste correspondante.
"""

import datetime
from pathlib import Path

from django.conf import settings
from django.db.models import Count
from django.utils import timezone

AGE_MAX_SAUVEGARDE = datetime.timedelta(hours=36)
AGE_MAX_COPIE_BNC = datetime.timedelta(days=8)  # ordinateur du BNC allumé ≥ 1 fois par semaine


def etat_sauvegarde() -> dict:
    chemin = getattr(settings, "FICHIER_ETAT_SAUVEGARDE", "")
    if not chemin:
        return {"suivie": False, "date": None, "nom": "", "trop_ancienne": False}
    fichier = Path(chemin)
    if not fichier.is_file():
        return {"suivie": True, "date": None, "nom": "", "trop_ancienne": True}
    date = datetime.datetime.fromtimestamp(fichier.stat().st_mtime, tz=datetime.UTC)
    lignes = fichier.read_text(encoding="utf-8", errors="replace").split()
    return {
        "suivie": True,
        "date": date,
        "nom": lignes[-1] if lignes else "",
        "trop_ancienne": timezone.now() - date > AGE_MAX_SAUVEGARDE,
    }


def etat_copie_bnc() -> dict:
    """Dernier accusé « copie reçue » du programme Windows du BNC (journal)."""
    from apps.journal.models import COPIE_BNC_RECUE, EntreeJournal

    if not getattr(settings, "JETON_COPIE_BNC", ""):
        return {"suivie": False, "date": None, "nom": "", "trop_ancienne": False}
    derniere = EntreeJournal.objects.filter(action=COPIE_BNC_RECUE).order_by("-date").first()
    if derniere is None:
        return {"suivie": True, "date": None, "nom": "", "trop_ancienne": True}
    return {
        "suivie": True,
        "date": derniere.date,
        "nom": derniere.details.get("fichier", ""),
        "trop_ancienne": timezone.now() - derniere.date > AGE_MAX_COPIE_BNC,
    }


def securite(jours: int = 7) -> dict:
    from axes.models import AccessFailureLog

    from apps.journal.models import VERIFICATION_MEMBRE, VERIFICATION_REFUSEE, EntreeJournal

    depuis = timezone.now() - datetime.timedelta(days=jours)
    echecs = AccessFailureLog.objects.filter(attempt_time__gte=depuis)
    verifs = EntreeJournal.objects.filter(date__gte=depuis, action=VERIFICATION_MEMBRE)
    return {
        "jours": jours,
        "echecs": echecs.count(),
        "bloques": echecs.filter(locked_out=True).values("username").distinct().count(),
        "adresses": list(echecs.values("ip_address").annotate(nb=Count("pk")).order_by("-nb")[:5]),
        "verifications": verifs.count(),
        "par_compte": list(
            verifs.values("auteur_identifiant").annotate(nb=Count("pk")).order_by("-nb")[:10]
        ),
        "refus": EntreeJournal.objects.filter(
            date__gte=depuis, action=VERIFICATION_REFUSEE
        ).count(),
    }


def qualite() -> dict:
    from apps.bureaux.perimetre import Niveau, Unite, membres_visibles
    from apps.bureaux.qualite import MANQUES, doublons_probables, filtrer_manque
    from apps.organisation.models import Region

    def ligne(unite, manques):
        tous = membres_visibles(unite)
        return {
            "unite": unite,
            "cases": [(m, filtrer_manque(tous, m).count()) for m in manques],
        }

    national = Unite(Niveau.NATIONAL, None)
    par_region = [k for k in MANQUES if k != "affectation"]  # sans paroisse = hors région
    return {
        "manques": MANQUES,
        "national": ligne(national, list(MANQUES)),
        "colonnes": [MANQUES[k] for k in par_region],
        "regions": [
            ligne(Unite(Niveau.REGION, r), par_region) for r in Region.objects.order_by("code")
        ],
        "doublons": doublons_probables(membres_visibles(national)),
    }


def resume_de_la_semaine() -> str:
    s, e = securite(7), etat_sauvegarde()
    if not e["suivie"]:
        sauvegarde = "sauvegarde non suivie sur ce serveur"
    elif e["date"] is None:
        sauvegarde = "AUCUNE sauvegarde trouvée"
    else:
        quand = timezone.localtime(e["date"]).strftime("%d/%m/%Y %H:%M")
        sauvegarde = f"dernière sauvegarde le {quand}" + (
            " — TROP ANCIENNE" if e["trop_ancienne"] else ""
        )
    c = etat_copie_bnc()
    if not c["suivie"]:
        copie = ""
    elif c["date"] is None:
        copie = " ; AUCUNE copie sur le disque du BNC"
    else:
        quand = timezone.localtime(c["date"]).strftime("%d/%m/%Y")
        copie = f" ; copie sur le disque du BNC le {quand}" + (
            " — TROP ANCIENNE (plus de 8 jours)" if c["trop_ancienne"] else ""
        )
    return (
        f"Sécurité de la semaine : {s['echecs']} échecs de connexion, {s['bloques']} compte(s) "
        f"bloqué(s), {s['verifications']} vérification(s) de membres ({s['refus']} refusée(s)) ; "
        f"{sauvegarde}{copie}."
    )
