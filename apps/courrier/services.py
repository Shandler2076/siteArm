"""Seuls points d'écriture du courrier et des communiqués (décisions du 13 au 16/11/2026).

Circuit d'un courrier : le Secrétaire (ou le Chef) prépare → le signataire (Président ou Chef ;
le Secrétaire « pour ordre ») valide avec son propre compte et SA signature déposée → le courrier
part : notification (et e-mail) au responsable de chaque bureau destinataire et aux membres
désignés. Un courrier envoyé ne se modifie plus.
"""

import datetime
import io
import re
import unicodedata
import warnings

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import F, Max, Q
from django.utils import formats, timezone
from django.utils.dateparse import parse_date
from PIL import Image, ImageChops, UnidentifiedImageError

from apps.bureaux.perimetre import (
    Niveau,
    Unite,
    membres_visibles,
    peut_deposer_signature,
    qualite_signataire,
    unite_par_cle,
    unites_courrier,
    unites_inferieures,
)
from apps.comptes.models import Compte
from apps.courrier.models import (
    POLICE_PAR_LANGUE,
    POLICES_GOUN,
    TAILLES,
    Courrier,
    Destinataire,
    Etat,
    FormeDocument,
    Langue,
    Mode,
    MotClavier,
    Nature,
    OrigineMot,
    PieceJointe,
    Police,
    Qualite,
    ReglagesClavier,
    SignatureDeposee,
    TypeDestinataire,
)
from apps.journal import models as journal

TAILLE_MAX = 10 * 1024 * 1024
FORMATS_IMAGES = ("JPEG", "PNG")  # Pillow n'essaie aucun autre format
PIECES_MAX = 5
SORTIS = {"exclu", "demissionnaire", "decede"}
CHAMPS_DOCUMENT = (
    "references",
    "adresse_expediteur",
    "formule_appel",
    "introduction",
    "developpement",
    "conclusion",
    "directive",
    "date_effet",
    "date_reunion",
    "heure_debut",
    "lieu_reunion",
    "president_seance",
    "secretaire_seance",
    "presents",
    "absents",
    "ordre_du_jour",
    "decisions",
    "heure_levee",
    "ampliations",
)
CHAMPS_PAR_FORME = {
    FormeDocument.STANDARD: (),
    FormeDocument.LETTRE_SERVICES: ("references",),
    FormeDocument.LETTRE_PERSONNELLE: (
        "adresse_expediteur",
        "formule_appel",
        "introduction",
        "developpement",
        "conclusion",
    ),
    FormeDocument.NOTE_SERVICE: ("directive", "date_effet", "ampliations"),
    FormeDocument.COMPTE_RENDU: (
        "date_reunion",
        "heure_debut",
        "lieu_reunion",
        "president_seance",
        "secretaire_seance",
        "presents",
        "absents",
        "ordre_du_jour",
        "decisions",
        "heure_levee",
    ),
}
SIGLES = {Niveau.PAROISSE: "UP", Niveau.CIRCUIT: "SC", Niveau.REGION: "BRC"}
LIEU_NATIONAL = "Porto-Novo"
JETON = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class CourrierRefuse(Exception):
    """Opération refusée ; le message s'affiche tel quel."""


def _journal(par, action, unite="", **details):
    from apps.journal.services import journaliser

    journaliser(par, action, unite=unite, **details)


# --- Présentation du bureau expéditeur -----------------------------------------------------------
def _sans_accents(texte: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texte) if unicodedata.category(c) != "Mn"
    )


def _nom_propre(unite: Unite) -> str:
    """Nom de l'unité sans « Paroisse », « Circuit » ou « Région » en tête."""
    nom = unite.objet.nom.strip()
    for prefixe in ("paroisse ", "circuit ", "région ", "region "):
        if nom.lower().startswith(prefixe):
            return nom[len(prefixe) :].strip()
    return nom


def sigle_bureau(unite: Unite) -> str:
    if unite.niveau == Niveau.NATIONAL:
        return "BNC"
    nom = re.sub(r"[^A-Z0-9]+", "-", _sans_accents(_nom_propre(unite)).upper()).strip("-")
    return f"{SIGLES[unite.niveau]}-{nom}"


def numero_complet(unite: Unite, numero_ordre: int, annee: int) -> str:
    auteur = "SN" if unite.niveau == Niveau.NATIONAL else "S"
    return f"{numero_ordre:03d}-{annee}/CCOSECS-CNC/AS/{sigle_bureau(unite)}/{auteur}"


def ligne_bureau(unite: Unite) -> str:
    """Dernière ligne du bandeau d'en-tête."""
    if unite.niveau == Niveau.NATIONAL:
        return "BUREAU NATIONAL DE COMMANDEMENT"
    nom = _nom_propre(unite).upper()
    if unite.niveau == Niveau.PAROISSE:
        region = unite.objet.circuit.region.nom.upper()
        return f"UNITÉ PAROISSIALE DE {nom} — RÉGION {region}"
    if unite.niveau == Niveau.CIRCUIT:
        return f"SECTION CIRCUIT DE {nom} — RÉGION {unite.objet.region.nom.upper()}"
    return f"BUREAU RÉGIONAL DE COORDINATION — {nom}"


def nom_bureau(unite: Unite) -> str:
    """Nom du bureau sous le numéro d'ordre (« Bureau National de Commandement »…)."""
    if unite.niveau == Niveau.NATIONAL:
        return "Bureau National de Commandement"
    nom = _nom_propre(unite)
    return {
        Niveau.PAROISSE: f"Unité paroissiale de {nom}",
        Niveau.CIRCUIT: f"Section circuit de {nom}",
        Niveau.REGION: f"Bureau régional de coordination — {nom}",
    }[unite.niveau]


def lieu_par_defaut(unite: Unite) -> str:
    return LIEU_NATIONAL if unite.niveau == Niveau.NATIONAL else _nom_propre(unite)


def unite_expeditrice(courrier: Courrier) -> Unite | None:
    return unite_par_cle(courrier.expediteur_cle)


# --- Numéro d'ordre ------------------------------------------------------------------------------
def proposer_numero(unite: Unite, annee: int) -> int:
    """Numéro suivant du bureau pour l'année (décision du 18/11/2026 : automatique, non
    modifiable). Il est définitif à la signature : un courrier abandonné ne laisse pas de trou."""
    dernier = Courrier.objects.filter(
        expediteur_cle=unite.cle, annee=annee, etat=Etat.ENVOYE
    ).aggregate(m=Max("numero_ordre"))["m"]
    return (dernier or 0) + 1


# --- Fichiers ------------------------------------------------------------------------------------
MESSAGE_FORMAT = "Format refusé : envoyez un fichier PDF, JPEG ou PNG de 10 Mo au plus."


def type_fichier(fichier) -> str:
    """« pdf », « jpg » ou « png » ; sinon CourrierRefuse."""
    if fichier.size > TAILLE_MAX:
        raise CourrierRefuse(MESSAGE_FORMAT)
    fichier.seek(0)
    debut = fichier.read(5)
    fichier.seek(0)
    if debut.startswith(b"%PDF"):
        _verifier_pdf(fichier)
        return "pdf"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(fichier, formats=FORMATS_IMAGES)
            image.verify()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as e:
        raise CourrierRefuse("L'image est trop grande (dimensions démesurées).") from e
    except (UnidentifiedImageError, OSError, SyntaxError) as e:
        raise CourrierRefuse(MESSAGE_FORMAT) from e
    finally:
        fichier.seek(0)
    formats = {"JPEG": "jpg", "PNG": "png"}
    if image.format not in formats:
        raise CourrierRefuse(MESSAGE_FORMAT)
    return formats[image.format]


def _verifier_pdf(fichier) -> None:
    """Refuse un PDF illisible ou protégé : il ne pourrait pas être joint au courrier imprimé."""
    from pypdf import PdfReader

    try:
        lecteur = PdfReader(fichier)
        if lecteur.is_encrypted or len(lecteur.pages) < 1:
            raise CourrierRefuse("PDF protégé ou vide : enregistrez-le sans mot de passe.")
    except CourrierRefuse:
        raise
    except Exception as e:  # noqa: BLE001 — tout PDF mal formé est refusé ici, pas plus tard
        raise CourrierRefuse(
            "Ce PDF est illisible. Enregistrez-le de nouveau, ou scannez-le."
        ) from e
    finally:
        fichier.seek(0)


