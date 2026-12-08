"""Sötét, modern téma + sötét Windows címsor + rajzoló segédek."""
from __future__ import annotations

import ctypes
import re
import platform
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QPainter, QPainterPath, QPalette,
                           QPixmap)
from PySide6.QtWidgets import QApplication, QWidget

from . import ikonok

# A Mac 72 dpi-vel számol (Windows 96): ugyanaz a pontméret ott kisebb, ezért szorzunk.
MAC = platform.system() == "Darwin"
BETU = 1.3 if MAC else 1.0

# ---------------------------------------------------------------- színek
HATTER = "#111318"
OLDALSAV = "#15171d"
KARTYA = "#1a1d24"
KARTYA2 = "#21242c"
KARTYA_HOVER = "#20232b"
KERET = "#2a2e37"
KERET2 = "#343944"
SZOVEG = "#e8eaed"
SZOVEG2 = "#c4c8d0"
HALVANY = "#8b919c"
NARANCS = "#f97316"
NARANCS_VIL = "#fdba74"
NARANCS_HATTER = "#2a1d12"

ALLAPOT_SZIN = {
    "Kész": ("#12301f", "#4ade80"),
    "Folyamatban": ("#33260c", "#fbbf24"),
    "Tervezve": ("#172338", "#60a5fa"),
}
FORMATUM_SZIN = {
    "STL": "#60a5fa", "3MF": "#4ade80", "F3D": "#fb923c", "GCODE": "#c084fc",
    "STEP": "#f87171", "STP": "#f87171", "OBJ": "#22d3ee", "SVG": "#facc15",
    "DXF": "#facc15", "BLEND": "#fb923c",
}
AVATAR_PALETTA = ["#6366f1", "#ef4444", "#22c55e", "#f59e0b", "#06b6d4",
                  "#ec4899", "#8b5cf6", "#14b8a6"]


def szin_nevbol(nev: str) -> str:
    return AVATAR_PALETTA[sum(map(ord, nev)) % len(AVATAR_PALETTA)]


# ---------------------------------------------------------------- paletta
def sotet_paletta() -> QPalette:
    p = QPalette()
    c = {
        QPalette.Window: HATTER, QPalette.WindowText: SZOVEG,
        QPalette.Base: KARTYA2, QPalette.AlternateBase: KARTYA,
        QPalette.Text: SZOVEG, QPalette.Button: KARTYA2,
        QPalette.ButtonText: SZOVEG, QPalette.ToolTipBase: KARTYA2,
        QPalette.ToolTipText: SZOVEG, QPalette.Highlight: NARANCS,
        QPalette.HighlightedText: "#1a1208", QPalette.PlaceholderText: HALVANY,
        QPalette.Link: NARANCS_VIL, QPalette.BrightText: "#ffffff",
    }
    for szerep, szin in c.items():
        p.setColor(szerep, QColor(szin))
    p.setColor(QPalette.Disabled, QPalette.Text, QColor(HALVANY))
    p.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(HALVANY))
    return p


