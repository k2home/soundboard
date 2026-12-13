#!/usr/bin/env bash
# update.sh – holt die neuste Version aus dem GitHub-Main (k2home/soundboard)
# und aktualisiert die Abhängigkeiten, falls requirements.txt sich geändert hat.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

if [ ! -d .git ]; then
    echo "Kein Git-Repo gefunden – update.sh muss im Repo-Ordner laufen."
    exit 1
fi

# Lokale Änderungen würden den Pull blockieren -> zuerst aufräumen
if ! git diff --quiet || ! git diff --cached --quiet; then
    echo "Lokale Änderungen vorhanden. Bitte zuerst committen oder 'git stash' ausführen"
    exit 1
fi

BEFORE="$(git rev-parse HEAD)"
if ! git pull --ff-only origin main; then
    echo "git pull fehlgeschlagen (Konflikt oder Nicht-Fast-Forward)."
    exit 1
fi
AFTER="$(git rev-parse HEAD)"

if [ "$BEFORE" = "$AFTER" ]; then
    echo "Schon aktuell – keine neuen Änderungen."
else
    echo "Update: ${BEFORE:0:8} -> ${AFTER:0:8}"
    if [ -f requirements.txt ] && [ -x .venv/bin/pip ]; then
        .venv/bin/pip install --quiet -r requirements.txt
        echo "Abhängigkeiten aktualisiert."
    fi
    # Marker für die GUI: sie startet die App danach neu
    echo "NEUSTART"
fi