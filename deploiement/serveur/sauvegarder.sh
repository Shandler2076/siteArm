#!/usr/bin/env bash
# Sauvegarde complète et chiffrée du site, valable chez tout hébergeur Linux.
# Usage à la main : bash deploiement/serveur/sauvegarder.sh   (une phrase de passe est demandée)
# Usage automatique : CLE_PUBLIQUE=/chemin/cle-sauvegarde.asc bash deploiement/serveur/sauvegarder.sh
#   (aucune phrase secrète sur le serveur : seule la clé PRIVÉE gardée par le BNC peut ouvrir ;
#   voir sauvegarde_nocturne.sh et docs/guide-maintenance.md § 20).
#
# L'archive contient :
#   - code/siteArm.bundle    : tout le code et tout son historique (git bundle) ;
#   - base/donnees.json      : toutes les données, lisibles par n'importe quelle base (dumpdata) ;
#   - base/postgresql.dump   : copie exacte de la base PostgreSQL (si le site utilise PostgreSQL) ;
#   - fichiers/prive/        : photos d'identité, signatures, fichiers des lots — SAUF en mode
#                              automatique (clé publique) : sauvegarde en deux parties, les
#                              fichiers sont chiffrés un par un dans $DESTINATION/fichiers/
#                              (fichiers_chiffres.py) et l'archive garde fichiers/inventaire.txt ;
#   - reglages/.env          : réglages secrets du site (clé secrète, mot de passe de la base).
# Elle est chiffrée : soit avec une phrase de passe (AES-256), soit avec la clé publique du BNC.
set -euo pipefail

DOSSIER="$(cd "$(dirname "$0")/../.." && pwd)"
VENV="${VENV:-$HOME/venv-siteArm}"
if [ -z "${PYTHON:-}" ]; then
    if [ -x "$VENV/bin/python" ]; then PYTHON="$VENV/bin/python"; else PYTHON="$(command -v python3)"; fi
fi
DESTINATION="${DESTINATION:-$HOME/sauvegardes}"
DATE="$(date +%Y-%m-%d_%Hh%M)"
NOM="siteArm-sauvegarde-$DATE"
cd "$DOSSIER"

command -v gpg >/dev/null || { echo "Erreur : gpg est introuvable sur ce serveur."; exit 1; }

TRAVAIL="$(mktemp -d)"
trap 'rm -rf "$TRAVAIL"' EXIT
umask 077
mkdir -p "$TRAVAIL/$NOM"/{code,base,fichiers,reglages} "$DESTINATION"
CIBLE="$TRAVAIL/$NOM"

echo "== 1/5 Code et historique"
git bundle create "$CIBLE/code/siteArm.bundle" --all --quiet
git log -1 --format='Dernière version : %h du %cd — %s' --date=format:'%d/%m/%Y %H:%M' \
    > "$CIBLE/code/version.txt"

echo "== 2/5 Données (format universel)"
"$PYTHON" manage.py dumpdata --natural-foreign --exclude contenttypes \
    --exclude auth.permission --exclude admin.logentry --exclude sessions \
    --indent 1 --output "$CIBLE/base/donnees.json"

echo "== 3/5 Base PostgreSQL"
URL="$(grep -E '^DATABASE_URL=' .env 2>/dev/null | head -1 | cut -d= -f2- || true)"
URL="${DATABASE_URL:-$URL}"
case "$URL" in
    postgres://*|postgresql://*)
        # Le mot de passe passe par un fichier PGPASSFILE privé, jamais par la ligne de commande
        # (visible des autres processus du serveur).
        export PGPASSFILE="$TRAVAIL/pgpass"
        # L'adresse (avec le mot de passe) passe par l'environnement, pas par les arguments.
        URL_BASE="$URL" "$PYTHON" - "$PGPASSFILE" > "$TRAVAIL/pgargs" <<'PY'
import os
import sys
import urllib.parse as u

p = u.urlsplit(os.environ["URL_BASE"])
def esc(s):
    return (s or "").replace("\\", "\\\\").replace(":", "\\:")
hote, port = p.hostname or "localhost", str(p.port or 5432)
base, user = u.unquote(p.path.lstrip("/")), u.unquote(p.username or "")
with open(sys.argv[1], "w") as f:
    f.write(":".join(esc(x) for x in (hote, port, base, user, u.unquote(p.password or ""))) + "\n")
print(hote, port, user, base, sep="\n")
PY
        chmod 600 "$PGPASSFILE"
        mapfile -t PG < "$TRAVAIL/pgargs"
        pg_dump --format=custom --no-owner --file "$CIBLE/base/postgresql.dump" \
            --host "${PG[0]}" --port "${PG[1]}" --username "${PG[2]}" --dbname "${PG[3]}" \
            --no-password
        # Contrôle : la copie doit se relire (sinon, on s'arrête en erreur).
        pg_restore --list "$CIBLE/base/postgresql.dump" > /dev/null
        echo "   copie PostgreSQL faite et relue." ;;
    *)
        echo "   le site n'utilise pas PostgreSQL : le format universel suffit." ;;
esac

