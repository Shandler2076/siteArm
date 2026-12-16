"""Menu principal (refonte du 15/12/2026, plan validé par le mainteneur).

« ⌂ Ma page » en tête, un bloc « À faire » (seulement ce qui attend), puis six rubriques par
tâche, chacune avec une icône : Membres, Cotisations, Courrier, Événements, Administration,
Mon espace (en dernier pour les responsables). Une rubrique d'un seul lien devient un lien
direct. Quand on a plusieurs bureaux, chaque rubrique a une entrée par bureau (19/11/2026).
Chaque fonction n'apparaît qu'une fois dans les rubriques. La rubrique de la page ouverte est
marquée « active », y compris sur ses sous-pages : le lien dont l'adresse est le plus long
préfixe de la page gagne. Une seule rubrique ouverte : celle de la page en cours.
Les droits viennent du gardien des périmètres (`perimetre.py`) et de `MandatBackend`.
"""

from dataclasses import dataclass, field

from django.urls import reverse

from apps.bureaux.perimetre import (
    Niveau,
    Unite,
    est_bn,
    est_tresorier_national,
    est_validateur_reversements,
    peut_deposer_signature,
    peut_gerer_avis_evenement,
    unites_cotisations,
    unites_courrier,
    unites_gerees,
    unites_tresorerie,
    unites_verification,
)

ELIGIBLES = (
    "?envoye=1&statut=actif&eligible_a=&colonnes=matricule&colonnes=nom&colonnes=prenoms"
    "&colonnes=grade&colonnes=date_grade&colonnes=paroisse"
)


@dataclass
class Lien:
    libelle: str
    url: str
    prefixes: tuple = ()
    exact: bool = False  # actif seulement sur l'adresse exacte (Accueil)
    requis: dict = field(default_factory=dict)  # paramètres d'adresse qui distinguent le lien
    compteur: int = 0
    actif: bool = False
    section: str = ""  # repère de lecture dans une longue rubrique (« Registre », « Grades »…)

    def score(self, chemin: str, parametres) -> int:
        """Longueur du préfixe reconnu (0 : pas reconnu)."""
        # Valeur None : le paramètre doit seulement être présent (sa valeur varie).
        if any(
            (k not in parametres) if v is None else parametres.get(k) != v
            for k, v in self.requis.items()
        ):
            return 0
        chemin_lien = self.url.split("?", 1)[0]
        if self.exact:
            return len(chemin_lien) if chemin == chemin_lien else 0
        meilleur = 0
        for p in (chemin_lien, *self.prefixes):
            if chemin.startswith(p):
                meilleur = max(meilleur, len(p))
        # Un lien sans paramètre requis cède la place à un lien qui en a (Listes / Éligibles).
        return meilleur * 2 + (1 if self.requis else 0) if meilleur else 0


@dataclass
class Groupe:
    titre: str
    liens: list
    ouvert: bool = False
    icone: str = ""  # nom du symbole dans static/img/icones.svg

    @property
    def direct(self) -> bool:
        """Un seul lien : on l'affiche directement, sans rubrique à ouvrir."""
        return len(self.liens) == 1 and not isinstance(self.liens[0], SousGroupe)


@dataclass
class SousGroupe:
    """Un bureau dans une rubrique : son nom, et ses liens (dépliés au clic)."""

    titre: str
    liens: list
    ouvert: bool = False
    sous_groupe: bool = True


NOMS_BUREAUX = {
    Niveau.REGION: "Bureau régional de coordination",
    Niveau.CIRCUIT: "Section circuit",
    Niveau.PAROISSE: "Unité paroissiale",
}


def nom_bureau(unite) -> str:
    """« Bureau National de Commandement », « Section circuit — Ekpe A »…"""
    if unite.niveau == Niveau.NATIONAL:
        return "Bureau National de Commandement"
    return f"{NOMS_BUREAUX[unite.niveau]} — {unite.objet.nom}"


def _par_bureau(blocs, avant=(), apres=()) -> list:
    """Un seul bureau : ses liens à plat ; plusieurs : une entrée (dépliable) par bureau."""
    blocs = [(titre, liens) for titre, liens in blocs if liens]
    if len(blocs) == 1:
        milieu = list(blocs[0][1])
    else:
        milieu = [SousGroupe(titre, liens) for titre, liens in blocs]
    return [*avant, *milieu, *apres]


def _liens(groupe):
    """(sous-groupe ou None, lien) pour chaque lien du groupe, sous-groupes compris."""
    for element in groupe.liens:
        if isinstance(element, SousGroupe):
            for lien in element.liens:
                yield element, lien
        else:
            yield None, element


def _membre(user):
    try:
        return user.membre
    except Exception:  # pas de fiche membre (compte technique)
        return None


