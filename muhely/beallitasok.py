"""Gépenkénti beállítások (NEM a Drive-ban, mert gépenként eltérhet)."""
from __future__ import annotations

import json
import os
import platform
from pathlib import Path

from .megnyito import bambu_keresese


def _mappa() -> Path:
    if platform.system() == "Windows" and os.environ.get("APPDATA"):
        alap = Path(os.environ["APPDATA"])
    elif platform.system() == "Darwin":
        alap = Path.home() / "Library" / "Application Support"
    else:
        alap = Path(os.environ.get("APPDATA") or Path.home() / ".config")
    m = alap / "3D_Muhely"
    m.mkdir(parents=True, exist_ok=True)
    return m


UT = _mappa() / "beallitasok.json"


def betolt() -> dict:
    b = {"fo_mappa": "", "bambu": ""}
    try:
        b.update(json.loads(UT.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    if not b["bambu"]:
        b["bambu"] = bambu_keresese()
    return b


def ment(b: dict) -> None:
    UT.write_text(json.dumps(b, ensure_ascii=False, indent=2),
                  encoding="utf-8")


def drive_javaslat() -> str:
    """Google Drive for desktop helye: Windowson a G: meghajtó vagy a felhasználói mappa,
    Macen ~/Library/CloudStorage/GoogleDrive-<email>/Saját meghajtó (My Drive)."""
    jeloltek = [Path(r"G:\Saját meghajtó"), Path(r"G:\My Drive"),
                Path.home() / "Saját meghajtó", Path.home() / "My Drive"]
    felho = Path.home() / "Library" / "CloudStorage"
    if felho.exists():
        for d in sorted(felho.glob("GoogleDrive-*")):
            jeloltek += [d / "Saját meghajtó", d / "My Drive"]
    for m in jeloltek:
        if m.exists():
            if (m / "3D_Muhely").exists():
                return str(m / "3D_Muhely")
    for m in jeloltek:
        if m.exists():
            return str(m / "3D_Muhely")
    return str(Path.home() / "3D_Muhely")
