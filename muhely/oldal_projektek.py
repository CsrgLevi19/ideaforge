"""Projektek rácsnézete: kártyák borítóképpel, állapottal, formátumokkal."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMenu,
                               QVBoxLayout, QWidget)

from . import ikonok, megnyito
from .stilus import HALVANY, SZOVEG2
from .tarolo import ALLAPOTOK, Projekt
from .vezerlok import (KeresoMezo, ModernCombo, ProjektKartya,
                       UjProjektDialog, ikon_gomb)


class UresAllapot(QWidget):
    def __init__(self, ikon_nev, cim, szoveg, gombok):
        super().__init__()
        l = QVBoxLayout(self)
        l.addStretch()
        ik = QLabel(alignment=Qt.AlignCenter)
        ik.setPixmap(ikonok.pixmap(ikon_nev, "#4a505c", 56, 1.4))
        l.addWidget(ik)
        c = QLabel(cim, alignment=Qt.AlignCenter)
        c.setStyleSheet("font-size: 14pt; font-weight: 600;")
        l.addWidget(c)
        self.szoveg = QLabel(szoveg, alignment=Qt.AlignCenter, wordWrap=True)
        self.szoveg.setStyleSheet(f"color: {HALVANY};")
        l.addWidget(self.szoveg)
        sor = QHBoxLayout()
        sor.addStretch()
        for g in gombok:
            sor.addWidget(g)
        sor.addStretch()
        l.addSpacing(8)
        l.addLayout(sor)
        l.addStretch(2)


class ProjektekOldal(QWidget):
    megnyitas = Signal(object)  # Projekt

    def __init__(self, app):
        super().__init__(objectName="oldal")
        self.app = app
        self.gyujtemeny_szuro = ""
        self._projektek: list[Projekt] = []

        fo = QVBoxLayout(self)
        fo.setContentsMargins(32, 28, 32, 12)
        fo.setSpacing(18)

        fej = QHBoxLayout()
        fej.setSpacing(12)
        cimek = QVBoxLayout()
        cimek.setSpacing(0)
        self.cim = QLabel("Projektek", objectName="cim")
        cimek.addWidget(self.cim)
        self.alcim = QLabel("", objectName="halvany")
        cimek.addWidget(self.alcim)
        fej.addLayout(cimek, 1)
        self.kereso = KeresoMezo("Keresés névre, címkére, fájlra…")
        self.kereso.setFixedWidth(340)
        self.kereso.textChanged.connect(self.szur)
        fej.addWidget(self.kereso)
        self.allapot = ModernCombo()
        self.allapot.setMinimumHeight(40)
        self.allapot.setMinimumWidth(170)
        self.allapot.addItems(["Minden állapot"] + ALLAPOTOK)
        self.allapot.currentIndexChanged.connect(self.szur)
        fej.addWidget(self.allapot)
        uj = ikon_gomb("plusz", "Új projekt", fo=True)
        uj.setMinimumHeight(40)
        uj.clicked.connect(self.uj_projekt)
        fej.addWidget(uj)
        fo.addLayout(fej)

        self.lista = QListWidget(objectName="racs")
        self.lista.setViewMode(QListWidget.IconMode)
        self.lista.setItemDelegate(ProjektKartya(self.lista))
        self.lista.setGridSize(QSize(ProjektKartya.W, ProjektKartya.H))
        self.lista.setResizeMode(QListWidget.Adjust)
        self.lista.setMovement(QListWidget.Static)
        self.lista.setUniformItemSizes(True)
        self.lista.setMouseTracking(True)
        self.lista.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.lista.verticalScrollBar().setSingleStep(24)
        self.lista.itemDoubleClicked.connect(lambda it: self.megnyitas.emit(it.data(Qt.UserRole)))
        self.lista.setContextMenuPolicy(Qt.CustomContextMenu)
        self.lista.customContextMenuRequested.connect(self._menu)
        self.lista.viewport().installEventFilter(self)
        fo.addWidget(self.lista, 1)

        g1 = ikon_gomb("plusz", "Új projekt", fo=True)
        g1.clicked.connect(self.uj_projekt)
        self.ures = UresAllapot("kocka", "Még nincs projekt",
                                "Hozz létre egy új projektet, vagy alakíts át egy ötletet "
                                "projektté.", [g1])
        fo.addWidget(self.ures, 1)
        self.ures.hide()

    # ----------------------------------------------------------------
    def gyujtemenyt_mutat(self, nev: str):
        self.gyujtemeny_szuro = nev
        self.cim.setText(nev or "Projektek")
        self.szur()

    def frissit(self, projektek=None):
        kij = self.lista.currentItem()
        kij_ut = kij.data(Qt.UserRole).mappa if kij else None
        self._projektek = projektek if projektek is not None else self.app.tarolo.projektek()
        self.lista.setUpdatesEnabled(False)
        self.lista.clear()
        for p in self._projektek:
            it = QListWidgetItem()
            it.setData(Qt.UserRole, p)
            it.setSizeHint(QSize(ProjektKartya.W, ProjektKartya.H))
            self.lista.addItem(it)
            if kij_ut and p.mappa == kij_ut:
                self.lista.setCurrentItem(it)
        self.szur()
        self.lista.setUpdatesEnabled(True)

    def szur(self):
        s = self.kereso.text().strip().lower()
        allapot = self.allapot.currentText()
        n = 0
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            p: Projekt = it.data(Qt.UserRole)
            ok = ((not s or s in p.osszegzes["kereso"])
                  and (allapot == "Minden állapot" or p.allapot == allapot)
                  and (not self.gyujtemeny_szuro
                       or p.adat.get("gyujtemeny") == self.gyujtemeny_szuro))
            it.setHidden(not ok)
            n += ok
        osszes = sum(1 for p in self._projektek if not self.gyujtemeny_szuro
                     or p.adat.get("gyujtemeny") == self.gyujtemeny_szuro)
        self.alcim.setText(f"{osszes} projekt" if n == osszes else f"{n} / {osszes} projekt")
        ures = n == 0
        self.lista.setVisible(not ures)
        self.ures.setVisible(ures)
        if self._projektek and ures:
            self.ures.szoveg.setText("Nincs a szűrésnek megfelelő projekt.")
        else:
            self.ures.szoveg.setText("Hozz létre egy új projektet, vagy alakíts át egy "
                                     "ötletet projektté.")

    def uj_projekt(self):
        d = UjProjektDialog(self, self.app.tarolo.gyujtemenyek(self.app.o_projektek._projektek), self.gyujtemeny_szuro)
        if d.exec() == QDialog.Accepted:
            p = self.app.tarolo.uj_projekt(d.nev.text(), d.gyujt.currentText(),
                                           d.allapot.currentText())
            self.app.sajat_iras()
            self.app.frissit_mind()
            self.megnyitas.emit(p)

    # --- csillagozás
    def csillag_valt(self, p: Projekt):
        try:
            p.kedvenc_beallit(not p.kedvenc)
        except OSError:
            return
        self.app.sajat_iras()
        self.frissit(sorted(self._projektek, key=lambda x: (x.kedvenc, x.adat.get("modositva", "")),
                            reverse=True))
        self.app.statusz(f"„{p.nev}” " + ("a kedvencek közé került" if p.kedvenc
                                          else "már nem kedvenc"))

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if obj is self.lista.viewport() and ev.type() in (QEvent.MouseMove,
                                                         QEvent.MouseButtonRelease):
            pos = ev.position().toPoint()
            it = self.lista.itemAt(pos)
            rajta = bool(it) and ProjektKartya.csillag_terulet(
                self.lista.visualItemRect(it)).contains(pos)
            if ev.type() == QEvent.MouseMove:
                self.lista.viewport().setCursor(Qt.PointingHandCursor if rajta else Qt.ArrowCursor)
            elif rajta and ev.button() == Qt.LeftButton:
                self.csillag_valt(it.data(Qt.UserRole))
                return True
        return super().eventFilter(obj, ev)

    def _menu(self, pos):
        it = self.lista.itemAt(pos)
        if not it:
            return
        p: Projekt = it.data(Qt.UserRole)
        m = QMenu(self)
        m.addAction(ikonok.ikon("kulso", SZOVEG2, 16), "Megnyitás", lambda: self.megnyitas.emit(p))
        m.addAction(ikonok.ikon("csillag", SZOVEG2, 16),
                    "Csillag levétele" if p.kedvenc else "Csillagozás (mindig elöl)",
                    lambda: self.csillag_valt(p))
        m.addAction(ikonok.ikon("mappa_nyit", SZOVEG2, 16), "Mappa megnyitása",
                    lambda: megnyito.mutat_mappaban(p.mappa))
        m.exec(self.lista.mapToGlobal(pos))