def _contenu_nettoye(fichier, extension: str):
    """Les images sont réenregistrées sans métadonnées (position GPS, appareil…)."""
    if extension == "pdf":
        return fichier
    from PIL import ImageOps

    fichier.seek(0)
    image = Image.open(fichier, formats=FORMATS_IMAGES)
    image.load()
    image = ImageOps.exif_transpose(image)
    sortie = io.BytesIO()
    if extension == "jpg":
        image.convert("RGB").save(sortie, "JPEG", quality=88)
    else:
        image.save(sortie, "PNG")
    return ContentFile(sortie.getvalue())


def _nom_de_fichier(nom: str, extension: str) -> str:
    base = re.sub(r"[^A-Za-z0-9_-]+", "-", _sans_accents(nom.rsplit(".", 1)[0]))[:60].strip("-")
    return f"{base or 'fichier'}.{extension}"


# --- Destinataires -------------------------------------------------------------------------------
def _bureaux_permis(unite: Unite) -> dict[str, Unite]:
    """Bureaux auxquels ce bureau peut écrire : tous pour le BN ; le BN et les bureaux placés
    en dessous pour un bureau local."""
    permis = {u.cle: u for u in unites_inferieures(unite)}
    if unite.niveau != Niveau.NATIONAL:
        permis["national"] = Unite(Niveau.NATIONAL, None)
    return permis


def bureaux_proposes(unite: Unite) -> list[Unite]:
    return list(_bureaux_permis(unite).values())


def _membres_selectionnes(unite: Unite, membres) -> list:
    from apps.membres.models import Membre

    visibles = membres_visibles(unite)
    demandes = list(membres or [])
    ids = []
    membres_directs = {}
    for valeur in demandes:
        if isinstance(valeur, Membre):
            membres_directs[valeur.pk] = valeur
            ids.append(valeur.pk)
        else:
            try:
                ids.append(int(valeur))
            except (TypeError, ValueError) as exc:
                raise CourrierRefuse("Un des membres choisis est invalide.") from exc
    membres_directs.update(Membre.objects.in_bulk(set(ids)))
    if set(membres_directs) != set(ids):
        raise CourrierRefuse("Un des membres choisis est introuvable.")
    liste_membres = []
    for identifiant in ids:
        m = membres_directs[identifiant]
        if m.statut in SORTIS or not visibles.filter(pk=m.pk).exists():
            raise CourrierRefuse("Un des membres choisis ne peut pas recevoir ce courrier.")
        if m not in liste_membres:
            liste_membres.append(m)
    return liste_membres


def _destinataires(unite: Unite, bureaux, niveaux, membres) -> tuple[list[Unite], list]:
    permis = _bureaux_permis(unite)
    choisis: dict[str, Unite] = {}
    for cle in bureaux or []:
        if cle not in permis:
            raise CourrierRefuse("Un des bureaux choisis ne peut pas recevoir ce courrier.")
        choisis[cle] = permis[cle]
    for niveau in niveaux or []:
        if niveau not in (Niveau.REGION, Niveau.CIRCUIT, Niveau.PAROISSE):
            raise CourrierRefuse("Niveau de bureaux inconnu.")
        for u in permis.values():
            if u.niveau == niveau:
                choisis[u.cle] = u
    liste_membres = _membres_selectionnes(unite, membres)
    if not choisis and not liste_membres:
        raise CourrierRefuse("Choisissez au moins un destinataire (bureau ou membre).")
    return list(choisis.values()), liste_membres


def destinataires_directs(courrier: Courrier):
    return courrier.destinataires.filter(actif=True, transmis_par="").select_related("membre")


def libelle_destinataires(courrier: Courrier, avec_membres: bool = True, membre=None) -> str:
    """Texte « Destinataire ».

    Les noms des membres destinataires ne sont montrés qu'à l'expéditeur et au BNC
    (`avec_membres`) ; un membre destinataire ne voit que son propre nom (un membre ne voit jamais
    un autre membre).
    """
    if courrier.communique:
        return "À l'attention de tous les bureaux"
    directs = destinataires_directs(courrier)
    bureaux = [d.libelle for d in directs.filter(type=TypeDestinataire.BUREAU)[:4]]
    nb_bureaux = directs.filter(type=TypeDestinataire.BUREAU).count()
    membres = directs.filter(type=TypeDestinataire.MEMBRE)
    nb_membres = membres.count()
    if avec_membres:
        if nb_bureaux + nb_membres > 3:
            morceaux = []
            if nb_bureaux:
                morceaux.append(f"{nb_bureaux} bureaux")
            if nb_membres:
                morceaux.append(f"{nb_membres} membres")
            return "À l'attention de " + " et ".join(morceaux) + " (liste en annexe)"
        return " ; ".join(bureaux + [d.libelle for d in membres])
    morceaux = bureaux if nb_bureaux <= 3 else [f"{nb_bureaux} bureaux"]
    autres, lui = nb_membres, False
    if membre is not None and membres.filter(membre=membre).exists():
        morceaux.append(membre.nom_complet)
        autres, lui = autres - 1, True
    if autres:
        morceaux.append(f"{autres} autre(s) membre(s)" if lui else f"{autres} membre(s)")
    return " ; ".join(morceaux)


def _libelle_bureau(u: Unite) -> str:
    if u.niveau == Niveau.NATIONAL:
        return "Bureau National de Commandement"
    nom = _nom_propre(u)
    return {
        Niveau.PAROISSE: f"Bureau de l'unité paroissiale de {nom}",
        Niveau.CIRCUIT: f"Bureau de la section circuit de {nom}",
        Niveau.REGION: f"Bureau régional de coordination — {nom}",
    }[u.niveau]


# --- Ligne d'adresse (décisions du 18/11/2026) ---------------------------------------------------
TITRES_RESPONSABLES = {
    Niveau.NATIONAL: "Monsieur le Président du Bureau National de Commandement",
    Niveau.PAROISSE: "Monsieur le Chef de l'Unité paroissiale de {nom}",
    Niveau.CIRCUIT: "Monsieur le Chef de la Section circuit de {nom}",
    Niveau.REGION: "Monsieur le Coordinateur du Bureau régional de coordination — {nom}",
}
COMMUNIQUE_ADRESSE = "À l'attention de tous les bureaux"


def _verifier_adresse(langue: str, adresse: str) -> None:
    """La ligne d'adresse suit la langue : « Hlan … » en goun, pas de « Hlan » en français."""
    mots = re.findall(r"[^\W\d_]+", (adresse or "").lower())
    commence_par_hlan = bool(mots) and mots[0] == "hlan"
    if langue == Langue.GOUN and (not commence_par_hlan or len(mots) < 2):
        raise CourrierRefuse(
            "En goun, la ligne d'adresse commence par « Hlan », suivi du destinataire."
        )
    if langue == Langue.FRANCAIS and commence_par_hlan:
        raise CourrierRefuse("En français, la ligne d'adresse ne commence pas par « Hlan ».")


MARQUES = {
    "***": ("<b><i>", "</i></b>"),
    "**": ("<b>", "</b>"),
    "*": ("<i>", "</i>"),
    "__": ("<u>", "</u>"),
}
DECOUPE = re.compile(r"(\*\*\*|\*\*|\*|__)")


def mise_en_forme(texte: str) -> str:
    """Texte sûr pour le PDF et l'aperçu : ***gras italique***, **gras**, *italique* et
    __souligné__ (boutons G, I et S).

    Les marques sont lues avec une pile : une marque fermante qui ne correspond pas à la
    dernière ouverte, ou une marque jamais fermée, reste écrite telle quelle. Les balises
    produites sont donc toujours bien imbriquées (le PDF ne peut pas échouer)."""
    from xml.sax.saxutils import escape

    sur = escape(texte or "")
    sortie: list[str] = []
    pile: list[tuple[str, int]] = []  # (marque, position dans `sortie`)
    debut = 0
    for trouve in DECOUPE.finditer(sur):
        m = trouve.group()
        sortie.append(sur[debut : trouve.start()])
        debut = trouve.end()
        avant = sur[trouve.start() - 1] if trouve.start() else " "
        apres = sur[trouve.end()] if trouve.end() < len(sur) else " "
        if pile and pile[-1][0] == m and not avant.isspace():
            pile.pop()
            sortie.append(MARQUES[m][1])
        elif m not in (p for p, _ in pile) and not apres.isspace():
            pile.append((m, len(sortie)))
            sortie.append(MARQUES[m][0])
        else:
            sortie.append(m)
    sortie.append(sur[debut:])
    for m, position in pile:  # jamais fermées : la marque reste du texte
        sortie[position] = m
    return "".join(sortie)


def texte_html(texte: str) -> str:
    """Texte du courrier pour les pages du site (paragraphes, gras, souligné), déjà échappé."""
    blocs = [b.strip() for b in (texte or "").replace("\r\n", "\n").split("\n\n")]
    return "".join(f"<p>{mise_en_forme(b).replace(chr(10), '<br>')}</p>" for b in blocs if b)