def construire_menu(request) -> list[Groupe]:
    user = request.user
    if not getattr(user, "is_authenticated", False):
        return []
    gestion_bn = user.has_perm("membres.gerer_membres")
    national = est_bn(user)
    unites = [u for u in unites_gerees(user) if u.niveau != Niveau.NATIONAL]
    # Plusieurs unités (ou le national en plus d'une unité) : chaque lien porte le nom de l'unité.
    plusieurs = len(unites) > 1 or (national and bool(unites))
    national_suffixe = " — national" if national and unites else ""

    def suffixe(unite):
        return f" — {unite.libelle}" if plusieurs else ""

    groupes: list[Groupe] = []
    nat = Unite(Niveau.NATIONAL, None)

    def avec_section(liens, section):
        for lien in liens:
            lien.section = section
        return liens

    # 1. Membres : registre (par bureau), listes et statistiques, grades.
    blocs = []
    if national or gestion_bn:
        registre = []
        if national:
            registre.append(
                Lien(
                    "Tous les membres",
                    reverse("bureaux:membres", args=["national"]),
                    prefixes=("/membres/bn/",),
                )
            )
        if user.has_perm("membres.enregistrer"):
            registre += [
                Lien("Enregistrer un membre", reverse("membres:bn_enregistrer")),
                Lien("Enregistrer par lots", reverse("lots:liste")),
            ]
        if gestion_bn:
            registre.append(
                Lien("Photos à valider", reverse("membres:bn_photos"), compteur=_nb_photos())
            )
        if national:
            registre.append(Lien("Demandes", reverse("mouvements:demandes", args=["national"])))
        if gestion_bn:
            registre.append(
                Lien(
                    "Décisions à prendre",
                    reverse("mouvements:bn_decisions"),
                    compteur=_nb_decisions(),
                )
            )
        listes = []
        if national:
            listes = [
                Lien("Listes", reverse("listes:liste", args=[nat.cle])),
                Lien("Statistiques", reverse("listes:statistiques", args=[nat.cle])),
            ]
            if gestion_bn:
                listes.append(Lien("Tranches d'âge", reverse("listes:tranches")))
        blocs.append(
            (nom_bureau(nat), avec_section(registre, "Registre") + avec_section(listes, "Listes"))
        )
    for u in unites:
        blocs.append(
            (
                nom_bureau(u),
                [
                    Lien("Membres", reverse("bureaux:membres", args=[u.cle])),
                    Lien("Anciens membres", reverse("bureaux:anciens", args=[u.cle])),
                    Lien("Demandes", reverse("mouvements:demandes", args=[u.cle])),
                    Lien("Listes", reverse("listes:liste", args=[u.cle])),
                    Lien("Statistiques", reverse("listes:statistiques", args=[u.cle])),
                ],
            )
        )
    grades = []
    if user.has_perm("grades.gerer"):
        # Grades (13/11/2026) : éligibles → test ou examen → promotion ; promotion spéciale
        # (art. 84) ; actes. Le BN a sa propre page « Éligibles », avec les sessions de test.
        grades = [
            Lien("Éligibles au grade visé", reverse("grades:bn_eligibles")),
            Lien(
                "Promotion après test ou examen",
                reverse("grades:bn_sessions"),
                prefixes=("/grades/bn/serie/",),
            ),
            Lien("Promotions spéciales", reverse("grades:bn_speciales")),
            Lien("Actes de promotion", reverse("grades:bn_actes")),
        ]
    for u in ([nat] if national and not grades else []) + unites:
        nom = national_suffixe if u.niveau == Niveau.NATIONAL else suffixe(u)
        grades.append(
            Lien(
                f"Éligibles au grade visé{nom}",
                reverse("listes:liste", args=[u.cle]) + ELIGIBLES,
                requis={"eligible_a": None},
            )
        )
    avant = []
    if unites_verification(user):
        avant.append(Lien("Vérifier un membre", reverse("bureaux:verifier")))
    membres = _par_bureau(blocs, avant=avant, apres=avec_section(grades, "Grades"))
    if blocs or grades:
        groupes.append(Groupe("Membres", membres, icone="membres"))

    # 2. Cotisations (« Argent » jugé trop familier, 15/12/2026) : cotisations mensuelles et
    # trésorerie, par bureau ; puis les pages nationales.
    blocs = {}
    for u in unites_cotisations(user):
        bloc = blocs.setdefault(u.cle, (nom_bureau(u), []))[1]
        bloc.append(Lien("Cotisations mensuelles", reverse("cotisations:accueil", args=[u.cle])))
        if u.niveau != Niveau.PAROISSE:
            bloc.append(Lien("Parts reçues", reverse("cotisations:parts", args=[u.cle])))
    for u, _agit in unites_tresorerie(user):
        blocs.setdefault(u.cle, (nom_bureau(u), []))[1].append(
            Lien("Trésorerie du bureau", reverse("tresorerie:espace", args=[u.cle]))
        )
    apres = []
    if user.has_perm("tresorerie.creer_speciales"):
        apres.append(Lien("Cotisations spéciales", reverse("tresorerie:bn_speciales")))
    if gestion_bn or est_tresorier_national(user) or est_validateur_reversements(user):
        apres.append(Lien("Reversements mensuels", reverse("tresorerie:bn_reversements")))
    argent = _par_bureau(list(blocs.values()), apres=apres)
    if argent:
        groupes.append(Groupe("Cotisations", argent, icone="cotisations"))

    # 3. Courrier : l'essentiel par bureau ; « En correction » et « Abandonnés » s'il y en a.
    blocs = []
    for u in unites_courrier(user):
        liens = [
            Lien("Nouveau courrier", reverse("courrier:nouveau", args=[u.cle])),
            Lien("Courrier reçu", reverse("courrier:recus", args=[u.cle])),
            Lien(
                "Courriers envoyés",
                reverse("courrier:envoyes", args=[u.cle]),
                prefixes=(f"/courrier/{u.cle}/",),
            ),
        ]
        en_correction = _nb_courriers(u.cle, "a_corriger")
        if en_correction:
            liens.append(
                Lien(
                    "En correction",
                    reverse("courrier:en_correction", args=[u.cle]),
                    compteur=en_correction,
                )
            )
        if _nb_courriers(u.cle, "annule"):  # abandonnés
            liens.append(Lien("Courriers abandonnés", reverse("courrier:abandonnes", args=[u.cle])))
        blocs.append((nom_bureau(u), liens))
    apres = []
    if peut_deposer_signature(user):
        apres += [
            Lien("Courriers à signer", reverse("courrier:a_signer"), compteur=_nb_a_signer(user)),
            Lien("Ma signature", reverse("courrier:ma_signature")),
        ]
    courrier = _par_bureau(blocs, apres=apres)
    if courrier:
        groupes.append(Groupe("Courrier", courrier, icone="courrier"))

    # 4. Événements.
    evenements = []
    if user.has_perm("evenements.gerer"):
        evenements.append(Lien("Événements nationaux", reverse("evenements:liste")))
    if peut_gerer_avis_evenement(user) or any(peut_gerer_avis_evenement(user, u) for u in unites):
        evenements.append(Lien("Avis des membres", reverse("evenements:avis_liste")))
    if evenements:
        groupes.append(Groupe("Événements", evenements, icone="evenements"))

    # 5. Administration (Bureau National de Commandement) : bureaux et droits, contrôle, réglages.
    from apps.bureaux import deux_cles

    bureaux = []
    if deux_cles.peut_voir_les_demandes(user):
        bureaux.append(
            Lien(
                "Actions à valider",
                reverse("bureaux:bn_validations"),
                compteur=deux_cles.demandes_en_attente().count(),
            )
        )
    if user.has_perm("bureaux.installer"):
        bureaux.append(Lien("Installer un bureau", reverse("bureaux:bn_installer")))
    if gestion_bn:
        bureaux.append(
            Lien(
                "Bureaux en place",
                reverse("bureaux:bn_bureaux"),
                prefixes=("/bureau/bn/bureaux/",),
            )
        )
    if user.has_perm("bureaux.installer"):
        bureaux += [
            Lien("Fonctions et droits", reverse("bureaux:bn_fonctions")),
            Lien("Mandats à corriger", reverse("bureaux:bn_mandats_a_corriger")),
        ]
    if gestion_bn:
        bureaux.append(Lien("Mandats à échéance", reverse("bureaux:bn_echeances")))
    if deux_cles._a_la_fonction(user, "Président"):
        bureaux.append(Lien("Déléguer une validation", reverse("bureaux:bn_delegations")))
    controle = []
    if user.has_perm("journal.voir"):
        controle.append(Lien("Journal", reverse("journal:liste")))
    if user.is_superuser:
        controle.append(Lien("Administration technique", "/gestion/"))
    reglages = []
    if gestion_bn:
        reglages += [
            Lien("Réglages des cotisations", reverse("cotisations:bn_reglages")),
            Lien("Numéros des trésoriers", reverse("tresorerie:bn_numeros")),
            Lien("Registre des courriers", reverse("courrier:bn_registre")),
            Lien("Clavier goun", reverse("courrier:bn_clavier")),
        ]
    publications = []
    if user.has_perm("publications.publier"):
        publications = [
            Lien("Photos de l'accueil", reverse("publications:gestion_photos")),
            Lien(
                "Informations",
                reverse("publications:gestion_informations"),
                prefixes=("/publications/informations/",),
            ),
        ]
    administration = (
        avec_section(bureaux, "Bureaux et droits")
        + avec_section(publications, "Publications")
        + avec_section(controle, "Contrôle")
        + avec_section(reglages, "Réglages")
    )
    if administration:
        groupes.append(Groupe("Administration", administration, icone="administration"))

    # 6. Mon espace : en dernier pour les responsables, seul (et ouvert) pour un membre simple.
    espace = _mon_espace(user)
    if espace:
        groupes.append(Groupe("Mon espace", espace, icone="mon-espace", ouvert=not groupes))

    # 7. Paramètres (15/12/2026) : thème du site, mot de passe, double vérification.
    groupes.append(
        Groupe("Paramètres", [Lien("Paramètres", reverse("parametres"))], icone="parametres")
    )

    _marquer_actif(groupes, request.path, request.GET, getattr(request, "rubrique_menu", None))
    return groupes


