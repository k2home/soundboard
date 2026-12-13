#!/usr/bin/env python3
"""Soundboard – minimalistisches Soundboard für Linux (PulseAudio / PipeWire).

Aufrufe:
    soundboard.py                # GUI starten
    soundboard.py play <name>    # Sound abspielen (CLI, z. B. für KDE-Shortcuts)
    soundboard.py list           # verfügbare Sounds auflisten
    soundboard.py devices        # Audio-Ausgabegeräte (Sinks) auflisten

Konfiguration: config.toml im selben Ordner.
Sounds: Audiodateien im Unterordner sounds/ (Endung egal, z. B. .mp3/.wav/.ogg).
"""

import argparse
import re
import shlex
import subprocess
import sys
import tomllib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SOUNDS_DIR = BASE_DIR / "sounds"
CONFIG_FILE = BASE_DIR / "config.toml"

# PySide6 wird nur für den GUI-Modus gebraucht (play/list/devices laufen
# ohne es weiter).
try:
    from PySide6.QtCore import Qt, QTimer, Signal
    from PySide6.QtGui import QKeySequence, QShortcut
    from PySide6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
        QGridLayout, QComboBox, QPushButton, QLabel, QSlider, QSizePolicy,
        QScrollArea,
    )
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


# ------------------------------------------------------------- sound button --

if HAVE_QT:
    class SoundButton(QPushButton):
        """Sound-Kachel: Linksklick spielt den Sound, Rechtsklick kopiert
        den Terminal-Command (z. B. für KDE-Shortcuts) in die Zwischenablage."""

        rightClicked = Signal()

        def mousePressEvent(self, event) -> None:
            if event.button() == Qt.RightButton:
                self.rightClicked.emit()
            super().mousePressEvent(event)


# ---------------------------------------------------------------- config ----

def load_config() -> dict:
    """Liest config.toml; liefert Defaults bei fehlender/kaputter Datei."""
    cfg = {"device": None, "hotkeys": {}, "grid_columns": None}
    if CONFIG_FILE.exists():
        try:
            with CONFIG_FILE.open("rb") as f:
                data = tomllib.load(f)
            cfg.update(data)
        except (tomllib.TOMLDecodeError, OSError) as e:
            print(f"Warnung: config.toml ist fehlerhaft ({e}) – Defaults werden verwendet.",
                  file=sys.stderr)
    return cfg


def write_config(device: str | None = None, hotkeys: dict | None = None,
                 grid_columns: int | None = None) -> None:
    """Schreibt Device + Grid-Spalten + Hotkeys zurück in config.toml."""
    lines = []
    if device:
        lines.append(f'device = "{device}"')
    if grid_columns:
        lines.append(f"grid_columns = {grid_columns}")
    if device or grid_columns:
        lines.append("")
    if hotkeys:
        lines.append("[hotkeys]")
        for seq, name in hotkeys.items():
            lines.append(f'"{seq}" = "{name}"')
    try:
        CONFIG_FILE.write_text("\n".join(lines) + "\n")
    except OSError as e:
        print(f"Warnung: config.toml konnte nicht gespeichert werden ({e}).",
              file=sys.stderr)


def save_device(device: str) -> None:
    """Schreibt das gewählte Ziel-Device zurück in config.toml."""
    cfg = load_config()
    write_config(cfg.get("device"), cfg.get("hotkeys") or {}, cfg.get("grid_columns"))


def save_grid_columns(columns: int) -> None:
    """Speichert die Grid-Breite (Spaltenzahl) in config.toml."""
    cfg = load_config()
    write_config(cfg.get("device"), cfg.get("hotkeys") or {}, columns)


# ---------------------------------------------------------------- audio ----