def texte_document(courrier: Courrier) -> str:
    """Texte lisible de la partie structurée, sans exposer de champs non pertinents."""
    if courrier.forme == FormeDocument.LETTRE_SERVICES:
        return "\n\n".join(x for x in (courrier.references, courrier.texte) if x)
    if courrier.forme == FormeDocument.LETTRE_PERSONNELLE:
        return "\n\n".join(
            x
            for x in (
                courrier.formule_appel,
                courrier.introduction,
                courrier.developpement,
                courrier.conclusion,
            )
            if x
        )
    if courrier.forme == FormeDocument.NOTE_SERVICE:
        morceaux = [
            f"Directive\n{courrier.directive}",
            (
                f"Date d’effet : {formats.date_format(courrier.date_effet, 'j F Y')}"
                if courrier.date_effet
                else ""
            ),
            courrier.texte,
            f"Ampliations\n{courrier.ampliations}" if courrier.ampliations else "",
        ]
        return "\n\n".join(x for x in morceaux if x)
    if courrier.forme == FormeDocument.COMPTE_RENDU:
        morceaux = [
            (
                f"Date : {formats.date_format(courrier.date_reunion, 'j F Y')}"
                if courrier.date_reunion
                else ""
            ),
            f"Heure de début : {courrier.heure_debut}",
            f"Lieu : {courrier.lieu_reunion}",
            f"Présidence : {courrier.president_seance}",
            f"Présents\n{courrier.presents}" if courrier.presents else "",
            f"Absents\n{courrier.absents}" if courrier.absents else "",
            f"Ordre du jour\n{courrier.ordre_du_jour}",
            f"Décisions\n{courrier.decisions}",
            f"Heure de levée : {courrier.heure_levee}",
        ]
        return "\n\n".join(x for x in morceaux if x)
    return courrier.texte


def _titre(nature: str, titre: str) -> str:
    titre = (titre or "").strip()[:120].upper()
    if nature == Nature.AUTRE and not titre:
        raise CourrierRefuse("Indiquez le titre du document (ex. « DÉCISION »).")
    return titre if nature == Nature.AUTRE else ""


def adresse_proposee(nature: str, langue: str, bureaux=(), membres=()) -> str:
    """Début de la ligne d'adresse ; le rédacteur l'écrit ou la corrige toujours à la main.

    Français : « À Monsieur le … », « Au Capitaine … », « À la Capitaine … ».
    Goun : « Hlan », suivi de ce que le rédacteur écrit lui-même.
    """
    # Comme dans les lettres administratives : « À » seul en haut, le titre à la ligne.
    if langue == Langue.GOUN:
        return "Hlan\n"
    if nature == Nature.COMMUNIQUE:
        return COMMUNIQUE_ADRESSE
    if len(bureaux) + len(membres) != 1:
        return "À\nMesdames et Messieurs les destinataires"
    if bureaux:
        u = bureaux[0]
        titre = TITRES_RESPONSABLES[u.niveau]
        return "À\n" + (titre if u.niveau == Niveau.NATIONAL else titre.format(nom=_nom_propre(u)))
    m = membres[0]
    return ("À la\n" if m.sexe == "F" else "Au\n") + m.nom_complet


# --- Préparation ---------------------------------------------------------------------------------
def _controler_preparateur(unite: Unite, par) -> None:
    if unite not in unites_courrier(par):
        raise CourrierRefuse("Vous ne pouvez pas préparer de courrier pour ce bureau.")


def _presentation(langue, police, taille, une_page) -> dict:
    if langue not in Langue.values:
        raise CourrierRefuse("Langue inconnue.")
    police = police or POLICE_PAR_LANGUE[langue]
    if police not in Police.values:
        raise CourrierRefuse("Police inconnue.")
    if langue == Langue.GOUN and police not in POLICES_GOUN:
        raise CourrierRefuse(
            "Cette police ne pose pas correctement les lettres et les tons du goun : "
            "choisissez Charis SIL, Gentium Plus, Noto Serif, Andika ou Lato."
        )
    try:
        taille = int(taille or 12)
    except (TypeError, ValueError):
        taille = 12
    if taille not in TAILLES:
        raise CourrierRefuse("Taille du texte : 10, 11, 12 ou 13 points.")
    return {"langue": langue, "police": police, "taille": taille, "une_page": bool(une_page)}


def _contenu(
    mode, texte, fichier, courrier=None, *, texte_structurel=False
) -> tuple[str, str | None]:
    texte = (texte or "").strip()
    if mode == Mode.REDIGE:
        if not texte and not texte_structurel:
            raise CourrierRefuse("Le texte du courrier est vide.")
        return texte, None
    if mode != Mode.IMPORTE:
        raise CourrierRefuse("Façon de rédiger inconnue.")
    if fichier is None:
        if courrier is not None and courrier.fichier:
            return texte, None
        raise CourrierRefuse("Joignez le fichier du courrier (photo, scan ou PDF).")
    return texte, type_fichier(fichier)


def _normaliser_forme(nature, forme, champs, courant=None):
    inconnus = set(champs or {}) - set(CHAMPS_DOCUMENT)
    if inconnus:
        raise CourrierRefuse("Un champ du modèle de document est inconnu.")
    try:
        forme = FormeDocument(forme or (courant.forme if courant else FormeDocument.STANDARD))
    except ValueError as exc:
        raise CourrierRefuse("Type de document inconnu.") from exc
    if nature == Nature.COMMUNIQUE and forme != FormeDocument.STANDARD:
        raise CourrierRefuse("Un communiqué utilise la forme standard.")
    if forme in (FormeDocument.LETTRE_SERVICES, FormeDocument.LETTRE_PERSONNELLE):
        if nature != Nature.LETTRE:
            raise CourrierRefuse("Cette forme doit être créée comme un courrier.")
    elif forme in (FormeDocument.NOTE_SERVICE, FormeDocument.COMPTE_RENDU):
        if nature != Nature.AUTRE:
            raise CourrierRefuse("Cette forme doit être créée comme un autre document.")

    valeurs = {}
    dates = {"date_effet", "date_reunion"}
    limites = {
        "references": 250,
        "formule_appel": 250,
        "heure_debut": 30,
        "lieu_reunion": 150,
        "president_seance": 250,
        "secretaire_seance": 250,
        "heure_levee": 30,
    }
    champs_autorises = set(CHAMPS_PAR_FORME[forme])
    for champ in CHAMPS_DOCUMENT:
        if champ not in champs_autorises:
            valeurs[champ] = None if champ in dates else ""
            continue
        valeur = champs.get(champ) if champ in champs else getattr(courant, champ, "")
        if champ in dates:
            if valeur and not isinstance(valeur, datetime.date):
                valeur = parse_date(str(valeur))
                if valeur is None:
                    raise CourrierRefuse(f"La date « {champ.replace('_', ' ')} » est invalide.")
            valeurs[champ] = valeur or None
            continue
        valeur = (valeur or "").strip()
        if champ in limites and len(valeur) > limites[champ]:
            raise CourrierRefuse(f"Le champ « {champ.replace('_', ' ')} » est trop long.")
        valeurs[champ] = valeur

    requis = {
        FormeDocument.LETTRE_PERSONNELLE: (
            "adresse_expediteur",
            "formule_appel",
            "introduction",
            "developpement",
            "conclusion",
        ),
        FormeDocument.NOTE_SERVICE: ("directive", "date_effet"),
        FormeDocument.COMPTE_RENDU: (
            "date_reunion",
            "heure_debut",
            "lieu_reunion",
            "president_seance",
            "secretaire_seance",
            "ordre_du_jour",
            "decisions",
            "heure_levee",
        ),
    }.get(forme, ())
    for champ in requis:
        if not valeurs[champ]:
            raise CourrierRefuse(f"Le champ « {champ.replace('_', ' ')} » est obligatoire.")
    return forme, valeurs


def _titre_forme(nature, titre, forme):
    if forme == FormeDocument.NOTE_SERVICE:
        return "NOTE DE SERVICE"
    if forme == FormeDocument.COMPTE_RENDU:
        return "COMPTE RENDU DE RÉUNION"
    return _titre(nature, titre)


def _extraire_champs_document(donnees):
    champs = dict(donnees.pop("champs_document", {}) or {})
    for champ in CHAMPS_DOCUMENT:
        if champ in donnees:
            champs[champ] = donnees.pop(champ)
    return champs


