# Soundboard

Minimalistisches Soundboard für Linux (PulseAudio/PipeWire) mit Hotkeys und wählbarem Ziel-Audio-Device.

## Features

- Minimalistische dunkel gehaltene Oberfläche (Qt/PySide6)
- **Hotkeys** im App-Fenster (z. B. `F1` → Airhorn) – direkt per Button
  neben jedem Sound belegbar (Klick → Taste drücken)
- **Neu laden**: `⟳`-Symbol oben rechts liest den `sounds/`-Ordner neu ein
  (z. B. nach dem Addieren neuer Sound-Dateien)
- **Globale Hotkeys** über KDE-Shortcuts (Wayland-tauglich, siehe unten)
- **Ziel-Device wählbar** – Dropdown in der GUI listet alle Audio-Sinks (`pactl`), die Auswahl wird in `config.toml` gespeichert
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
- Hotkeys und Ziel-Device in `config.toml`:

```toml
device = "alsa_output.pci-0000_00_01.0.analog-surround-40"

[hotkeys]
"F1" = "airhorn"
"F2" = "boom"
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
Sounds per Klick abspielen. Neben jedem Sound-Button gibt es den
**Hotkey-Button**: Klick startet den Belegungs-Modus („Taste drücken …"),
dann die Wunsch-Taste(n) drücken (z. B. `F5` oder `Ctrl+Shift+B`).
`Esc` (oder ein erneuter Klick) bricht ab; die Belegung wird in
`config.toml` gespeichert und sofort aktiv. Das `⟳`-Symbol oben rechts
lädt neue/ geänderte Sound-Dateien aus `sounds/` neu ein.
Hotkeys aus `config.toml` wirken, solange das Soundboard-Fenster fokussiert
ist. Das Ziel-Device per Dropdown wählen.

### Globale Hotkeys (KDE Plasma / Wayland)
Under Wayland kann eine App keine Tasten außerhalb ihres Fensters abfangen.
Der saubere Weg unter KDE: **Custom Shortcuts** starten die App im CLI-Modus.

1. `System Settings → Custom Shortcuts → New → Edit`
2. Trigger z. B. `Meta+F1` (oder beliebige Kombination)
3. Command:
   ```
   /pfad/zu/soundboard/soundboard play airhorn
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