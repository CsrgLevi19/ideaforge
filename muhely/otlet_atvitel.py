"""Ötletek exportálása / importálása ötletcsomagba (.otletek) – az On My Own Way-be és vissza."""
from __future__ import annotations

import re
import shutil
import tempfile
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from . import beallitasok, otletcsomag
from .stilus import HALVANY, KERET, NARANCS_VIL, SZOVEG2
from .tarolo import Otlet, Tarolo, egyedi_utvonal
from .vezerlok import KeresoMezo, ModernDialog, torles, uzen

FORRAS = "IdeaForge"


class _Sor(QFrame):
    def __init__(self, cim, al, pipa, megjegyzes="", vonal=True):
        super().__init__(objectName="asor")
        self.setStyleSheet("#asor { background: transparent; border: none; "
                           + (f"border-top: 1px solid {KERET};" if vonal else "") + " }")
        self.setCursor(Qt.PointingHandCursor)
        l = QHBoxLayout(self)
        l.setContentsMargins(2, 9, 2, 9)
        l.setSpacing(10)
        self.cb = QCheckBox()
        self.cb.setChecked(pipa)
        l.addWidget(self.cb, 0, Qt.AlignTop)
        k = QVBoxLayout()
        k.setSpacing(2)
        c = QLabel(cim or "(cím nélkül)")
        c.setStyleSheet("font-weight: 700;")
        k.addWidget(c)
        if al:
            a = QLabel(al)
            a.setStyleSheet(f"color: {HALVANY};")
            a.setMaximumWidth(520)
            a.setText(a.fontMetrics().elidedText(al, Qt.ElideRight, 520))
            k.addWidget(a)
        l.addLayout(k, 1)
        if megjegyzes:
            m = QLabel(megjegyzes)
            m.setStyleSheet(f"color: {NARANCS_VIL}; font-weight: 700;")
            l.addWidget(m)
        self.kereso_szoveg = f"{cim} {al}".lower()

    def mousePressEvent(self, e):
        self.cb.toggle()


class ValasztoDialog(ModernDialog):
    def __init__(self, parent, cim, leiras, sorok, ok, athelyez=False):
        super().__init__(parent, cim, leiras, ok=ok, szelesseg=640)
        self.setMinimumHeight(600)
        fej = QHBoxLayout()
        self.kereso = KeresoMezo("Szűrés…")
        self.kereso.textChanged.connect(self._szur)
        fej.addWidget(self.kereso, 1)
        for felirat, be in (("Mind", True), ("Egyik sem", False)):
            g = QPushButton(felirat)
            g.setMinimumHeight(36)
            g.clicked.connect(lambda _=False, be=be: self._mind(be))
            fej.addWidget(g)
        self.torzs.addLayout(fej)
        g = QScrollArea()
        g.setWidgetResizable(True)
        g.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        g.setFrameShape(QFrame.NoFrame)
        belso = QWidget()
        bl = QVBoxLayout(belso)
        bl.setContentsMargins(0, 0, 8, 0)
        bl.setSpacing(0)
        self.sorok = []
        for i, s in enumerate(sorok):
            w = _Sor(*s, vonal=i > 0)
            w.cb.toggled.connect(self._szamol)
            bl.addWidget(w)
            self.sorok.append(w)
        bl.addStretch()
        g.setWidget(belso)
        g.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        self.torzs.addWidget(g, 1)
        self.athelyez = QCheckBox("Áthelyezés: exportálás után innen törlődjenek (a Lomtárba kerülnek)")
        self.athelyez.setVisible(athelyez)
        self.torzs.addWidget(self.athelyez)
        self.db = QLabel()
        self.db.setStyleSheet(f"color: {SZOVEG2};")
        self.torzs.addWidget(self.db)
        self._szamol()

    def _szur(self, s):
        s = s.strip().lower()
        for w in self.sorok:
            w.setHidden(bool(s) and s not in w.kereso_szoveg)

    def _mind(self, be):
        for w in self.sorok:
            if not w.isHidden():
                w.cb.setChecked(be)

    def _szamol(self, *_):
        n = len(self.kivalasztott())
        self.db.setText(f"{n} kiválasztva")
        self.ok_gomb.setEnabled(n > 0)

    def kivalasztott(self):
        return [i for i, w in enumerate(self.sorok) if w.cb.isChecked()]


def _iso(datum: str) -> str:
    return datum.replace(".", "-") if re.match(r"^\d{4}\.\d{2}\.\d{2}$", datum or "") else ""


def _al(szoveg, cimkek, datum="", fajl_db=0):
    reszek = []
    if datum:
        reszek.append(datum.replace("-", "."))
    if cimkek:
        reszek.append(" ".join("#" + c for c in cimkek))
    if fajl_db:
        reszek.append(f"📎 {fajl_db}")
    if szoveg:
        reszek.append(" ".join(szoveg.split())[:120])
    return "  ·  ".join(reszek)


