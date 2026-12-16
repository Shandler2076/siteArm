"""Menu principal (refonte du 15/12/2026, plan validé par le mainteneur) :
- « ⌂ Ma page » en tête ; un bloc « À faire » (seulement ce qui attend, avec son nombre) ;
- six rubriques par tâche, chacune avec une icône : Membres, Cotisations, Courrier, Événements,
  Administration, Mon espace (en dernier pour les responsables) ; puis « Paramètres » (thème,
  mot de passe, double vérification) ;
- une rubrique d'un seul lien devient un lien direct ; une seule rubrique ouverte à la fois ;
- « En correction » et « Abandonnés » seulement s'il y a des courriers ;
- Notifications hors du menu (la cloche suffit) ; Protection des données et site public en bas ;
- par bureau à l'intérieur des rubriques quand on a plusieurs bureaux (décision du 19/11/2026).
Les droits ne changent pas : chacun voit les mêmes pages qu'avant, mieux rangées."""

from html import unescape

from django.test import RequestFactory

from apps.bureaux import menu as module_menu


def _menu(compte, chemin="/", **get):
    from apps.bureaux.menu import construire_menu

    requete = RequestFactory().get(chemin, get)
    requete.user = compte
    return construire_menu(requete)


def _titres(menu):
    return [g.titre for g in menu]


def _tous(groupe):
    """Liens d'un groupe, y compris ceux des entrées par bureau (sous-groupes)."""
    for element in groupe.liens:
        yield from getattr(element, "liens", [element]) if hasattr(element, "titre") else [element]


def _libelles(groupe):
    return [lien.libelle for lien in _tous(groupe)]


def _groupe(menu, titre):
    return next(g for g in menu if g.titre == titre)


def _actifs(menu):
    return [(g.titre, lien.libelle) for g in menu for lien in _tous(g) if lien.actif]


def test_menu_bn_six_rubriques_au_plus_sans_doublon(compte_technique):
    menu = _menu(compte_technique)
    # Compte technique : ni fiche membre (pas de « Mon espace »), ni bureau de courrier (le
    # registre et le clavier goun sont dans Administration).
    assert _titres(menu) == ["Membres", "Cotisations", "Événements", "Administration", "Paramètres"]
    assert all(g.icone for g in menu)
    adresses = [(lien.url, lien.libelle) for g in menu for lien in _tous(g)]
    assert len(adresses) == len(set(adresses))
    membres = _groupe(menu, "Membres")
    assert _libelles(membres) == [
        "Tous les membres",
        "Enregistrer un membre",
        "Enregistrer par lots",
        "Photos à valider",
        "Demandes",
        "Décisions à prendre",
        "Listes",
        "Statistiques",
        "Tranches d'âge",
        "Éligibles au grade visé",
        "Promotion après test ou examen",
        "Promotions spéciales",
        "Actes de promotion",
    ]
    # Repères de lecture dans une longue rubrique.
    assert [lien.section for lien in _tous(membres)][:7:6] == ["Registre", "Listes"]
    assert [lien.section for lien in _tous(membres)][-1] == "Grades"
    admin = _libelles(_groupe(menu, "Administration"))
    for libelle in ("Installer un bureau", "Journal", "Registre des courriers", "Clavier goun"):
        assert libelle in admin
    assert "Notifications" not in [lien.libelle for g in menu for lien in _tous(g)]


def test_rubrique_active_sur_sous_page(compte_technique, monde):
    m1 = monde["m1"]
    menu = _menu(compte_technique, f"/bureau/national/membres/{m1.matricule}/")
    assert _actifs(menu) == [("Membres", "Tous les membres")]
    assert [g.titre for g in menu if g.ouvert] == ["Membres"]
    menu = _menu(compte_technique, f"/membres/bn/{m1.matricule}/")
    assert _actifs(menu) == [("Membres", "Tous les membres")]
    # Le plus long préfixe gagne : « Enregistrer un membre », pas « Tous les membres ».
    menu = _menu(compte_technique, "/membres/bn/enregistrer/")
    assert _actifs(menu) == [("Membres", "Enregistrer un membre")]
    menu = _menu(compte_technique, "/cotisations/national/parts/")
    assert _actifs(menu) == [("Cotisations", "Parts reçues")]


def test_eligibles_distingues_des_listes(compte_technique, monde):
    sec = monde["sec_p1"].compte
    url = f"/bureau/paroisse-{monde['P1'].pk}/listes/"
    menu = _menu(sec, url, envoye="1", eligible_a="5")
    assert _actifs(menu) == [("Membres", "Éligibles au grade visé")]
    assert _actifs(_menu(sec, url)) == [("Membres", "Listes")]
    menu = _menu(compte_technique, "/grades/bn/eligibles/", grade="5")
    assert _actifs(menu) == [("Membres", "Éligibles au grade visé")]


def test_ma_page_hors_des_rubriques(compte_technique):
    assert _actifs(_menu(compte_technique, "/")) == []
    assert _actifs(_menu(compte_technique, "/page-inconnue/")) == []


def test_menu_bureau_paroisse(monde):
    menu = _menu(monde["sec_p1"].compte)
    titres = _titres(menu)
    assert titres[0] == "Membres" and titres[-2:] == ["Mon espace", "Paramètres"]
    assert "Cotisations" in titres and "Courrier" in titres and "Administration" not in titres
    # « Vérifier un membre » d'abord (décision du 19/11/2026), listes et grades réunis.
    assert _libelles(_groupe(menu, "Membres")) == [
        "Vérifier un membre",
        "Membres",
        "Anciens membres",
        "Demandes",
        "Listes",
        "Statistiques",
        "Éligibles au grade visé",
    ]
    courrier = _libelles(_groupe(menu, "Courrier"))
    assert courrier[:3] == ["Nouveau courrier", "Courrier reçu", "Courriers envoyés"]
    assert "En correction" not in courrier and "Courriers abandonnés" not in courrier


