#!/usr/bin/env bash
# Essai de restauration, chaque mois, sur l'ordinateur du BNC qui garde la clé PRIVÉE
# (diagnostic du 17/12/2026, S2). Rien n'est envoyé sur le site : tout se passe en local, dans
# une base SQLite jetable, avec le code contenu dans la sauvegarde elle-même.
# Usage : bash essai_restauration.sh siteArm-sauvegarde-AAAA-MM-JJ_HHhMM.tar.gz.gpg
# Il faut : gpg (avec la clé privée du BNC), git, python3 (3.12 ou plus) avec pip.
set -euo pipefail
FICHIER="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
TRAVAIL="$(mktemp -d)"
trap 'rm -rf "$TRAVAIL"' EXIT
cd "$TRAVAIL"
echo "== 1/4 Déchiffrement (la clé privée du BNC est demandée)"
gpg --decrypt "$FICHIER" | tar -xzf -
RACINE="$(find . -maxdepth 1 -name 'siteArm-sauvegarde-*' -type d | head -1)"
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