def _csatolmanyok(o: Otlet) -> list[Path]:
    return [f for f in o.csatolmanyok() if f.name.lower() != "jegyzet.docx"]


def _alap_mappa() -> str:
    return (beallitasok.betolt().get("export_mappa")
            or QStandardPaths.writableLocation(QStandardPaths.DesktopLocation))


def _mappa_ment(ut: str):
    try:
        b = beallitasok.betolt()
        b["export_mappa"] = str(Path(ut).parent)
        beallitasok.ment(b)
    except (OSError, ValueError):
        pass


def exportal(parent, t: Tarolo) -> bool:
    otletek = t.otletek()
    if not otletek:
        uzen(parent, "Exportálás", "Nincs mit exportálni.")
        return False
    sorok = [(o.cim, _al(o.szoveg, o.cimkek, o.datum, len(_csatolmanyok(o)) + bool(o.borito())), False)
             for o in otletek]
    d = ValasztoDialog(parent, "Ötletek exportálása",
                       "Jelöld be, melyeket viszed át. A kész .otletek fájlt az On My Own Way-ben (Üzleti ötletek "
                       "vagy Gondolatok → ⇅ Export / Import → Importálás) tudod betölteni – a képek, csatolmányok, "
                       "címkék és linkek is átkerülnek.", sorok, "Exportálás…", athelyez=True)
    if d.exec() != QDialog.Accepted:
        return False
    valasztott = [otletek[i] for i in d.kivalasztott()]
    nev = f"IdeaForge_otletek_{__import__('datetime').date.today().isoformat()}{otletcsomag.KITERJESZTES}"
    ut, _ = QFileDialog.getSaveFileName(parent, "Ötletcsomag mentése", str(Path(_alap_mappa() or "") / nev),
                                        otletcsomag.SZURO)
    if not ut:
        return False
    _mappa_ment(ut)
    adat = [{"cim": o.cim, "szoveg": o.szoveg, "cimkek": o.cimkek, "linkek": o.linkek, "datum": _iso(o.datum),
             "borito": o.borito(), "fajlok": _csatolmanyok(o), "extra": {"ideaforge": 1}} for o in valasztott]
    try:
        db = otletcsomag.irj(Path(ut), adat, FORRAS)
    except OSError as e:
        uzen(parent, "Exportálás", f"Nem sikerült menteni:\n{e}")
        return False
    athelyezve = 0
    if d.athelyez.isChecked():
        for o in valasztott:
            if torles(parent, o.ut):
                athelyezve += 1
    uzen(parent, "Exportálás kész", f"{db} ötlet bekerült ide:\n{ut}"
         + (f"\n\n{athelyezve} innen a Lomtárba került." if athelyezve else ""))
    return athelyezve > 0


def importal(parent, t: Tarolo) -> int:
    ut, _ = QFileDialog.getOpenFileName(parent, "Ötletcsomag betöltése", _alap_mappa() or "", otletcsomag.SZURO)
    if not ut:
        return 0
    try:
        cs = otletcsomag.olvas(Path(ut))
    except ValueError as e:
        uzen(parent, "Importálás", str(e))
        return 0
    if not cs["otletek"]:
        uzen(parent, "Importálás", "A csomag üres.")
        return 0
    meglevo = t.otletek()
    sorok = []
    for o in cs["otletek"]:
        van = any(otletcsomag.azonos(o["cim"], o["szoveg"], m.cim, m.szoveg) for m in meglevo)
        sorok.append((o["cim"], _al(o["szoveg"], o["cimkek"], o["datum"], len(o["fajlok"]) + bool(o["borito"])),
                      not van, "már megvan" if van else ""))
    d = ValasztoDialog(parent, "Ötletek importálása",
                       f"Forrás: {cs['forras']}  ·  {Path(ut).name}. A már meglévőket (azonos cím és szöveg) "
                       "alapból nem pipáltuk be.", sorok, "Importálás")
    if d.exec() != QDialog.Accepted:
        return 0
    db = 0
    for i in d.kivalasztott():
        o = cs["otletek"][i]
        tmp = Path(tempfile.mkdtemp(prefix="ideaforge_import_"))
        try:
            borito, fajlok = otletcsomag.kibont(Path(ut), o, tmp)
            uj = t.uj_otlet(o["cim"], o["szoveg"], o["cimkek"], fajlok, borito, o["linkek"])
            # az eredeti dátum maradjon meg (a mappa / fájl neve azzal kezdődik)
            if o["datum"] and not uj.ut.name.startswith(o["datum"]):
                cel = egyedi_utvonal(uj.ut.with_name(re.sub(r"^\d{4}-\d{2}-\d{2}_", f"{o['datum']}_", uj.ut.name)))
                try:
                    uj.ut.rename(cel)
                except OSError:
                    pass
            db += 1
        except OSError:
            continue
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return db
