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

## Points ouverts
- N1 (prestataire distant) : **résolu** par la copie au Bénin. Un second prestataire reste
  possible.
- N2 : clé privée du BNC (création, rangement).
- N3 : statistiques à 100 requêtes.
- N4 : `.update()` en masse et mémo des mandats.
- N5 : limite des vérifications à revoir à l'usage.
- N6 : durées de conservation sur le disque du BNC : **résolu** (30 jours + 1 copie par mois pendant 12 mois, validé le 18/12/2026, déjà au dossier APDP).
- Nouveau N7 : premier essai sur l'ordinateur Windows du BNC (tâche planifiée, PowerShell 5.1).