def _brouillon(
    *,
    unite: Unite,
    nature: str,
    forme: str = FormeDocument.STANDARD,
    champs_document: dict | None = None,
    objet: str,
    par,
    texte: str = "",
    mode: str = Mode.REDIGE,
    fichier=None,
    lieu: str = "",
    langue: str = Langue.FRANCAIS,
    adresse: str = "",
    titre: str = "",
    police: str = "",
    taille: int = 12,
    une_page: bool = False,
    bureaux=(),
    niveaux=(),
    membres=(),
    pieces=(),
    apercu: bool = False,
):
    """Vérifie tout et construit le courrier SANS l'enregistrer (préparation ou aperçu)."""
    _controler_preparateur(unite, par)
    if nature not in Nature.values:
        raise CourrierRefuse("Nature du courrier inconnue.")
    forme, champs_document = _normaliser_forme(nature, forme, champs_document or {})
    objet = (objet or "").strip()
    if not objet:
        raise CourrierRefuse("L'objet du courrier est obligatoire.")
    titre = _titre_forme(nature, titre, forme)
    if apercu and mode == Mode.IMPORTE and fichier is None:
        texte, extension = (texte or "").strip(), None  # l'aperçu ne demande pas le fichier
    else:
        texte, extension = _contenu(
            mode,
            texte,
            fichier,
            texte_structurel=forme
            in (
                FormeDocument.LETTRE_PERSONNELLE,
                FormeDocument.NOTE_SERVICE,
                FormeDocument.COMPTE_RENDU,
            ),
        )
    destinataires_bureaux, destinataires_membres = _destinataires(unite, bureaux, niveaux, membres)
    if len(pieces) > PIECES_MAX:
        raise CourrierRefuse(f"{PIECES_MAX} pièces jointes au plus.")
    extensions_pieces = [] if apercu else [type_fichier(p) for p in pieces]
    presentation = _presentation(langue, police, taille, une_page)
    adresse = (adresse or "").strip()[:500] or adresse_proposee(
        nature, langue, destinataires_bureaux, destinataires_membres
    )
    _verifier_adresse(langue, adresse)
    annee = timezone.localdate().year
    c = Courrier(
        adresse=adresse,
        titre=titre,
        forme=forme,
        **champs_document,
        **presentation,
        nature=nature,
        mode=mode,
        expediteur_cle=unite.cle,
        expediteur_libelle=nom_bureau(unite),
        annee=annee,
        numero_ordre=proposer_numero(unite, annee),  # provisoire, définitif à la signature
        lieu=(lieu or "").strip()[:100] or lieu_par_defaut(unite),
        objet=objet[:250],
        texte=texte,
        prepare_par=par,
    )
    return c, extension, destinataires_bureaux, destinataires_membres, extensions_pieces


def apercu(*, unite: Unite, par, **donnees) -> Courrier:
    """Courrier mis en forme pour l'aperçu : rien n'est enregistré (décision du 18/11/2026)."""
    donnees.pop("fichier", None)
    donnees.pop("pieces", None)
    forme = donnees.pop("forme", FormeDocument.STANDARD)
    champs_document = _extraire_champs_document(donnees)
    c, _ext, *_reste = _brouillon(
        unite=unite,
        par=par,
        apercu=True,
        forme=forme,
        champs_document=champs_document,
        **donnees,
    )
    return c


def apercu_modification(
    courrier: Courrier,
    *,
    par,
    objet,
    texte="",
    lieu="",
    adresse="",
    titre=None,
    langue=None,
    police=None,
    taille=None,
    une_page=False,
    forme=None,
    champs_document=None,
):
    """Copie du courrier en correction avec les modifications du formulaire, SANS l'enregistrer.

    Seulement en correction : un courrier envoyé porte la signature et le QR code ; un aperçu
    au texte changé serait un faux (relecture du 18/11/2026)."""
    import copy

    _preparateur(courrier, par)
    if courrier.etat != Etat.A_CORRIGER:
        raise CourrierRefuse(
            "L'aperçu des modifications n'existe que pour un courrier en correction."
        )
    c = copy.copy(courrier)
    _appliquer_modifications(
        c,
        objet=objet,
        texte=texte,
        fichier=None,
        lieu=lieu,
        adresse=adresse,
        titre=titre,
        langue=langue,
        police=police,
        taille=taille,
        une_page=une_page,
        forme=forme,
        champs_document=champs_document,
    )
    return c


@transaction.atomic
def preparer(*, unite: Unite, par, fichier=None, pieces=(), **donnees) -> Courrier:
    forme = donnees.pop("forme", FormeDocument.STANDARD)
    champs_document = _extraire_champs_document(donnees)
    c, extension, destinataires_bureaux, destinataires_membres, extensions_pieces = _brouillon(
        unite=unite,
        par=par,
        fichier=fichier,
        pieces=pieces,
        forme=forme,
        champs_document=champs_document,
        **donnees,
    )
    if extension:
        c.fichier.save(
            _nom_de_fichier(fichier.name, extension),
            _contenu_nettoye(fichier, extension),
            save=False,
        )
    c.save()
    for u in destinataires_bureaux:
        Destinataire.objects.create(
            courrier=c, type=TypeDestinataire.BUREAU, unite_cle=u.cle, libelle=_libelle_bureau(u)
        )
    for m in destinataires_membres:
        Destinataire.objects.create(
            courrier=c, type=TypeDestinataire.MEMBRE, membre=m, libelle=m.nom_complet
        )
    for p, ext in zip(pieces, extensions_pieces, strict=True):
        pj = PieceJointe(courrier=c, nom=p.name[:200])
        pj.fichier.save(_nom_de_fichier(p.name, ext), _contenu_nettoye(p, ext), save=True)
    _journal(par, "courrier_prepare", unite=unite.cle, courrier=c.pk, objet=c.objet)
    _avertir_signataires(c, unite)
    return c


def _avertir_signataires(c: Courrier, unite: Unite) -> None:
    from apps.bureaux.perimetre import signataires_courrier
    from apps.notifications.services import notifier

    comptes = [x for x in signataires_courrier(unite) if x.pk != c.prepare_par_id]
    lien = f"/courrier/c/{c.pk}/"
    message = f"Courrier à signer : « {c.objet} »."
    transaction.on_commit(lambda: notifier(comptes, message, lien))


def _verrouiller(courrier: Courrier) -> Courrier:
    return Courrier.objects.select_for_update().get(pk=courrier.pk)


def _preparateur(c: Courrier, par) -> Unite:
    unite = unite_expeditrice(c)
    if unite is None:
        raise CourrierRefuse("Bureau expéditeur introuvable.")
    _controler_preparateur(unite, par)
    return unite


def _avertir_correction(c: Courrier, unite: Unite) -> None:
    from apps.bureaux.perimetre import signataires_courrier
    from apps.notifications.services import notifier

    comptes = [x for x in signataires_courrier(unite) if x.pk != c.prepare_par_id]
    lien = f"/courrier/c/{c.pk}/"
    message = f"Courrier en correction (ne pas signer pour l'instant) : « {c.objet} »."
    transaction.on_commit(lambda: notifier(comptes, message, lien))


@transaction.atomic
def mettre_en_correction(courrier: Courrier, *, par) -> Courrier:
    """Le préparateur clique sur « Modifier » : le signataire ne peut plus signer (18/11/2026)."""
    c = _verrouiller(courrier)
    unite = _preparateur(c, par)
    if c.etat == Etat.A_CORRIGER:
        return c
    if c.etat != Etat.A_SIGNER:
        raise CourrierRefuse("Ce courrier n'est plus modifiable.")
    c.etat = Etat.A_CORRIGER
    c.version += 1
    c.save(update_fields=["etat", "version"])
    _journal(par, "courrier_en_correction", unite=unite.cle, courrier=c.pk, objet=c.objet)
    _avertir_correction(c, unite)
    return c


