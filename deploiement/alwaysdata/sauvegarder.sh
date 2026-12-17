#!/usr/bin/env bash
# Sauvegarde complète et chiffrée (site d'essai chez alwaysdata) : même script que chez tout
# hébergeur (deploiement/serveur/sauvegarder.sh), puis l'adresse pour la récupérer.
# Usage : bash ~/siteArm/deploiement/alwaysdata/sauvegarder.sh
set -euo pipefail
DOSSIER="$(cd "$(dirname "$0")/../.." && pwd)"
DESTINATION="${DESTINATION:-$HOME/sauvegardes}"
export DESTINATION
bash "$DOSSIER/deploiement/serveur/sauvegarder.sh"
MOI="${USER:-$(id -un)}"
NOM="$(tail -1 "$DESTINATION/derniere-sauvegarde.txt")"
echo "Pour la copier sur votre ordinateur (PowerShell ou Terminal), puis sur la clé USB :"
echo "   scp $MOI@ssh-$MOI.alwaysdata.net:${DESTINATION#"$HOME"/}/$NOM ."