def test_etats_du_courrier_seulement_s_il_y_en_a(monde, monkeypatch):
    monkeypatch.setattr(module_menu, "_nb_courriers", lambda cle, etat: 2)
    courrier = _libelles(_groupe(_menu(monde["sec_p1"].compte), "Courrier"))
    assert "En correction" in courrier and "Courriers abandonnés" in courrier


def test_menu_membre_simple(monde):
    menu = _menu(monde["m1"].compte)
    assert _titres(menu) == ["Mon espace", "Paramètres"]
    assert menu[0].ouvert  # seule vraie rubrique : ouverte d'office
    assert _libelles(menu[0]) == [
        "Ma fiche et mon parcours",
        "Ma photo",
        "Mes coordonnées",
        "Mes cotisations",
        "Payer (mobile money)",
        "Mes événements",
        "Mes courriers",
        "Comment faire…",
    ]


def test_rubrique_d_un_seul_lien_devient_directe():
    from apps.bureaux.menu import Groupe, Lien

    assert Groupe("Événements", [Lien("Événements nationaux", "/evenements/")]).direct
    assert not Groupe("X", [Lien("a", "/a/"), Lien("b", "/b/")]).direct


def test_a_faire_seulement_ce_qui_attend(compte_technique, monkeypatch):
    from apps.bureaux.menu import a_faire

    monkeypatch.setattr(module_menu, "_nb_decisions", lambda: 0)
    monkeypatch.setattr(module_menu, "_nb_photos", lambda: 0)
    assert [lien.libelle for lien in a_faire(_menu(compte_technique))] == []
    monkeypatch.setattr(module_menu, "_nb_decisions", lambda: 3)
    monkeypatch.setattr(module_menu, "_nb_photos", lambda: 2)
    faire = {lien.libelle: lien.compteur for lien in a_faire(_menu(compte_technique))}
    assert faire == {"Décisions à prendre": 3, "Photos à valider": 2}


def test_rendu_du_menu(client_technique, monde, monkeypatch):
    monkeypatch.setattr(module_menu, "_nb_decisions", lambda: 4)
    r = client_technique.get(f"/bureau/national/membres/{monde['m1'].matricule}/")
    html = unescape(r.content.decode())
    debut = html.index('<nav class="menu"')
    menu = html[debut : html.index("</nav>", debut)]
    # Ma page en tête, recherche, « À faire », rubriques avec de vraies icônes (SVG du site).
    assert menu.index('class="menu__accueil') < menu.index('class="menu__recherche')
    assert menu.index('class="menu__recherche') < menu.index('class="menu__a-faire')
    assert "Décisions à prendre" in menu[menu.index('class="menu__a-faire') :]
    assert '<svg class="icone"' in menu and "img/icones.svg#membres" in menu
    assert menu.count('<details class="menu__groupe" open') == 1
    assert 'class="actif" aria-current="page">Tous les membres' in menu
    # En bas : protection des données et site public.
    assert menu.index("Protection de vos données") > menu.index("Administration")
    assert "Voir le site public" in menu


def test_bn_avec_un_mandat_local_une_entree_par_bureau(monde, donner_mandat):
    """Décision du 19/11/2026 : dans chaque rubrique, une entrée par bureau, avec son nom."""
    from apps.bureaux.menu import SousGroupe

    sec = monde["sec_p1"]
    donner_mandat(sec, "Secrétaire national")
    menu = _menu(sec.compte)
    for titre in ("Membres", "Courrier"):
        groupe = _groupe(menu, titre)
        bureaux = [e.titre for e in groupe.liens if isinstance(e, SousGroupe)]
        assert bureaux == ["Bureau National de Commandement", "Unité paroissiale — P1"], titre
    membres = _groupe(menu, "Membres")
    assert membres.liens[0].libelle == "Vérifier un membre"
    p1 = next(e for e in membres.liens if getattr(e, "titre", "") == "Unité paroissiale — P1")
    assert [lien.libelle for lien in p1.liens] == [
        "Membres",
        "Anciens membres",
        "Demandes",
        "Listes",
        "Statistiques",
    ]
    # La page ouverte déplie le bon bureau.
    menu = _menu(sec.compte, f"/bureau/paroisse-{monde['P1'].pk}/membres/")
    membres = _groupe(menu, "Membres")
    assert [e.titre for e in membres.liens if getattr(e, "ouvert", False)] == [
        "Unité paroissiale — P1"
    ]


def test_gestes_du_menu_dans_le_script():
    """Une seule rubrique ouverte à la fois ; recherche « Aller à… » (accents ignorés)."""
    from pathlib import Path

    from django.conf import settings

    js = (Path(settings.BASE_DIR) / "static/js/site.js").read_text(encoding="utf-8")
    assert "function menuFluide(" in js and "[data-recherche-menu]" in js
    assert 'querySelectorAll("#menu").forEach(menuFluide)' in js


def test_intertitres_du_menu_en_rouge():
    """Décision du 16/12/2026 : les intertitres (Registre, Listes, Grades, Bureaux et droits,
    Publications…) sont en rouge bordeaux pour bien les distinguer des liens."""
    import re
    from pathlib import Path

    from django.conf import settings

    css = (Path(settings.BASE_DIR) / "static/css/site.css").read_text()
    regle = re.search(r"\.menu__section \{[^}]*\}", css).group(0)
    assert "color: var(--bordeaux)" in regle
