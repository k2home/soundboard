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
    """Liest config.toml; liefert Defaults, wenn Datei fehlt/lesbar ist."""
    cfg = {"device": None, "hotkeys": {}}
    if CONFIG_FILE.exists():
        with CONFIG_FILE.open("rb") as f:
            data = tomllib.load(f)
        cfg.update(data)
    return cfg


def save_device(device: str) -> None:
    """Schreibt das gewählte Ziel-Device zurück in config.toml."""
    cfg = {}
    if CONFIG_FILE.exists():
        with CONFIG_FILE.open("rb") as f:
            cfg = tomllib.load(f)
    cfg["device"] = device
    lines = [f'device = "{device}"', ""]
    if cfg.get("hotkeys"):
        lines.append("[hotkeys]")
        for seq, name in cfg["hotkeys"].items():
            lines.append(f'"{seq}" = "{name}"')
    CONFIG_FILE.write_text("\n".join(lines) + "\n")


# ---------------------------------------------------------------- audio ----

def list_sinks() -> list[tuple[str, str]]:
    """Liefert (Name, Beschreibung) aller Audio-Sinks via pactl."""
    try:
        out = subprocess.run(
            ["pactl", "list", "sinks"], capture_output=True, text=True, timeout=5
        ).stdout
    except (FileNotFoundError, subprocess.TimeoutExpired):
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


def find_sound(name: str) -> Path | None:
    """Sucht in sounds/ eine Datei, deren Name mit <name> beginnt."""
    if not SOUNDS_DIR.exists():
        return None
    for f in sorted(SOUNDS_DIR.iterdir()):
        if f.is_file() and f.stem.lower() == name.lower():
            return f
    for f in sorted(SOUNDS_DIR.iterdir()):
        if f.is_file() and f.stem.lower().startswith(name.lower()):
            return f
    return None


def play(name: str, device: str | None = None) -> None:
    """Spielt einen Sound über das (optional) gewählte Device ab."""
    path = find_sound(name)
    if path is None:
        print(f"Sound '{name}' nicht gefunden in {SOUNDS_DIR}", file=sys.stderr)
        sys.exit(1)
    cmd = ["paplay"]
    if device:
        cmd += ["--device", device]
    cmd.append(str(path))
    subprocess.run(cmd, check=False)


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
        names = sorted(p.stem for p in SOUNDS_DIR.glob("*") if p.is_file() and not p.name.startswith(".")) \
            if SOUNDS_DIR.exists() else []
        for n in names:
            hk = next((k for k, v in cfg["hotkeys"].items() if v == n), "")
            print(f"{n}{'  [' + hk + ']' if hk else ''}")
        return

    if args.command == "play":
        if not args.name:
            p.error("'play' braucht einen Sound-Namen")
        device = args.device or load_config()["device"]
        play(args.name, device)
        return

    # gui
    try:
        from PySide6.QtCore import Qt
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

    sounds = sorted(p.stem for p in SOUNDS_DIR.glob("*") if p.is_file() and not p.name.startswith(".")) \
        if SOUNDS_DIR.exists() else []
    for name in sounds:
        btn = QPushButton(name)
        btn.clicked.connect(lambda _, n=name: play(n, combo.currentText()))
        layout.addWidget(btn)

    layout.addStretch(1)

    # Device-Auswahl (pactl-Sinks)
    combo = QComboBox()
    combo.setToolTip("Ziel-Ausgabegerät (pactl sink)")
    for name, desc in list_sinks():
        combo.addItem(f"{name}  –  {desc}" if desc else name, name)
    layout.addWidget(QLabel("Ziel-Device"))
    layout.addWidget(combo)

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
    for seq, name in cfg.get("hotkeys", {}).items():
        sc = QShortcut(QKeySequence(seq), win)
        sc.activated.connect(lambda _, n=name: play(n, combo.currentText()))

    win.setCentralWidget(central)
    win.resize(280, max(240, 60 + len(sounds) * 44 + 80))
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    cli()