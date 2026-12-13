#!/usr/bin/env bash
# Installer für Bazzite (und andere Fedora-basierte Systeme).
# Richtet ein venv mit PySide6 ein und erstellt den Startlink.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$DIR/.venv"

# Python-Vorhandensein prüfen (auf Bazzite normalerweise gegeben)
if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 fehlt. Auf Bazzite: rpm-ostree install python3 && systemctl reboot"
    exit 1
fi

if [ ! -d "$VENV" ]; then
    echo "Erstelle venv in $VENV ..."
    python3 -m venv "$VENV"
fi

echo "Installiere PySide6 ..."
"$VENV/bin/pip" install --quiet --upgrade pip PySide6

# Startskript executable machen
chmod +x "$DIR/soundboard" "$DIR/soundboard.py"

echo ""
echo "Fertig. Soundboard starten:"
echo "    $DIR/soundboard            # GUI"
echo "    $DIR/soundboard play <name>  # Sound abspielen (für KDE-Shortcuts)"
echo ""
echo "Sounds in '$DIR/sounds/' ablegen, Hotkeys in 'config.toml' eintragen."