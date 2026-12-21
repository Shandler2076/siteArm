# Diagnostic du 18/12/2026 — copie des sauvegardes sur le disque du BNC

Lot : programme Windows du Bureau National de Commandement qui récupère les sauvegardes sur son
disque (`deploiement/bnc-windows/`), empreinte écrite par la sauvegarde, accusé « copie reçue » et
alerte dans « Santé du site ». Il répond au point N1 du diagnostic précédent (copie hors de
l'hébergeur et APDP). Il est complété par la saisie simplifiée du matricule (voir le diagnostic
du lot 2).

## Sécurité
| Point | Mesure | Reste à surveiller |
|---|---|---|
| Accès du BNC au serveur | Compte `bnc-copie` en SFTP **lecture seule** (`internal-sftp -R`), enfermé (chroot), sans shell, sans redirection, par clé seulement. Essai : effacement refusé, shell refusé, `/etc` invisible | La clé SSH de l'ordinateur du BNC n'a pas de phrase : elle doit servir sans personne devant l'écran. Protégée par les droits Windows. Si elle est volée, elle ne donne que des sauvegardes chiffrées |
| Clé du serveur | Empreinte comparée à l'installation, puis `StrictHostKeyChecking=yes` : un faux serveur est refusé | Donner l'empreinte au BNC de vive voix ou sur papier |
| Accusé `/securite/copie-recue/` | POST seulement ; jeton comparé en temps constant (`hmac.compare_digest`) ; nom de fichier contrôlé par motif (pas de chemin) ; empreinte comparée à celle du serveur (409 si elle diffère) ; jeton vide = 404. Le jeton n'ouvre aucune donnée | Jeton de 32 octets (deviner est hors de portée). Chaque refus est écrit au journal technique ; `limit_req` de nginx peut s'ajouter sur cette adresse si le journal se remplit |
| Jeton sur l'ordinateur du BNC | Chiffré par Windows (DPAPI), lisible par ce compte seulement | En cas de perte : changer `DJANGO_JETON_COPIE_BNC` |
| **Clé privée du BNC** | Rappel écrit dans le guide : jamais sur l'ordinateur ni sur le disque des copies | **Point N2, toujours ouvert** : où la ranger (clé USB au coffre et phrase sur papier ailleurs) |

## Données (APDP)
- Une copie complète reste **au Bénin** : le dossier APDP et la page publique sont mis à jour. Le
  second prestataire devient facultatif.
- Conservation sur le disque : 30 jours, puis la première copie de chaque mois pendant 12 mois
  (réglable : `JOURS_GARDER`, `MOIS_GARDER`). **Validé par le mainteneur le 18/12/2026** ; à garder identique
  dans le dossier APDP. Une copie trop ancienne pour être gardée n'est jamais téléchargée.

## Lenteur et volume
- Une sauvegarde de démo fait 27 Mo. Le programme ne télécharge que ce qui manque. Le passage
  hebdomadaire télécharge donc environ 7 copies, puis ne garde sur le disque qu'environ 30 + 12
  copies.
- Le serveur garde au moins 10 sauvegardes : si le BNC manque plusieurs semaines, les plus récentes
  restent disponibles.

## Entretien
- Alerte « plus de 8 jours sans copie » dans **Santé du site** et dans le résumé du lundi.
- Journal des copies sur le disque : `journal-des-copies.txt`.
- Vérifications faites : 9 tests automatiques (accusé, refus, empreinte, santé, résumé) ; essai de
  bout en bout avec PowerShell 7 contre un vrai serveur SFTP enfermé en lecture seule : sauvegarde
  réelle, 4 copies vérifiées, règle de conservation, copie abîmée effacée, jeton faux refusé, disque
  absent signalé, accusé visible dans Santé du site ; `bandit` sans alerte sur le code ajouté ;
  aucune nouvelle dépendance.