def qss(beall_mappa: Path) -> str:
    nyil = ikonok.png_fajlba("le", HALVANY, 14, beall_mappa / "nyil_le.png")
    pipa = ikonok.png_fajlba("pipa", "#1a1208", 14, beall_mappa / "pipa.png")
    ag_zart = ikonok.png_fajlba("jobbra", HALVANY, 12, beall_mappa / "ag_zart.png")
    ag_nyit = ikonok.png_fajlba("le", HALVANY, 12, beall_mappa / "ag_nyit.png")
    csalad = ("'SF Pro Text', 'Helvetica Neue', 'Segoe UI', sans-serif" if MAC
              else "'Segoe UI Variable Text', 'Segoe UI', 'Inter', sans-serif")
    szoveg = f"""
* {{ font-family: {csalad}; font-size: 10pt; }}
QWidget {{ color: {SZOVEG}; }}
QMainWindow, QDialog, QWidget#oldal {{ background: {HATTER}; }}
QWidget#oldalsav {{ background: {OLDALSAV}; border-right: 1px solid {KERET}; }}
QLabel#logo {{ font-size: 14pt; font-weight: 700; }}
QLabel#cim {{ font-size: 20pt; font-weight: 700; }}
QLabel#nagycim {{ font-size: 24pt; font-weight: 700; }}
QLabel#alcim {{ font-size: 11pt; font-weight: 600; }}
QLabel#halvany {{ color: {HALVANY}; }}
QLabel#szekcio {{ color: {HALVANY}; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#mezocimke {{ color: {HALVANY}; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#chip {{ background: {KARTYA2}; border: 1px solid {KERET}; border-radius: 13px;
    padding: 3px 12px; color: {SZOVEG2}; }}
QFrame#kartya {{ background: {KARTYA}; border: 1px solid {KERET}; border-radius: 14px; }}
QFrame#gyors {{ background: {KARTYA}; border: 1px solid {KERET}; border-radius: 14px; }}
QFrame#gyors[aktiv="true"] {{ border: 1px solid {NARANCS}; }}
QPushButton#szegmens {{ background: transparent; border: 1px solid {KERET}; border-radius: 9px;
    padding: 6px 14px; color: {SZOVEG2}; }}
QPushButton#szegmens:hover {{ border-color: {KERET2}; }}
QPushButton#szegmens:checked {{ background: {NARANCS_HATTER}; color: {NARANCS_VIL}; border-color: #5a3a1c; }}
QFrame#csatchip {{ background: {KARTYA2}; border: 1px solid {KERET}; border-radius: 10px; }}
QFrame#csatchip:hover {{ border-color: {NARANCS}; }}
QFrame#elvalaszto {{ background: {KERET}; max-height: 1px; min-height: 1px; border: 0; }}

QPushButton#nav {{ background: transparent; border: 0; border-radius: 10px;
    padding: 9px 12px; text-align: left; color: {SZOVEG2}; }}
QPushButton#nav:hover {{ background: {KARTYA2}; }}
QPushButton#nav:checked {{ background: {NARANCS_HATTER}; color: {NARANCS_VIL}; font-weight: 600; }}

QLineEdit, QPlainTextEdit, QComboBox {{
    background: {KARTYA2}; border: 1px solid {KERET}; border-radius: 10px;
    padding: 8px 12px; selection-background-color: {NARANCS};
    selection-color: #1a1208; }}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover {{ border-color: {KERET2}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {NARANCS}; }}
QLineEdit#kereso {{ padding-left: 36px; }}
QLineEdit#nevmezo {{ background: transparent; border: 0; border-radius: 0;
    border-bottom: 2px solid transparent; font-size: 22pt; font-weight: 700;
    padding: 0 0 2px 0; margin: 0; }}
QLineEdit#nevmezo:hover {{ border-bottom-color: {KERET2}; }}
QLineEdit#nevmezo:focus {{ border-bottom-color: {NARANCS}; background: transparent; }}
QLineEdit#adatmezo, QPlainTextEdit#adatmezo {{ background: transparent; border: 0;
    padding: 2px 0; font-size: 11pt; }}
QComboBox {{ padding-right: 30px; combobox-popup: 0; }}
QComboBoxPrivateContainer {{ background: transparent; border: 0; margin: 0; padding: 0; }}
QComboBox::drop-down {{ border: 0; width: 30px; }}
QComboBox::down-arrow {{ image: url("{nyil}"); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{ background: {KARTYA2}; border: 1px solid {KERET2};
    border-radius: 10px; padding: 4px; outline: 0; margin: 0; selection-background-color: {NARANCS_HATTER};
    selection-color: {NARANCS_VIL}; }}
QComboBox QAbstractItemView::item {{ min-height: 32px; padding: 0 10px; border-radius: 6px; }}
QComboBox QAbstractItemView::item:hover {{ background: #2b2f38; }}
QComboBox QAbstractItemView::item:selected {{ background: {NARANCS_HATTER}; color: {NARANCS_VIL}; }}

QPushButton {{ background: {KARTYA2}; border: 1px solid {KERET}; border-radius: 10px;
    padding: 8px 16px; color: {SZOVEG}; }}
QPushButton:hover {{ border-color: {KERET2}; background: #272b34; }}
QPushButton:pressed {{ background: {KARTYA}; }}
QPushButton#fo {{ background: {NARANCS}; color: #1a1208; border: 0; font-weight: 600; }}
QPushButton#fo:hover {{ background: #fb923c; }}
QPushButton#fo:disabled {{ background: #5a3a22; color: #9a7a62; }}
QPushButton#link {{ background: transparent; border: 0; color: {NARANCS_VIL}; padding: 4px 2px; }}
QPushButton#link:hover {{ color: #fed7aa; }}
QPushButton#ikongomb {{ background: transparent; border: 1px solid transparent; padding: 6px; border-radius: 8px; }}
QPushButton#ikongomb:hover {{ background: {KARTYA2}; border-color: {KERET}; }}
QPushButton#veszely {{ background: transparent; border: 1px solid #5b2626; color: #f87171; }}
QPushButton#veszely:hover {{ background: #2a1515; }}

QListWidget#racs {{ background: transparent; border: 0; outline: 0; }}
QTreeView {{ background: transparent; border: 0; outline: 0; show-decoration-selected: 1; }}
QTreeView#fajlfa {{ background: {HATTER}; border: 1px solid {KERET}; border-radius: 10px; padding: 4px 6px; }}
QTreeView#fajlfa QHeaderView {{ background: transparent; }}
QTreeView::item {{ padding: 6px 2px; border: 0; }}
QTreeView::item:hover, QTreeView::branch:hover {{ background: {KARTYA2}; }}
QTreeView::item:selected, QTreeView::branch:selected {{ background: {NARANCS_HATTER}; color: {NARANCS_VIL}; }}
QTreeView::branch {{ background: transparent; border: 0; image: none; }}
QTreeView::branch:has-children:closed {{ image: url("{ag_zart}"); }}
QTreeView::branch:has-children:open {{ image: url("{ag_nyit}"); }}
QHeaderView::section {{ background: transparent; color: {HALVANY}; border: 0;
    border-bottom: 1px solid {KERET}; padding: 6px 4px; font-size: 8pt; font-weight: 700; }}
QScrollArea {{ background: transparent; border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {KERET2}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #4a505c; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {KERET2}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0; width: 0; }}
QSplitter::handle {{ background: transparent; }}
QStatusBar {{ background: {OLDALSAV}; color: {HALVANY}; border-top: 1px solid {KERET}; }}
QStatusBar QLabel {{ color: {HALVANY}; padding: 0 8px; }}
QMenu {{ background: {KARTYA2}; border: 1px solid {KERET2}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 8px 18px 8px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {NARANCS_HATTER}; color: {NARANCS_VIL}; }}
QMenu::separator {{ height: 1px; background: {KERET}; margin: 4px 8px; }}
QMenu::icon {{ padding-left: 8px; }}
QToolTip {{ background: {KARTYA2}; border: 1px solid {KERET2}; color: {SZOVEG}; padding: 6px; border-radius: 6px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid {KERET2}; background: {KARTYA2}; }}
QCheckBox::indicator:checked {{ background: {NARANCS}; border-color: {NARANCS}; image: url("{pipa}"); }}
"""
    if BETU != 1.0:
        szoveg = re.sub(r"(\d+(?:\.\d+)?)pt", lambda m: f"{float(m[1]) * BETU:.1f}pt", szoveg)
    return szoveg


