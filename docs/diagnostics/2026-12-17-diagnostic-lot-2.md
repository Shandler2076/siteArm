# Diagnostic du site — 17/12/2026, lot 2 (corrections du premier diagnostic)

Établi pour le Bureau National de Commandement (mainteneur : KOUDAKPO Thoovi Marc Aurel). Ce lot
réalise les corrections décidées le 17/12/2026 après le premier diagnostic
(`2026-12-17-diagnostic.md`) : « 1. au plus 5 par jour ; 2. d'accord ; 3. oui ; et les autres
points aussi », **pour un vrai hébergeur**, pas selon l'offre gratuite du site d'essai.

## Méthode

- `python manage.py check --deploy` (réglages de production) : **aucun problème**.
- `pip-audit` : **aucune faille connue**.
- `bandit` (gravité moyenne et plus) : toujours les 2 mêmes `mark_safe` du courrier, fausses
  alertes (texte échappé avant mise en forme, testé). Aucune alerte dans le code de ce lot.
- Mesures avant / après sur la copie de démonstration (158 membres), et sur une copie gonflée à
  **10 158 membres fictifs** pour les exports.
- Sauvegarde automatique essayée de bout en bout : chiffrement pour une clé d'essai, copie vers
  une destination rclone, déchiffrement et restauration dans une base neuve.

## Ce qui a été corrigé

| # | Constat | Correction | État |
|---|---------|------------|------|
| S1 | « Vérifier un membre » sans limite | 5 matricules différents par compte et par jour ; même matricule revu = 1 ; refus au journal (`verification_refusee`) + alerte au BNC une fois par jour + journal technique ; compteur affiché | **Corrigé** |
| S2 | Sauvegarde seulement manuelle | Sauvegarde de nuit chiffrée avec la **clé publique** du BNC (aucun secret sur le serveur), contrôlée (relecture du dump, JSON, chiffrement), copiée hors hébergeur (rclone), 30 jours ; essai de restauration mensuel sur l'ordinateur du BNC | **Corrigé** (à mettre en place sur le serveur) |
| P1 | Vignettes = photos entières, sans cache | Miniature 128 × 160 faite à la validation (ou au premier affichage pour les anciennes), cache **privé** 1 h + ETag (304), mêmes droits que la photo | **Corrigé** |
| P2 | Mandats relus 8 à 11 fois par page | Mandats du compte lus **une fois** par requête, oubliés à chaque changement (signaux) ; règles inchangées | **Corrigé** |
| S3 | Pages connectées gardées en cache | Fiches, carte de vérification, profil : `no-store` ; autres pages connectées : `private, no-cache` ; déconnexion : `Clear-Site-Data: "cache"` | **Corrigé** |
| S4 | Erreurs et attaques invisibles | `LOGGING` (console ou fichier tournant 10 × 5 Mo), `ADMINS` prévenus sur erreur 500, résumé de sécurité au BNC chaque lundi | **Corrigé** |
| P3 | Exports lourds pendant la requête | Mesuré : 4 s au plus pour 10 158 membres → pas de tâche de fond ; gunicorn ≥ 3 processus, délai 60 s | **Traité par la mesure** |
| D1 | Qualité des fiches non suivie | Page **Santé du site** (BNC) : sans photo validée, sans date de naissance, sans téléphone, sans paroisse actuelle, national et par région, chaque nombre ouvre la liste (`?manque=…`) ; doublons probables | **Corrigé** |
| M1 | Tables qui grossissent | `entretien` chaque jour : sessions expirées, traces de connexion > 90 jours | **Corrigé** |

## Mesures

Requêtes en base par page (copie de démonstration) :

| Page | Avant | Après |
|---|---|---|
| « Ma page » du BNC | 48 | **35** |
| « Ma page » d'un Secrétaire paroissial | 45 | **31** |
| « Mon profil » d'un membre | 30 | **18** |
| « Vérifier un membre » | 34 | **20** |

