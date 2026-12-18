"""Refus précoce des envois démesurés (faille M4 de l'analyse du 19/11/2026)."""

from django.conf import settings
from django.http import HttpResponse

MESSAGE = (
    "<!doctype html><meta charset='utf-8'><title>Envoi trop volumineux</title>"
    "<p>Envoi trop volumineux : les fichiers ne doivent pas dépasser la taille indiquée sur la "
    "page. Revenez à la page précédente et envoyez un fichier plus petit.</p>"
)


class TailleDesEnvois:
    """Refuse une requête dont la taille annoncée dépasse TAILLE_MAX_ENVOI, avant de la lire."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            taille = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            taille = 0
        if taille > settings.TAILLE_MAX_ENVOI:
            return HttpResponse(MESSAGE, status=413)
        return self.get_response(request)


PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"


def politique_contenus(jeton: str) -> str:
    """CSP : seul le JavaScript du site (fichiers de /static/ et scripts marqués du jeton de la
    page) s'exécute. Les styles écrits dans les pages restent permis (risque faible)."""
    return "; ".join(
        [
            "default-src 'self'",
            f"script-src 'self' 'nonce-{jeton}'",
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data: blob:",
            "font-src 'self'",
            "connect-src 'self'",
            "object-src 'none'",
            "base-uri 'self'",
            "form-action 'self'",
            "frame-ancestors 'none'",
        ]
    )


class EntetesDeSecurite:
    """En-têtes ajoutés à chaque réponse : le site n'utilise ni caméra, ni micro, ni position, ni
    paiement par le navigateur (le paiement mobile money passe par la plateforme)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        import secrets

        request.csp_nonce = secrets.token_urlsafe(18)
        reponse = self.get_response(request)
        _cache(request, reponse)
        reponse.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        reponse.headers.setdefault("Content-Security-Policy", politique_contenus(request.csp_nonce))
        return reponse


# --- Cache des pages (diagnostic du 17/12/2026, S3) -------------------------------------------
# Pages qui montrent l'identité, les coordonnées ou la photo d'un membre : jamais gardées par le
# navigateur. Les autres pages d'un compte connecté sont gardées mais revérifiées à chaque
# affichage (le retour arrière reste fluide). À la déconnexion, le cache du site est effacé.
PAGES_SENSIBLES = frozenset(
    {
        "bureaux:verifier",
        "bureaux:fiche_membre",
        "membres:bn_fiche",
        "membres:ma_fiche",
        "membres:mon_profil",
        "membres:mes_coordonnees",
    }
)


def _cache(request, reponse) -> None:
    correspondance = getattr(request, "resolver_match", None)
    vue = correspondance.view_name if correspondance else ""
    if vue == "deconnexion" and request.method == "POST":
        reponse.headers["Clear-Site-Data"] = '"cache"'
    utilisateur = getattr(request, "user", None)
    if not getattr(utilisateur, "is_authenticated", False) or "Cache-Control" in reponse.headers:
        return
    if vue in PAGES_SENSIBLES:
        reponse.headers["Cache-Control"] = "private, no-store, max-age=0"
    elif reponse.headers.get("Content-Type", "").startswith("text/html"):
        reponse.headers["Cache-Control"] = "private, no-cache"