def _appliquer_modifications(
    c: Courrier,
    *,
    objet,
    texte,
    fichier,
    lieu,
    adresse,
    titre,
    langue,
    police,
    taille,
    une_page,
    forme=None,
    champs_document=None,
):
    """Applique les champs du formulaire de correction à `c` (sans enregistrer). Partagé par
    `modifier` et `apercu_modification` : l'aperçu montre exactement ce qui sera enregistré."""
    objet = (objet or "").strip()
    if not objet:
        raise CourrierRefuse("L'objet du courrier est obligatoire.")
    forme, champs_document = _normaliser_forme(c.nature, forme, champs_document or {}, courant=c)
    texte, extension = _contenu(
        c.mode,
        texte,
        fichier,
        courrier=c,
        texte_structurel=forme
        in (
            FormeDocument.LETTRE_PERSONNELLE,
            FormeDocument.NOTE_SERVICE,
            FormeDocument.COMPTE_RENDU,
        ),
    )
    presentation = _presentation(
        langue or c.langue,
        police or c.police,
        taille if taille is not None else c.taille,
        c.une_page if une_page is None else une_page,
    )
    for champ, valeur in presentation.items():
        setattr(c, champ, valeur)
    c.forme = forme
    for champ, valeur in champs_document.items():
        setattr(c, champ, valeur)
    c.objet, c.texte = objet[:250], texte
    if titre is not None or forme != FormeDocument.STANDARD:
        c.titre = _titre_forme(c.nature, titre if titre is not None else c.titre, forme)
    if lieu is not None and lieu.strip():
        c.lieu = lieu.strip()[:100]
    if adresse is not None:
        c.adresse = adresse.strip()[:500]
    if not c.adresse:  # vidée : le site propose de nouveau (français) ou demande « Hlan … »
        bureaux = [
            u
            for u in (
                unite_par_cle(d.unite_cle)
                for d in c.destinataires.filter(
                    type=TypeDestinataire.BUREAU, transmis_par="", actif=True
                )
            )
            if u is not None
        ]
        membres = [
            d.membre
            for d in c.destinataires.filter(
                type=TypeDestinataire.MEMBRE, transmis_par="", actif=True
            ).select_related("membre")
        ]
        c.adresse = adresse_proposee(c.nature, c.langue, bureaux, membres).strip()
    _verifier_adresse(c.langue, c.adresse)
    return extension


def _actualiser_membres_destinataires(c, unite, membres, par):
    souhaites = _membres_selectionnes(unite, membres)
    if (
        not souhaites
        and not c.destinataires.filter(type=TypeDestinataire.BUREAU, actif=True).exists()
    ):
        raise CourrierRefuse("Choisissez au moins un destinataire (bureau ou membre).")
    existants = list(
        c.destinataires.filter(
            type=TypeDestinataire.MEMBRE, transmis_par="", actif=True
        ).select_related("membre")
    )
    ids_actuels = {d.membre_id for d in existants}
    ids_souhaites = {m.pk for m in souhaites}
    retires = [d for d in existants if d.membre_id not in ids_souhaites]
    ajoutes = [m for m in souhaites if m.pk not in ids_actuels]
    if not retires and not ajoutes:
        return
    maintenant = timezone.now()
    if retires:
        Destinataire.objects.filter(pk__in=[d.pk for d in retires]).update(
            actif=False, retire_le=maintenant, retire_par_id=par.pk
        )
    Destinataire.objects.bulk_create(
        [
            Destinataire(
                courrier=c,
                type=TypeDestinataire.MEMBRE,
                membre=m,
                libelle=m.nom_complet,
            )
            for m in ajoutes
        ]
    )
    _journal(
        par,
        journal.COURRIER_DESTINATAIRES_MODIFIES,
        unite=unite.cle,
        courrier=c.pk,
        objet=c.objet,
        ajoutes=[m.matricule for m in ajoutes],
        retires=[d.membre.matricule for d in retires],
    )


@transaction.atomic
def modifier(
    courrier: Courrier,
    *,
    objet: str,
    par,
    texte: str = "",
    fichier=None,
    lieu: str | None = None,
    adresse: str | None = None,
    titre: str | None = None,
    langue: str | None = None,
    police: str | None = None,
    taille: int | None = None,
    une_page: bool | None = None,
    forme: str | None = None,
    champs_document: dict | None = None,
    membres=None,
    soumettre: bool = False,
) -> Courrier:
    """Le préparateur corrige un courrier en correction ; `soumettre` le renvoie à la signature."""
    c = _verrouiller(courrier)
    unite = _preparateur(c, par)
    if c.etat != Etat.A_CORRIGER:
        raise CourrierRefuse("Cliquez d'abord sur « Modifier » : le courrier passe en correction.")
    extension = _appliquer_modifications(
        c,
        objet=objet,
        texte=texte,
        fichier=fichier,
        lieu=lieu,
        adresse=adresse,
        titre=titre,
        langue=langue,
        police=police,
        taille=taille,
        une_page=une_page,
        forme=forme,
        champs_document=champs_document,
    )
    if extension:
        c.fichier.save(
            _nom_de_fichier(fichier.name, extension),
            _contenu_nettoye(fichier, extension),
            save=False,
        )
    c.version += 1  # le signataire doit relire la nouvelle version
    c.save()
    if membres is not None:
        _actualiser_membres_destinataires(c, unite, membres, par)
        if adresse is not None and not adresse.strip():
            bureaux = [
                u
                for u in (
                    unite_par_cle(d.unite_cle)
                    for d in c.destinataires.filter(
                        type=TypeDestinataire.BUREAU, actif=True, transmis_par=""
                    )
                )
                if u is not None
            ]
            membres_actifs = [
                d.membre
                for d in c.destinataires.filter(
                    type=TypeDestinataire.MEMBRE, actif=True, transmis_par=""
                ).select_related("membre")
            ]
            c.adresse = adresse_proposee(c.nature, c.langue, bureaux, membres_actifs).strip()
            c.save(update_fields=["adresse"])
    _journal(par, "courrier_modifie", unite=unite.cle, courrier=c.pk, objet=c.objet)
    if soumettre:
        return soumettre_a_la_signature(c, par=par)
    return c


@transaction.atomic
def soumettre_a_la_signature(courrier: Courrier, *, par) -> Courrier:
    c = _verrouiller(courrier)
    unite = _preparateur(c, par)
    if c.etat != Etat.A_CORRIGER:
        raise CourrierRefuse("Ce courrier n'est pas en correction.")
    c.etat, c.motif_renvoi = Etat.A_SIGNER, ""
    c.save(update_fields=["etat", "motif_renvoi"])
    _journal(par, "courrier_soumis", unite=unite.cle, courrier=c.pk, objet=c.objet)
    _avertir_signataires(c, unite)
    return c


@transaction.atomic
def planifier_envoi(courrier: Courrier, *, quand, par) -> Courrier:
    """Planifie un envoi futur sans envoyer ni supprimer la possibilité de correction."""
    c = _verrouiller(courrier)
    unite = _preparateur(c, par)
    if c.etat in (Etat.ENVOYE, Etat.ANNULE):
        raise CourrierRefuse("Seul un courrier non envoyé peut être programmé.")
    if quand is None:
        raise CourrierRefuse("Indiquez la date et l'heure de l'envoi différé.")
    if timezone.is_naive(quand):
        quand = timezone.make_aware(quand)
    if quand <= timezone.now():
        raise CourrierRefuse("La date de l'envoi différé doit être future.")
    c.date_envoi_programmee = quand
    c.programme_par = par
    c.save(update_fields=["date_envoi_programmee", "programme_par"])
    local = timezone.localtime(quand)
    _journal(
        par,
        "courrier_programme",
        unite=unite.cle,
        courrier=c.pk,
        objet=c.objet,
        quand=local.strftime("%d/%m/%Y à %H:%M"),
    )
    return c


@transaction.atomic
def annuler_programmation(courrier: Courrier, *, par) -> Courrier:
    c = _verrouiller(courrier)
    unite = _preparateur(c, par)
    if c.date_envoi_programmee is None:
        raise CourrierRefuse("Aucun envoi différé n'est programmé.")
    c.date_envoi_programmee = None
    c.programme_par = None
    c.save(update_fields=["date_envoi_programmee", "programme_par"])
    _journal(
        par,
        "courrier_programmation_annulee",
        unite=unite.cle,
        courrier=c.pk,
        objet=c.objet,
    )
    return c


@transaction.atomic
def annuler(courrier: Courrier, *, par) -> Courrier:
    c = _verrouiller(courrier)
    unite = unite_expeditrice(c)
    if unite is None or unite not in unites_courrier(par):
        raise CourrierRefuse("Vous ne pouvez pas abandonner ce courrier.")
    if c.etat not in (Etat.A_SIGNER, Etat.A_CORRIGER):
        raise CourrierRefuse("Un courrier envoyé ne s'abandonne pas.")
    c.etat, c.date_abandon = Etat.ANNULE, timezone.now()
    c.date_envoi_programmee, c.programme_par = None, None
    c.save(update_fields=["etat", "date_abandon", "date_envoi_programmee", "programme_par"])
    _journal(par, "courrier_abandonne", unite=unite.cle, courrier=c.pk, objet=c.objet)
    return c


