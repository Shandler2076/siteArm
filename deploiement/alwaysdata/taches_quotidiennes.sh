#!/usr/bin/env bash
# Tâche quotidienne (à programmer chaque matin dans « Tâches planifiées »).
# Toutes les tâches sont dans la commande `taches_quotidiennes` (même liste chez tout hébergeur).
set -euo pipefail
DOSSIER="$(cd "$(dirname "$0")/../.." && pwd)"
VENV="${VENV:-$HOME/venv-siteArm}"
cd "$DOSSIER"
"$VENV/bin/python" manage.py taches_quotidiennes
