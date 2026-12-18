import datetime
import re
import time

import segno
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.journal.models import DOUBLE_VERIFICATION
from apps.journal.services import journaliser
from apps.securite.models import DoubleVerification
from apps.securite.services import (
    ECHECS_MAX,
    SESSION_ECHECS,
    SESSION_OK,
    SESSION_SECRET,
    doit_verifier,
    double_verification_active,
)
from apps.securite.totp import nouveau_secret, uri_provisioning, verifier

DUREE_BLOCAGE = datetime.timedelta(minutes=15)


def _suivant(request) -> str:
    suivant = request.POST.get("suivant") or request.GET.get("suivant") or "/"
    if not url_has_allowed_host_and_scheme(suivant, {request.get_host()}):
        return "/"
    return suivant


def _ouvrir(request, dv: DoubleVerification, pas: int) -> None:
    dv.dernier_pas = pas
    dv.save(update_fields=["dernier_pas", "secret", "active", "date_activation"])
    request.session[SESSION_OK] = request.user.pk
    request.session.pop(SESSION_ECHECS, None)
    request.session.pop(SESSION_SECRET, None)


def _echec(request) -> bool:
    """Compte un code faux ; True si la limite est atteinte (session fermée)."""
    echecs = request.session.get(SESSION_ECHECS, 0) + 1
    request.session[SESSION_ECHECS] = echecs
    journaliser(request.user, DOUBLE_VERIFICATION, evenement="code_faux", essai=echecs)
    if echecs >= ECHECS_MAX:
        journaliser(request.user, DOUBLE_VERIFICATION, evenement="deconnexion_apres_echecs")
        logout(request)
        messages.error(request, "Trop de codes erronés : reconnectez-vous.")
        return True
    return False


def _prevenir_activation(compte) -> None:
    """Le titulaire et le mainteneur voient toute activation : si quelqu'un a volé le mot de
    passe avant la première activation, l'intrus ne passe pas inaperçu."""
    from apps.comptes.models import Compte
    from apps.notifications.services import notifier

    quand = timezone.localtime().strftime("%d/%m/%Y à %H:%M")
    notifier(
        [compte],
        f"La double vérification a été activée sur votre compte le {quand}. Si ce n'est pas "
        "vous, prévenez tout de suite le mainteneur du site.",
    )
    notifier(
        Compte.objects.filter(is_superuser=True, is_active=True).exclude(pk=compte.pk),
        f"Pour information : la double vérification a été activée par {compte} le {quand}.",
    )


@login_required
def activer(request):
    if not doit_verifier(request.user):
        return redirect("/")
    if double_verification_active(request.user):
        return redirect("securite:code")
    secret = request.session.get(SESSION_SECRET) or nouveau_secret()
    request.session[SESSION_SECRET] = secret
    erreur = None
    if request.method == "POST":
        pas = verifier(secret, request.POST.get("code", ""), time.time(), None)
        if pas is None:
            erreur = "Code incorrect. Vérifiez l'heure de votre téléphone et réessayez."
            if _echec(request):
                return redirect("connexion")
        else:
            dv, _ = DoubleVerification.objects.get_or_create(compte=request.user)
            dv.secret, dv.active, dv.date_activation = secret, True, timezone.now()
            _ouvrir(request, dv, pas)
            journaliser(request.user, DOUBLE_VERIFICATION, evenement="activation")
            _prevenir_activation(request.user)
            messages.success(request, "Double vérification activée.")
            return redirect(_suivant(request))
    uri = uri_provisioning(secret, request.user.identifiant)
    return render(
        request,
        "securite/activer.html",
        {
            # omitsize : dessin réduit à la taille de la page (jamais rogné) ; fond blanc et marge.
            "qr": segno.make(uri, error="m").svg_inline(
                scale=5, dark="#14284B", light="#ffffff", omitsize=True, border=4
            ),
            "uri": uri,
            "secret": secret,
            "cle": " ".join(secret[i : i + 4] for i in range(0, len(secret), 4)),
            "erreur": erreur,
            "suivant": _suivant(request),
        },
    )


