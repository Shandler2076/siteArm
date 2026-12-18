"""« Vérifier un membre » hors de son périmètre (décision du mainteneur du 13/11/2026).

Exception encadrée à la règle du gardien des périmètres :
- seulement le Chef et le Secrétaire d'un bureau de paroisse, de circuit ou de région
  (`perimetre.unites_verification`) ;
- par le matricule EXACT, jamais par le nom ;
- un motif obligatoire, inscrit au journal avec l'auteur et le bureau ;
- une carte réduite : photo validée, grade, prénoms et NOM, matricule, statut, catégorie,
  paroisse / circuit / région actuels et le contact de sa paroisse (Secrétaire paroissial) ;
- sous la photo, ses fonctions en cours (20/11/2026) : « Trésorier national »,
  « Chef de Section de Circuit — Ekpe A »…
  Ni téléphone ni adresse du membre, jamais le NPI ni la photo du CIP.
- 17/12/2026 : sexe et âge (jamais la date de naissance) pour recouper ; sans photo validée,
  alerte « Identité NON confirmée par photo » et `sans_photo` au journal.
- 17/12/2026 (diagnostic S1) : au plus `LIMITE_VERIFICATIONS_JOUR` (5) matricules différents
  par compte et par jour ; revoir un matricule déjà vérifié le même jour ne compte pas. Au-delà :
  refus, `VERIFICATION_REFUSEE` au journal, et alerte au Bureau National de Commandement une
  fois par jour et par compte.
"""

import base64
from dataclasses import dataclass

MOTIFS = [
    ("visite", "Membre en visite dans notre paroisse / notre unité"),
    ("faute", "Faute commise"),
    ("controle", "Contrôle lors d'une activité"),
    ("autre", "Autre motif (à préciser)"),
]


@dataclass
class Carte:
    matricule: str
    nom_complet: str
    statut: str
    categorie: str
    paroisse: str
    circuit: str
    region: str
    photo: str  # data URI de la photo d'identité validée, ou ""
    contact_paroisse: list  # [(nom complet du secrétaire, téléphone)]
    fonctions: list  # fonctions en cours, en clair
    # 17/12/2026 : pour recouper l'identité quand il n'y a pas de photo (jamais la date complète).
    sexe: str = ""
    age: str = "inconnu"


def libelle_fonction(mandat) -> str:
    """« Trésorier national », « Président — Bureau National de Commandement »,
    « Chef de Section de Circuit — Ekpe A »."""
    nom = mandat.fonction.nom
    unite = mandat.unite
    if unite is not None:
        return f"{nom} — {unite.nom}"
    if "national" in nom.lower():
        return nom
    return f"{nom} — Bureau National de Commandement"


def fonctions_en_cours(membre) -> list[str]:
    from apps.bureaux.models import Mandat

    mandats = (
        Mandat.objects.en_cours()
        .filter(membre=membre)
        .select_related("fonction", "paroisse", "circuit", "region")
    )
    ordre = {"national": 0, "region": 1, "circuit": 2, "paroisse": 3}
    mandats = sorted(mandats, key=lambda m: (ordre.get(m.fonction.niveau, 9), m.fonction.ordre))
    return [libelle_fonction(m) for m in mandats]


def _photo_validee(membre) -> str:
    from apps.membres.models import EtatPhoto

    photo = membre.photos.filter(etat=EtatPhoto.ACCEPTEE).order_by("-pk").first()
    if photo is None or not photo.fichier:
        return ""
    try:
        with photo.fichier.open("rb") as f:
            contenu = f.read()
    except OSError:
        return ""
    nom = photo.fichier.name.lower()
    type_mime = "image/png" if nom.endswith(".png") else "image/jpeg"
    return f"data:{type_mime};base64,{base64.b64encode(contenu).decode()}"


