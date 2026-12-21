# Déploiement sur un vrai serveur (tout hébergeur Linux)

Préparé le 17/12/2026 (diagnostic du site). Détails : `docs/guide-maintenance.md` § 26.

| Fichier | Rôle |
|---|---|
| `gunicorn.conf.py` | Processus du site (≥ 3, délai 60 s, renouvellement) |
| `siteArm.service` | Service systemd durci |
| `nginx-siteArm.conf` | Relais HTTPS, limite d'envoi, rafales sur la connexion |
| `crontab.exemple` | Sauvegarde de nuit, tâches quotidiennes (+ résumé du lundi) |
| `sauvegarder.sh` | Sauvegarde complète chiffrée (phrase de passe, ou clé publique) |
| `fichiers_chiffres.py` | Fichiers privés chiffrés un par un (seuls les nouveaux/changés), et leur restauration |
| `sauvegarde_nocturne.sh` | Sauvegarde automatique : clé publique du BNC, empreinte `.sha256`, 30 jours ; copie rclone facultative |
| `../bnc-windows/` | Programme Windows du BNC : récupère les sauvegardes sur son disque (compte SFTP en lecture seule) |
| `essai_restauration.sh` | Essai mensuel, sur un ordinateur Linux de confiance (clé privée importée depuis la clé USB, puis retirée ; guide 16) |

Ordre d'installation : PostgreSQL et utilisateur `siteArm` → code dans `/srv/siteArm`, `venv`,
`pip install -r requirements.txt` → `.env` (droits 600, voir `.env.exemple`) → `migrate`,
`collectstatic`, `charger_territoire` → service systemd → nginx + certbot → crontab → première
sauvegarde à la main avec `sauvegarde_nocturne.sh`, puis un essai de restauration.
