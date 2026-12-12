#!/bin/bash
# Copie la Belgique d'une sortie du pipeline (run local, artefact site-BE ou site assemblé) vers l'instantané embarqué
# app/data/ (les autres pays ne sont pas embarqués : ils se téléchargent à la demande).
# Usage : tools/snapshot.sh /chemin/vers/site
set -euo pipefail
SITE="${1:?dossier site produit par tools/build.py}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$SITE/v1/BE/manifest.json" ] || { echo "manifest absent dans $SITE" >&2; exit 1; }
rm -rf "$ROOT/app/data/BE"
mkdir -p "$ROOT/app/data"
cp -R "$SITE/v1/BE" "$ROOT/app/data/BE"
cp "$SITE/v1/categories.json" "$ROOT/app/data/"
# countries.json : seulement s'il liste tous les pays (site assemblé), pas la sortie d'un job d'un seul pays
if python3 -c 'import json,sys; sys.exit(0 if len(json.load(open(sys.argv[1]))["countries"]) > 1 else 1)' "$SITE/v1/countries.json"; then
  cp "$SITE/v1/countries.json" "$ROOT/app/data/"
fi
du -sh "$ROOT/app/data"
