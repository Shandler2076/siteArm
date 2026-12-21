#!/usr/bin/env bash
# Essai de restauration, chaque mois, sur un ordinateur de confiance où la clé PRIVÉE du BNC
# est importée le temps de l'essai depuis une clé USB, puis retirée (guide 16)
# (diagnostic du 17/12/2026, S2). Rien n'est envoyé sur le site : tout se passe en local, dans
# une base SQLite jetable, avec le code contenu dans la sauvegarde elle-même.
# Usage : bash essai_restauration.sh siteArm-sauvegarde-AAAA-MM-JJ_HHhMM.tar.gz.gpg [DOSSIER_FICHIERS]
#   DOSSIER_FICHIERS : copies des fichiers chiffrés un par un (sauvegarde en deux parties) ;
#   par défaut « fichiers » à côté des sauvegardes (serveur) ou à côté du dossier « copies »
#   (disque du BNC).
# Il faut : gpg (avec la clé privée du BNC), git, python3 (3.12 ou plus) avec pip.
set -euo pipefail
FICHIER="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
ICI="$(dirname "$FICHIER")"
OUTILS="$(cd "$(dirname "$0")" && pwd)"
if [ -n "${2:-}" ]; then FICHIERS="$(cd "$2" && pwd)"
elif [ -d "$ICI/fichiers" ]; then FICHIERS="$ICI/fichiers"
else FICHIERS="$ICI/../fichiers"; fi
TRAVAIL="$(mktemp -d)"
trap 'rm -rf "$TRAVAIL"' EXIT
cd "$TRAVAIL"
echo "== 1/4 Déchiffrement (la clé privée du BNC est demandée)"
gpg --decrypt "$FICHIER" | tar -xzf -
RACINE="$(find . -maxdepth 1 -name 'siteArm-sauvegarde-*' -type d | head -1)"
if [ -f "$RACINE/fichiers/inventaire.txt" ]; then
    echo "   fichiers à part (deux parties) : déchiffrement depuis $FICHIERS"
    python3 -I "$OUTILS/fichiers_chiffres.py" restaurer --source "$FICHIERS" \
        --inventaire "$RACINE/fichiers/inventaire.txt" --destination "$RACINE/fichiers/prive"
fi
echo "== 2/4 Code"
git clone --quiet "$RACINE/code/siteArm.bundle" code
cat "$RACINE/code/version.txt"
python3 -m venv venv
venv/bin/pip install --quiet --disable-pip-version-check -r code/requirements.txt
echo "== 3/4 Restauration des données dans une base neuve"
export DATABASE_URL="sqlite:///$TRAVAIL/essai.sqlite3" DJANGO_DEBUG=True \
    DJANGO_SECRET_KEY="essai-de-restauration-seulement" DJANGO_PRIVATE_MEDIA_ROOT="$RACINE/fichiers/prive"
cd code
../venv/bin/python manage.py migrate --verbosity 0
../venv/bin/python manage.py loaddata "$TRAVAIL/$RACINE/base/donnees.json" --verbosity 0
echo "== 4/4 Contrôles"
../venv/bin/python manage.py shell -c "
from apps.membres.models import Membre
from apps.journal.models import EntreeJournal
from apps.membres.models import PhotoIdentite
print('Membres :', Membre.objects.count())
print('Entrées du journal :', EntreeJournal.objects.count())
print('Photos :', PhotoIdentite.objects.count())
"
ls "$TRAVAIL/$RACINE/fichiers/prive" > /dev/null 2>&1 && echo "Fichiers privés : présents"
echo
echo "Essai réussi. Comparez ces nombres avec ceux du site (page « Santé du site »), puis notez la date de l'essai."