@transaction.atomic
def reprendre(courrier: Courrier, *, par) -> Courrier:
    """Un courrier abandonné revient en correction (à modifier, puis soumettre)."""
    c = _verrouiller(courrier)
    unite = _preparateur(c, par)
    if c.etat != Etat.ANNULE:
        raise CourrierRefuse("Seul un courrier abandonné se reprend.")
    c.etat, c.date_abandon, c.motif_renvoi = Etat.A_CORRIGER, None, ""
    c.save(update_fields=["etat", "date_abandon", "motif_renvoi"])
    _journal(par, "courrier_repris", unite=unite.cle, courrier=c.pk, objet=c.objet)
    return c


def _effacer(c: Courrier) -> None:
    """Efface un courrier jamais envoyé, ses destinataires et ses fichiers."""
    fichiers = [p.fichier for p in c.pieces.all()] + ([c.fichier] if c.fichier else [])
    PieceJointe.objects.filter(courrier=c).delete()
    Destinataire.objects.filter(courrier=c).delete()
    Courrier.objects.filter(pk=c.pk, etat=Etat.ANNULE).delete()
    noms = [(f.storage, f.name) for f in fichiers]

    def effacer_fichiers():
        for stockage, nom in noms:
            try:
                stockage.delete(nom)
            except OSError:  # un fichier déjà absent n'arrête pas les autres
                pass

    transaction.on_commit(effacer_fichiers)


def _trace(c: Courrier) -> dict:
    return {
        "courrier": c.pk,
        "objet": c.objet,
        "expediteur": c.expediteur_cle,
        "prepare_par": getattr(c.prepare_par, "identifiant", ""),
    }


@transaction.atomic
def supprimer(courrier: Courrier, *, par) -> None:
    """Supprimer soi-même un courrier abandonné (jamais un courrier envoyé)."""
    c = _verrouiller(courrier)
    unite = _preparateur(c, par)
    if c.etat != Etat.ANNULE:
        raise CourrierRefuse("Seul un courrier abandonné se supprime.")
    _journal(par, "courrier_supprime", unite=unite.cle, **_trace(c))
    _effacer(c)


DUREE_ABANDON_JOURS = 30  # décision du 18/11/2026 : un mois


def purger_abandonnes(jours: int = DUREE_ABANDON_JOURS) -> int:
    """Tâche quotidienne : efface les courriers abandonnés depuis plus d'un mois (une entrée de
    journal par courrier, dans le journal de son bureau)."""
    limite = timezone.now() - datetime.timedelta(days=jours)
    effaces = 0
    for pk in Courrier.objects.filter(etat=Etat.ANNULE, date_abandon__lt=limite).values_list(
        "pk", flat=True
    ):
        try:
            with transaction.atomic():
                c = (
                    Courrier.objects.select_for_update(of=("self",))
                    .select_related("prepare_par")
                    .filter(pk=pk, etat=Etat.ANNULE, date_abandon__lt=limite)
                    .first()
                )
                if c is None:
                    continue
                _journal(None, "courriers_purges", unite=c.expediteur_cle, **_trace(c))
                _effacer(c)
                effaces += 1
        except Exception:  # noqa: BLE001 — un courrier en échec n'empêche pas les autres
            import logging

            logging.getLogger(__name__).exception("Effacement du courrier %s impossible", pk)
    return effaces


# --- Signature -----------------------------------------------------------------------------------
def _image_signature(fichier) -> ContentFile:
    """PNG nettoyé, fond blanc rendu transparent, 900 × 360 pixels au plus."""
    if type_fichier(fichier) == "pdf":
        raise CourrierRefuse("La signature doit être une image JPEG ou PNG.")
    image = Image.open(fichier, formats=FORMATS_IMAGES)
    image.load()
    image = image.convert("RGBA")
    image.thumbnail((900, 360))
    r, g, b, a = image.split()
    clair = ImageChops.darker(ImageChops.darker(r, g), b).point(lambda v: 0 if v > 225 else 255)
    image.putalpha(ImageChops.multiply(a, clair))
    cadre = image.getchannel("A").getbbox()  # recadrage sur le trait (marges blanches retirées)
    if cadre:
        g, h, d, b = cadre
        image = image.crop(
            (max(0, g - 6), max(0, h - 6), min(image.width, d + 6), min(image.height, b + 6))
        )
    sortie = io.BytesIO()
    image.save(sortie, "PNG")
    return ContentFile(sortie.getvalue(), name="signature.png")


def deposer_signature(
    compte, fichier, *, mot_de_passe: str = "", code: str = ""
) -> SignatureDeposee:
    """Le signataire dépose lui-même l'image de sa signature (personne d'autre ne le peut).

    Pour la **changer**, il confirme son identité : mot de passe, plus le code à 6 chiffres si sa
    double vérification est active (décision du 18/11/2026)."""
    if not peut_deposer_signature(compte):
        raise CourrierRefuse(
            "Seuls le Président, les Chefs et les Secrétaires en fonction déposent une signature."
        )
    contenu = _image_signature(fichier)  # l'image d'abord : un code n'est pas gaspillé
    remplacement = signature_active(compte) is not None
    if remplacement:
        from apps.securite.services import confirmer_identite

        erreur = confirmer_identite(compte, mot_de_passe, code)
        if erreur:
            raise CourrierRefuse(erreur)
    with transaction.atomic():
        Compte.objects.select_for_update().filter(pk=compte.pk).first()  # dépôts simultanés
        actives = SignatureDeposee.objects.filter(compte=compte, active=True)
        if actives.exists() and not remplacement:  # dépôt simultané : on recommence, confirmé
            raise CourrierRefuse("Une signature vient d'être déposée : rechargez la page.")
        remplacee = actives.update(active=False)
        sig = SignatureDeposee(compte=compte)
        sig.image.save(f"signature-{compte.pk}.png", contenu, save=True)
        _journal(compte, "signature_deposee", remplacement=bool(remplacee))
        return sig


def signature_active(compte) -> SignatureDeposee | None:
    return SignatureDeposee.objects.filter(compte=compte, active=True).first()


def peut_signer(compte, courrier: Courrier):
    unite = unite_expeditrice(courrier)
    return qualite_signataire(compte, unite) if unite is not None else None


@transaction.atomic
def valider(courrier: Courrier, *, par, version: int | None = None) -> Courrier:
    """Signature : le courrier reçoit son numéro définitif, la signature du validateur et part."""
    c = _verrouiller(courrier)
    unite = unite_expeditrice(c)
    qualite = qualite_signataire(par, unite) if unite is not None else None
    if qualite is None:
        raise CourrierRefuse(
            "Seul le signataire du bureau (Président ou Chef ; le Secrétaire pour ordre) valide."
        )
    if c.etat == Etat.A_CORRIGER:
        raise CourrierRefuse("Ce courrier est en correction : il sera signé une fois corrigé.")
    if c.etat != Etat.A_SIGNER:
        raise CourrierRefuse("Ce courrier n'attend pas de signature.")
    sig = signature_active(par)
    if sig is None:
        raise CourrierRefuse(
            "Déposez d'abord l'image de votre signature (rubrique « Ma signature »)."
        )
    visibles = membres_visibles(unite)
    for d in c.destinataires.filter(
        type=TypeDestinataire.MEMBRE, transmis_par="", actif=True
    ).select_related("membre"):
        if d.membre.statut in SORTIS or not visibles.filter(pk=d.membre_id).exists():
            raise CourrierRefuse(
                f"{d.libelle} ne peut plus recevoir ce courrier (sorti du bureau ou du "
                "mouvement) : demandez une correction au secrétaire."
            )
    if version is not None and version != c.version:
        raise CourrierRefuse(
            "Le courrier a été modifié depuis que vous l'avez ouvert : relisez-le avant de signer."
        )
    # Numéro définitif : le suivant de l'année de la signature (jamais deux fois le même).
    c.annee = timezone.localdate().year
    c.numero_ordre = proposer_numero(unite, c.annee)
    membre = getattr(par, "membre", None)
    c.etat = Etat.ENVOYE
    c.numero = numero_complet(unite, c.numero_ordre, c.annee)
    c.signe_par = par
    c.qualite = Qualite.TITULAIRE if qualite[0] == "titulaire" else Qualite.PO
    c.fonction_signataire = qualite[1]
    c.nom_signataire = membre.nom_complet if membre is not None else str(par)
    c.signature = sig
    c.date_envoi = timezone.now()
    try:
        with transaction.atomic():
            c.save()
    except IntegrityError as e:
        raise CourrierRefuse(
            "Un autre courrier vient d'être signé au même moment : cliquez de nouveau "
            "sur « Signer »."
        ) from e
    _journal(par, "courrier_envoye", unite=unite.cle, courrier=c.pk, numero=c.numero, objet=c.objet)
    texte, pk = c.texte, c.pk
    if c.langue == Langue.GOUN:  # le lexique goun n'apprend que des courriers en goun
        transaction.on_commit(lambda: _apprendre_mots(texte))
    transaction.on_commit(lambda: _prevenir_destinataires(Courrier.objects.get(pk=pk)))
    return c


