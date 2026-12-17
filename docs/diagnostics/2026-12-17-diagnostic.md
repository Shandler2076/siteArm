# Diagnostic du site — 17/12/2026

Établi pour le Bureau National de Commandement (mainteneur : KOUDAKPO Thoovi Marc Aurel), après la
fusion de la PR #39 (photos, vérification d'identité). Un diagnostic de ce type accompagne
désormais chaque lot de modifications : il reprend les points encore ouverts et ajoute les
nouveaux.

## Méthode

- `python manage.py check --deploy` avec les réglages de production : **aucun problème**.
- `pip-audit` sur `requirements.txt` : **aucune faille connue** dans les dépendances.
- Analyse statique `bandit` (gravité moyenne et plus) : 2 alertes `mark_safe` dans le courrier,
  **fausses alertes** (texte échappé avant la mise en forme, test `test_lot_18_11_b.py`).
- Mesures sur une copie de démonstration (158 membres fictifs) : nombre de requêtes en base, temps
  et poids des pages, coût d'une photo.
- Relecture des réglages de sécurité, des tâches planifiées et de la sauvegarde.

Gravité : **Élevée** (à corriger vite), **Moyenne** (à planifier), **Faible** (à surveiller).

## Résumé

| # | Domaine | Constat | Gravité |
|---|---------|---------|---------|
| S1 | Sécurité | « Vérifier un membre » sans limite : moisson possible des données de tout le pays | **Élevée** |
| P1 | Lenteur | Vignettes = photos entières, retéléchargées à chaque page, 14 requêtes chacune | **Élevée** |
| S2 | Sécurité | Sauvegarde seulement manuelle | **Élevée** |
| S3 | Sécurité | Pages connectées gardées en cache (cybercafés) | Moyenne |
| S4 | Surveillance | Erreurs et attaques invisibles (pas de journal technique ni d'alerte) | Moyenne |
| P2 | Lenteur | 30 à 48 requêtes en base par page ; mandats relus 8 fois | Moyenne |
| P3 | Lenteur | PDF et Excel longs produits pendant la requête (hébergement gratuit) | Moyenne |
| D1 | Données | Qualité des fiches non suivie (date de naissance, photo, téléphone) | Moyenne |
| M1 | Entretien | Sessions expirées et tentatives de connexion jamais purgées | Faible |

## Sécurité

### S1 — « Vérifier un membre » sans limite (Élevée)
- **Constat** : le Chef et le Secrétaire de **chaque** bureau (des centaines de personnes) peuvent
  vérifier n'importe quel matricule du pays. Le format `AAAA-RRAS-NNNN` est prévisible. La
  vérification est inscrite au journal, mais **rien ne la limite ni n'alerte** : les autres
  recherches par matricule (payer pour un autre, aperçu de mutation) sont limitées à 30 par jour
  (`journal/recherches.py`), la vérification non.
- **Risque** : un compte malveillant ou volé peut parcourir les matricules et recueillir le nom,
  la photo, le sexe, l'âge, la paroisse et les fonctions de tous les membres.
- **Correction proposée** : faire passer la vérification par `journal/recherches.chercher`
  (limite par compte et par jour, par exemple 20) ; au-delà, refus et notification au Bureau
  National de Commandement. Effort : faible.

### S2 — Sauvegarde seulement manuelle (Élevée)
- **Constat** : `sauvegarder.sh` est complet et chiffré, mais il se lance à la main et demande une
  phrase secrète. Les tâches quotidiennes (`taches_quotidiennes.sh`) ne sauvegardent rien.
- **Risque** : panne, erreur de manipulation ou piratage chez l'hébergeur = perte des données
  depuis la dernière sauvegarde faite à la main.
- **Correction proposée** : sauvegarde automatique chaque nuit, chiffrée avec une **clé publique**
  (aucune phrase secrète sur le serveur ; seule la clé privée gardée par le BNC peut ouvrir),
  copie hors de l'hébergeur, conservation 30 jours, essai de restauration chaque mois. Effort :
  moyen.

### S3 — Pages connectées gardées en cache (Moyenne)
- **Constat** : seuls les fichiers (photos, PDF) portent `Cache-Control: no-store`. Les pages HTML
  d'un membre connecté (fiche avec téléphone, carte de vérification avec photo) n'ont pas
  d'en-tête de cache.
- **Risque** : sur un ordinateur partagé (cybercafé), après la déconnexion, le bouton Précédent ou
  l'historique peut réafficher une fiche.
- **Correction proposée** : à la déconnexion, en-tête `Clear-Site-Data: "cache"` (efface le cache
  du navigateur pour le site) ; `no-store` sur les pages les plus sensibles (carte de
  vérification, fiches). À doser : `no-store` partout rendrait le retour arrière moins fluide.
  Effort : faible.

### S4 — Erreurs et attaques invisibles (Moyenne)
- **Constat** : aucun réglage `LOGGING` ni `ADMINS`. Une erreur 500 ou une vague de tentatives de
  connexion bloquées ne prévient personne.
- **Correction proposée** : journal technique dans un fichier (rotation), e-mail au mainteneur sur
  erreur 500 ; résumé hebdomadaire au BNC des blocages de connexion (axes) et des vérifications
  par compte. Effort : faible.

### Ce qui est solide
Double vérification du BNC, blocage des connexions par identifiant et par adresse, CSP stricte
(aucun script sans jeton), HSTS, cookies sécurisés, fichiers privés servis après contrôle des
droits, photos nettoyées (EXIF retiré, JPEG/PNG seulement, taille bornée, cadre au plus 2× la
photo), envois trop gros refusés tôt, `/gestion/` en lecture seule hors site d'essai, journal
immuable, dépendances figées et auditées.

## Lenteur

### P1 — Vignettes des photos (Élevée sur téléphone)
- **Mesure** : une vignette de 48 px affiche la **photo entière** (jusqu'à 800 px, environ 60 à
  150 Ko pour une vraie photo) ; elle est **retéléchargée à chaque affichage** (`no-store`) et
  coûte **14 requêtes en base** (contrôle des droits). Une page de 50 membres avec photo = 50
  appels au site, environ 700 requêtes en base et plusieurs Mo de données mobiles.
- **Correction proposée** : créer une miniature (128 px, environ 3 Ko) au moment de la validation
  par le BNC ; la servir avec un cache privé court (`private, max-age=3600` + ETag) ; alléger le
  contrôle des droits (un seul calcul du périmètre par requête). Effort : moyen.

### P2 — Requêtes répétées sur chaque page (Moyenne)
- **Mesure** : 30 requêtes pour « Mon profil » d'un membre simple, 45 à 48 pour « Ma page » d'un
  bureau ou du BNC. Les **mandats du compte sont relus 8 fois** par page et l'existence d'un mandat
  vérifiée 4 à 5 fois (menu, droits, avatar, tuiles).
- **Correction proposée** : mémoriser pour la durée d'une requête les mandats et les unités gérées
  du compte (dans `perimetre.py`, sans changer les règles). Gain attendu : environ 12 requêtes par
  page, sensible quand la base est sur un autre serveur. Effort : faible à moyen.

### P3 — Documents lourds produits pendant la requête (Moyenne)
- **Constat** : les PDF et Excel (listes, statistiques, fiches en série) sont produits pendant que
  l'utilisateur attend. Sur l'offre gratuite, peu de processus : une grosse liste peut ralentir
  tout le monde.
- **Correction proposée** : mesurer le temps des exports sur une liste nationale de taille réelle ;
  au-delà de quelques secondes, préparer le fichier en tâche de fond et prévenir par notification.
  Effort : à évaluer après mesure.

## Données

### D1 — Qualité des fiches non suivie (Moyenne)
- **Constat** : aucune vue d'ensemble des fiches incomplètes. Or une fiche sans date de naissance
  donne « âge inconnu » à la vérification, et une fiche sans photo validée affiche « Identité NON
  confirmée ».
- **Correction proposée** : page « Santé des données » pour le BNC : nombre de membres sans photo
  validée, sans date de naissance, sans téléphone, sans affectation en cours, doublons probables
  (même nom, prénoms et date de naissance), par région ; chaque chiffre ouvre la liste
  correspondante (règle des statistiques). Effort : moyen.

## Entretien

### M1 — Tables qui grossissent sans fin (Faible)
- **Constat** : les sessions expirées (`clearsessions`) et les anciennes tentatives de connexion
  (axes) ne sont jamais purgées.
- **Correction proposée** : ajouter `clearsessions` et la purge des tentatives de plus de 90 jours
  aux tâches quotidiennes. Effort : très faible.

## Ordre recommandé

1. **S1** (limite des vérifications) et **M1** : petits, rapides, utiles tout de suite.
2. **S2** (sauvegarde automatique) : protège tout le reste.
3. **P1** (miniatures) puis **P2** (requêtes) : le site devient plus léger sur téléphone.
4. **S4** (surveillance) et **S3** (cache après déconnexion).
5. **D1** (santé des données) et **P3** (exports lourds), après mesure.