def list_sinks() -> list[tuple[str, str]]:
    """Liefert (Name, Beschreibung) aller Audio-Sinks via pactl."""
    try:
        out = subprocess.run(
            ["pactl", "list", "sinks"], capture_output=True, text=True, timeout=5
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    sinks = []
    for block in re.split(r"(?m)^Sink #\d+", out)[1:]:
        name = desc = None
        for line in block.splitlines():
            line = line.strip()
            if line.startswith("Name: "):
                name = line[6:].strip()
            elif line.startswith("Description: "):
                desc = line[13:].strip()
        if name:
            sinks.append((name, desc or ""))
    return sinks


def list_sound_files() -> list[Path]:
    """Alle (nicht versteckten) Sound-Dateien in sounds/, alphabetisch."""
    if not SOUNDS_DIR.exists():
        return []
    return sorted(p for p in SOUNDS_DIR.iterdir()
                  if p.is_file() and not p.name.startswith("."))


def find_sound(name: str) -> Path | None:
    """Sucht in sounds/ eine Datei, deren Name (ohne Endung) mit <name> beginnt."""
    files = list_sound_files()
    for f in files:
        if f.stem.lower() == name.lower():
            return f
    for f in files:
        if f.stem.lower().startswith(name.lower()):
            return f
    return None


# Laufende Wiedergaben (paplay-Prozesse); der „Stop"-Button beendet sie alle.
_active_players: list[subprocess.Popen] = []


def play(name: str, device: str | None = None) -> bool:
    """Startet die Wiedergabe eines Sounds über das (optional) gewählte Device.

    Liefert True, wenn der Player gestartet wurde, False bei Fehlern.
    Startet paplay non-blocking (GUI friert während der Wiedergabe nicht ein);
    Fehlermeldungen von paplay laufen im Terminal weiter.
    """
    path = find_sound(name)
    if path is None:
        print(f"Sound '{name}' nicht gefunden in {SOUNDS_DIR}", file=sys.stderr)
        return False
    cmd = ["paplay"]
    if device:
        cmd += ["--device", device]
    cmd.append(str(path))
    try:
        proc = subprocess.Popen(cmd)
    except FileNotFoundError:
        print("paplay nicht installiert (Paket 'pulseaudio-utils' bzw. 'alsa-utils').",
              file=sys.stderr)
        return False
    # bereits beendete Players verwerfen, damit die Liste nicht wächst
    _active_players[:] = [p for p in _active_players if p.poll() is None]
    _active_players.append(proc)
    return True


def stop_all() -> int:
    """Beendet alle laufenden Sound-Wiedergaben (paplay); liefert die Anzahl."""
    stopped = 0
    for proc in _active_players:
        if proc.poll() is None:
            try:
                proc.terminate()
                stopped += 1
            except OSError:
                pass
    _active_players.clear()
    return stopped


def get_sink_volume(sink: str) -> int | None:
    """Aktuelle Lautstärke eines Sinks in Prozent (None bei Fehler)."""
    try:
        out = subprocess.run(
            ["pactl", "get-sink-volume", sink],
            capture_output=True, text=True, timeout=5,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"/\s*(\d+)\s*%", out)
    return int(m.group(1)) if m else None


def set_sink_volume(sink: str, percent: int) -> bool:
    """Setzt die Lautstärke eines Sinks in Prozent (pactl set-sink-volume)."""
    try:
        proc = subprocess.run(
            ["pactl", "set-sink-volume", sink, f"{percent}%"],
            capture_output=True, timeout=5,
        )
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


# ------------------------------------------------------------------- CLI ----

def cli() -> None:
    p = argparse.ArgumentParser(description="Minimalistisches Soundboard")
    p.add_argument("command", nargs="?", default="gui",
                   choices=["gui", "play", "list", "devices"],
                   help="gui (Default), play <name>, list, devices")
    p.add_argument("name", nargs="?", help="Sound-Name für 'play'")
    p.add_argument("--device", help="Ziel-Audio-Device (Sink-Name)")
    args = p.parse_args()

    if args.command == "devices":
        for name, desc in list_sinks():
            print(f"{name}  ({desc})")
        return

    if args.command == "list":
        cfg = load_config()
        hotkeys = cfg.get("hotkeys") or {}
        for f in list_sound_files():
            hk = next((k for k, v in hotkeys.items() if v == f.stem), "")
            print(f"{f.stem}{'  [' + hk + ']' if hk else ''}")
        return

    if args.command == "play":
        if not args.name:
            p.error("'play' braucht einen Sound-Namen")
        device = args.device or load_config().get("device")
        ok = play(args.name, device)
        sys.exit(0 if ok else 1)
        return

    # gui
    if not HAVE_QT:
        print("PySide6 fehlt. Bitte install.sh ausführen (oder: pip install PySide6).")
        sys.exit(1)

    cfg = load_config()
    app = QApplication(sys.argv)
    app.setStyleSheet("""
        QMainWindow, QWidget { background: #181a1b; color: #e6e6e6; }
        QPushButton { background: #2b2e31; border: 1px solid #3a3f44;
                      border-radius: 6px; padding: 8px 16px; font-size: 15px; }
        QPushButton:hover { background: #3a4047; }
        QPushButton:pressed { background: #1f6feb; }
        QSlider::groove:horizontal { background: #2b2e31; border-radius: 3px; height: 8px; }
        QSlider::handle:horizontal { background: #4a5058; border-radius: 6px;
                                     width: 12px; margin: -2px 0; }
        QSlider::sub-page:horizontal { background: #1f6feb; border-radius: 3px; }
        QComboBox { background: #2b2e31; border: 1px solid #3a3f44;
                    border-radius: 6px; padding: 6px; }
        QLabel { color: #9a9da0; }
    """)

    win = QMainWindow()
    win.setWindowTitle("Soundboard")
    central = QWidget()
    layout = QVBoxLayout(central)
    layout.setContentsMargins(12, 12, 12, 12)
    layout.setSpacing(8)

    # Kopfzeile: Titel links, „Stop" und „Neu laden" rechts
    header = QHBoxLayout()
    header.addWidget(QLabel("Sounds"))
    header.addStretch(1)
    stop_btn = QPushButton("Stop")
    stop_btn.setToolTip("Alle laufenden Wiedergaben sofort beenden")
    header.addWidget(stop_btn)
    reload_btn = QPushButton("Neu laden")
    reload_btn.setToolTip("Sound-Dateien aus sounds/ neu laden")
    header.addWidget(reload_btn)
    layout.addLayout(header)

    # Device-Auswahl (pactl-Sinks); wird von den Klick-Handlern genutzt
    combo = QComboBox()
    combo.setToolTip("Ziel-Ausgabegerät (pactl sink)")
    # Nicht die Fensterbreite erzwingen: lange Sink-Namen werden verkürzt (…),
    # statt das Fenster breit zu machen; kein Mindestbreiten-Beitrag.
    combo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    for name, desc in list_sinks():
        combo.addItem(f"{name}  –  {desc}" if desc else name, name)

    def current_device() -> str | None:
        """Echter Sink-Name des gewählten Devices (oder None bei leerer Liste)."""
        return combo.currentData() if combo.count() else None

    status = QLabel("")
    # Keine Mindestbreiten-Erzwingung: auch lange Statusmeldungen (z. B. vom
    # Update) lassen das Fenster dann jederzeit schrumpfen.
    status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    def play_gui(name: str) -> None:
        """Klick-/Hotkey-Handler: non-blocking abspielen, Feedback in Statuszeile."""
        ok = play(name, current_device())
        status.setText(f"'{name}' wird abgespielt" if ok
                       else f"'{name}' konnte nicht abgespielt werden")

    def stop_gui() -> None:
        """Stop-Button: alle laufenden Wiedergaben beenden."""
        n = stop_all()
        status.setText(f"{n} Sound(s) gestoppt" if n else "Es lief gerade kein Sound")

    def copy_command(name: str) -> None:
        """Rechtsklick auf eine Kachel: Terminal-Command in die Zwischenablage."""
        # shlex.quote: Names und Paths mit Leerzeichen bleiben so ein einziges
        # Argument – der Command funktioniert dann auch in der Shell.
        cmd = f"{shlex.quote(str(BASE_DIR / 'soundboard'))} play {shlex.quote(name)}"
        QApplication.clipboard().setText(cmd)
        # Kurz halten: lange Statuszeilen dürfen die Fensterbreite nicht erzwingen
        status.setText(f"Terminal-Command für '{name}' kopiert")

    def run_update() -> None:
        """Holt die neuste Version aus GitHub-Main (update.sh) und startet die App neu."""
        script = BASE_DIR / "update.sh"
        if not script.exists():
            status.setText("update.sh nicht gefunden – kein Git-Update möglich")
            return
        try:
            proc = subprocess.run(["bash", str(script)],
                                  capture_output=True, text=True, timeout=180)
            out = (proc.stdout or "") + (proc.stderr or "")
            lines = [l for l in out.strip().splitlines() if l.strip()]
            status.setText(lines[-1] if lines else "Update beendet (keine Ausgabe)")
            if "NEUSTART" in out:
                # Neue Version ist da: App neu starten, damit sie greift
                QTimer.singleShot(300, lambda: (
                    subprocess.Popen([sys.executable, str(BASE_DIR / "soundboard.py")]),
                    app.quit(),
                ))
        except subprocess.TimeoutExpired:
            status.setText("Update-Timeout: git pull dauert zu lange")
        except OSError as e:
            status.setText(f"Update fehlgeschlagen: {e}")

    # Gridbreite per Schieberegler (1–10 Spalten), in config.toml gesichert
    width_row = QHBoxLayout()
    width_label = QLabel("Spalten")
    slider = QSlider(Qt.Horizontal)
    slider.setRange(1, 10)
    cols_cfg = cfg.get("grid_columns")
    slider.setValue(cols_cfg if isinstance(cols_cfg, int) and 1 <= cols_cfg <= 10 else 4)
    slider.setToolTip("Anzahl der Spalten im Sound-Grid")
    slider_value = QLabel(str(slider.value()))
    slider_value.setFixedWidth(24)
    slider_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    width_row.addWidget(width_label)
    width_row.addWidget(slider, 1)
    width_row.addWidget(slider_value)
    layout.addLayout(width_row)

    # Sound-Kacheln im Grid – als Scrollarea, damit das Fenster nicht
    # mit der Sound-Anzahl wächst; überflüssiges scrollt.
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)  # Grid füllt die Breite; bei Höhen-Überlauf kommt die Scrollbar
    sound_box = QWidget()
    grid = QGridLayout(sound_box)
    grid.setSpacing(6)
    scroll.setWidget(sound_box)
    layout.addWidget(scroll, 1)  # stretch: füllt den verfügbaren Raum

    shortcuts: dict[str, QShortcut] = {}  # Sound -> registrierter QShortcut

    def clear_layout(lo) -> None:
        while lo.count():
            item = lo.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
            elif item.layout() is not None:
                clear_layout(item.layout())

    def rebuild_sounds(columns: int) -> None:
        """sounds/ neu einlesen und das Grid mit <columns> Spalten aufbauen."""
        clear_layout(grid)
        for i, path in enumerate(list_sound_files()):
            name = path.stem
            cell = QWidget()
            cell_layout = QVBoxLayout(cell)
            cell_layout.setSpacing(4)
            btn = SoundButton(name)
            # Keine Mindestbreiten-Erzwingung: Zellen dürfen schrumpfen,
            # sonst hält die Soundbreite das Fenster in jeder Größe groß.
            btn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            btn.setToolTip("Rechtsklick: Terminal-Command in die Zwischenablage kopieren")
            btn.clicked.connect(lambda _, n=name: play_gui(n))
            btn.rightClicked.connect(lambda n=name: copy_command(n))
            cell_layout.addWidget(btn, 1)
            grid.addWidget(cell, *divmod(i, columns))

    def on_grid_width(value: int) -> None:
        slider_value.setText(str(value))
        rebuild_sounds(value)
        save_grid_columns(value)

    slider.valueChanged.connect(on_grid_width)
    reload_btn.clicked.connect(lambda: rebuild_sounds(slider.value()))
    stop_btn.clicked.connect(stop_gui)
    rebuild_sounds(slider.value())

    layout.addWidget(QLabel("Ziel-Device"))
    layout.addWidget(combo)

    # Lautstärke des gewählten Devices als Schieberegler (0–100 %)
    vol_row = QHBoxLayout()
    vol_label = QLabel("Lautstärke")
    vol_slider = QSlider(Qt.Horizontal)
    vol_slider.setRange(0, 100)
    vol_slider.setToolTip("Lautstärke des gewählten Ziel-Devices (pactl)")
    vol_value = QLabel("")
    vol_value.setFixedWidth(38)
    vol_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    vol_row.addWidget(vol_label)
    vol_row.addWidget(vol_slider, 1)
    vol_row.addWidget(vol_value)
    layout.addLayout(vol_row)

    def sync_volume() -> None:
        """Regler + Zahler auf die aktuelle Lautstärke des Devices setzen."""
        dev = current_device()
        vol = get_sink_volume(dev) if dev else None
        vol_slider.blockSignals(True)
        vol_slider.setValue(vol if vol is not None else 100)
        vol_slider.blockSignals(False)
        vol_value.setText(f"{vol_slider.value()} %")

    def on_volume_changed(value: int) -> None:
        vol_value.setText(f"{value} %")
        dev = current_device()
        if dev and not set_sink_volume(dev, value):
            status.setText("Lautstärke konnte nicht geändert werden (pactl)")

    vol_slider.valueChanged.connect(on_volume_changed)
    combo.currentIndexChanged.connect(lambda idx: sync_volume())
    sync_volume()

    layout.addWidget(status)

    update_btn = QPushButton("Update")
    update_btn.setToolTip("Neuste Version aus GitHub-Main laden (und neu starten)")
    update_btn.clicked.connect(run_update)
    layout.addWidget(update_btn)

    # Config-Device als Vorauswahl
    cfg_device = cfg.get("device")
    if cfg_device:
        for i in range(combo.count()):
            if combo.itemData(i) == cfg_device:
                combo.setCurrentIndex(i)
                break

    def on_device_changed(idx: int):
        if idx >= 0:
            save_device(combo.itemData(idx))

    combo.currentIndexChanged.connect(on_device_changed)

    # Hotkeys aus config.toml (wirken, solange das Fenster fokussiert ist;
    # für globale Hotkeys: CLI-Modus über KDE-Shortcuts, siehe README)
    hotkeys = cfg.get("hotkeys") or {}
    for seq, name in hotkeys.items():
        try:
            key = QKeySequence(seq)
        except (ValueError, TypeError):
            print(f"Warnung: ungültige Taste '{seq}' in config.toml – übersprungen.",
                  file=sys.stderr)
            continue
        if not key:
            print(f"Warnung: Taste '{seq}' wird von Qt nicht verstanden – übersprungen.",
                  file=sys.stderr)
            continue
        sc = QShortcut(key, win)
        # activated sendet KEINE Argumente -> Callback ohne Pflichtparameter
        sc.activated.connect(lambda n=name: play_gui(n))
        shortcuts[name] = sc

    win.setCentralWidget(central)
    # Feste Größe – die Sounds scrollen in der Scrollarea, das Fenster
    # wächst nicht mehr automatisch mit der Sound-Anzahl.
    win.resize(460, 520)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    cli()