@transaction.atomic
def executer_envois_programmes() -> int:
    """Envoie une fois les courriers dus, avec verrouillage et réexamen de toutes les conditions."""
    from apps.bureaux.perimetre import signataires_courrier
    from apps.notifications.services import notifier

    maintenant = timezone.now()
    ids = list(
        Courrier.objects.filter(
            date_envoi_programmee__lte=maintenant,
            date_envoi__isnull=True,
        )
        .exclude(etat=Etat.ANNULE)
        .values_list("pk", flat=True)
    )
    envoyes = 0
    for pk in ids:
        c = (
            Courrier.objects.select_for_update(of=("self",))
            .select_related("prepare_par")
            .filter(pk=pk)
            .first()
        )
        if c is None or c.date_envoi is not None or c.date_envoi_programmee is None:
            continue
        if c.etat == Etat.ENVOYE:
            continue
        if c.etat != Etat.A_SIGNER:
            continue
        unite = unite_expeditrice(c)
        if unite is None:
            continue

        candidats = []
        for signataire in signataires_courrier(unite):
            qualite = qualite_signataire(signataire, unite)
            if qualite is not None and signature_active(signataire) is not None:
                candidats.append((0 if qualite[0] == "titulaire" else 1, signataire))
        if not candidats:
            motif = "aucun signataire autorisé avec une signature active"
            tentative_precedente = c.derniere_tentative_envoi
            c.derniere_tentative_envoi = maintenant
            c.save(update_fields=["derniere_tentative_envoi"])
            _journal(
                None,
                "courrier_programme_echec",
                unite=unite.cle,
                courrier=c.pk,
                objet=c.objet,
                motif=motif,
            )
            if c.prepare_par_id:
                limite = maintenant - datetime.timedelta(hours=6)
                if tentative_precedente is None or tentative_precedente <= limite:
                    comptes_avertis = list(
                        dict.fromkeys([c.prepare_par, *signataires_courrier(unite)])
                    )
                    message = (
                        f"Envoi différé impossible : « {c.objet} » — ajoutez une signature active."
                    )
                    lien = f"/courrier/c/{c.pk}/"
                    transaction.on_commit(
                        lambda comptes=comptes_avertis, message=message, lien=lien: notifier(
                            comptes, message, lien
                        )
                    )
            continue

        candidats.sort(key=lambda item: item[0])
        signataire = candidats[0][1]
        try:
            valider(c, par=signataire, version=c.version)
        except CourrierRefuse as erreur:
            c.derniere_tentative_envoi = maintenant
            c.save(update_fields=["derniere_tentative_envoi"])
            _journal(
                None,
                "courrier_programme_echec",
                unite=unite.cle,
                courrier=c.pk,
                objet=c.objet,
                motif=str(erreur),
            )
            continue
        c.refresh_from_db()
        if c.etat == Etat.ENVOYE:
            envoyes += 1
    return envoyes


def _prevenir_destinataires(c: Courrier) -> None:
    """Après l'envoi (hors verrou) : responsables des bureaux et membres destinataires."""
    from apps.bureaux.perimetre import titulaires_gestion_par_cle
    from apps.notifications.services import notifier

    nature = {"communique": "Communiqué", "autre": (c.titre or "Document").capitalize()}.get(
        c.nature, "Courrier"
    )
    message = f"{nature} reçu de {c.expediteur_libelle} : « {c.objet} » (n° {c.numero})."
    lien = f"/courrier/c/{c.pk}/"
    lignes = c.destinataires.filter(actif=True).select_related("membre__compte")
    cles = [d.unite_cle for d in lignes if d.type == TypeDestinataire.BUREAU]
    comptes = [compte for liste in titulaires_gestion_par_cle(cles).values() for compte in liste]
    comptes += [
        d.membre.compte
        for d in lignes
        if d.type == TypeDestinataire.MEMBRE and d.membre and d.membre.compte_id
    ]
    notifier(comptes, message, lien)


@transaction.atomic
def renvoyer(courrier: Courrier, *, motif: str, par) -> Courrier:
    """Le signataire renvoie le courrier au préparateur pour correction."""
    c = _verrouiller(courrier)
    if peut_signer(par, c) is None:
        raise CourrierRefuse("Seul un signataire du bureau renvoie un courrier.")
    if c.etat != Etat.A_SIGNER:
        raise CourrierRefuse("Ce courrier n'attend pas de signature.")
    motif = (motif or "").strip()
    if not motif:
        raise CourrierRefuse("Indiquez ce qu'il faut corriger.")
    c.etat, c.motif_renvoi = Etat.A_CORRIGER, motif[:300]
    c.save(update_fields=["etat", "motif_renvoi"])
    _journal(par, "courrier_renvoye", unite=c.expediteur_cle, courrier=c.pk, motif=c.motif_renvoi)
    if c.prepare_par_id and c.prepare_par_id != par.pk:
        from apps.notifications.services import notifier

        comptes, lien = [c.prepare_par], f"/courrier/c/{c.pk}/"
        message = f"Courrier à corriger : « {c.objet} » ({c.motif_renvoi})."
        transaction.on_commit(lambda: notifier(comptes, message, lien))
    return c


# --- Réception -----------------------------------------------------------------------------------
def destinataires_du_compte(compte, courrier: Courrier) -> list[Destinataire]:
    """Lignes de destinataire que ce compte représente (son bureau, ou lui-même)."""
    if not courrier.envoye:
        return []
    cles = [u.cle for u in unites_courrier(compte)]
    return list(
        courrier.destinataires.filter(
            (
                Q(type=TypeDestinataire.BUREAU, unite_cle__in=cles)
                | Q(type=TypeDestinataire.MEMBRE, membre__compte=compte)
            ),
            actif=True,
        )
    )


def marquer_recus(destinataires, compte) -> None:
    """Accusé de réception : le courrier est apparu dans la boîte du responsable."""
    pks = [d.pk for d in destinataires if d.recu_le is None]
    if pks:
        Destinataire.objects.filter(pk__in=pks, recu_le__isnull=True).update(recu_le=timezone.now())


def ouvrir(destinataire: Destinataire, compte) -> None:
    """Accusé de lecture : la première ouverture est gardée."""
    maintenant = timezone.now()
    Destinataire.objects.filter(pk=destinataire.pk, recu_le__isnull=True).update(recu_le=maintenant)
    Destinataire.objects.filter(pk=destinataire.pk, lu_le__isnull=True).update(
        lu_le=maintenant, lu_par=compte
    )


@transaction.atomic
def accuser(destinataire: Destinataire, *, par) -> Destinataire:
    """Bouton « Courrier reçu »."""
    d = Destinataire.objects.select_for_update().select_related("courrier").get(pk=destinataire.pk)
    if d.pk not in {x.pk for x in destinataires_du_compte(par, d.courrier)}:
        raise CourrierRefuse("Ce courrier ne vous est pas adressé.")
    if d.accuse_le is None:
        ouvrir(d, par)
        Destinataire.objects.filter(pk=d.pk).update(accuse_le=timezone.now(), accuse_par=par)
        _journal(par, "courrier_accuse", unite=d.unite_cle, courrier=d.courrier_id)
        d.refresh_from_db()
    return d


@transaction.atomic
def transmettre_aux_membres(courrier: Courrier, unite: Unite, *, par, membres=None) -> int:
    """Un bureau destinataire transmet à des membres de son périmètre."""
    if unite not in unites_courrier(par):
        raise CourrierRefuse("Seul un responsable du bureau destinataire peut transmettre.")
    c = _verrouiller(courrier)
    if not c.envoye:
        raise CourrierRefuse("Seul un courrier envoyé se transmet aux membres.")
    if not c.destinataires.filter(
        type=TypeDestinataire.BUREAU, unite_cle=unite.cle, actif=True
    ).exists():
        raise CourrierRefuse("Ce courrier n'a pas été adressé à votre bureau.")
    if membres is None:
        if not (c.communique and unite.niveau == Niveau.PAROISSE):
            raise CourrierRefuse("Choisissez les membres auxquels transmettre ce courrier.")
        selection = list(
            membres_visibles(unite).exclude(statut__in=SORTIS).select_related("compte")
        )
        action, type_message = journal.COURRIER_TRANSMIS, "communiqué"
    else:
        selection = _membres_selectionnes(unite, membres)
        if not selection:
            raise CourrierRefuse("Choisissez au moins un membre destinataire.")
        action, type_message = journal.COURRIER_TRANSFERE, "courrier"
    deja = set(
        c.destinataires.filter(type=TypeDestinataire.MEMBRE, actif=True).values_list(
            "membre", flat=True
        )
    )
    nouveaux = [
        Destinataire(
            courrier=c,
            type=TypeDestinataire.MEMBRE,
            membre=m,
            libelle=m.nom_complet,
            transmis_par=unite.cle,
        )
        for m in selection
        if m.pk not in deja
    ]
    Destinataire.objects.bulk_create(nouveaux)
    _journal(par, action, unite=unite.cle, courrier=c.pk, objet=c.objet, nombre=len(nouveaux))
    from apps.notifications.services import notifier

    comptes = [d.membre.compte for d in nouveaux if d.membre.compte_id]
    message = f"{type_message.capitalize()} transmis par {unite.libelle} : « {c.objet} »."
    lien = f"/courrier/c/{c.pk}/"
    transaction.on_commit(lambda: notifier(comptes, message, lien))
    return len(nouveaux)