@login_required
def code(request):
    if not doit_verifier(request.user):
        return redirect("/")
    dv = DoubleVerification.objects.filter(compte=request.user, active=True).first()
    if dv is None:
        return redirect("securite:activer")
    erreur = None
    if request.method == "POST":
        with transaction.atomic():
            # Verrou : un même code envoyé deux fois en même temps n'est accepté qu'une fois ;
            # le compteur d'échecs est sur le compte (une reconnexion ne le remet pas à zéro).
            dv = DoubleVerification.objects.select_for_update().get(pk=dv.pk)
            maintenant = timezone.now()
            if dv.bloque_jusqu_a and dv.bloque_jusqu_a > maintenant:
                fin = timezone.localtime(dv.bloque_jusqu_a)
                erreur = f"Trop d'essais erronés : réessayez après {fin:%H:%M}."
                pas = None
            else:
                pas = verifier(dv.secret, request.POST.get("code", ""), time.time(), dv.dernier_pas)
                if pas is None:
                    dv.echecs += 1
                    if dv.echecs >= ECHECS_MAX:
                        dv.echecs, dv.bloque_jusqu_a = 0, maintenant + DUREE_BLOCAGE
                    dv.save(update_fields=["echecs", "bloque_jusqu_a"])
                    erreur = "Code incorrect ou déjà utilisé."
                else:
                    dv.echecs, dv.bloque_jusqu_a = 0, None
                    dv.save(update_fields=["echecs", "bloque_jusqu_a"])
                    _ouvrir(request, dv, pas)
        if pas is not None:
            journaliser(request.user, DOUBLE_VERIFICATION, evenement="code_correct")
            return redirect(_suivant(request))
        if erreur.startswith("Code") and _echec(request):
            return redirect("connexion")
    return render(request, "securite/code.html", {"erreur": erreur, "suivant": _suivant(request)})


# --- Authentifier un document (16/12/2026, inspiré de service-public.bj) -------------------

ESSAIS_MAX = 30  # saisies de code par adresse et par fenêtre
FENETRE_ESSAIS = 10 * 60  # secondes


def _document_par_code(code: str) -> str | None:
    """Adresse de la page de vérification du document qui porte ce code, ou None.

    Seuls les documents réellement émis : fiche inscrite au registre, autorisation, courrier
    envoyé (jamais un projet). Chaque page de vérification applique ensuite ses propres règles
    (valable ou non, et le strict minimum affiché).
    """
    from django.urls import reverse

    from apps.courrier.models import Courrier, Etat
    from apps.evenements.models import Convocation
    from apps.membres.models import FicheEmise

    fiche = FicheEmise.objects.filter(code=code).only("jeton").first()
    if fiche:
        return reverse("membres:verifier", args=[fiche.jeton])
    convocation = Convocation.objects.filter(code=code).only("jeton").first()
    if convocation:
        return reverse("evenements:verifier", args=[convocation.jeton])
    courrier = Courrier.objects.filter(code=code, etat=Etat.ENVOYE).only("jeton").first()
    if courrier:
        return reverse("courrier:verifier", args=[courrier.jeton])
    return None


def authentifier(request):
    """Page publique : on saisit le code imprimé sous le QR d'un document."""
    from django.core.cache import cache

    from apps.comptes.securite import adresse_ip
    from apps.securite.codes import normaliser_code

    saisie = (request.GET.get("code") or "").strip()[:40]
    erreur, statut = "", 200
    if saisie:
        cle = f"authentifier:{adresse_ip(request)}"
        cache.add(cle, 0, FENETRE_ESSAIS)
        try:
            essais = cache.incr(cle)
        except ValueError:  # entrée expirée entre-temps
            cache.set(cle, 1, FENETRE_ESSAIS)
            essais = 1
        code = normaliser_code(saisie)
        if essais > ESSAIS_MAX:
            erreur, statut = "Trop d'essais. Réessayez dans quelques minutes.", 429
        elif not code:
            erreur = (
                "Le code de vérification compte 12 caractères (chiffres et lettres), "
                "par exemple AB12-CD34-EF56."
            )
        else:
            adresse = _document_par_code(code)
            if adresse:
                return redirect(adresse)
            erreur = (
                "Aucun document ne correspond à ce code. Vérifiez chaque caractère : "
                "si le code est juste, le document n'a pas été émis par le site."
            )
    reponse = render(
        request, "securite/authentifier.html", {"saisie": saisie, "erreur": erreur}, status=statut
    )
    reponse["Cache-Control"] = "no-store"
    reponse["X-Robots-Tag"] = "noindex"
    return reponse


