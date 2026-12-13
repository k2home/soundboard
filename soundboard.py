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
import subprocess
import sys
import tomllib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SOUNDS_DIR = BASE_DIR / "sounds"
CONFIG_FILE = BASE_DIR / "config.toml"


# ---------------------------------------------------------------- config ----

def load_config() -> dict:
    """Liest config.toml; liefert Defaults bei fehlender/kaputter Datei."""
    cfg = {"device": None, "hotkeys": {}}
    if CONFIG_FILE.exists():
        try:
            with CONFIG_FILE.open("rb") as f:
                data = tomllib.load(f)
            cfg.update(data)
        except (tomllib.TOMLDecodeError, OSError) as e:
            print(f"Warnung: config.toml ist fehlerhaft ({e}) – Defaults werden verwendet.",
                  file=sys.stderr)
    return cfg


def save_device(device: str) -> None:
    """Schreibt das gewählte Ziel-Device zurück in config.toml."""
    cfg = {}
    if CONFIG_FILE.exists():
        try:
            with CONFIG_FILE.open("rb") as f:
                cfg = tomllib.load(f)
        except (tomllib.TOMLDecodeError, OSError):
            cfg = {}
    cfg["device"] = device
    lines = [f'device = "{device}"', ""]
    if cfg.get("hotkeys"):
        lines.append("[hotkeys]")
        for seq, name in cfg["hotkeys"].items():
            lines.append(f'"{seq}" = "{name}"')
    try:
        CONFIG_FILE.write_text("\n".join(lines) + "\n")
    except OSError as e:
        print(f"Warnung: config.toml konnte nicht gespeichert werden ({e}).",
              file=sys.stderr)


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
        subprocess.Popen(cmd)
    except FileNotFoundError:
        print("paplay nicht installiert (Paket 'pulseaudio-utils' bzw. 'alsa-utils').",
              file=sys.stderr)
        return False
    return True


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
    try:
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtGui import QKeySequence, QShortcut
        from PySide6.QtWidgets import (
            QApplication, QMainWindow, QWidget, QVBoxLayout, QComboBox,
            QPushButton, QLabel,
        )
    except ImportError:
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

    layout.addWidget(QLabel("Sounds"))

    # Device-Auswahl (pactl-Sinks); wird von den Klick-Handlern genutzt
    combo = QComboBox()
    combo.setToolTip("Ziel-Ausgabegerät (pactl sink)")
    for name, desc in list_sinks():
        combo.addItem(f"{name}  –  {desc}" if desc else name, name)

    def current_device() -> str | None:
        """Echter Sink-Name des gewählten Devices (oder None bei leerer Liste)."""
        return combo.currentData() if combo.count() else None

    status = QLabel("")

    def play_gui(name: str) -> None:
        """Klick-/Hotkey-Handler: non-blocking abspielen, Feedback in Statuszeile."""
        ok = play(name, current_device())
        status.setText(f"'{name}' wird abgespielt" if ok
                       else f"'{name}' konnte nicht abgespielt werden")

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

    sounds = [f.stem for f in list_sound_files()]
    for name in sounds:
        btn = QPushButton(name)
        btn.clicked.connect(lambda _, n=name: play_gui(n))
        layout.addWidget(btn)

    layout.addStretch(1)
    layout.addWidget(QLabel("Ziel-Device"))
    layout.addWidget(combo)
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

    win.setCentralWidget(central)
    win.resize(280, max(240, 60 + len(sounds) * 44 + 120))
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    cli()