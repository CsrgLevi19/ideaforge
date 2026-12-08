"""Vonalas SVG ikonok (24×24) – színezve, bármekkora méretben."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

UTAK = {
    "otlet": "M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7c.6.5 1 1.2 1 2V17h6v-.3c0-.8.4-1.5 1-2A7 7 0 0 0 12 2z",
    "kocka": "M12 2 3 7v10l9 5 9-5V7z M3 7l9 5 9-5 M12 12v10",
    "mappa": "M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
    "mappa_nyit": "M4 19h13l3-8H7l-3 8z M4 19V6a1 1 0 0 1 1-1h4l2 2h7a1 1 0 0 1 1 1v3",
    "kereses": "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14z M20 20l-3.5-3.5",
    "plusz": "M12 5v14M5 12h14",
    "beallitas": "M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1 M15 4v4M9 10v4M17 16v4",
    "lombik": "M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3 M7.5 15h9",
    "vissza": "M19 12H5M11 6l-6 6 6 6",
    "fajl_plusz": "M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z M14 3v6h6 M12 12v6M9 15h6",
    "retegek": "M12 3 2 8l10 5 10-5z M2 13l10 5 10-5",
    "jegyzet": "M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z M14 3v6h6 M8 13h8M8 17h6",
    "gemkapocs": "M21 11l-8.5 8.5a5 5 0 0 1-7-7L14 4a3.5 3.5 0 0 1 5 5l-8.5 8.5a2 2 0 0 1-3-3L15 7",
    "le": "M6 9l6 6 6-6",
    "jobbra": "M9 6l6 6-6 6",
    "csillag": "M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9z",
    "kep": "M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z M8.5 10a1.5 1.5 0 1 0 0-3a1.5 1.5 0 0 0 0 3z M21 15l-5-5L5 21",
    "racs": "M4 4h7v7H4z M13 4h7v7h-7z M4 13h7v7H4z M13 13h7v7h-7z",
    "nyomtato": "M6 9V3h12v6 M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2 M6 14h12v7H6z",
    "kuka": "M3 6h18 M8 6V4h8v2 M6 6l1 14h10l1-14",
    "kulso": "M14 3h7v7 M21 3l-9 9 M19 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h5",
    "pipa": "M5 12l5 5 9-10",
    "forgat_bal": "M3 12a9 9 0 1 0 3-6.7 M3 4v5h5",
    "forgat_jobb": "M21 12a9 9 0 1 1-3-6.7 M21 4v5h-5",
    "x": "M6 6l12 12M18 6 6 18",
    "felho": "M7 18a5 5 0 1 1 .9-9.9A6 6 0 0 1 19 10a4 4 0 0 1-1 8z",
    "cimke": "M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9z M7.5 7.5h.01",
}


def eroforras(rel: str) -> Path:
    """Fájl elérése: a (frissített) kód mellől, vagy az exe-be csomagoltból."""
    kod = Path(__file__).resolve().parent.parent / rel
    if kod.exists():
        return kod
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / rel


def _svg(nev: str, szin: str, vastag: float) -> QByteArray:
    d = UTAK.get(nev, UTAK["kocka"])
    return QByteArray(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{szin}" stroke-width="{vastag}" stroke-linecap="round" '
        f'stroke-linejoin="round"><path d="{d}"/></svg>'.encode())


_cache: dict = {}


def pixmap(nev: str, szin: str = "#c4c8d0", meret: int = 18,
           vastag: float = 1.8) -> QPixmap:
    kulcs = (nev, szin, meret, vastag)
    if kulcs not in _cache:
        arany = 2  # éles kép HiDPI kijelzőn is
        pm = QPixmap(meret * arany, meret * arany)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        QSvgRenderer(_svg(nev, szin, vastag)).render(
            p, QRectF(0, 0, meret * arany, meret * arany))
        p.end()
        pm.setDevicePixelRatio(arany)
        _cache[kulcs] = pm
    return _cache[kulcs]


def ikon(nev: str, szin: str = "#c4c8d0", meret: int = 18) -> QIcon:
    return QIcon(pixmap(nev, szin, meret))


def png_fajlba(nev: str, szin: str, meret: int, cel: Path) -> str:
    """A QSS-hez (pl. legördülő nyíl) fájlként kell az ikon."""
    if not cel.exists():
        pm = QPixmap(meret * 2, meret * 2)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        QSvgRenderer(_svg(nev, szin, 2.2)).render(p, QRectF(0, 0, meret * 2, meret * 2))
        p.end()
        pm.save(str(cel))
    return cel.as_posix()
