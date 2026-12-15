"""Főablak: oldalsáv (Jelszószéf-stílus) + oldalak."""
from __future__ import annotations

import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QDialog, QFrame, QHBoxLayout,
                               QLabel, QMainWindow, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import VERZIO, beallitasok, frissites, ikonok, kalkulacio, megnyito
from .figyelo import Figyelo
from .oldal_otletek import OtletekOldal
from .oldal_projekt import ProjektOldal
from .oldal_projektek import ProjektekOldal
from .stilus import HALVANY, sotet_cimsor
from .tarolo import Tarolo
from .vezerlok import BeallitasokDialog, NavGomb, ikon_gomb, kerdez, uzen


class _VisszaGomb(QObject):
    """Az egér oldalsó „vissza” gombja (és Alt+Balra) projektből a listára visz."""

    def __init__(self, ablak):
        super().__init__(ablak)
        self.ablak = ablak

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.MouseButtonPress and ev.button() == Qt.BackButton:
            if self.ablak.isActiveWindow() and self.ablak.vissza_egy_szintet():
                return True
        return False


class Ablak(QMainWindow):
    def __init__(self, fo_mappa: str | None = None):
        super().__init__()
        self.setWindowTitle("IdeaForge")
        import platform as _pl
        if _pl.system() != "Darwin":
            self.setWindowIcon(QIcon(str(ikonok.eroforras(
                "assets/ikon.ico" if _pl.system() == "Windows" else "assets/ikon.png"))))
        else:
            # Macen a Dock-ikon a .app-é maradjon (helyes margóval). A régebbi indító (main.py)
            # induláskor még beállítja a margó nélküli PNG-t – üres ikonnal visszaáll a .app-é.
            from PySide6.QtWidgets import QApplication as _QA
            _QA.setWindowIcon(QIcon())
        self.resize(1400, 880)
        self.setMinimumSize(1100, 680)
        self.beall = beallitasok.betolt()
        if fo_mappa:
            self.beall["fo_mappa"] = fo_mappa
        self.tarolo: Tarolo | None = None
        self.figyelo: Figyelo | None = None
        self.kalk = kalkulacio.betolt(Path("."))
        self._nav_kulcs = ("projektek", "")

        kozep = QWidget()
        h = QHBoxLayout(kozep)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        # ------------------------------------------------------ oldalsáv
        sav = QWidget(objectName="oldalsav")
        sav.setFixedWidth(260)
        sl = QVBoxLayout(sav)
        sl.setContentsMargins(16, 22, 16, 16)
        sl.setSpacing(4)
        logo = QHBoxLayout()
        logo.setContentsMargins(8, 0, 0, 18)
        lk = QLabel()
        lk.setPixmap(QPixmap(str(ikonok.eroforras("assets/ikon.png"))).scaled(
            34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo.addWidget(lk)
        logo.addSpacing(8)
        logo.addWidget(QLabel("IdeaForge", objectName="logo"), 1)
        sl.addLayout(logo)

        self.csoport = QButtonGroup(self)
        self.csoport.setExclusive(True)
        self.nav_otletek = NavGomb("otlet", "Ötletek")
        self.nav_projektek = NavGomb("racs", "Minden projekt")
        for g, k in ((self.nav_otletek, ("otletek", "")), (self.nav_projektek, ("projektek", ""))):
            g.clicked.connect(lambda _=False, k=k: self._navigal(k))
            self.csoport.addButton(g)
            sl.addWidget(g)
        import platform as _pl2
        kereso = NavGomb("kereses", "Keresés")
        kereso.setCheckable(False)
        kereso.db.setText("⌘K" if _pl2.system() == "Darwin" else "Ctrl+K")
        kereso.clicked.connect(self.gyorskereses)
        sl.addWidget(kereso)

        self.gy_cim = QLabel("GYŰJTEMÉNYEK", objectName="szekcio")
        self.gy_cim.setContentsMargins(12, 20, 0, 6)
        sl.addWidget(self.gy_cim)
        self.gy_doboz = QVBoxLayout()
        self.gy_doboz.setSpacing(2)
        sl.addLayout(self.gy_doboz)
        self.gy_gombok: dict[str, NavGomb] = {}
        sl.addStretch()

        for ikon_nev, szoveg, fv in (("mappa_nyit", "Fő mappa megnyitása",
                                      lambda: self.tarolo and megnyito.mutat_mappaban(self.tarolo.fo)),
                                     ("beallitas", "Beállítások", self.beallitasok)):
            b = NavGomb(ikon_nev, szoveg)
            b.setCheckable(False)
            b.clicked.connect(fv)
            sl.addWidget(b)

        self.szinkron = QLabel("")
        self.szinkron.setWordWrap(True)
        self.szinkron.setStyleSheet(f"color: {HALVANY}; font-size: 8.5pt; padding: 12px 12px 0 12px;")
        sl.addWidget(self.szinkron)
        h.addWidget(sav)

        # --------------------------------------------------------- oldalak
        self.oldalak = QStackedWidget()
        self.o_otletek = OtletekOldal(self)
        self.o_projektek = ProjektekOldal(self)
        self.o_projekt = ProjektOldal(self)
        for o in (self.o_otletek, self.o_projektek, self.o_projekt):
            self.oldalak.addWidget(o)
        self.o_projektek.megnyitas.connect(self.projekt_megnyitasa)
        self.o_otletek.projekt_lett.connect(self.projekt_megnyitasa)
        self.o_projekt.vissza.connect(self._vissza_listahoz)

        jobb = QVBoxLayout()
        jobb.setContentsMargins(0, 0, 0, 0)
        jobb.setSpacing(0)
        self.frissites_sav = self._frissites_sav()
        jobb.addWidget(self.frissites_sav)
        jobb.addWidget(self.oldalak, 1)
        h.addLayout(jobb, 1)
        self._frissites_info = None
        self._kihagyott_verzio = None
        self._frissites_letolto = None
        self._frissites_folyik = False
        self._frissites_idozito = QTimer(self, interval=30 * 60 * 1000)
        self._frissites_idozito.timeout.connect(self.frissites_ellenorzes)
        self._frissites_idozito.start()
        self.setCentralWidget(kozep)
        self.statusBar().setSizeGripEnabled(False)

        QShortcut(QKeySequence("Alt+Left"), self, activated=self.vissza_egy_szintet)
        # Ctrl+K – Macen a Qt ezt magától Cmd+K-ra fordítja
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.gyorskereses)
        self._vissza_szuro = _VisszaGomb(self)
        from PySide6.QtWidgets import QApplication
        QApplication.instance().installEventFilter(self._vissza_szuro)

        QTimer.singleShot(0, self._indulas)

    # -------------------------------------------------------- frissítés
    def _frissites_sav(self) -> QFrame:
        f = QFrame()
        f.setStyleSheet("QFrame { background: #2a1d12; border-bottom: 1px solid #5a3a1c; }")
        h = QHBoxLayout(f)
        h.setContentsMargins(32, 10, 24, 10)
        h.setSpacing(12)
        ik = QLabel()
        ik.setPixmap(ikonok.pixmap("felho", "#fdba74", 20))
        ik.setStyleSheet("border: 0; background: transparent;")
        h.addWidget(ik)
        self.frissites_szoveg = QLabel("")
        self.frissites_szoveg.setWordWrap(True)
        self.frissites_szoveg.setStyleSheet("color: #fed7aa; border: 0; background: transparent;")
        h.addWidget(self.frissites_szoveg, 1)
        self.frissites_gomb = ikon_gomb("pipa", "Frissítés most", fo=True)
        self.frissites_gomb.clicked.connect(self._frissites_telepites)
        h.addWidget(self.frissites_gomb)
        kesobb = QPushButton("Később")
        kesobb.setMinimumHeight(38)
        kesobb.clicked.connect(self._frissites_kesobb)
        h.addWidget(kesobb)
        f.hide()
        return f

    def frissites_ellenorzes(self):
        """A weboldal frissítésleírójának letöltése a háttérben."""
        if self._frissites_letolto is None:
            self._frissites_letolto = frissites.Letolto(self)
            self._frissites_letolto.kesz.connect(self._frissites_info_jott)
        self._frissites_letolto.indit(frissites.ALAP_URL + frissites.INFO_FAJL, 20)

    def _frissites_info_jott(self, adat: bytes):
        if self._frissites_folyik:
            return
        info = frissites.ertelmez(adat)
        self._frissites_info = info
        if not info or info.get("verzio") == self._kihagyott_verzio:
            self.frissites_sav.hide()
            return
        megj = f" – {info['megjegyzes']}" if info.get("megjegyzes") else ""
        if info["kell_build"]:
            self.frissites_szoveg.setText(
                f"Új IdeaForge érhető el: {info['verzio']}{megj}.  Ehhez a frissítéshez az új "
                "telepítőt kell letölteni a weboldalról (a beállításaid és az adataid megmaradnak).")
            self.frissites_gomb.setText("Letöltés")
        else:
            self.frissites_szoveg.setText(
                f"Új verzió érhető el: {info['verzio']}  (most: {VERZIO}){megj}")
            self.frissites_gomb.setText("Frissítés most")
        self.frissites_gomb.setEnabled(True)
        self.frissites_sav.show()

    def _frissites_kesobb(self):
        if self._frissites_info:
            self._kihagyott_verzio = self._frissites_info.get("verzio")
        self.frissites_sav.hide()

    def _frissites_telepites(self):
        info = self._frissites_info
        if not info or self._frissites_folyik:
            return
        if info["kell_build"]:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl(info.get("oldal") or frissites.OLDAL))
            return
        self.o_projekt.ment()
        self._frissites_folyik = True
        self.frissites_gomb.setEnabled(False)
        self.frissites_szoveg.setText(f"Az {info['verzio']} letöltése…")
        le = frissites.Letolto(self)
        le.halad.connect(lambda p: self.frissites_szoveg.setText(
            f"Az {info['verzio']} letöltése… {p}%"))
        le.kesz.connect(lambda adat: self._frissites_letoltve(info, adat))
        le.hiba.connect(self._frissites_hiba)
        le.indit(frissites.ALAP_URL + info.get("kod", "IdeaForge-kod.zip"), 120)

    def _frissites_letoltve(self, info: dict, adat: bytes):
        try:
            frissites.telepit(info, adat)
        except Exception as e:  # noqa: BLE001
            self._frissites_hiba(str(e))
            return
        frissites.ujraindit()

    def _frissites_hiba(self, szoveg: str):
        self._frissites_folyik = False
        self.frissites_gomb.setEnabled(True)
        if self._frissites_info:
            self.frissites_szoveg.setText(
                f"Új verzió érhető el: {self._frissites_info['verzio']}  (most: {VERZIO})")
        uzen(self, "A frissítés nem sikerült",
             f"{szoveg}\n\nNézd meg, van-e internet, és próbáld újra egy perc múlva.")

    # ---------------------------------------------------------- indulás
    def _indulas(self):
        if not self.beall.get("fo_mappa"):
            d = BeallitasokDialog(self, self.beall, elso=True)
            if d.exec() != QDialog.Accepted:
                self.close()
                return
            self.beall.update(d.ertekek())
            beallitasok.ment(self.beall)
        self._tarolo_nyitasa()

    def _tarolo_nyitasa(self):
        try:
            self.tarolo = Tarolo(Path(self.beall["fo_mappa"]))
        except OSError as e:
            uzen(self, "A fő mappa nem érhető el", f"{self.beall['fo_mappa']}\n\n{e}")
            self.beallitasok()
            return
        if self.figyelo:
            self.figyelo.leallit()
        self.kalk = kalkulacio.betolt(self.tarolo.fo)
        self.figyelo = Figyelo(self.tarolo.fo, self)
        self.figyelo.valtozas.connect(self.frissit_mind)
        self.frissit_mind()
        self._navigal(("projektek", ""))
        self.frissites_ellenorzes()

    # -------------------------------------------------------------- menü
    def _gyujtemenyek_epitese(self, projektek):
        gy = self.tarolo.gyujtemenyek(projektek)
        for nev in list(self.gy_gombok):
            if nev not in gy:
                g = self.gy_gombok.pop(nev)
                self.csoport.removeButton(g)
                g.deleteLater()
        for i, nev in enumerate(gy):
            if nev not in self.gy_gombok:
                g = NavGomb("mappa", nev)
                g.clicked.connect(lambda _=False, n=nev: self._navigal(("gyujtemeny", n)))
                self.csoport.addButton(g)
                self.gy_gombok[nev] = g
            self.gy_doboz.insertWidget(i, self.gy_gombok[nev])
            self.gy_gombok[nev].darab(sum(1 for p in projektek if p.adat.get("gyujtemeny") == nev))
        self.gy_cim.setVisible(bool(gy))

    def _nav_jeloles(self):
        t, ertek = self._nav_kulcs
        g = {"otletek": self.nav_otletek, "projektek": self.nav_projektek}.get(t) \
            or self.gy_gombok.get(ertek) or self.nav_projektek
        g.setChecked(True)

    def _navigal(self, kulcs):
        self.o_projekt.ment()
        if kulcs[0] == "gyujtemeny" and kulcs[1] not in self.gy_gombok:
            kulcs = ("projektek", "")
        self._nav_kulcs = kulcs
        self._nav_jeloles()
        if kulcs[0] == "otletek":
            self.oldalak.setCurrentWidget(self.o_otletek)
        else:
            self.o_projektek.gyujtemenyt_mutat(kulcs[1])
            self.oldalak.setCurrentWidget(self.o_projektek)

    def _vissza_listahoz(self):
        self.o_projektek.frissit()
        self._navigal(self._nav_kulcs if self._nav_kulcs[0] != "otletek" else ("projektek", ""))

    def vissza_egy_szintet(self) -> bool:
        if self.oldalak.currentWidget() is self.o_projekt:
            self.o_projekt._vissza()
            return True
        return False

    def gyorskereses(self):
        if not self.tarolo:
            return
        from .gyorskereso import GyorsKereso
        GyorsKereso(self).exec()

    def projekt_megnyitasa(self, p):
        self.o_projekt.mutat(p)
        self.oldalak.setCurrentWidget(self.o_projekt)
        if self._nav_kulcs[0] == "otletek":
            self._nav_kulcs = ("projektek", "")
            self._nav_jeloles()

    # ------------------------------------------------------------- közös
    def frissit_mind(self):
        if not self.tarolo:
            return
        try:  # telefonról (Gyors ötlet űrlap) érkezett ötletek
            uj = self.tarolo.bejovo_feldolgozas()
        except OSError:
            uj = []
        if uj:
            self.sajat_iras()
            self.statusz(f"Telefonról érkezett: {', '.join(uj)}")
        projektek = self.tarolo.projektek()
        otletek = self.tarolo.otletek()
        self.kalk = kalkulacio.betolt(self.tarolo.fo)  # másik gépen is módosíthatták
        self.nav_projektek.darab(len(projektek))
        self.nav_otletek.darab(len(otletek))
        self._gyujtemenyek_epitese(projektek)
        if self._nav_kulcs[0] == "gyujtemeny" and self._nav_kulcs[1] not in self.gy_gombok:
            self._navigal(("projektek", ""))
        self._nav_jeloles()
        self.o_otletek.frissit(otletek)
        self.o_projektek.frissit(projektek)
        if self.oldalak.currentWidget() is self.o_projekt:
            self.o_projekt.frissit()
        mod = "élő figyelés" if self.figyelo and self.figyelo.aktiv else "15 mp-es ellenőrzés"
        self.szinkron.setText(f"IdeaForge {VERZIO}  ·  szinkron: {mod}\n"
                              f"Frissítve: {datetime.datetime.now():%H:%M:%S}\n{self.tarolo.fo}")
        self.szinkron.setToolTip(str(self.tarolo.fo))

    def sajat_iras(self):
        if self.figyelo:
            self.figyelo.tudomasul_vesz()

    def statusz(self, szoveg: str):
        self.statusBar().showMessage("  " + szoveg, 6000)

    def megnyit(self, fajl: Path):
        try:
            mivel = megnyito.megnyit(fajl, self.beall.get("bambu", ""))
            self.statusz(f"{fajl.name} megnyitva: {mivel}")
        except (OSError, FileNotFoundError) as e:
            uzen(self, "Nem sikerült megnyitni", str(e))

    # ------------------------------------------------------ beállítások
    def beallitasok(self):
        d = BeallitasokDialog(self, self.beall, verzio=VERZIO,
                              kalk=self.kalk if self.tarolo else None)
        if d.exec() == QDialog.Accepted:
            regi = self.beall.get("fo_mappa")
            self.beall.update(d.ertekek())
            beallitasok.ment(self.beall)
            if self.tarolo and d.kalk_ertekek():
                self.kalk.update(d.kalk_ertekek())
                try:
                    kalkulacio.ment(self.tarolo.fo, self.kalk)
                except OSError as e:
                    uzen(self, "Nem sikerült menteni", str(e))
                self.sajat_iras()
                if self.oldalak.currentWidget() is self.o_projekt:
                    self.o_projekt._kalk_frissit()
            if self.beall["fo_mappa"] != regi:
                self._tarolo_nyitasa()

    def showEvent(self, e):
        super().showEvent(e)
        if not self.property("_sotet"):
            self.setProperty("_sotet", True)
            sotet_cimsor(self)

    def closeEvent(self, e):
        from PySide6.QtWidgets import QApplication
        QApplication.instance().removeEventFilter(self._vissza_szuro)
        self.o_projekt.ment()
        if self.figyelo:
            self.figyelo.leallit()
        super().closeEvent(e)