- **Non essayé** : la tâche planifiée et Windows PowerShell 5.1 (pas de Windows ici). Les scripts
  sont en UTF-8 avec BOM, avec des fins de ligne Windows, et contournent la gestion des erreurs
  des programmes propre à PowerShell 5.1. Le premier essai réel se fera sur l'ordinateur du BNC.

## Ajout du 18/12/2026 — retrait de la photo du CIP
- **Données** : plus aucune copie de pièce d'identité sur le site. Le champ, la page et le droit
  « voir_cip » sont retirés. La migration `membres/0010_retrait_cip` **efface les fichiers déjà
  déposés** (`prive/cip/`) : c'est irréversible, mais il n'y a que des données fictives sur le
  site d'essai. Le NPI, facultatif, reste. Le dossier APDP, la page publique, le cahier des
  charges (texte), les guides et le récapitulatif sont mis à jour. Les PDF de ces documents sont
  à régénérer.
- **Sécurité** : une donnée très sensible en moins (usurpation d'identité en cas de fuite).
- **Volume** : une sauvegarde passe d'environ 2 Mo à environ 130 Ko par membre. Pour 20 000
  membres, cela fait environ 3 Go par sauvegarde au lieu de 43 Go, et environ 130 Go pour les
  42 copies du disque du BNC. **Un disque de 1 To suffit.** Le téléchargement de chaque semaine
  (environ 7 × 3 Go) reste lourd : la séparation « données chaque nuit / fichiers copiés une seule
  fois » est toujours conseillée (point N8).
- La promesse faite à l'APDP de supprimer les coordonnées 5 ans après la perte de la qualité de
  membre n'est pas encore automatique (point N9).

## Ajout du 18/12/2026 — sauvegarde en deux parties et durées de conservation
- **Volume** : les photos et fichiers sont chiffrés un par un et ne voyagent qu'une fois. Le
  téléchargement de chaque semaine passe d'environ 20 Go à quelques centaines de Mo pour 20 000
  membres (après le premier passage). Point N8 **résolu**. Essai complet : serveur SFTP d'essai,
  53 fichiers, ajout/changement/retrait, restauration identique (`diff -r`).
- **Sécurité** : noms de fichiers opaques ; le lien nom → chemin n'est que dans l'archive
  chiffrée ; empreinte vérifiée au téléchargement et à la restauration ; un chemin qui sortirait
  du dossier est refusé.
- **Données (APDP)** : `appliquer_conservation` chaque nuit : coordonnées 5 ans après la sortie,
  fichiers des lots 1 an, journal 5 ans. Point N9 **résolu**. La base garde le journal immuable
  (modification refusée, effacement refusé avant 5 ans).
- Nouvelles remarques :
  - N10 : les demandes « deux clés » ne sont pas encore effacées après 5 ans ;
  - N11 : les lignes brutes des lots validés (`LigneLot.brutes`) restent après l'effacement des
    fichiers ;
  - N12 : après effacement, le téléphone (obligatoire) est vide : à ressaisir en cas de
    réhabilitation.

## Ajout du 18/12/2026 — page Statistiques plus rapide (N3)
- **Mesure** (copie de la base d'essai, 10 158 membres, SQLite) : 94 % du temps passait dans le
  calcul de la situation des cotisations, refait pour chacun des 3 chiffres « Cotisations », avec
  une recherche du tarif pour chaque membre et chaque mois (362 000 recherches).
- **Correction** : situation calculée une seule fois par page (mémo partagé entre les chiffres,
  `membres_filtres(..., memo)`), tarif de chaque mois cherché une seule fois
  (`cotisations/regles.py::situations`). Chaque chiffre reste celui de la liste qu'il ouvre (mêmes
  filtres, même formulaire) ; tests `listes/tests/test_statistiques_rapides.py`.
- **Résultat** : 2,16 s → 0,49 s pour la page (76 → 66 requêtes) ; tableaux croisés 0,63 s
  inchangés (368 requêtes courtes, une par case). La page des listes filtrées « cotisations »
  profite aussi du tarif mémorisé.

## Ajout du 19/12/2026 — anciennes photos d'identité
- Constat : une nouvelle photo validée remplaçait bien l'ancienne partout (nouveau numéro, donc
  nouvelle adresse et pas d'ancienne vignette en mémoire), mais les fichiers des photos remplacées
  et refusées restaient sans limite sur le serveur et dans les sauvegardes.
- Décision du mainteneur : refusée effacée après 30 jours, remplacée 1 an après le remplacement
  (`conservation.effacer_anciennes_photos`, tâche de chaque nuit). Sur le disque du BNC, le
  fichier retiré passe dans `fichiers-supprimes\` et y reste encore 1 an.

## Ajout du 21/12/2026 — mémoire des mandats et changements en masse (N4)
- **Risque** : les mandats d'un compte sont gardés le temps d'une requête et oubliés par signal
  quand un Mandat, une Fonction ou un Membre est enregistré. Un changement en masse (`update`,
  `bulk_create`, `bulk_update`) n'envoie pas de signal : dans la même requête, un droit retiré
  pouvait encore être lu (aucune vue actuelle ne le faisait, mais rien ne l'empêchait).
- **Correction** : `apps/bureaux/memo.py::OubliMandatsQuerySet`, gestionnaire de Mandat, Fonction
  et Membre : tout changement en masse fait oublier les mandats mémorisés. Plus de règle à
  retenir. Tests : `bureaux/tests/test_mandats_memorises.py` (fin de mandat, sanction, fonction
  modifiée, mandats ajoutés, tous en masse). Aucune migration.

## Ajout du 21/12/2026 — PDF des documents refaits
- Outil `outils/documents-pdf/fabriquer.mjs` (Markdown → Chromium, page de garde, sommaire, pages
  numérotées). Les cinq PDF de `docs/` refaits le 21/12/2026 : ils dataient de novembre et ne
  reprenaient ni le retrait du CIP ni les durées de conservation. Récapitulatif mis à jour
  (chiffres, § 2.3 décembre).
- Clé du BNC (N2) : guide 16 ; correction d'une contradiction du guide de maintenance (la clé
  privée était créée et gardée sur l'ordinateur du BNC, alors qu'elle ne doit rester sur aucun
  ordinateur).

## Points ouverts
- N1 (prestataire distant) : **résolu** par la copie au Bénin. Un second prestataire reste
  possible.
- N2 : clé privée du BNC : **procédure écrite** le 21/12/2026 (guide 16 : création avec Kleopatra, deux clés USB, phrase secrète sous enveloppe, clé retirée de l'ordinateur, vérification mensuelle). Reste au BNC : désigner les deux détenteurs et créer la clé.
- N3 : statistiques : **résolu** (0,49 s au lieu de 2,16 s ; voir l'ajout ci-dessus). Si les tableaux croisés deviennent lents (bien au-delà de 20 000 membres), les regrouper en requêtes par groupes.
- N4 : `.update()` en masse et mémo des mandats : **résolu** le 21/12/2026 (voir l'ajout ci-dessus).
- N5 : limite des vérifications à revoir à l'usage.
- N6 : durées de conservation sur le disque du BNC : **résolu** (30 jours + 1 copie par mois pendant 12 mois, validé le 18/12/2026, déjà au dossier APDP).
- Nouveau N7 : premier essai sur l'ordinateur Windows du BNC (tâche planifiée, PowerShell 5.1).
- N8 : sauvegarde en deux parties : **résolu**.
- N9 : effacement automatique des coordonnées : **résolu** (`appliquer_conservation`).
- N10 : demandes « deux clés » effacées après 5 ans : **résolu**.
- N11 : valeurs lues des lots effacées 1 an après la validation, brouillons abandonnés effacés
  1 an après le dépôt : **résolu**.
- N12 : réhabilitation sans téléphone : paroisse prévenue et tuile « Mes coordonnées : à
  ressaisir » sur Ma page : **résolu**.