# ------------------------------------------------- sötét Windows címsor
def sotet_cimsor(w: QWidget) -> None:
    if platform.system() != "Windows":
        return
    try:
        hwnd = int(w.winId())
        ertek = ctypes.c_int(1)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (új / régi Win10)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(ertek), ctypes.sizeof(ertek)) == 0:
                break
        szin = ctypes.c_int(0x001D1715)  # címsor háttér (BGR) Win11
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(szin),
                                                   ctypes.sizeof(szin))
    except Exception:
        pass


def alkalmaz(app: QApplication, beall_mappa: Path) -> None:
    app.setStyle("Fusion")
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    except AttributeError:
        pass
    app.setPalette(sotet_paletta())
    app.setStyleSheet(qss(beall_mappa))


# ------------------------------------------------------- rajz segédek
_kepcache: dict = {}


def kep_betoltese(ut: Path | None) -> QPixmap | None:
    if not ut:
        return None
    try:
        kulcs = (str(ut), ut.stat().st_mtime)
    except OSError:
        return None
    if kulcs not in _kepcache:
        pm = QPixmap(str(ut))
        if not pm.isNull() and max(pm.width(), pm.height()) > 900:
            pm = pm.scaled(900, 900, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        _kepcache[kulcs] = None if pm.isNull() else pm
    return _kepcache[kulcs]


def kitolt(p: QPainter, kep: QPixmap, r: QRectF) -> None:
    s = kep.scaled(int(r.width()), int(r.height()), Qt.KeepAspectRatioByExpanding,
                   Qt.SmoothTransformation)
    p.drawPixmap(int(r.x()), int(r.y()), s, (s.width() - int(r.width())) // 2,
                 (s.height() - int(r.height())) // 2, int(r.width()), int(r.height()))


def helyettesito(p: QPainter, r: QRectF, nev: str, ikon_nev="kocka") -> None:
    """Borító helyett: színes háttér + ikon + monogram."""
    szin = QColor(szin_nevbol(nev))
    hatter = QColor(szin)
    hatter.setAlpha(45)
    p.fillRect(r, QColor(KARTYA2))
    p.fillRect(r, hatter)
    m = int(min(r.width(), r.height()) * 0.34)
    pm = ikonok.pixmap(ikon_nev, szin.lighter(140).name(), m, 1.4)
    p.drawPixmap(int(r.center().x() - m / 2), int(r.center().y() - m / 2), pm)


def borito_kep(nev: str, borito: Path | None, w: int, h: int,
               sugar: int = 14) -> QPixmap:
    pm = QPixmap(w * 2, h * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    ut = QPainterPath()
    r = QRectF(0, 0, w, h)
    ut.addRoundedRect(r, sugar, sugar)
    p.setClipPath(ut)
    k = kep_betoltese(borito)
    if k:
        kitolt(p, k, r)
    else:
        helyettesito(p, r, nev)
    p.end()
    return pm


def pirula(p: QPainter, x: float, y: float, szoveg: str, hatter: str,
           elo: str, pont=8, felkover=True, magas=22) -> float:
    """Kis lekerekített címke; visszaadja a szélességét."""
    f = QFont(p.font())
    f.setPointSizeF(pont * BETU)
    f.setBold(felkover)
    p.setFont(f)
    w = p.fontMetrics().horizontalAdvance(szoveg) + 18
    r = QRectF(x, y, w, magas)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(hatter))
    p.drawRoundedRect(r, magas / 2, magas / 2)
    p.setPen(QColor(elo))
    p.drawText(r, Qt.AlignCenter, szoveg)
    return w