def carte_de(matricule: str) -> Carte | None:
    from apps.bureaux.perimetre import Niveau, Unite, secretaires
    from apps.membres.models import Membre

    membre = (
        Membre.objects.filter(matricule=(matricule or "").strip().upper())
        .select_related("paroisse_integration")
        .first()
    )
    if membre is None:
        return None
    a = membre.affectation_actuelle
    contact = []
    if a is not None:
        for compte in secretaires(Unite(Niveau.PAROISSE, a.paroisse)).select_related("membre"):
            m = getattr(compte, "membre", None)
            if m is not None:
                contact.append((m.nom_complet, m.telephone))
    return Carte(
        matricule=membre.matricule,
        nom_complet=membre.nom_complet,
        statut=membre.get_statut_display(),
        categorie=membre.get_categorie_display(),
        paroisse=a.paroisse.nom if a else "—",
        circuit=a.paroisse.circuit.nom if a else "—",
        region=a.paroisse.circuit.region.nom if a else "—",
        photo=_photo_validee(membre),
        contact_paroisse=contact,
        fonctions=fonctions_en_cours(membre),
        sexe=membre.get_sexe_display(),
        age=age_en_annees(membre.date_naissance),
    )


def age_en_annees(naissance, aujourdhui=None) -> str:
    """« 45 ans » (au jour près), ou « inconnu » sans date de naissance."""
    import datetime

    if naissance is None:
        return "inconnu"
    j = aujourdhui or datetime.date.today()
    ans = j.year - naissance.year - ((j.month, j.day) < (naissance.month, naissance.day))
    return f"{ans} an{'s' if ans > 1 else ''}"


# --- Limite du jour (diagnostic du 17/12/2026, S1) -------------------------------------------


def _debut_du_jour():
    from django.utils import timezone

    return timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)


def cle_verification(saisi: str, carte: "Carte | None") -> str:
    return carte.matricule if carte is not None else (saisi or "").strip().upper()[:20]


def matricules_verifies_du_jour(compte) -> set[str]:
    from apps.journal.models import VERIFICATION_MEMBRE, EntreeJournal

    entrees = EntreeJournal.objects.filter(
        action=VERIFICATION_MEMBRE, auteur=compte, date__gte=_debut_du_jour()
    ).values_list("details", flat=True)
    return {(d.get("membre") or d.get("saisi") or "").upper() for d in entrees}


def verifications_restantes(compte) -> int:
    from django.conf import settings

    return max(0, settings.LIMITE_VERIFICATIONS_JOUR - len(matricules_verifies_du_jour(compte)))


def verification_permise(compte, cle: str) -> bool:
    from django.conf import settings

    faites = matricules_verifies_du_jour(compte)
    return cle in faites or len(faites) < settings.LIMITE_VERIFICATIONS_JOUR


def refuser_verification(compte, *, unite: str, saisi: str) -> None:
    """Inscrit le refus au journal ; au premier refus du jour, alerte le Bureau National."""
    from django.conf import settings

    from apps.bureaux.models import Niveau
    from apps.bureaux.perimetre import Unite
    from apps.journal.models import VERIFICATION_REFUSEE, EntreeJournal
    from apps.journal.services import journaliser
    from apps.notifications.services import notifier_unite

    premier = not EntreeJournal.objects.filter(
        action=VERIFICATION_REFUSEE, auteur=compte, date__gte=_debut_du_jour()
    ).exists()
    limite = settings.LIMITE_VERIFICATIONS_JOUR
    journaliser(compte, VERIFICATION_REFUSEE, unite=unite, saisi=saisi[:20], limite=limite)
    import logging

    logging.getLogger("siteArm.securite").warning(
        "Vérification refusée (limite de %s par jour) pour le compte %s", limite, compte.pk
    )
    if premier:
        membre = getattr(compte, "membre", None)
        qui = membre.nom_complet if membre is not None else compte.get_username()
        notifier_unite(
            Unite(Niveau.NATIONAL, None),
            f"{qui} a atteint la limite des vérifications de membres ({limite} par jour) et "
            "continue d'essayer. Voir le journal.",
            "/journal/",
        )