def _mon_espace(user) -> list[Lien]:
    """Pages du membre lui-même. « Ma page » est en tête du menu, les notifications sous la
    cloche de l'en-tête, la protection des données en bas du menu (15/12/2026)."""
    membre = _membre(user)
    if membre is None:
        return []
    from apps.mouvements.views import demandes_du_membre

    mutations, signalements = demandes_du_membre(membre)
    demandes = (
        [Lien("Mes demandes", reverse("membres:mes_demandes"))]
        if mutations.exists() or signalements.exists()
        else []
    )
    return [
        Lien("Ma fiche et mon parcours", reverse("membres:ma_fiche")),
        *demandes,
        Lien("Ma photo", reverse("membres:ma_photo")),
        Lien("Mes coordonnées", reverse("membres:mes_coordonnees")),
        Lien("Mes cotisations", reverse("cotisations:moi")),
        Lien("Payer (mobile money)", reverse("tresorerie:payer"), prefixes=("/tresorerie/payer",)),
        Lien("Mes événements", reverse("evenements:moi")),
        Lien("Mes courriers", reverse("courrier:moi")),
        Lien("Comment faire…", reverse("aide"), prefixes=("/aide/",)),
    ]


# Ce qui attend une action : repris en tête du menu, dans « À faire », avec son nombre.
A_FAIRE = (
    "Décisions à prendre",
    "Actions à valider",
    "Courriers à signer",
    "En correction",
    "Photos à valider",
)


