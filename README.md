# Soundboard

Minimalistisches Soundboard für Linux (PulseAudio/PipeWire) mit Hotkeys und wählbarem Ziel-Audio-Device.

## Features

- Minimalistische dunkel gehaltene Oberfläche (Qt/PySide6)
- **Kachel-Grid**: Sounds als Kacheln im Raster; die Breite (1–10 Spalten)
  stellt ein **Schieberegler** ein, die Wahl wird in `config.toml` gesichert.
  Das Fenster wächst nicht automatisch mit der Sound-Zahl – bei vielen Sounds
  scrollt das Grid in der Scrollarea
- **Stop**-Button oben rechts beendet alle laufenden Wiedergaben sofort
- **Rechtsklick** auf eine Sound-Kachel kopiert den Terminal-Command
  (`…/soundboard play <name>`) in die Zwischenablage – ideal für
  KDE-Custom-Shortcuts (Namen mit Leerzeichen werden automatisch in
  Anführungszeichen gesetzt – der Command funktioniert weiterhin)
- **Hotkeys** per `config.toml` belegbar (z. B. `F1` → Vine-Boom); sie
  wirken im fokussierten Fenster
- **Neu laden**-Button oben rechts liest den `sounds/`-Ordner neu ein
  (z. B. nach dem Addieren neuer Sound-Dateien)
- **Globale Hotkeys** über KDE-Shortcuts (Wayland-tauglich, siehe unten)
- **Ziel-Device wählbar** – Dropdown in der GUI listet alle Audio-Sinks (`pactl`), die Auswahl wird in `config.toml` gespeichert
- **Lautstärke-Regler**: Schieberegler (0–100 %) für das gewählte Device –
  zeigt die aktuelle Lautstärke an und setzt sie sofort per `pactl`
- CLI-Modus zum Abspielen ohne GUI

## Installation (Bazzite)

```bash
git clone https://github.com/k2home/soundboard.git
cd soundboard
./install.sh        # legt .venv an und installiert PySide6
./soundboard        # GUI starten
```

Auf Bazzite ist `python3` normalerweise vorinstalliert. Falls nicht:
`rpm-ostree install python3 && systemctl reboot`

## Sounds & Konfiguration

- Audiodateien (`.mp3`, `.wav`, `.ogg`, …) in den Ordner `sounds/` legen.
  Der Dateiname (ohne Endung) ist der Sound-Name.
- `sounds/` und `config.toml` sind per `.gitignore` **lokal** – das Repo
  enthält keine Sounds. Eigene Dateien und die Device-/Hotkey-Wahl
  bleiben bei Updates erhalten (siehe `update.sh`).
- Beliebte Meme-Sounds (z. B. `vine-boom`, `bruh`, `sad-violin`) stammen
  aus dem Online-Soundboard
  [3kh0/soundboard](https://github.com/3kh0/soundboard) (Apache-2.0-Lizenz)
  – die `.mp3`-Dateien einfach nach `sounds/` kopieren.
- Hotkeys, Ziel-Device und Grid-Breite in `config.toml`:

```toml
device = "alsa_output.pci-0000_00_01.0.analog-surround-40"
grid_columns = 4            # Breite des Sound-Grids (per Slider einstellbar)

[hotkeys]
"F1" = "vine-boom"
"F2" = "bruh"
```

Verfügbare Devices anzeigen: `./soundboard devices`
Verfügbare Sounds: `./soundboard list`

## Update

Neuste Version aus dem GitHub-Main holen:

```bash
./update.sh
```

Das Skript verwirft **alle lokalen Änderungen automatisch** – ausgenommen
`sounds/` (eigene Sound-Dateien) und `config.toml` (Hotkeys/Device-Wahl) –
und macht dann `git pull --ff-only origin main`. Die Abhängigkeiten aus
`requirements.txt` werden nachgezogen, falls sie sich geändert haben.

In der GUI gibt es dafür den **„Update"-Button**: er startet dasselbe Skript,
zeigt das Ergebnis in der Statuszeile und startet die App nach einem
erfolgreichen Update automatisch neu.

## Bedienung

### Im App-Fenster
Sounds erscheinen als **Kacheln im Grid** und spielen per Klick. Der
**„Spalten"-Schieberegler** (1–10) stellt die Grid-Breite ein; die Wahl
wird in `config.toml` gesichert. Das Fenster bleibt in fester Größe; bei vielen
Sounds scrollt das Grid in der Scrollarea. **Rechtsklick** auf eine Kachel kopiert
den Terminal-Command für den Sound in die Zwischenablage (z. B. um ihn
als KDE-Custom-Shortcut zu hinterlegen). Der **„Stop"-Button** oben rechts
beendet alle laufenden Wiedergaben sofort; der **„Neu laden"-Button**
liest neue/ geänderte Sound-Dateien aus `sounds/` neu ein. Hotkeys aus
`config.toml` wirken, solange das Soundboard-Fenster fokussiert ist. Das
Ziel-Device per Dropdown wählen; der **Lautstärke-Schieberegler** darunter
zeigt die aktuelle Lautstärke des Devices an und ändert sie sofort
(`pactl`). Beim Device-Wechsel zeigt der Regler die Lautstärke des neuen
Devices an.

### Globale Hotkeys (KDE Plasma / Wayland)
Unter Wayland kann eine App keine Tasten außerhalb ihres Fensters abfangen.
Der saubere Weg unter KDE: **Custom Shortcuts** starten die App im CLI-Modus.

1. `System Settings → Custom Shortcuts → New → Edit`
2. Trigger z. B. `Meta+F1` (oder beliebige Kombination)
3. Command:
   ```
   /pfad/zu/soundboard/soundboard play vine-boom
   ```
4. Speichern – der Sound spielt jetzt systemweit per Hotkey.

Alternative (ohne KDE-Einstellungen): Hotkeys nur im fokussierten Fenster
via `config.toml` – funktioniert auf jedem Desktop sofort.

## Befehlsübersicht

| Befehl                  | Wirkung                          |
|-------------------------|----------------------------------|
| `./soundboard`          | GUI starten                      |
| `./soundboard play <n>` | Sound `<n>` abspielen            |
| `./soundboard play <n> --device <sink>` | auf specificem Device abspielen |
| `./soundboard list`     | Sounds + zugeordnete Hotkeys     |
| `./soundboard devices`  | Audio-Sinks auflisten            |