@login_required
def sante(request):
    """« Santé du site » (diagnostic du 17/12/2026) : Bureau National de Commandement."""
    from django.core.exceptions import PermissionDenied

    from apps.securite.sante import etat_copie_bnc, etat_sauvegarde, qualite, securite

    if not request.user.has_perm("membres.gerer_membres"):
        raise PermissionDenied
    return render(
        request,
        "securite/sante.html",
        {
            "sauvegarde": etat_sauvegarde(),
            "copie_bnc": etat_copie_bnc(),
            "securite": securite(),
            "qualite": qualite(),
        },
    )


NOM_SAUVEGARDE = re.compile(
    r"^siteArm-sauvegarde-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{2}h[0-9]{2}\.tar\.gz\.gpg$"
)
EMPREINTE = re.compile(r"^[0-9a-fA-F]{64}$")


@csrf_exempt
@require_POST
def copie_recue(request):
    """Accusé du programme Windows du BNC : « cette sauvegarde est sur notre disque, entière ».

    Pas de session : un jeton (DJANGO_JETON_COPIE_BNC) dans l'en-tête Authorization. Le jeton ne
    permet QUE d'écrire cet accusé au journal ; il n'ouvre aucune donnée. Si le serveur connaît
    l'empreinte de la sauvegarde (fichier .sha256 à côté), elle doit être identique.
    """
    import hmac
    import json
    import logging
    from pathlib import Path

    from django.conf import settings
    from django.http import Http404, HttpResponse, HttpResponseBadRequest, HttpResponseForbidden

    from apps.journal.models import COPIE_BNC_RECUE

    attendu = getattr(settings, "JETON_COPIE_BNC", "")
    if not attendu:
        raise Http404
    recu = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    if not recu or not hmac.compare_digest(recu.encode(), attendu.encode()):
        logging.getLogger("siteArm.securite").warning("Accusé de copie BNC : jeton refusé.")
        return HttpResponseForbidden("Jeton refusé.")
    try:
        corps = json.loads(request.body)
        fichier, empreinte, taille = corps["fichier"], corps["sha256"], int(corps["taille"])
    except (ValueError, KeyError, TypeError):
        return HttpResponseBadRequest("Contenu illisible.")
    if not (
        isinstance(fichier, str)
        and NOM_SAUVEGARDE.match(fichier)
        and isinstance(empreinte, str)
        and EMPREINTE.match(empreinte)
        and taille >= 0
    ):
        return HttpResponseBadRequest("Contenu invalide.")
    empreinte = empreinte.lower()
    etat = getattr(settings, "FICHIER_ETAT_SAUVEGARDE", "")
    if etat:
        somme = Path(etat).parent / f"{fichier}.sha256"
        if somme.is_file():
            connue = somme.read_text(encoding="ascii", errors="replace").split()[:1]
            if connue and connue[0].lower() != empreinte:
                logging.getLogger("siteArm.securite").error(
                    "Copie BNC abîmée : empreinte différente pour %s.", fichier
                )
                return HttpResponse("Empreinte différente : copie abîmée.", status=409)
    journaliser(None, COPIE_BNC_RECUE, fichier=fichier, sha256=empreinte, taille=taille)
    return HttpResponse("Copie enregistrée.", content_type="text/plain; charset=utf-8")