Exports nationaux avec 10 158 membres fictifs (SQLite, machine de test chargée) :

| Export | Durée | Poids |
|---|---|---|
| Liste (page) | 0,3 s | 99 Ko |
| Liste PDF | 4,0 s | 1,5 Mo |
| Liste Excel | 0,7 s | 515 Ko |
| Statistiques (page / PDF) | 2,4 s / 2,4 s | 84 / 471 Ko |
| Santé du site | 0,1 s | 10 Ko |

Vignette : quelques Ko (test : moins de 15 Ko) au lieu de 60 à 150 Ko, et plus retéléchargée
pendant une heure.

## Nouveaux points et points restants

### N1 — Copie distante des sauvegardes : prestataire à choisir et à déclarer (Élevée, organisation)
Le code est prêt, mais il faut choisir le second prestataire (stockage objet), régler rclone et
**déclarer ce prestataire dans le dossier APDP** (§ 3.9 et § 4, s'il est hors du Bénin ; les
copies sont illisibles sans la clé privée, à indiquer comme garantie). Le jeton d'accès rclone vit
sur le serveur : lui donner seulement le droit d'**ajouter** des fichiers si le prestataire le
permet (un pirate du serveur ne pourrait alors pas effacer les copies), et une règle de
conservation côté prestataire (30 jours).

### N2 — Clé privée du BNC (Élevée, organisation)
Sans elle, aucune sauvegarde ne s'ouvre. Deux copies hors du serveur (clé USB au BNC, coffre),
phrase de passe notée à part ; décider qui la détient (au moins deux personnes). Faire le premier
essai de restauration dès la mise en place.

### N3 — Statistiques : 83 à 100 requêtes par page (Faible)
2,4 s pour 10 158 membres : acceptable ; à regrouper en moins de requêtes si le nombre de
membres dépasse largement ce volume.

### N4 — Mémoire des mandats et changements « en masse » (Faible, surveillance)
Les mandats gardés le temps d'une requête sont oubliés à chaque enregistrement d'un mandat, d'une
fonction ou d'un membre. Une mise à jour en masse (`.update()`) ne prévient pas : dans la même
requête seulement, un droit pourrait être lu dans son état précédent. Aucune vue actuelle ne lit
les droits après une telle mise à jour ; la requête suivante est toujours à jour. Règle : après un
`.update()` sur les mandats, appeler `perimetre.oublier_mandats_memorises()`.

### N5 — Limite de 5 vérifications : à revoir à l'usage (Faible)
Un Secrétaire qui accueille un groupe en visite (camp, rassemblement) peut atteindre la limite.
Le réglage `DJANGO_LIMITE_VERIFICATIONS_JOUR` permet de l'ajuster sans modifier le code ; le
résumé du lundi montre combien de refus ont eu lieu.

### Ajout du 18/12/2026 — saisie simplifiée du matricule
Partout où un matricule exact est attendu (vérifier un membre, demande de mutation, payer pour un
autre, installer un bureau, pourvoir, remplacer, déléguer), on tape les chiffres seuls : la case
ajoute tirets et « AS », et le serveur normalise aussi (`normaliser_identifiant`), même sans
JavaScript. Sécurité : aucun changement des droits ni des limites (la normalisation a lieu avant
le contrôle et le comptage des 5 vérifications par jour). Les recherches « matricule ou nom »
restent libres pour ne pas casser la recherche par numéro partiel.

### Restent ouverts du premier diagnostic
Aucun. Le PDF du dossier APDP est à régénérer après le choix du prestataire de sauvegarde.

## Ce qui est solide (rappel)
Double vérification du BNC, blocage des connexions par identifiant et par adresse, CSP stricte,
HSTS, cookies sécurisés, fichiers privés servis après contrôle des droits, photos nettoyées,
journal immuable, dépendances figées et auditées ; désormais aussi : vérifications limitées,
sauvegarde automatique illisible sans la clé du BNC, pages sensibles hors cache, alertes.
