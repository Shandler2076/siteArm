#!/usr/bin/env bash
# Sauvegarde automatique de chaque nuit (diagnostic du 17/12/2026, S2), chez tout hébergeur.
# À programmer chaque nuit (voir crontab.exemple). Réglages (dans .env ou l'environnement) :
#   CLE_PUBLIQUE_SAUVEGARDE : fichier .asc de la clé PUBLIQUE du BNC (obligatoire). Aucune phrase
#       secrète n'est gardée sur le serveur : un pirate du serveur ne peut pas ouvrir les copies.
#   DESTINATION_SAUVEGARDES : dossier local des copies (défaut ~/sauvegardes).
#   COPIE_DISTANTE : destination rclone HORS de l'hébergeur (ex. « b2:asb-sauvegardes/siteArm »,
#       « s3-ovh:sauvegardes », « sftp-bnc:/sauvegardes ») ; vide = pas de copie distante (déconseillé).
#   JOURS_GARDER : conservation (défaut 30 jours, ici et sur la copie distante).
#   GROUPE_COPIE_BNC : groupe du compte SFTP en lecture seule par lequel le programme Windows du
#       BNC vient chercher les copies (deploiement/bnc-windows/) ; vide = pas de compte de copie.
# Si une étape échoue, le script s'arrête en erreur : le planificateur l'envoie par e-mail
# (MAILTO de cron) et la page « Santé du site » du BNC signale une sauvegarde trop ancienne.
set -euo pipefail
DOSSIER="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$DOSSIER"
lire() { # valeur d'un réglage : l'environnement a priorité sur .env
    local v="${!1:-}"
    [ -n "$v" ] || v="$(grep -E "^$1=" .env 2>/dev/null | head -1 | cut -d= -f2- || true)"
    printf '%s' "$v"
}
CLE="$(lire CLE_PUBLIQUE_SAUVEGARDE)"
[ -n "$CLE" ] || { echo "Erreur : CLE_PUBLIQUE_SAUVEGARDE n'est pas réglée."; exit 1; }
DEST="$(lire DESTINATION_SAUVEGARDES)"; DEST="${DEST:-$HOME/sauvegardes}"
DISTANT="$(lire COPIE_DISTANTE)"
JOURS="$(lire JOURS_GARDER)"; JOURS="${JOURS:-30}"
GROUPE="$(lire GROUPE_COPIE_BNC)"

CLE_PUBLIQUE="$CLE" DESTINATION="$DEST" JOURS_GARDER="$JOURS" GROUPE_COPIE="$GROUPE" \
    bash "$DOSSIER/deploiement/serveur/sauvegarder.sh"
NOM="$(tail -1 "$DEST/derniere-sauvegarde.txt")"

# Contrôle sans clé privée : le fichier est bien un message chiffré pour la clé du BNC.
GNUPGHOME="$(mktemp -d)"; export GNUPGHOME
trap 'rm -rf "$GNUPGHOME"' EXIT
PAQUETS="$(gpg --batch --list-packets "$DEST/$NOM" 2>&1 || true)"
case "$PAQUETS" in
    *"pubkey enc packet"*) ;;
    *) echo "Erreur : la sauvegarde n'est pas chiffrée pour la clé du BNC."; exit 1 ;;
esac

if [ -n "$DISTANT" ]; then
    command -v rclone >/dev/null || { echo "Erreur : rclone est introuvable."; exit 1; }
    rclone copy "$DEST/$NOM" "$DISTANT" --quiet
    rclone check "$DEST" "$DISTANT" --one-way --include "$NOM" --quiet
    rclone delete "$DISTANT" --min-age "${JOURS}d" --include "siteArm-sauvegarde-*.tar.gz.gpg" --quiet
    echo "Copie hors de l'hébergeur faite : $DISTANT/$NOM"
elif [ -z "$GROUPE" ]; then
    echo "Attention : ni COPIE_DISTANTE ni GROUPE_COPIE_BNC : la sauvegarde reste chez l'hébergeur."
fi