def a_faire(groupes: list[Groupe]) -> list[Lien]:
    """Raccourcis vers ce qui attend (nombre > 0), sans doublon d'adresse."""
    vus, resultat = set(), []
    for g in groupes:
        for sous, lien in _liens(g):
            if lien.libelle in A_FAIRE and lien.compteur and lien.url not in vus:
                vus.add(lien.url)
                libelle = f"{lien.libelle} — {sous.titre}" if sous else lien.libelle
                resultat.append(Lien(libelle, lien.url, compteur=lien.compteur))
    return resultat


def _nb_photos() -> int:
    from apps.membres.models import EtatPhoto, PhotoIdentite

    return PhotoIdentite.objects.filter(etat=EtatPhoto.EN_ATTENTE).count()


def _nb_courriers(cle: str, etat: str) -> int:
    from apps.courrier.models import Courrier

    return Courrier.objects.filter(expediteur_cle=cle, etat=etat).count()


def _nb_a_signer(user) -> int:
    from apps.courrier.services import courriers_a_signer

    return courriers_a_signer(user).count()


def _nb_decisions() -> int:
    from apps.mouvements.models import EN_COURS, EtatDemande, Mutation, Signalement

    return (
        Mutation.objects.filter(etat__in=EN_COURS).count()
        + Signalement.objects.filter(etat=EtatDemande.BN).count()
    )


def _marquer_actif(groupes: list[Groupe], chemin: str, parametres, rubrique=None) -> None:
    """`rubrique` : adresse imposée par la page (ex. un courrier rattaché à « En correction »)."""
    if rubrique:
        for g in groupes:
            for sous, lien in _liens(g):
                if lien.url == rubrique:
                    g.ouvert = lien.actif = True
                    if sous:
                        sous.ouvert = True
                    return
    meilleur, choix = 0, None
    for g in groupes:
        for sous, lien in _liens(g):
            score = lien.score(chemin, parametres)
            if score > meilleur:
                meilleur, choix = score, (g, sous, lien)
    if choix:
        choix[0].ouvert = choix[2].actif = True
        if choix[1]:
            choix[1].ouvert = True