echo "== 4/5 Fichiers privés et réglages"
PRIVE="$(grep -E '^DJANGO_PRIVATE_MEDIA_ROOT=' .env 2>/dev/null | head -1 | cut -d= -f2- || true)"
PRIVE="${DJANGO_PRIVATE_MEDIA_ROOT:-$PRIVE}"
if [ -n "${CLE_PUBLIQUE:-}" ]; then
    # Deux parties (18/12/2026) : chaque fichier chiffré une seule fois, puis seulement s'il
    # change ; le lien nom opaque → vrai chemin reste dans cette archive chiffrée.
    "$PYTHON" -I "$DOSSIER/deploiement/serveur/fichiers_chiffres.py" chiffrer \
        --source "${PRIVE:-/dossier/absent}" --destination "$DESTINATION/fichiers" \
        --cle "$CLE_PUBLIQUE" --inventaire "$CIBLE/fichiers/inventaire.txt" \
        ${GROUPE_COPIE:+--groupe "$GROUPE_COPIE"}
elif [ -n "$PRIVE" ] && [ -d "$PRIVE" ]; then
    cp -a "$PRIVE" "$CIBLE/fichiers/prive"
else
    echo "   aucun dossier privé trouvé."
fi
[ -f .env ] && cp .env "$CIBLE/reglages/.env"
cat > "$CIBLE/LISEZMOI.txt" <<FIN
Sauvegarde du site de l'Armée du Salut du Bénin — $DATE
Restauration : voir docs/guide-maintenance.md, section « Sauvegarde sur clé USB et restauration ».
Pour retrouver le code : git clone code/siteArm.bundle siteArm
Si fichiers/inventaire.txt est présent : les fichiers privés sont à part, chiffrés un par un
(dossier « fichiers » à côté des sauvegardes) ; voir deploiement/serveur/essai_restauration.sh.
FIN

echo "== 5/5 Chiffrement"
# Contrôle des données : le fichier universel doit être un JSON lisible.
"$PYTHON" -c "import json,sys; json.load(open(sys.argv[1]))" "$CIBLE/base/donnees.json"
SORTIE="$DESTINATION/$NOM.tar.gz.gpg"
if [ -n "${CLE_PUBLIQUE:-}" ]; then
    [ -f "$CLE_PUBLIQUE" ] || { echo "Erreur : clé publique introuvable : $CLE_PUBLIQUE"; exit 1; }
    # Trousseau jetable : rien n'est ajouté au trousseau du compte du serveur.
    export GNUPGHOME="$TRAVAIL/gnupg"; mkdir -m 700 "$GNUPGHOME"
    tar -C "$TRAVAIL" -czf - "$NOM" \
        | gpg --batch --yes --trust-model always --recipient-file "$CLE_PUBLIQUE" \
              --encrypt --output "$SORTIE"
else
    if [ -z "${PHRASE:-}" ]; then
        echo "   Choisissez une phrase de passe longue (au moins 4 mots). Rien ne s'affiche : c'est normal."
        read -r -s -p "   Phrase de passe : " PHRASE; echo
        read -r -s -p "   Encore une fois : " PHRASE2; echo
        [ "$PHRASE" = "$PHRASE2" ] || { echo "Les deux saisies diffèrent : recommencez."; exit 1; }
    fi
    [ "${#PHRASE}" -ge 12 ] || { echo "Phrase de passe trop courte (12 caractères au moins)."; exit 1; }
    tar -C "$TRAVAIL" -czf - "$NOM" \
        | gpg --batch --yes --symmetric --cipher-algo AES256 --pinentry-mode loopback \
              --passphrase-fd 3 --output "$SORTIE" 3<<<"$PHRASE"
fi
chmod 600 "$SORTIE"
# Empreinte SHA-256 à côté : le programme Windows du BNC la compare à sa copie
# (deploiement/bnc-windows/), et le site refuse l'accusé si elles diffèrent.
( cd "$DESTINATION" && sha256sum "$NOM.tar.gz.gpg" > "$NOM.tar.gz.gpg.sha256" )
# Compte de copie du BNC (lecture seule, SFTP) : il lit par son groupe, rien d'autre.
if [ -n "${GROUPE_COPIE:-}" ]; then
    chgrp "$GROUPE_COPIE" "$SORTIE" "$SORTIE.sha256"
    chmod 640 "$SORTIE" "$SORTIE.sha256"
fi

# Rotation : sauvegardes de plus de JOURS_GARDER jours effacées (30 par défaut), en gardant
# toujours au moins les GARDER plus récentes (10 par défaut).
JOURS_GARDER="${JOURS_GARDER:-30}"
GARDER="${GARDER:-10}"
ls -1t "$DESTINATION"/siteArm-sauvegarde-*.tar.gz.gpg 2>/dev/null | tail -n +"$((GARDER + 1))" \
    | while read -r ANCIENNE; do
        if [ -n "$(find "$ANCIENNE" -mtime +"$JOURS_GARDER" 2>/dev/null)" ]; then
            rm -f -- "$ANCIENNE" "$ANCIENNE.sha256"; echo "   ancienne sauvegarde effacée : $ANCIENNE"
        fi
    done

date '+%Y-%m-%dT%H:%M:%S%z' > "$DESTINATION/derniere-sauvegarde.txt"
echo "$NOM.tar.gz.gpg" >> "$DESTINATION/derniere-sauvegarde.txt"
TAILLE="$(du -h "$SORTIE" | cut -f1)"
echo
echo "Sauvegarde terminée : $SORTIE ($TAILLE)"
