# Contexte du projet — site de gestion des membres de l'Armée du Salut (Bénin)

Site Django en français pour gérer les membres : matricules, parcours, bureaux, mutations,
sanctions, puis grades, événements, communication et médias (modules 2 à 5).

## Mainteneur
- **KOUDAKPO Thoovi Marc Aurel** — mainteneur du site, pour le Bureau National de Commandement
  (BNC). C'est sous ce nom que les documents sont établis (cahier des charges, guides).

## Documents de référence
- Cahier des charges général (v2.9, modules 1 à 5 ; module 4 : courrier § 18.1 ; module 2 = grades + cotisations mensuelles
  détaillé § 15-16, décisions du BNC § 15.8 / 16.9 ; nom affiché « Grade Prénoms NOM » ; grade par défaut « Camarade ») : `docs/cahier-des-charges.md` (+ PDF)
- Cahier des charges du module 1 : `docs/superpowers/specs/2026-11-09-module1-fondations-design.md`
  (version PDF : `docs/cahier-des-charges-module1.pdf`)
- Plans de réalisation : `docs/superpowers/plans/`
- Territoire 2027 (répertoire des paroisses reçu le 26/12/2026 ; 15 régions, 109 circuits, 374 paroisses ;
  sans Togo, Côte d'Ivoire-Gabon ni Ifesowopo du Nigeria, décisions du mainteneur ; région 16 fermée par
  `organisation/0002_fermer_ifesowopo` là où elle était chargée ; « TATONNONKON 1 / 2 » noms provisoires ;
  jamais les noms ni téléphones des responsables) :
  `docs/donnees/regions-circuits-paroisses.md` → `apps/organisation/data/territoire_2027.json` ;
  liste publique `/territoire/?vue=regions|circuits|paroisses` (`organisation/views.py::territoire`,
  unités ouvertes seulement, noms d'unités seulement) ouverte par les trois chiffres de l'accueil (28/12/2026)

## Règles métier à ne jamais casser
- Matricule `AAAA-RRAS-NNNN` (ex. `2015-01AS-0157`) : année d'intégration, code région 2 chiffres,
  « AS » fixe, numéro d'ordre par (année, région). Définitif, généré dans une opération verrouillée.
- Code de région : 2 chiffres, jamais réattribué. On ne supprime jamais région/circuit/paroisse :
  on les ferme (`fermer()` / `rouvrir()`).
- Pas d'inscription libre : les membres sont enregistrés par le Bureau national.
- Droits par mandat (fonction + unité + dates) ; un « gardien des périmètres » central (étape 3)
  filtre toutes les données. Un membre simple ne voit jamais un autre membre.
- Pas de photo du CIP sur le site (retirée le 18/12/2026, migration `membres/0010_retrait_cip` : fichiers effacés) ; le NPI (facultatif) reste. Validation des photos : BN uniquement.
- Sanctions : seul le BNC les inscrit sur le site (procédures locales hors site). Statuts : Actif,
  Sanctionné, Exclu, Démissionnaire, Décédé. Catégorie (actif / d'honneur / sympathisant) sans
  effet sur le matricule. Fonctions et durées de mandat : règlement intérieur (`docs/donnees/`).

## Points techniques
- Matricule : `apps/membres/services.py::attribuer_matricule` (verrou `select_for_update`, à appeler
  dans une transaction) ; enregistrement : `enregistrer_membre` (tout ou rien).
- Fichiers sensibles : `stockage_prive` (`PRIVATE_MEDIA_ROOT`, dossier `prive/`), servis uniquement
  par `apps/membres/views_fichiers.py` (404 si pas le droit).
- Gardien des périmètres : `apps/bureaux/perimetre.py` est le SEUL endroit qui décide qui voit
  quels membres (unites_gerees, membres_visibles, unite_depuis_cle…). Toute nouvelle vue passe par lui.
  Mandats du compte lus une fois par requête (`mandats_du_compte`, mémo sur l'objet compte, oublié
  par signal à chaque changement de Mandat/Fonction/Membre, et par `bureaux/memo.py::OubliMandatsQuerySet` pour les changements en masse) : filtrer cette liste, pas de requête.
- Cache : `securite/envois.py::PAGES_SENSIBLES` (no-store) ; pages connectées `private, no-cache` ;
  déconnexion `Clear-Site-Data`. Vignettes : `membres:miniature` (128 × 160, cache privé 1 h).
- Droits BNC : `apps/bureaux/backends.py::MandatBackend` traduit un mandat national de gestion en
  permission `membres.gerer_membres` (vérifier avec `has_perm`).
- Notifications : `apps/notifications/services.py::notifier` / `notifier_unite`.
- Journal : `apps/journal/services.py::journaliser(par, action, unite="", **details)` ; toute
  action sensible y est inscrite (constantes dans `apps/journal/models.py`).
- Listes et statistiques (`apps/listes`) : filtres en base (`membres_filtres`), âge au jour près
  (`ages.py` : « plus de 40 » = 41 ans et plus), chaque chiffre de statistique = nombre de lignes de
  la liste qu'il ouvre (mêmes filtres ; mémo `membres_filtres(..., memo)` partagé par la page : situations des cotisations calculées une fois). Jamais de NPI dans une liste.
- Mouvements (`apps/mouvements`) : mutations (demande paroisse d'arrivée → avis circuit/région de
  départ → décision BN), signalements (décès, démission, réhabilitation, catégorie → décision BN).
  `statuts.py::changer_statut` / `changer_categorie` sont les SEULS points d'entrée des statuts et
  catégories (historique + compte + mandats). Décisions atomiques avec revérification.
- Sanctions (`apps/mouvements/sanctions.py`) : BNC seulement ; statut via `changer_statut` ;
  fin automatique par la commande quotidienne `fin_des_sanctions` ; une sanction se lève, ne se
  supprime pas. Correction exceptionnelle : `apps/membres/services.py::corriger_integration`.
- Journal immuable (`JournalImmuable`) ; page BN `/journal/`.
- Grades (`apps/membres/grades.py` : Camarade = 0, puis 12 grades RI ; `apps/grades`) : `services.py`
  est le SEUL point d'entrée (promouvoir, promouvoir_en_serie, corriger_grade, attribuer_grade_initial ;
  durées art. 78, nomination ≥ Commandant, exceptionnelle art. 84). Nom affiché `nom_complet` =
  « Grade Prénoms NOM ». Démo : `reinitialiser_demo --oui` (PostgreSQL).
- Cotisations (`apps/cotisations`) : `services.py` SEUL point d'écriture (saisie paroisse, validation
  circuit, refus, annulation, parts reçues, réglages BN) ; `regles.py` (mois dus, `situations`) ; accès
  `perimetre.unites_cotisations` (gestion + trésoriers) ; rien sur la fiche membre (état + reçu PDF à part).