# --- Consultation --------------------------------------------------------------------------------
def peut_voir(compte, courrier: Courrier) -> bool:
    if not getattr(compte, "is_authenticated", False) or not compte.is_active:
        return False
    cles = {u.cle for u in unites_courrier(compte)}
    if courrier.expediteur_cle in cles:
        return True
    if courrier.etat in (Etat.A_SIGNER, Etat.A_CORRIGER) and peut_signer(compte, courrier):
        return True
    # Décision du 18/11/2026 : pas de droit de regard du BNC sur les courriers des
    # autres niveaux ; il ne voit que ce qu'il envoie ou ce qui lui est adressé.
    return bool(destinataires_du_compte(compte, courrier))


def courriers_recus(unite: Unite):
    return (
        Courrier.objects.filter(
            etat=Etat.ENVOYE,
            destinataires__type=TypeDestinataire.BUREAU,
            destinataires__unite_cle=unite.cle,
            destinataires__actif=True,
        )
        .distinct()
        .order_by("-date_envoi")
    )


def courriers_envoyes(unite: Unite):
    return Courrier.objects.filter(expediteur_cle=unite.cle).order_by("-date_preparation")


def courriers_a_signer(compte):
    """Courriers en attente que ce compte peut signer."""
    from apps.bureaux.models import Mandat
    from apps.bureaux.perimetre import SIGNATAIRES_PO, SIGNATAIRES_TITULAIRES
    from apps.membres.models import Statut

    noms = (*SIGNATAIRES_TITULAIRES.values(), *SIGNATAIRES_PO.values())
    mandats = Mandat.objects.en_cours().filter(
        membre__compte=compte, membre__statut=Statut.ACTIF, fonction__nom__in=noms
    )
    cles = set()
    for m in mandats.select_related("fonction"):
        cles.add(
            "national"
            if m.fonction.niveau == Niveau.NATIONAL
            else f"{m.fonction.niveau}-{m.unite.pk}"
        )
    return Courrier.objects.filter(expediteur_cle__in=cles, etat=Etat.A_SIGNER)


def courriers_du_membre(membre):
    return (
        Courrier.objects.filter(
            etat=Etat.ENVOYE,
            destinataires__type=TypeDestinataire.MEMBRE,
            destinataires__membre=membre,
            destinataires__actif=True,
        )
        .distinct()
        .order_by("-date_envoi")
    )


# --- Clavier goun --------------------------------------------------------------------------------
MOT = re.compile(r"(?:[^\W\d_]|[̀-ͯ])+")
LONGUEUR_MIN = 3


FRANCAIS = set("abcdefghijklmnopqrstuvwxyzàâäçéèêëîïôöùûüÿœæ")
SEUIL_COURRIERS = 2  # un mot appris n'est proposé qu'après 2 courriers différents


def _mots(texte: str) -> list[str]:
    """Mots goun du texte : au moins une lettre hors de l'alphabet français (ẹ, ọ, ɖ, ɛ, á…).

    Les mots français et les noms propres (écrits avec une majuscule) ne sont pas appris : les
    propositions ne doivent rien révéler des courriers des autres bureaux.
    """
    texte = unicodedata.normalize("NFC", texte or "")
    resultat = []
    for m in MOT.findall(texte):
        if not (LONGUEUR_MIN <= len(m) <= 60) or m[0] != m[0].lower():
            continue
        if any(ch not in FRANCAIS for ch in m.lower()):
            resultat.append(m.lower())
    return resultat


def _apprendre_mots(texte: str) -> None:
    """Chaque courrier compte une fois par mot (ordre trié : pas de verrous croisés)."""
    for mot in sorted(set(_mots(texte))):
        obj, cree = MotClavier.objects.get_or_create(
            mot=mot, defaults={"origine": OrigineMot.APPRIS, "nombre": 1}
        )
        if not cree:
            MotClavier.objects.filter(pk=obj.pk).update(nombre=F("nombre") + 1)


def mots_appris_proposes(limite: int = 500):
    return MotClavier.objects.filter(
        actif=True, origine=OrigineMot.APPRIS, nombre__gte=SEUIL_COURRIERS
    ).order_by("-nombre", "mot")[:limite]


def _cle(mot: str) -> str:
    from apps.courrier.models import cle_de_recherche

    return cle_de_recherche(mot)


def proposer_mots(debut: str, limite: int = 8) -> list[str]:
    """Mots qui commencent par `debut`, sans tenir compte des points ni des tons : liste du BN
    d'abord, puis lexique et mots appris (après deux courriers), du plus fréquent au moins."""
    from django.db.models import Case, IntegerField, Value, When

    cle = _cle(debut)
    if not cle:
        return []
    deja = unicodedata.normalize("NFC", debut).lower()
    mots = (
        MotClavier.objects.filter(actif=True, cle__startswith=cle[:60])
        .filter(~Q(origine=OrigineMot.APPRIS) | Q(nombre__gte=SEUIL_COURRIERS))
        .exclude(mot=deja)
        .annotate(
            rang=Case(
                When(origine=OrigineMot.BN, then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            )
        )
        .order_by("rang", "-nombre", "mot")
    )
    candidats = list(mots.values_list("mot", "rang")[:60])
    # Les mots qui gardent les points tapés (« tọ » → tọn avant to) passent devant.
    tape = _sans_tons(deja)
    if "\u0323" in unicodedata.normalize("NFD", tape):  # point tapé : on le respecte d'abord
        candidats.sort(key=lambda p: (p[1], not _sans_tons(p[0]).startswith(tape)))
    return [mot for mot, _rang in candidats[:limite]]


def _sans_tons(mot: str) -> str:
    """Retire les tons mais garde le point souscrit (ẹ, ọ, ṣ)."""
    decompose = unicodedata.normalize("NFD", mot)
    garde = "".join(c for c in decompose if unicodedata.category(c) != "Mn" or c == "\u0323")
    return unicodedata.normalize("NFC", garde)


@transaction.atomic
def enregistrer_mots_bn(texte: str, *, par) -> int:
    """Liste du BN : un mot (ou une courte expression) par ligne ; remplace la liste précédente."""
    lignes = []
    for ligne in (texte or "").splitlines():
        mot = unicodedata.normalize("NFC", ligne.strip()).lower()[:60]
        if mot and mot not in lignes:
            lignes.append(mot)
    MotClavier.objects.filter(origine=OrigineMot.BN).exclude(mot__in=lignes).update(
        origine=OrigineMot.APPRIS
    )
    for mot in lignes:
        MotClavier.objects.update_or_create(
            mot=mot, defaults={"origine": OrigineMot.BN, "actif": True}
        )
    _journal(par, "clavier_modifie", unite="national", mots=len(lignes))
    return len(lignes)


def masquer_mot(mot: str, *, par) -> None:
    MotClavier.objects.filter(mot=unicodedata.normalize("NFC", mot).lower()).update(actif=False)
    _journal(par, "clavier_modifie", unite="national", masque=mot)


def enregistrer_lettres(texte: str, *, par) -> ReglagesClavier:
    r = ReglagesClavier.courant()
    lettres = []
    for x in (texte or "").split():
        x = unicodedata.normalize("NFC", x)
        if unicodedata.category(x[0]) == "Mn":  # ton seul : touche « ◌́ »
            x = "\u25cc" + x
        if len(x) <= 4:
            lettres.append(x)
    if not lettres:
        raise CourrierRefuse("Indiquez au moins une lettre.")
    r.lettres = " ".join(lettres)
    r.save()
    _journal(par, "clavier_modifie", unite="national", lettres=r.lettres)
    return r
