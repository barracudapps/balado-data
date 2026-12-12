#!/bin/bash
# Copie une sortie du pipeline (dossier « site » d'un run local) vers l'instantané embarqué app/data/.
# Usage : tools/snapshot.sh /chemin/vers/site
set -euo pipefail
SITE="${1:?dossier site produit par tools/build.py}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$SITE/v1/BE/manifest.json" ] || { echo "manifest absent dans $SITE" >&2; exit 1; }
rm -rf "$ROOT/app/data/BE"
mkdir -p "$ROOT/app/data"
cp -R "$SITE/v1/BE" "$ROOT/app/data/BE"
cp "$SITE/v1/categories.json" "$SITE/v1/countries.json" "$ROOT/app/data/"
du -sh "$ROOT/app/data"