- Événements nationaux (`apps/evenements`, BN seulement) : `services.py` SEUL point d'écriture ;
  autorisation PDF (QR → `/evenements/verifier/<jeton>/`, public, valable/non valable) ; impression par
  le membre ou sa paroisse (`perimetre.peut_imprimer_autorisation`) ; les bureaux ne voient pas les événements.
- Journal lisible : `apps/journal/lecture.py` (une phrase par action ; toute nouvelle action y est ajoutée).
- Double vérification BN (`apps/securite`) : TOTP, intergiciel `DoubleVerificationObligatoire` ;
  désactivée dans les tests par `conftest.py` racine (sauf `apps/securite/tests`).
- PDF : ReportLab + polices DejaVu embarquées (`static/fonts/`) ; `dessiner_fiche` pour les PDF multi-fiches.
- Lots Excel (`apps/lots`) : AUCUNE création de membre avant `valider_lot` (tout ou rien) ; validation
  des lignes par `apps/membres/forms.py::valider_futur_membre` (mêmes règles que l'individuel).
- Menu : `apps/bureaux/menu.py::construire_menu` (refonte du 15/12/2026, guide 01) : « Ma page »,
  recherche « Aller à… », « À faire » (`menu.a_faire`, compteurs > 0), six rubriques avec icônes
  SVG (`static/img/icones.svg`, `composants/icone.html`) : Membres, Cotisations, Courrier, Événements,
  Administration, Mon espace ; rubrique d'un lien = lien direct (`Groupe.direct`) ; une seule
  ouverte à la fois et recherche (`site.js::menuFluide`) ; « Paramètres » en dernier (`/parametres/`,
  `comptes/views.py::parametres` : thème, mot de passe, double vérification ; le sélecteur de
  thème de l'en-tête n'est plus que pour les visiteurs) ; filigrane = `logo-armee-du-salut-filigrane.png`
  (fond transparent, sans carré sur les thèmes sombres) ; par bureau à l'intérieur ; rubrique
  active par plus long préfixe d'adresse ; toute nouvelle page du menu y est ajoutée.
- Paroisse actuelle à l'inscription : `enregistrer_membre(paroisse_actuelle=...)` (affectée dès
  l'inscription sur le site ; lots : colonne facultative). Bienvenue au nouveau membre sans mot de passe.
- Notifications : liens par `notifications/services.py::resoudre_lien` (« membre:<matricule> » selon
  les droits) ; clic = lue (`/notifications/<pk>/`).
- Vérifier un membre hors périmètre : 5 matricules différents/jour/compte (`LIMITE_VERIFICATIONS_JOUR`,
  `verification.py::verification_permise`, refus `VERIFICATION_REFUSEE` + alerte BNC 1×/jour) ;
  Chef et Secrétaire seulement (`perimetre.unites_verification`),
  matricule exact, motif journalisé, carte réduite (`membres/verification.py`) ; sexe et âge
  (`age_en_annees`, jamais la date) ; sans photo validée : alerte « Identité NON confirmée par
  photo » + `sans_photo` au journal (17/12/2026). Relances : tuile « Ma photo d'identité »
  (`comptes/tableau.py::_rappel_photo`) et filtre `?sans_photo=1` dans `bureaux:membres`.
- Événements par blocs (20/11/2026, `apps/evenements/blocs.py`) : bureau d'organisation
  (`Evenement.postes_bureau`, `Convocation.poste`, un titulaire par poste), supervision, sections
  (`Role.CHEF_SECTION` unique, `TRAVAILLEUR`), participants (sans section), invitations d'honneur ;
  autorisation : qualité en grand (`Convocation.qualite_autorisation` / `precision_autorisation`),
  plus de « Est autorisé(e) à… » ; en-tête `LOGO_EN_TETE` sans texte ; page Convoquer en onglets.
- Trésorerie (`apps/tresorerie`, `services.py` SEUL point d'écriture) : paiement mobile money parti du
  site (plateforme simulée sur le site d'essai), cotisations spéciales, quittances, reversements
  mensuels (Trésorier national prépare, Président ou Secrétaire national valide) ; rôles dans
  `perimetre.py` (`tresoriers`, `unites_tresorerie`…). Guides : `docs/guides/` (17 : se protéger + fiche incident).
- Cotisations spéciales : cibles `pour_membres` (tous/certains/aucun), `membres_des_bureaux`,
  `membres_designes`, critères, `pour_unites` (l'unité paie ensemble) et `pour_bureaux` ; clé de
  payeur `cle_payeur` (« unite:paroisse-3 » / « paroisse-3 ») ; amende = cotisation liée à une
  `Sanction` (`creer_amende`), jamais listée.
- Grades : `eligibles_au_grade` (grade visé), `SessionEpreuve` / `Candidat` (test ou examen),
  `promouvoir_admis`, `promotion_speciale`, `ActePromotion` (PDF `grades/pdf.py`, signature du
  Président, extrait par promu).
- Courrier (`apps/courrier`, `services.py` SEUL point d'écriture) : préparer (Secrétaire/Chef) →
  `valider` par le signataire (`perimetre.qualite_signataire` : Président/Chef, ou Secrétaire P.O.)
  avec SA `SignatureDeposee` (stockage privé, visible de lui seul) ; numéro par bureau et par année
  (`numero_complet`, sigles BNC/UP/SC/BRC) ; réception par les responsables (`unites_courrier`),
  accusés ; transmission d'un communiqué par la paroisse ; le BN ne voit QUE ses courriers
  envoyés ou reçus (pas ceux des autres niveaux ; registre BN = national seulement) ; PDF `courrier/pdf.py` (modèle national,
  QR → `/courrier/verifier/<jeton>/`) ; clavier goun `static/js/clavier-goun.js` (lettres
  `ReglagesClavier` : ẹ ọ ṣ + tons ; mots `MotClavier` : liste BN, lexique goun 6 481 mots
  `courrier/data/lexique_gun.json`, mots appris ; `proposer_mots` via `/courrier/mots/?debut=`).
  Numéro automatique à la signature ; langue fr/goun ; ligne d'adresse (« À Monsieur le … » / « Hlan … ») ;
  16 polices libres `static/fonts/courrier/` (normal, gras, italique, gras italique ; 15/12/2026) ; en
  goun seulement `models.POLICES_GOUN` (Charis, Gentium, Noto Serif, Andika, Lato : tons bien posés),
  refus dans `services._presentation` ; + taille + « une page » ;
  mise en forme `services.mise_en_forme` (***gras italique***, **gras**, *italique*, __souligné__) ;
  aperçu sans enregistrement (`services.apercu`, `/courrier/<cle>/apercu/`) ; nature « autre » + titre ; états : à signer → en correction
  (`mettre_en_correction`, `soumettre_a_la_signature`) → envoyé ; abandonné (`reprendre`, `supprimer`,
  effacé après 30 jours : `purger_courriers_abandonnes`, tâche quotidienne).
- Fiche d'identification (20/11/2026) : en-tête = marques de l'Église (Congrégation, Comité National
  de Coordination, Bureau National de Commandement), titre + devise dessous ; petits logos AS en
  filigrane (`pdf.petits_logos_en_filigrane`, fiche seule). Authenticité : registre `FicheEmise`
  (`membres/authenticite.py::emettre_fiche`, SEUL point d'écriture ; chaque impression remplace les
  précédentes), numéro FI-AAAA-NNNNNN + QR → `/membres/verifier/<jeton>/` public : authentique ou
  non, matricule, statut, numéro, date — JAMAIS le nom ni la photo.
- En-tête commun de TOUS les documents (20/11/2026) : `membres/entete.py` (`entete_eglise`,
  `entete_excel`) via `listes/exports.py::entete_officiel` ; seuls les courriers (modèle national)
  et la carte d'autorisation gardent le leur. Aucun document ne dessine son propre en-tête (test).
- Listes déroulantes longues : `organisation/widgets.py::ListeAvecRecherche` + `site.js::listeAvecRecherche`
  (filet : toute liste de plus de 15 choix).
- Logos : `LOGO_CONGREGATION_SANS_TEXTE` (triangle + anges, sans texte) là où le nom de la
  Congrégation est déjà écrit (courriers, fiche du membre, accueil) ; l'ancien logo avec le texte en
  arc reste sur les autres PDF (listes, statistiques, autorisations).
- Bureaux (19/11/2026) : alertes d'échéance PAR BUREAU à 30/14/7 jours puis échu
  (`bureaux/services.py::alertes_echeances`, modèle `AlerteBureau`) ; page « Bureaux en place »
  (`views_bn.bureaux_en_place`, composition `bn_bureau`). Cotisations : mois dus depuis janvier de
  l'année d'intégration (`cotisations/regles.py::debut_cotisations`), pas depuis l'inscription.
  Événements : « passés » = tenus (convocations envoyées) ; « non aboutis » à part. Menu : lien
  « Accueil » (`/site/`) et « Ma page » dans Mon espace ; œil dans la case de tout mot de passe (`site.js::voirMotDePasse`, 16/12/2026) ; connexion : on tape les chiffres du matricule, tirets et « AS » ajoutés (`site.js::formatMatricule`, `data-format="matricule"` ; côté serveur `comptes/models.py::normaliser_identifiant`) ; de même (18/12/2026) pour tout champ qui attend un matricule exact : vérifier, demande de mutation, payer pour un autre, installer/pourvoir/remplacer, délégation (test `bureaux/tests/test_saisie_matricule.py`) ; PAS dans les recherches « matricule ou nom ».
- Publications (15/12/2026, `apps/publications`, `services.py` SEUL point d'écriture) : photos du
  diaporama de l'accueil (`PhotoAccueil`, stockage privé servi par `accueil/photos/<pk>/`, accord
  attesté obligatoire, image nettoyée : EXIF retiré, 1920 px) et espace « Informations » en bas de
  l'accueil (`Information`, épinglée, date de fin, image, PDF) ; droit `publications.publier` :
  Président et Secrétaire national d'office, sinon case `droit_publications` ; menu Administration
  → Publications ; guide 15.
- Inspirés de service-public.bj (16/12/2026) : code de vérification court (`securite/codes.py`,
  champ `code` de `FicheEmise`, `Convocation`, `Courrier`) imprimé sous chaque QR et page publique
  `/authentifier/` (`securite/views.py::authentifier`, essais limités par adresse, jamais par
  numéro de fiche) ; confirmation de l'e-mail (`membres/courriel.py`, `Membre.email_confirme`,
  lien signé 7 jours ; `notifier` n'envoie d'e-mail qu'à une adresse confirmée) ; suivi des
  demandes (`mouvements/suivi.py`, frise `_suivi.html`, « Mes demandes » du membre : dates
  seulement, jamais le contenu des avis) ; fiches « Comment faire… » (`comptes/aide.py`, `/aide/`,
  publiques) : toute règle qui change s'y reporte.
- Navigation fluide (16/12/2026, `static/js/site.js`, bloc « Navigation fluide ») : fil des pages
  en `sessionStorage` (jamais envoyé), « ← Retour : <page> » qui saute la page en cours et les
  formulaires envoyés ; sans fil, page parente par les blocs `parent` / `parent_titre` de
  `base.html` (défaut « Ma page ») ; défilement retrouvé ; `data-soumettre-auto` en POST
  enregistré par fetch sans recharger ; onglets (`.onglets`), filtres GET et liens de la même
  page par `location.replace` ; recherches en POST → Post/Redirect/Get (résultat en session :
  vérifier un membre 10 min, aperçu de mutation 15 min ; payer pour un autre → `?matricule=`) ;
  pas d'animation au retour arrière (script en tête de `base.html`, classe `sans-animation`) ;
  menu : position gardée (`_menu.html`). Guide 01.
- Photo d'identité (16/12/2026) : cadrage par le membre (`site.js::cadreurPhoto`, champ caché
  `cadrage` « g,h,l,ht » en fractions, découpe dans `images.py::verifier_et_preparer_photo`,
  minimum 240 × 300 px) ; clic = visionneuse (`a[data-agrandir]`, `<dialog class="visionneuse">`),
  droits (`views_fichiers.photo`) : le membre, le BN, et depuis le 17/12/2026 les bureaux pour la
  photo VALIDÉE de leur périmètre (`_bureau_voit` → `perimetre.peut_voir_membre` ; vignettes dans
  la recherche `bureaux/membres.html`, photo cliquable en tête du profil trouvé, tous onglets :
  `membres/_entete_profil.html`, inclus par `bureaux/fiche_membre.html` et `membres/bn_fiche.html`). Le cadre peut déborder de la photo
  (centre sur la photo, ≤ 2× ; blanc ajouté ; flèches et +/− en plus du glisser). Accueil : titres des blocs centrés et soulignés,
  pied centré.
- Avatar et « Mon profil » (17/12/2026) : `composants/avatar.html` (en-tête + tête du menu,
  contexte `mon_avatar` dans `bureaux/context_processors.py` : photo validée sinon silhouette) ;
  clic → `/membres/mon-profil/` (`views_membre.mon_profil`, jamais le NPI ; compte sans membre →
  Paramètres). Thème : réappliqué au `pageshow` (`base.html`) ; dans Paramètres, choix =
  retour automatique (`site.js::retourApresChoix`, `data-retour-apres-choix`).
- Catégories : exclusives ; pas de signalement « catégorie » ; `statuts.admettre_comme_actif`
  (sympathisant → actif, BNC) et `corriger_categorie` (BN).

- Sécurité (lot du 19/11/2026, `docs/securite/analyse-2026-11-19.md`) : réinitialisation d'un
  titulaire de mandat par le BN seul ; double vérification aussi pour le Trésorier national ;
  paiement simulé interdit sans `SITE_DEMO` (refus au démarrage) ; blocage des connexions par
  identifiant ET par IP (`comptes/securite.py`, `DERRIERE_RELAIS`) ; recherches par matricule
  journalisées et limitées (`journal/recherches.py`) ; envois > `TAILLE_MAX_ENVOI` refusés tôt
  (`securite/envois.py`, + Permissions-Policy) ; Pillow : JPEG/PNG seulement ; versions figées ;
  `/gestion/` en lecture seule hors site d'essai (`securite/admin_lecture.py`,
  `DJANGO_ADMIN_LECTURE_SEULE`) ; journal des coordonnées = noms des champs seulement.
  CSP (`securite/envois.py::politique_contenus`, jeton `request.csp_nonce`) : JAMAIS de onclick=
  ni de `<script>` sans `nonce="{{ request.csp_nonce }}"` ; gestes par attributs `data-confirmer`,
  `data-action`, `data-soumettre-auto` (`static/js/site.js`). Clés TOTP chiffrées
  (`securite/chiffrement.py::SecretChiffre`). `pip-audit` dans les tests GitHub.

- Bureaux et droits (19/11/2026, guide 14) : nomination seulement dans sa zone
  (`bureaux/services.py::raison_hors_zone`) ; `installer_bureau` / `remplacer_titulaire` /
  `pourvoir_poste` ; `mandats_incoherents`. Droits nationaux calculés par
  `perimetre.droits_nationaux` (en dur : `bureaux.installer`, `mouvements.sanctionner`,
  `membres.enregistrer` pour Président et Secrétaire national ; `tresorerie.creer_speciales` ;
  cases `droit_gerer`, `droit_evenements`, `droit_grades`, `droit_journal`). Deux clés et
  délégation : `bureaux/deux_cles.py` (toute action de bureaux/droits/sanctions passe par
  `soumettre_ou_executer`, via `views_bn.appliquer_ou_demander`). Menu par bureau :
  `menu.py::_par_bureau`, `SousGroupe`, `nom_bureau`. Toujours écrire « Bureau National de
  Commandement » en entier. Filigrane PDF : `membres/pdf.py::filigrane` + `mot_filigrane`.
- Style coloré (19/11/2026) : variables CSS en tête de `static/css/site.css` (marine #14284B,
  bordeaux #8E1F35, or #F2C230, fond crème #FBF6EA), Poppins (titres) + Inter (texte) servies par
  le site (`static/fonts/site/`, jamais Google Fonts) ; « Ma page » en tuiles
  (`apps/comptes/tableau.py::tuiles`, rien d'un autre membre) ; photos de l'accueil public dans
  `static/img/photos/` (accord des personnes, mention APDP finalité 10).

- Empreinte du concepteur (28/12/2026, pseudo choisi par le mainteneur : « Shandler2076 ») :
  `apps/comptes/conception.py` SEUL endroit du nom ; pied de chaque page (`composants/signature.html`),
  page publique `/a-propos/`, `nouveau_pdf` / `nouveau_classeur` pour TOUT PDF ou classeur (créateur
  dans les propriétés ; test : aucun `canvas.Canvas(` ni `Workbook()` ailleurs) ; `AUTEURS.md`.

## Hébergement
- Comparatif : `docs/hebergement/comparatif-hebergement.md` ; site d'essai chez alwaysdata (offre
  gratuite) : `docs/guide-alwaysdata.md` + scripts `deploiement/alwaysdata/` (installer, mettre à
  jour, tâches quotidiennes). Réglages lus aussi depuis `.env` (`config/env.py`, l'environnement a
  priorité). Site d'essai : `DJANGO_SITE_DEMO=True` (bandeau + `peupler_demo`, données FICTIVES).
- Sauvegarde complète chiffrée (code en git bundle, dumpdata + pg_dump, fichiers privés, .env ; gpg
  AES-256) : `deploiement/alwaysdata/sauvegarder.sh` ; restauration : `docs/guide-maintenance.md` § 20.
- Manuels à venir (membre, bureaux, manuel ultime du mainteneur ; PDF téléphone + A4, personnages dessinés) : NE PAS les fabriquer avant l'ordre du mainteneur ; tenir à jour `docs/manuels/notes-pour-les-manuels.md` à chaque lot.
- Récapitulatif de tout le projet : `docs/recapitulatif-du-projet.md` (+ PDF), à tenir à jour.
- PDF des documents : `node outils/documents-pdf/fabriquer.mjs` (guide de maintenance § 29), à refaire après chaque modification d'un document qui a un PDF.
- Vrai serveur (17/12/2026, ne pas régler selon l'offre gratuite) : `deploiement/serveur/` (gunicorn
  ≥ 3 processus, systemd, nginx, crontab) ; `manage.py taches_quotidiennes` (SEULE liste des tâches
  du jour, + `entretien` : sessions, traces axes > 90 j ; `appliquer_conservation` : durées APDP, `securite/conservation.py` SEUL point d'effacement — coordonnées 5 ans après la sortie (réhabilité sans téléphone : paroisse prévenue + tuile « Mes coordonnées »), lots 1 an (fichiers + valeurs lues ; brouillon abandonné effacé), demandes deux clés 5 ans, photos refusées 30 j / remplacées 1 an après la suivante (fichiers seulement), journal 5 ans via `EntreeJournal.objects.purger_avant`, la base refuse d'effacer une entrée de moins de 5 ans, migration `journal/0004` ; lundi : `resume_securite`) ; sauvegarde
  de nuit `sauvegarde_nocturne.sh` (clé PUBLIQUE du BNC, empreinte `.sha256`, 30 j ; rclone facultatif) ; sauvegarde en DEUX PARTIES (18/12/2026) : archive des données chaque nuit + fichiers privés chiffrés un par un sous nom opaque (`deploiement/serveur/fichiers_chiffres.py`, `inventaire.sha256` public, lien nom→chemin dans l'archive chiffrée) ; copie au Bénin par le programme Windows du BNC `deploiement/bnc-windows/` (SFTP lecture seule chroot, conservation 30 j + 1/mois 12 mois, fichiers : seulement nouveaux/changés, retirés gardés 1 an dans `fichiers-supprimes/`, accusé `POST /securite/copie-recue/` jeton `DJANGO_JETON_COPIE_BNC` → journal `copie_bnc_recue`, alerte Santé > 8 j : `sante.etat_copie_bnc`) et essai
  mensuel `essai_restauration.sh` ; `LOGGING`/`ADMINS` (`config/env.py::configuration_journaux`) ;
  page BNC « Santé du site » (`securite/sante.py`, `/securite/sante/`) ; manques des fiches
  `bureaux/qualite.py` (`?manque=photo|naissance|telephone|affectation`, actifs seulement).
- Diagnostic à chaque lot de modifications (demande du mainteneur, 17/12/2026) :
  `docs/diagnostics/AAAA-MM-JJ-diagnostic.md` — sécurité, lenteur, données, entretien ; mesures
  (requêtes par page, poids), `check --deploy`, `pip-audit`, `bandit` ; points ouverts repris.

## Protection des données (APDP)
- Dossier de demande d'autorisation (traitement + transfert hors Bénin, art. 391) :
  `docs/apdp/dossier-apdp.md` (+ PDF). Page publique `/protection-des-donnees/`
  (`templates/protection_donnees.html`, contact `DJANGO_CONTACT_DONNEES`). Toute nouvelle donnée
  ou finalité doit y être reportée.

## Commandes
- Tests : `DJANGO_DEBUG=True pytest -q`
- Style : `ruff check .`
- Migrations : `DJANGO_DEBUG=True python manage.py makemigrations` puis `migrate`
- Charger le territoire : `python manage.py charger_territoire`

## Conventions
- Tout texte visible est en français. Code et noms métier en français.
- TDD : test d'abord, le voir échouer, puis le code. Rien en production sans tests verts.
- Secrets uniquement en variables d'environnement (voir `.env.exemple`).
- Le mainteneur décide : toute modification passe par sa relecture avant mise en ligne.
