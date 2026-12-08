"""Kártya: egy 3MF fájl Bambu-beállításai (fő adatok, módosítások, tárgyra állított értékek)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout

from . import bambu, ikonok, kalkulacio, modell
from .stilus import HALVANY, NARANCS_VIL, SZOVEG, SZOVEG2
from .vezerlok import ikon_gomb, mezo_cimke


def fajl_ertekek(a: dict) -> dict:
    """A fájlból átvehető értékek az adatlap mezőinek formátumában."""
    e = {}
    if a.get("ido_perc"):
        e["ido"] = kalkulacio.ido_formazas(a["ido_perc"])
    if a.get("gramm"):
        e["gramm"] = modell.gramm_szoveg(a["gramm"])
    if a.get("anyag"):
        e["anyag"] = a["anyag"]
    return e


class BambuPanel(QFrame):
    atvetel = Signal(dict)   # az adatok átvétele (idő, gramm, anyag, réteg, kitöltés, nyomtató)
    bezar = Signal()

    def __init__(self, app, bezarhato=True, atveheto=True):
        super().__init__(objectName="kartya")
        self.app = app
        self.adat: dict | None = None
        l = QVBoxLayout(self)
        l.setContentsMargins(20, 14, 20, 16)
        l.setSpacing(6)
        fej = QHBoxLayout()
        fej.addWidget(mezo_cimke("Kijelölt fájl  ·  Bambu beállítások"))
        fej.addStretch()
        if bezarhato:
            x = ikon_gomb("x", "", nev="ikongomb")
            x.setToolTip("Bezárás")
            x.setFixedSize(28, 28)
            x.clicked.connect(self.bezar)
            fej.addWidget(x)
        l.addLayout(fej)
        self.nev = QLabel("", wordWrap=True)
        self.nev.setStyleSheet(f"color: {SZOVEG}; font-weight: 700; font-size: 11pt;")
        l.addWidget(self.nev)
        self.ido = QLabel("", wordWrap=True)
        self.ido.setStyleSheet(f"color: {NARANCS_VIL}; font-weight: 600;")
        l.addWidget(self.ido)
        self.racs = QGridLayout()
        self.racs.setHorizontalSpacing(12)
        self.racs.setVerticalSpacing(3)
        self.racs.setColumnStretch(1, 1)
        l.addLayout(self.racs)
        self.gomb = None
        if atveheto:
            self.gomb = ikon_gomb("pipa", "Adatok átvétele a fájlból")
            self.gomb.setToolTip("A fájlból kiolvasott nyomtatási időt, grammot és anyagot\n"
                                 "beírja az adatlap mezőibe (felülírva a mostaniakat).")
            self.gomb.clicked.connect(self._atvesz)
            gs = QHBoxLayout()
            gs.addWidget(self.gomb)
            gs.addStretch()
            l.addSpacing(6)
            l.addLayout(gs)

    def _atvesz(self):
        if self.adat:
            self.atvetel.emit(self.adat)
            nevek = {"ido": "idő", "gramm": "gramm", "anyag": "anyag"}
            self.gomb.setText("Átvéve: " + ", ".join(nevek[k] for k in fajl_ertekek(self.adat)))
            self.gomb.setEnabled(False)

    def egyezes(self, jelenlegi: dict):
        """A gomb jelzi, ha az adatlap már pontosan a fájl adatait tartalmazza."""
        if not self.gomb or not self.adat:
            return
        f = fajl_ertekek(self.adat)
        egyezik = bool(f) and all(str(jelenlegi.get(k, "")).strip() == v for k, v in f.items())
        self.gomb.setEnabled(not egyezik and bool(f))
        self.gomb.setText("Egyezik az adatlappal" if egyezik else "Adatok átvétele a fájlból")

    def _sor(self, i: int, cimke: str, ertek: str, kiemelt=False) -> int:
        c = QLabel(cimke)
        c.setStyleSheet(f"color: {HALVANY};")
        e = QLabel(ertek, wordWrap=True, alignment=Qt.AlignRight | Qt.AlignVCenter)
        e.setStyleSheet(f"color: {NARANCS_VIL if kiemelt else SZOVEG2};" + ("font-weight: 600;" if kiemelt else ""))
        self.racs.addWidget(c, i, 0)
        self.racs.addWidget(e, i, 1)
        return i + 1

    def _cim(self, i: int, szoveg: str, tipp: str = "") -> int:
        c = mezo_cimke(szoveg)
        c.setContentsMargins(0, 10, 0, 2)
        if tipp:
            c.setToolTip(tipp)
        self.racs.addWidget(c, i, 0, 1, 2)
        return i + 1

    def mutat(self, ut: Path):
        while self.racs.count():
            w = self.racs.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        ut = Path(ut)
        self.nev.setText(ut.name)
        a = bambu.beallitasok(ut)
        self.adat = a
        if a.get("hiba"):
            self.ido.setText(a["hiba"])
            if self.gomb:
                self.gomb.hide()
            return
        if not a["bambu"] and not (a["ido_perc"] or a["gramm"]):
            self.ido.setText("Fusion / webshop 3MF – nyomtatási beállítás nincs benne. "
                             "Ha változathoz adod, ebből rajzolja a program a színes borítót.")
            self.ido.setStyleSheet(f"color: {SZOVEG2};")
            if self.gomb:
                self.gomb.hide()
            return
        self.ido.setStyleSheet(f"color: {NARANCS_VIL}; font-weight: 600;")
        if a["ido_perc"] or a["gramm"]:
            darabok = []
            if a["ido_perc"]:
                darabok.append(kalkulacio.ido_formazas(a["ido_perc"]))
            if a["gramm"]:
                darabok.append(f"{modell.gramm_szoveg(a['gramm'])} g")
            szoveg = "  ·  ".join(darabok)
            if a["forras"] == "fájlnév":
                szoveg += "   (a fájlnévből)"
            r = kalkulacio.szamol_szam(a["gramm"] or 0, a["ido_perc"] or 0, self.app.kalk)
            szoveg += f"\nÖnköltség ≈ {kalkulacio.ft(r['onkoltseg'])}  ·  javasolt ár {kalkulacio.ft(r['javasolt'])}"
            self.ido.setText(szoveg)
        else:
            self.ido.setText("Idő és gramm nincs a fájlban. Tipp: írd a fájl nevébe, pl. „hátlap 4ó10p 154g”, "
                             "vagy mentsd szeletelt fájlként (Fájl → Exportálás → Tálca szeletelt fájlja).")
        i = 0
        if not a["bambu"]:
            n = QLabel("Ez nem Bambu Studio projekt (pl. Fusion export), nincs benne nyomtatási beállítás.",
                       wordWrap=True)
            n.setStyleSheet(f"color: {HALVANY};")
            self.racs.addWidget(n, 0, 0, 1, 2)
            if self.gomb:
                self.gomb.setVisible(bool(a["ido_perc"] or a["gramm"]))
            return
        i = self._cim(i, "Alapadatok")
        for c, e in a["fo"]:
            i = self._sor(i, c, e)
        if not a["modositott"] and not a["targy"]:
            i = self._cim(i, "Módosítva a gyári profilhoz képest")
            n = QLabel("Semmi – a gyári profil beállításaival nyomtatod.")
            n.setStyleSheet(f"color: {HALVANY};")
            self.racs.addWidget(n, i, 0, 1, 2)
            i += 1
        if a["modositott"]:
            i = self._cim(i, "Módosítva a gyári profilhoz képest",
                          "Ezeket a beállításokat te állítottad át a Bambu Studio alapprofiljához képest.")
            for c, e in a["modositott"]:
                i = self._sor(i, c, e, kiemelt=True)
        if a["targy"]:
            i = self._cim(i, "Tárgyra külön beállítva")
            for t, c, e in a["targy"]:
                i = self._sor(i, f"{c}  ({t})" if t else c, e, kiemelt=True)
        if self.gomb:
            self.gomb.show()
