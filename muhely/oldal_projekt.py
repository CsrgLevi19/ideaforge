"""Egy projekt belseje – a Jelszószéf részletnézetének stílusában."""
from __future__ import annotations

import datetime
import shutil
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
                               QGridLayout, QPushButton, QStackedWidget,
                               QHBoxLayout, QLabel, QLineEdit, QMenu,
                               QPlainTextEdit, QScrollArea, QSplitter,
                               QSizePolicy, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from . import beallitasok, ikonok, kalkulacio, megnyito, modell, webshop
from .stilus import (FORMATUM_SZIN, HALVANY, NARANCS_VIL, SZOVEG, SZOVEG2,
                     borito_kep)
from .tarolo import (ADATLAP_MEZOK, ALLAPOTOK, EREDMENYEK, KEP_KITERJ, Projekt,
                     biztonsagos_nev, egyedi_utvonal)
from .vezerlok import (ModernCombo, ModernDialog, SorMezo, SzovegMezo, fajl_ikon,
                       ido_szoveg, ikon_gomb, kerdez, mezo_cimke, szoveget_ker,
                       torles, uzen)

MODELL_KITERJ = {".stl", ".3mf"}
EREDMENY_SZIN = {"Sikeres": ("#12301f", "#4ade80"), "Részben sikerült": ("#33260c", "#fbbf24"),
                 "Sikertelen": ("#3a1515", "#f87171")}


class WebshopDialog(ModernDialog):
    """Melyik modell(ek) menjen a webshopba – mindegyik külön CSV-be."""

    def __init__(self, app, p: Projekt):
        super().__init__(app, "Webshop-export",
                         "Jelöld ki, melyik modell(eke)t exportálod. Mindegyik külön CSV-fájlba "
                         "kerül a saját adataival és képeivel, amit egyenként importálhatsz a "
                         "WooCommerce-be (Termékek → Importálás).", ok="Exportálás", szelesseg=600)
        self.app, self.p = app, p
        self.modellek = webshop.modellek(p, app.kalk)
        fej = QHBoxLayout()
        fej.addWidget(mezo_cimke("Modellek"))
        fej.addStretch()
        for felirat, ertek in (("Mind", True), ("Egyik sem", False)):
            b = QPushButton(felirat, objectName="link")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, e=ertek: [cb.setChecked(e) for cb, _m in self.jelolok])
            fej.addWidget(b)
        self.torzs.addLayout(fej)
        doboz = QWidget()
        dl = QVBoxLayout(doboz)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(4)
        self.jelolok = []
        cimkek = {"egyszeru": "", "valtozat": "", "alkatresz": "közös alkatrész · "}
        for m in self.modellek:
            ar = kalkulacio.ft(m["ar"]) if m["ar"] is not None else "nincs ár"
            cb = QCheckBox(f"{m['nev']}    ·    {cimkek[m['tipus']]}{ar}"
                           + ("" if m["kepek"] else "    ·    nincs kép"))
            cb.setChecked(True)
            cb.setMinimumHeight(30)
            cb.setCursor(Qt.PointingHandCursor)
            dl.addWidget(cb)
            self.jelolok.append((cb, m))
        dl.addStretch()
        if len(self.modellek) > 9:
            g = QScrollArea()
            g.setWidgetResizable(True)
            g.setFrameShape(QFrame.NoFrame)
            g.setWidget(doboz)
            g.setFixedHeight(300)
            self.torzs.addWidget(g)
        else:
            self.torzs.addWidget(doboz)

        self.torzs.addSpacing(8)
        self.kozzetesz = QCheckBox("Azonnal közzétéve (különben piszkozatként jön létre)")
        self.torzs.addWidget(self.kozzetesz)
        self.url = SorMezo(app.beall.get("webshop_kep_url", ""),
                           placeholderText="pl. https://webshopod.hu/wp-content/uploads/3d/")
        self.url.setMinimumHeight(40)
        self.mezo("Képek webcíme (nem kötelező)", self.url)
        megj = QLabel("Ha üresen hagyod, a képeket importálás után kézzel adod hozzá a "
                      "termékhez. A képek mindenképp bekerülnek az export mappájába.",
                      objectName="halvany", wordWrap=True)
        self.torzs.addWidget(megj)

    def valasztott(self) -> list[dict]:
        return [m for cb, m in self.jelolok if cb.isChecked()]

    def ellenoriz(self) -> bool:
        if not self.valasztott():
            uzen(self, "Nincs kijelölve modell", "Jelölj ki legalább egy modellt az exporthoz.")
            return False
        return True


class NaploDialog(ModernDialog):
    def __init__(self, parent, p: Projekt, b: dict | None = None):
        uj = b is None
        b = b or {}
        super().__init__(parent, "Nyomtatás rögzítése" if uj else "Nyomtatás szerkesztése",
                         ok="Mentés", szelesseg=520)
        self.foto: Path | None = None
        self.datum = self.mezo("Dátum", SorMezo(b.get("datum") or
                                                datetime.date.today().strftime("%Y. %m. %d.")))
        if p.osszetett:
            self.verzio = self.mezo("Mi készült?", ModernCombo())
            lehet = ([f"{r['nev']} (közös)" for r in p.alkatreszek()]
                     + [f"{v['nev']} – {p.valtozat_resz.lower()}" for v in p.valtozatok()]
                     + ["Teljes darab (összeszerelve)"])
            self.verzio.addItems(lehet)
            if b.get("verzio"):
                self.verzio.setCurrentText(b["verzio"])
        else:
            self.verzio = self.mezo("Verzió", ModernCombo())
            verziok = [v.name for v in reversed(p.verziok())]
            self.verzio.addItems(verziok or ["—"])
            alap = b.get("verzio") or p.adat.get("vegleges_verzio") or (verziok[0] if verziok else "")
            self.verzio.setCurrentText(alap)
        sor = QHBoxLayout()
        sor.setSpacing(10)
        bal, jobb, harm = QVBoxLayout(), QVBoxLayout(), QVBoxLayout()
        self.eredmeny = ModernCombo()
        self.eredmeny.addItems(EREDMENYEK)
        self.eredmeny.setCurrentText(b.get("eredmeny") or "Sikeres")
        self.darab = SorMezo(str(b.get("darab") or 1))
        self.gramm = SorMezo(str(b.get("gramm") or p.adat["adatlap"].get("gramm", "")))
        for l, c, w in ((bal, "Eredmény", self.eredmeny), (jobb, "Darab", self.darab),
                        (harm, "Anyag (g)", self.gramm)):
            l.addWidget(mezo_cimke(c))
            w.setMinimumHeight(40)
            l.addWidget(w)
            sor.addLayout(l, 2 if w is self.eredmeny else 1)
        self.torzs.addSpacing(6)
        self.torzs.addLayout(sor)
        self.megj = self.mezo("Megjegyzés (pl. mi volt a hiba)", SzovegMezo(b.get("megjegyzes", "")))
        self.megj.setFixedHeight(80)
        self.datum.setMinimumHeight(40)
        self.torzs.addSpacing(6)
        self.torzs.addWidget(mezo_cimke("Fotó a nyomatról"))
        fs = QHBoxLayout()
        fg = ikon_gomb("kep", "Fotó választása…")
        fg.clicked.connect(self._foto)
        fs.addWidget(fg)
        self.foto_cimke = QLabel(Path(b["foto"]).name if b.get("foto") else "nincs", objectName="halvany")
        fs.addWidget(self.foto_cimke, 1)
        self.torzs.addLayout(fs)

    def _foto(self):
        ut, _ = QFileDialog.getOpenFileName(self, "Fotó", "", "Képek (*.jpg *.jpeg *.png *.webp *.heic)")
        if ut:
            self.foto = Path(ut)
            self.foto_cimke.setText(self.foto.name)

    def ertek(self) -> dict:
        return {"datum": self.datum.text().strip(), "verzio": self.verzio.currentText(),
                "eredmeny": self.eredmeny.currentText(), "darab": self.darab.text().strip() or "1",
                "gramm": self.gramm.text().strip(), "megjegyzes": self.megj.toPlainText().strip()}


class NaploSor(QFrame):
    kattintas = Signal(dict)
    menu = Signal(dict, object)

    def __init__(self, b: dict, foto: Path | None):
        super().__init__(objectName="csatchip")
        self.b = b
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(44)
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 6, 10, 6)
        h.setSpacing(10)
        d = QLabel(b.get("datum", ""))
        d.setStyleSheet(f"color: {SZOVEG}; font-weight: 600; background: transparent;")
        h.addWidget(d)
        v = QLabel(b.get("verzio", ""))
        v.setStyleSheet(f"color: {HALVANY}; background: transparent;")
        h.addWidget(v)
        hat, elo = EREDMENY_SZIN.get(b.get("eredmeny"), EREDMENY_SZIN["Sikeres"])
        e = QLabel(b.get("eredmeny", ""))
        e.setStyleSheet(f"background: {hat}; color: {elo}; border-radius: 10px; padding: 2px 10px; font-size: 8.5pt; font-weight: 700;")
        h.addWidget(e)
        db = str(b.get("darab") or "1")
        info = (f"{db} db" if db not in ("", "1") else "") + (f"  {b['gramm']} g" if b.get("gramm") else "")
        if info.strip():
            i = QLabel(info.strip())
            i.setStyleSheet(f"color: {SZOVEG2}; background: transparent;")
            h.addWidget(i)
        m = QLabel()
        m.setStyleSheet(f"color: {HALVANY}; background: transparent;")
        m.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        m.setMinimumWidth(0)
        m.setText(b.get("megjegyzes", "").replace("\n", " "))
        m.setToolTip(b.get("megjegyzes", ""))
        h.addWidget(m, 1)
        if foto:
            f = QLabel()
            f.setPixmap(ikonok.pixmap("kep", "#a5b4fc", 16))
            f.setToolTip("Van fotó – jobb klikk: megnyitás")
            f.setStyleSheet("background: transparent;")
            h.addWidget(f)
        for w in self.findChildren(QLabel):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.kattintas.emit(self.b)

    def contextMenuEvent(self, e):
        self.menu.emit(self.b, e.globalPos())


def meret_szoveg(b: float) -> str:
    for e in ["B", "KB", "MB", "GB"]:
        if b < 1024:
            return f"{b:.0f} {e}" if e == "B" else f"{b:.1f} {e}"
        b /= 1024
    return f"{b:.1f} TB"


class BoritoCimke(QLabel):
    kep_valasztva = Signal(Path)

    def __init__(self, w=232, h=154):
        super().__init__()
        self.w, self.h = w, h
        self.setFixedSize(w, h)
        self.setCursor(Qt.PointingHandCursor)
        self.setAcceptDrops(True)
        self.setToolTip("Kattints, vagy húzz ide egy képet a borító cseréjéhez")

    def mouseReleaseEvent(self, e):
        # Az ablakot az egérgomb felengedése UTÁN nyitjuk meg, különben a
        # program bezárás után egy ideig „elnyelte” a kattintásokat.
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            QTimer.singleShot(0, self._tallozas)

    def _tallozas(self):
        ut, _ = QFileDialog.getOpenFileName(self.window(), "Borítókép választása", "",
                                            "Képek (*.jpg *.jpeg *.png *.webp *.bmp)")
        if ut:
            self.kep_valasztva.emit(Path(ut))

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            ut = Path(u.toLocalFile())
            if ut.suffix.lower() in KEP_KITERJ:
                self.kep_valasztva.emit(ut)
                return


class FajlFa(QTreeWidget):
    fajlok_ejtve = Signal(list, object)

    def __init__(self):
        super().__init__()
        self.setObjectName("fajlfa")
        self.setHeaderLabels(["FÁJL", "MÉRET", "MÓDOSÍTVA"])
        # a nézet saját (szögletes) háttere ne takarja el a lekerekített keretet – Macen ez látszott
        self.viewport().setAutoFillBackground(False)
        self.header().viewport().setAutoFillBackground(False)
        self.setFrameShape(QFrame.NoFrame)
        self.setColumnWidth(0, 360)
        self.setColumnWidth(1, 90)
        self.setAcceptDrops(True)
        self.setDragDropMode(QTreeWidget.DropOnly)
        self.setIconSize(QSize(16, 16))
        self.setIndentation(18)
        self.setAnimated(True)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        utak = [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]
        it = self.itemAt(e.position().toPoint())
        cel = (it.parent() or it).data(0, Qt.UserRole + 1) if it else None
        self.fajlok_ejtve.emit([u for u in utak if u.is_file()], cel)
        e.acceptProposedAction()


def kartya(cim: str) -> tuple[QFrame, QVBoxLayout]:
    f = QFrame(objectName="kartya")
    l = QVBoxLayout(f)
    l.setContentsMargins(20, 16, 20, 16)
    l.setSpacing(8)
    l.addWidget(mezo_cimke(cim))
    return f, l


class ProjektOldal(QWidget):
    vissza = Signal()

    def __init__(self, app):
        super().__init__(objectName="oldal")
        self.app = app
        self.p: Projekt | None = None
        self._piszkos = False
        self._json_ido = 0.0
        self._mento = QTimer(self, singleShot=True, interval=1000)
        self._mento.timeout.connect(self.ment)

        fo = QVBoxLayout(self)
        fo.setContentsMargins(32, 18, 32, 14)
        fo.setSpacing(16)

        felso = QHBoxLayout()
        v = ikon_gomb("vissza", "Projektek", nev="link")
        v.setIcon(ikonok.ikon("vissza", NARANCS_VIL, 16))
        v.clicked.connect(self._vissza)
        felso.addWidget(v)
        felso.addStretch()
        self.mentve = QLabel("", objectName="halvany")
        felso.addWidget(self.mentve)
        fo.addLayout(felso)

        # ---------------------------------------------------- fejléc
        fej = QHBoxLayout()
        fej.setSpacing(22)
        self.borito = BoritoCimke()
        self.borito.kep_valasztva.connect(self._borito)
        fej.addWidget(self.borito, 0, Qt.AlignTop)
        jobb = QVBoxLayout()
        jobb.setSpacing(10)
        self.nev = QLineEdit(objectName="nevmezo")
        self.nev.editingFinished.connect(self._atnevez)
        jobb.addWidget(self.nev)
        chipek = QHBoxLayout()
        chipek.setSpacing(8)
        self.allapot = ModernCombo()
        self.allapot.addItems(ALLAPOTOK)
        self.allapot.setMinimumHeight(36)
        self.allapot.currentTextChanged.connect(self._valtozott)
        chipek.addWidget(self.allapot)
        self.gyujt = ModernCombo(editable=True)
        self.gyujt.setMinimumHeight(36)
        self.gyujt.setMinimumWidth(220)
        self.gyujt.lineEdit().setPlaceholderText("Gyűjtemény…")
        self.gyujt.currentTextChanged.connect(self._valtozott)
        chipek.addWidget(self.gyujt)
        self.teszt_chip = QLabel("TESZT", objectName="chip")
        self.teszt_chip.setStyleSheet("background:#3b0764; color:#e9d5ff; border:0; border-radius: 13px; padding: 3px 12px; font-weight:700;")
        self.teszt_chip.setFixedHeight(26)
        chipek.addWidget(self.teszt_chip, 0, Qt.AlignVCenter)
        chipek.addStretch()
        jobb.addLayout(chipek)
        jobb.addStretch()
        gombok = QHBoxLayout()
        gombok.setSpacing(8)
        b = ikon_gomb("fajl_plusz", "Fájlok hozzáadása", fo=True)
        b.clicked.connect(self._fajlok_tallozas)
        gombok.addWidget(b)
        b = ikon_gomb("retegek", "Új verzió")
        b.clicked.connect(self._uj_verzio)
        gombok.addWidget(b)
        self.uj_verzio_gomb = b
        b = ikon_gomb("mappa_nyit", "Mappa")
        b.clicked.connect(lambda: self.p and megnyito.mutat_mappaban(self.p.mappa))
        gombok.addWidget(b)
        b = ikon_gomb("jegyzet", "Jegyzet (Word)")
        b.clicked.connect(self._jegyzet)
        gombok.addWidget(b)
        b = ikon_gomb("kulso", "Webshop-export")
        b.clicked.connect(self._webshop)
        gombok.addWidget(b)
        gombok.addStretch()
        jobb.addLayout(gombok)
        fej.addLayout(jobb, 1)
        fo.addLayout(fej)

        # ---------------------------------------------------- tartalom
        oszto = QSplitter(Qt.Horizontal)
        oszto.setChildrenCollapsible(False)
        oszto.setHandleWidth(12)  # ugyanannyi, mint a jobb oldali kártyák közti rés

        fk = QFrame(objectName="kartya")
        fkl = QVBoxLayout(fk)
        fkl.setContentsMargins(20, 14, 20, 16)
        fkl.setSpacing(10)
        szeg = QHBoxLayout()
        szeg.setSpacing(6)
        self.szeg_csoport = QButtonGroup(self)
        self.szeg_reszek = QPushButton("Alkatrészek és változatok", objectName="szegmens")
        self.szeg_fajlok = QPushButton("Minden fájl", objectName="szegmens")
        for i, b in enumerate((self.szeg_reszek, self.szeg_fajlok)):
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.szeg_csoport.addButton(b, i)
            szeg.addWidget(b)
        szeg.addStretch()
        fkl.addLayout(szeg)
        self.bal_stack = QStackedWidget()
        self.szeg_csoport.idClicked.connect(self.bal_stack.setCurrentIndex)
        fkl.addWidget(self.bal_stack, 1)

        from .reszek import ReszekNezet
        rg = QScrollArea()
        rg.setWidgetResizable(True)
        rg.setFrameShape(QFrame.NoFrame)
        rg.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.reszek = ReszekNezet(self)
        self.reszek.valtozott.connect(self._reszek_valtoztak)
        rg.setWidget(self.reszek)
        self.bal_stack.addWidget(rg)

        fajl_lap = QWidget(objectName="oldal")
        fl = QVBoxLayout(fajl_lap)
        fl.setContentsMargins(0, 0, 0, 0)
        self.bal_stack.addWidget(fajl_lap)
        tipp = QLabel("Dupla kattintás: megnyitás (STL/3MF → Bambu Studio, F3D → Fusion)  ·  "
                      "fájlokat ide is húzhatsz", objectName="halvany", wordWrap=True)
        tipp.setStyleSheet(f"color: {HALVANY}; font-size: 9pt; background: transparent;")
        fajl_lap.setObjectName("fajl_lap")
        fajl_lap.setStyleSheet("QWidget#fajl_lap { background: transparent; }")
        fl.setSpacing(6)
        fl.addWidget(tipp)
        self.fa = FajlFa()
        self.fa.itemDoubleClicked.connect(self._dupla)
        self.fa.currentItemChanged.connect(self._fa_kijeloles)
        self.fa.fajlok_ejtve.connect(self._ejtve)
        self.fa.setContextMenuPolicy(Qt.CustomContextMenu)
        self.fa.customContextMenuRequested.connect(self._fa_menu)
        fl.addWidget(self.fa, 1)
        oszto.addWidget(fk)

        gorgo = QScrollArea()
        gorgo.setWidgetResizable(True)
        gorgo.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        gorgo.setFrameShape(QFrame.NoFrame)
        belso = QWidget(objectName="oldal")
        bl = QVBoxLayout(belso)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(12)

        from .bambu_panel import BambuPanel
        self.bambu_panel = BambuPanel(app)
        self.bambu_panel.hide()
        self.bambu_panel.bezar.connect(self.bambu_panel.hide)
        self.bambu_panel.atvetel.connect(self._bambu_atvetel)
        bl.addWidget(self.bambu_panel)
        self.jobb_gorgo = gorgo

        lk, ll = kartya("Jegyzet  ·  szinkronban a Word-fájllal")
        self.leiras = QPlainTextEdit(objectName="adatmezo",
                                     placeholderText="Írj ide bármit a projektről…")
        self.leiras.setFixedHeight(120)
        self.leiras.textChanged.connect(self._valtozott)
        ll.addWidget(self.leiras)
        bl.addWidget(lk)

        ck, cl = kartya("Címkék")
        self.cimkek = QLineEdit(objectName="adatmezo", placeholderText="figura, ajándék, eladható…")
        self.cimkek.textEdited.connect(self._valtozott)
        cl.addWidget(self.cimkek)
        bl.addWidget(ck)

        ak, al = kartya("Nyomtatási adatlap")
        racs = QGridLayout()
        racs.setHorizontalSpacing(18)
        racs.setVerticalSpacing(4)
        self.mezok: dict[str, QLineEdit] = {}
        self.mezo_cimkek: dict[str, QLabel] = {}
        for i, (kulcs, cimke) in enumerate(ADATLAP_MEZOK):
            sor, osz = divmod(i, 2)
            c = QLabel(cimke, objectName="halvany")
            c.setStyleSheet(f"color: {HALVANY}; font-size: 8.5pt;")
            m = QLineEdit(objectName="adatmezo", placeholderText="—")
            m.textEdited.connect(self._valtozott)
            self.mezok[kulcs] = m
            self.mezo_cimkek[kulcs] = c
            racs.addWidget(c, sor * 2, osz)
            racs.addWidget(m, sor * 2 + 1, osz)
        al.addLayout(racs)
        bl.addWidget(ak)

        kk, kl = kartya("Árkalkuláció")
        self.kalk_racs = QGridLayout()
        self.kalk_racs.setHorizontalSpacing(16)
        self.kalk_racs.setVerticalSpacing(4)
        self.kalk_ertekek: dict[str, QLabel] = {}
        for i, (kulcs, cimke) in enumerate((("anyag", "Anyag"), ("aram", "Áram"),
                                             ("gep", "Gépidő"), ("egyeb", "Egyéb"),
                                             ("onkoltseg", "Önköltség"))):
            c = QLabel(cimke)
            c.setStyleSheet(f"color: {SZOVEG2 if kulcs == 'onkoltseg' else HALVANY};"
                            + ("font-weight: 700;" if kulcs == "onkoltseg" else ""))
            e = QLabel("—", alignment=Qt.AlignRight)
            e.setStyleSheet("font-weight: 700;" if kulcs == "onkoltseg" else f"color: {SZOVEG2};")
            self.kalk_racs.addWidget(c, i, 0)
            self.kalk_racs.addWidget(e, i, 1)
            self.kalk_ertekek[kulcs] = e
        kl.addLayout(self.kalk_racs)
        js = QHBoxLayout()
        jc = QLabel("Javasolt eladási ár")
        jc.setStyleSheet(f"color: {SZOVEG2};")
        js.addWidget(jc)
        js.addStretch()
        self.kalk_javasolt = QLabel("—")
        self.kalk_javasolt.setStyleSheet(f"color: {NARANCS_VIL}; font-size: 18pt; font-weight: 700;")
        js.addWidget(self.kalk_javasolt)
        kl.addSpacing(4)
        kl.addLayout(js)
        self.kalk_megj = QLabel("", objectName="halvany", wordWrap=True)
        self.kalk_megj.setStyleSheet(f"color: {HALVANY}; font-size: 8.5pt;")
        kl.addWidget(self.kalk_megj)
        kg = QHBoxLayout()
        self.kalk_gomb = ikon_gomb("pipa", "Beírás az adatlapba")
        self.kalk_gomb.clicked.connect(self._kalk_beiras)
        kg.addWidget(self.kalk_gomb)
        kb = ikon_gomb("beallitas", "Árak beállítása", nev="link")
        kb.setIcon(ikonok.ikon("beallitas", NARANCS_VIL, 14))
        kb.clicked.connect(lambda: self.app.beallitasok())
        kg.addWidget(kb)
        kg.addStretch()
        kl.addLayout(kg)
        bl.addWidget(kk)

        nk, nl = kartya("Nyomtatási napló")
        self.naplo_osszeg = QLabel("", objectName="halvany", wordWrap=True)
        self.naplo_osszeg.setStyleSheet(f"color: {SZOVEG2};")
        nl.addWidget(self.naplo_osszeg)
        self.naplo_doboz = QVBoxLayout()
        self.naplo_doboz.setSpacing(6)
        nl.addLayout(self.naplo_doboz)
        ng = ikon_gomb("plusz", "Nyomtatás rögzítése")
        ng.clicked.connect(lambda: self._naplo_szerk(None))
        ngs = QHBoxLayout()
        ngs.addWidget(ng)
        ngs.addStretch()
        nl.addLayout(ngs)
        bl.addWidget(nk)

        from .reszek import KijeloltKartya
        self.adatlap_kartya, self.kalk_kartya = ak, kk
        self.kijelolt = KijeloltKartya(self)
        bl.insertWidget(bl.indexOf(ak), self.kijelolt)
        self.kijelolt.hide()
        self.reszek.kijelolve.connect(lambda r: self.p and self.kijelolt.mutat(self.p, r))
        self.kijelolt.szerkeszt.connect(lambda r: self.reszek._szerk(r))
        for k in ("gramm", "ido"):
            self.mezok[k].textChanged.connect(self._kalk_frissit)

        self.idok = QLabel("", objectName="halvany")
        self.idok.setStyleSheet(f"color: {HALVANY}; font-size: 8.5pt; padding: 4px 2px;")
        bl.addWidget(self.idok)
        bl.addStretch()
        gorgo.setWidget(belso)
        oszto.addWidget(gorgo)
        oszto.setSizes([720, 420])
        oszto.setStretchFactor(0, 3)
        oszto.setStretchFactor(1, 2)
        fo.addWidget(oszto, 1)

    # ----------------------------------------------------------- betöltés
    def mutat(self, p: Projekt):
        self.ment()
        self.p = p
        p.jegyzet_szinkron()
        self.bal_stack.setCurrentIndex(0 if p.osszetett else 1)
        (self.szeg_reszek if p.osszetett else self.szeg_fajlok).setChecked(True)
        self.fa.clear()
        self._mezok_betoltese()
        self.frissit()

    def _mezok_betoltese(self):
        p = self.p
        w = [self.nev, self.allapot, self.gyujt, self.cimkek, self.leiras, *self.mezok.values()]
        for x in w:
            x.blockSignals(True)
        self.nev.setText(p.nev)
        self.allapot.setCurrentText(p.allapot)
        self.gyujt.clear()
        self.gyujt.addItems([""] + self.app.tarolo.gyujtemenyek(self.app.o_projektek._projektek))
        self.gyujt.setCurrentText(p.adat.get("gyujtemeny", ""))
        self.cimkek.setText(", ".join(p.adat.get("cimkek", [])))
        self.leiras.setPlainText(p.adat.get("leiras", ""))
        for k, m in self.mezok.items():
            m.setText(str(p.adat["adatlap"].get(k, "")))
        for x in w:
            x.blockSignals(False)
        self.teszt_chip.setVisible(bool(p.adat.get("teszt")))
        for m in self.mezok.values():
            m.setCursorPosition(0)   # a hosszú érték eleje látsszon
        self._osszetett_nezet()
        self.reszek.mutat(p)
        self._kalk_frissit()
        self._naplo_epit()
        self._piszkos = False
        self._json_ido = p.json_ido()
        self.mentve.setText("")
        self._idok()

    def _idok(self):
        def f(s):
            try:
                return datetime.datetime.fromisoformat(s).strftime("%Y. %m. %d. %H:%M")
            except (TypeError, ValueError):
                return "—"
        a = self.p.adat
        self.idok.setText(f"Létrehozva: {f(a.get('letrehozva'))}   ·   "
                          f"Módosítva: {f(a.get('modositva'))}")

    def frissit(self):
        p = self.p
        if not p:
            return
        if not p.mappa.exists():
            self._vissza()
            return
        if not self._piszkos:
            if p.json_ido() != self._json_ido:
                p.ujratolt()
                self._mezok_betoltese()
            if p.jegyzet_szinkron():       # a Wordben írtál bele
                self._mezok_betoltese()
        borito = p.borito()
        if not borito:  # összetett projektnél az első változat képe
            for v in p.valtozatok():
                borito = p.resz_borito(v)
                if borito:
                    break
        self.borito.setPixmap(borito_kep(p.nev, borito, self.borito.w, self.borito.h))
        self.uj_verzio_gomb.setVisible(not p.osszetett)
        self._fa_epitese()

    def _fa_epitese(self):
        p = self.p
        nyitott = {self.fa.topLevelItem(i).data(0, Qt.UserRole + 2)
                   for i in range(self.fa.topLevelItemCount())
                   if self.fa.topLevelItem(i).isExpanded()}
        elso = self.fa.topLevelItemCount() == 0
        self.fa.clear()
        vegleges = p.adat.get("vegleges_verzio", "")
        megj = p.adat.get("verzio_megjegyzesek", {})
        for nev, mappa in p.csoportok():
            fajlok = p.csoport_fajlai(mappa)
            if mappa == p.mappa and not fajlok:
                continue
            if p.osszetett and not fajlok and mappa.parent == p.mappa and nev.lower().startswith("v"):
                continue  # összetett projektnél az üres v1 csak zavarna
            felirat = nev
            if megj.get(nev):
                felirat += f"   —  {megj[nev]}"
            if nev == vegleges:
                felirat += "   ★ ezt nyomtasd"
            cs = QTreeWidgetItem([felirat, f"{len(fajlok)} fájl", ""])
            cs.setData(0, Qt.UserRole + 1, mappa)
            cs.setData(0, Qt.UserRole + 2, nev)
            ik = "csillag" if nev == vegleges else ("retegek" if mappa.parent == p.mappa
                                                     and nev.lower().startswith("v") else "mappa")
            cs.setIcon(0, ikonok.ikon(ik, NARANCS_VIL if nev == vegleges else SZOVEG2, 16))
            f = cs.font(0)
            f.setBold(True)
            cs.setFont(0, f)
            cs.setForeground(0, QBrush(QColor(NARANCS_VIL if nev == vegleges else SZOVEG)))
            cs.setForeground(1, QBrush(QColor(HALVANY)))
            self.fa.addTopLevelItem(cs)
            for fajl in fajlok:
                try:
                    st = fajl.stat()
                    meret, ido = meret_szoveg(st.st_size), ido_szoveg(st.st_mtime)
                except OSError:
                    meret, ido = "", ""
                nevsz = str(fajl.relative_to(mappa)) if mappa != p.mappa else fajl.name
                it = QTreeWidgetItem([nevsz, meret, ido])
                it.setIcon(0, fajl_ikon(fajl))
                it.setData(0, Qt.UserRole, fajl)
                it.setForeground(0, QBrush(QColor(SZOVEG2)))
                it.setForeground(1, QBrush(QColor(HALVANY)))
                it.setForeground(2, QBrush(QColor(HALVANY)))
                it.setToolTip(0, str(fajl))
                cs.addChild(it)
            cs.setExpanded(nev in nyitott or nev == vegleges or (elso and self.fa.topLevelItemCount() == 1))

    # -------------------------------------------------------------- mentés
    def _valtozott(self, *_):
        if self.p:
            self._piszkos = True
            self.mentve.setText("Mentés…")
            self._mento.start()

    def ment(self):
        p = self.p
        if not p or not self._piszkos:
            return
        p.adat["allapot"] = self.allapot.currentText()
        p.adat["gyujtemeny"] = self.gyujt.currentText().strip()
        p.adat["cimkek"] = [c.strip() for c in self.cimkek.text().split(",") if c.strip()]
        p.adat["leiras"] = self.leiras.toPlainText()
        for k, m in self.mezok.items():
            p.adat["adatlap"][k] = m.text()
        word_nyitva = False
        try:
            p.jegyzet_irasa()
        except OSError:
            word_nyitva = True
        try:
            p.ment()
        except OSError as e:
            self.mentve.setText("Mentés sikertelen!")
            uzen(self, "Nem sikerült menteni", str(e))
            return
        self._piszkos = False
        self._json_ido = p.json_ido()
        self.mentve.setText("✓ Mentve  (a Word-jegyzet nyitva van, bezárás után frissül)"
                            if word_nyitva else "✓ Mentve")
        self._idok()
        self.app.sajat_iras()

    def _atnevez(self):
        p = self.p
        uj = self.nev.text().strip()
        if not p or not uj or uj == p.nev:
            return
        self._piszkos = True
        self.ment()
        try:
            p.atnevez(uj)
        except OSError as e:
            uzen(self, "Átnevezés", "A mappát most nem lehet átnevezni (lehet, hogy egy "
                 f"fájl nyitva van egy másik programban).\n\n{e}")
            p.ment()
        self._json_ido = p.json_ido()
        self.app.sajat_iras()
        self.app.frissit_mind()

    def _vissza(self):
        self.ment()
        self.vissza.emit()

    # ----------------------------------------------------------- műveletek
    def _webshop(self):
        if not self.p:
            return
        if self._piszkos:
            self.ment()
        d = WebshopDialog(self.app, self.p)
        if d.exec() != QDialog.Accepted:
            return
        self.app.beall["webshop_kep_url"] = d.url.text().strip()
        try:
            beallitasok.ment(self.app.beall)
        except OSError:
            pass
        cel = egyedi_utvonal(self.app.tarolo.fo / "_Webshop_export" /
                             f"{biztonsagos_nev(self.p.nev)} {datetime.date.today():%Y-%m-%d}")
        try:
            csvk = webshop.exportal(self.p, d.valasztott(), cel, d.url.text(),
                                    d.kozzetesz.isChecked())
        except OSError as e:
            uzen(self, "Nem sikerült exportálni", str(e))
            return
        self.app.sajat_iras()
        self.app.statusz(f"{len(csvk)} termék exportálva: {cel.name}")
        megnyito.mutat_mappaban(cel)

    def _borito(self, kep: Path):
        try:
            self.p.borito_beallitasa(kep)
        except OSError as e:
            uzen(self, "Hiba", str(e))
        self.app.sajat_iras()
        self.app.frissit_mind()

    def _fajlok_tallozas(self):
        utak, _ = QFileDialog.getOpenFileNames(
            self, "Fájlok hozzáadása", "",
            "3D fájlok (*.stl *.3mf *.f3d *.step *.stp *.obj *.gcode);;Minden fájl (*)")
        if utak:
            self._ejtve([Path(u) for u in utak], self._kijelolt_csoport())

    def _kijelolt_csoport(self):
        it = self.fa.currentItem()
        return (it.parent() or it).data(0, Qt.UserRole + 1) if it else None

    def _ejtve(self, utak: list, cel):
        if not utak:
            return
        try:
            uj = self.p.fajlok_hozzaadasa(utak, cel)
        except OSError as e:
            uzen(self, "Másolás sikertelen", str(e))
            return
        self.app.statusz(f"{len(uj)} fájl bemásolva ide: {(cel or uj[0].parent).name}")
        for f in uj:
            if f.suffix.lower() == ".3mf":
                self._harommf(f, csak_ures=True, csendes=True)
        modellek = [f for f in uj if f.suffix.lower() in MODELL_KITERJ]
        # Fusionből mentett színes 3MF (nincs benne Bambu-beállítás) = webshop-kép →
        # mindig ebből legyen a borító, ugyanúgy, mint a változatoknál.
        from . import bambu
        szines = [f for f in uj if f.suffix.lower() == ".3mf"
                  and not bambu.beallitasok(f).get("bambu")]
        if szines:
            self._borito_modellbol(szines[0], csendes=True)
        elif modellek and not self.p.borito():
            self._borito_modellbol(modellek[0], csendes=True)
        self.app.sajat_iras()
        self.app.frissit_mind()

    def _uj_verzio(self):
        v = self.p.uj_verzio()
        self.app.statusz(f"Új verzió létrehozva: {v.name}")
        self.app.sajat_iras()
        self.app.frissit_mind()

    def _jegyzet(self):
        self._mento.stop()
        self.ment()
        try:
            megnyito.rendszerrel(self.p.jegyzet_ut())
        except OSError as e:
            uzen(self, "Hiba", str(e))

    def _dupla(self, it, _col):
        fajl = it.data(0, Qt.UserRole)
        if fajl:
            self.app.megnyit(fajl)

    def _fa_menu(self, pos):
        it = self.fa.itemAt(pos)
        if not it:
            return
        m = QMenu(self)
        fajl: Path | None = it.data(0, Qt.UserRole)
        I = lambda n: ikonok.ikon(n, SZOVEG2, 16)  # noqa: E731
        if fajl:
            kit = fajl.suffix.lower()
            if kit in megnyito.BAMBU_KITERJ:
                m.addAction(I("nyomtato"), "Megnyitás Bambu Studióban", lambda: self.app.megnyit(fajl))
            elif kit == ".f3d":
                m.addAction(I("kocka"), "Importálás Fusion 360-ba", lambda: self.app.megnyit(fajl))
            else:
                m.addAction(I("kulso"), "Megnyitás", lambda: self.app.megnyit(fajl))
            m.addAction(I("mappa_nyit"), "Megjelenítés a mappában", lambda: megnyito.mutat_mappaban(fajl))
            if kit in KEP_KITERJ:
                m.addAction(I("kep"), "Legyen ez a borítókép", lambda: self._borito(fajl))
            if kit == ".3mf":
                m.addAction(I("retegek"), "Adatok beolvasása (idő, gramm, anyag)",
                            lambda: self._harommf(fajl, csak_ures=False, csendes=False))
            if kit in MODELL_KITERJ:
                m.addAction(I("kep"), "Borítókép készítése ebből a modellből",
                            lambda: self._borito_modellbol(fajl, csendes=False))
            m.addSeparator()
            m.addAction(ikonok.ikon("kuka", "#f87171", 16), "Fájl törlése…",
                        lambda: self._fajl_torles(fajl))
        else:
            mappa: Path = it.data(0, Qt.UserRole + 1)
            nev = mappa.name
            if mappa != self.p.mappa:
                m.addAction(I("csillag"), "Legyen ez a végleges verzió", lambda: self._vegleges(nev))
                m.addAction(I("jegyzet"), "Megjegyzés a verzióhoz…", lambda: self._verzio_megj(nev))
            m.addAction(I("fajl_plusz"), "Fájlok hozzáadása ide…", self._fajlok_tallozas)
            m.addAction(I("mappa_nyit"), "Mappa megnyitása", lambda: megnyito.mutat_mappaban(mappa))
            if mappa != self.p.mappa:
                m.addSeparator()
                m.addAction(ikonok.ikon("kuka", "#f87171", 16), f"{nev} törlése…",
                            lambda: self._verzio_torles(mappa))
        m.exec(self.fa.viewport().mapToGlobal(pos))

    # ------------------------------------------------------- 3MF / borító
    def _fa_kijeloles(self, cur, _elozo=None):
        fajl = cur.data(0, Qt.UserRole) if cur else None
        if fajl and Path(fajl).suffix.lower() == ".3mf":
            self.bambu_panel.mutat(Path(fajl))
            if self.bambu_panel.gomb:
                # összetett projektnél az átvétel az alkatrész/változat saját adatlapjába való
                self.bambu_panel.gomb.setVisible(not self.p.osszetett)
                self.bambu_panel.egyezes({k: self.mezok[k].text() for k in ("ido", "gramm", "anyag")})
            self.bambu_panel.show()
            self.jobb_gorgo.verticalScrollBar().setValue(0)
        else:
            self.bambu_panel.hide()

    def _bambu_ertekek(self, a: dict) -> dict:
        e = {}
        if not self.p.osszetett:
            if a.get("ido_perc"):
                e["ido"] = kalkulacio.ido_formazas(a["ido_perc"])
            if a.get("gramm"):
                e["gramm"] = modell.gramm_szoveg(a["gramm"])
        for k in ("anyag", "reteg", "kitoltes", "nyomtato"):
            if a.get(k):
                e[k] = a[k]
        return e

    def _bambu_atvetel(self, a: dict):
        e = self._bambu_ertekek(a)
        felul = [k for k, v in e.items() if self.mezok[k].text().strip() and self.mezok[k].text().strip() != v]
        if felul and not kerdez(self, "Adatok átvétele",
                                "Ezek a mezők már ki vannak töltve, felülírjam őket a fájl adataival?\n\n"
                                + "\n".join(f"{self.mezo_cimkek[k].text()}: {self.mezok[k].text()} → {e[k]}"
                                             for k in felul), igen="Felülírás"):
            return
        for k, v in e.items():
            self.mezok[k].setText(v)
        if e:
            self._valtozott()
            self.app.statusz("Az adatlap kitöltve a fájl adataiból")

    def _harommf(self, fajl: Path, csak_ures: bool, csendes: bool):
        from . import bambu
        try:
            a = bambu.beallitasok(fajl)
        except Exception as e:  # noqa: BLE001
            if not csendes:
                uzen(self, "Nem sikerült beolvasni", str(e))
            return
        p = self.p
        if not csak_ures:
            self._bambu_atvetel(a)
        else:
            kitoltott = []
            for k, v in self._bambu_ertekek(a).items():
                if not self.mezok[k].text().strip():
                    self.mezok[k].setText(v)
                    kitoltott.append(self.mezo_cimkek[k].text())
            if kitoltott:
                self._valtozott()
                self.app.statusz(f"{fajl.name}: kitöltve – " + ", ".join(kitoltott))
        if a.get("kep") and not p.borito():
            try:
                p.borito_bajtokbol(a["kep"], ".png")
                self.app.sajat_iras()
                self.frissit()
            except OSError:
                pass

    def _borito_modellbol(self, fajl: Path, csendes: bool):
        if not csendes and self.p.borito() and not kerdez(
                self, "Borítókép", "Lecseréljem a jelenlegi borítóképet a modellből rajzoltra?",
                igen="Csere"):
            return
        p = self.p
        self.app.statusz(f"Borítókép készül: {fajl.name} …")

        def kesz(kep, hiba):
            if hiba or kep is None:
                if not csendes:
                    uzen(self, "Nem sikerült a borítókép", hiba or "")
                return
            try:
                p.borito_kepbol(kep)
            except OSError as e:
                if not csendes:
                    uzen(self, "Nem sikerült menteni", str(e))
                return
            self.app.statusz(f"Borítókép elkészült: {fajl.name}")
            self.app.sajat_iras()
            self.app.frissit_mind()
        modell.elonezet_hatterben(fajl, kesz)

    # --------------------------------------------------------- kalkuláció
    def _osszetett_nezet(self):
        """Összetett projektnél a jobb oldalon a kijelölt alkatrész/változat adatlapja látszik."""
        osszetett = bool(self.p and self.p.osszetett)
        self.adatlap_kartya.setVisible(not osszetett)
        self.kalk_kartya.setVisible(not osszetett)
        self.kijelolt.setVisible(osszetett)

    def _reszek_valtoztak(self):
        self._mezok_betoltese()
        self._json_ido = self.p.json_ido()
        self._kalk_frissit()
        self._naplo_epit()
        self.app.frissit_mind()
        self.frissit()

    def _kalk_frissit(self, *_):
        k = self.app.kalk
        if self.p and self.p.osszetett:
            self._kalk_osszetett(k)
            return
        self.kalk_gomb.show()
        r = kalkulacio.szamol(self.mezok["gramm"].text(), self.mezok["ido"].text(), k)
        self.kalk_gomb.setEnabled(bool(r))
        if not r:
            for e in self.kalk_ertekek.values():
                e.setText("—")
            self.kalk_javasolt.setText("—")
            self.kalk_megj.setText("Add meg a felhasznált anyagot (g) és a nyomtatási időt – "
                                   "vagy húzz be egy szeletelt Bambu 3MF-et.")
            return
        for kulcs, e in self.kalk_ertekek.items():
            e.setText(kalkulacio.ft(r[kulcs]))
        self.kalk_javasolt.setText(kalkulacio.ft(r["javasolt"]))
        hiany = [n for n, h in (("nyomtatási idő", r["hianyzik_ido"]), ("anyag (g)", r["hianyzik_gramm"])) if h]
        self.kalk_megj.setText(
            (f"Hiányzik: {', '.join(hiany)}.  " if hiany else "")
            + f"Haszonkulcs {k['haszon_szazalek']:g}%, filament {k['filament_ft_kg']:g} Ft/kg, "
              f"{k['watt']:g} W, {k['aram_ft_kwh']:g} Ft/kWh.")
        self._kalk = r

    def _kalk_osszetett(self, k):
        p = self.p
        kg, kp = p.kozos_osszeg()
        r = kalkulacio.szamol_szam(kg, kp, k)
        for kulcs, e in self.kalk_ertekek.items():
            e.setText(kalkulacio.ft(r[kulcs]))
        arak = []
        for v in p.valtozatok():
            g, pp = p._g_p(v)
            if g or pp:
                arak.append(kalkulacio.szamol_szam(g, pp, k)["javasolt"])
        if arak:
            lo, hi = min(arak), max(arak)
            self.kalk_javasolt.setText(kalkulacio.ft(lo) if lo == hi else
                                       f"{kalkulacio.ft(lo)} – {kalkulacio.ft(hi)}")
        else:
            self.kalk_javasolt.setText("—")
        self.kalk_megj.setText(
            f"A fenti sorok a közös alkatrészek önköltsége ({kalkulacio.ido_formazas(kp)} · "
            f"{modell.gramm_szoveg(kg)} g). A javasolt ár a változatoké (közös + saját "
            f"{p.valtozat_resz.lower()}); a pontos árat az egyes változatoknál látod.")
        self.kalk_gomb.hide()

    def _kalk_beiras(self):
        r = getattr(self, "_kalk", None)
        if not r:
            return
        self.mezok["koltseg"].setText(f"{round(r['onkoltseg']):,}".replace(",", " "))
        self.mezok["ar"].setText(f"{round(r['javasolt']):,}".replace(",", " "))
        self._valtozott()
        self.app.statusz("Önköltség és eladási ár beírva az adatlapba")

    # ---------------------------------------------------------------- napló
    def _naplo_epit(self):
        while self.naplo_doboz.count():
            w = self.naplo_doboz.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        p = self.p
        n = p.naplo()
        o = p.naplo_osszesites()
        if not n:
            self.naplo_osszeg.setText("Még nincs rögzített nyomtatás.")
        else:
            self.naplo_osszeg.setText(
                f"{o['darab']} db nyomtatva  ·  {o['sikeres']} sikeres  ·  selejt "
                f"{o['selejt']:.0f}%  ·  összesen {modell.gramm_szoveg(o['gramm'])} g")
        for b in n[:30]:
            foto = p.mappa / b["foto"] if b.get("foto") else None
            s = NaploSor(b, foto if foto and foto.exists() else None)
            s.kattintas.connect(self._naplo_szerk)
            s.menu.connect(self._naplo_menu)
            self.naplo_doboz.addWidget(s)

    def _naplo_szerk(self, b):
        d = NaploDialog(self, self.p, b)
        if d.exec() != QDialog.Accepted:
            return
        uj = d.ertek()
        if b:
            uj["id"] = b["id"]
            if b.get("foto"):
                uj["foto"] = b["foto"]
        try:
            self.p.naplo_ment(uj, d.foto)
        except OSError as e:
            uzen(self, "Nem sikerült menteni", str(e))
            return
        self._json_ido = self.p.json_ido()
        self.app.sajat_iras()
        self._naplo_epit()
        self.app.statusz("Nyomtatás rögzítve")

    def _naplo_menu(self, b, pos):
        m = QMenu(self)
        I = lambda n: ikonok.ikon(n, SZOVEG2, 16)  # noqa: E731
        m.addAction(I("jegyzet"), "Szerkesztés…", lambda: self._naplo_szerk(b))
        if b.get("foto") and (self.p.mappa / b["foto"]).exists():
            m.addAction(I("kep"), "Fotó megnyitása", lambda: self.app.megnyit(self.p.mappa / b["foto"]))
            m.addAction(I("kep"), "Fotó legyen a borítókép",
                        lambda: self._borito(self.p.mappa / b["foto"]))
        m.addSeparator()
        m.addAction(ikonok.ikon("kuka", "#f87171", 16), "Bejegyzés törlése…", lambda: self._naplo_torles(b))
        m.exec(pos)

    def _naplo_torles(self, b):
        if kerdez(self, "Bejegyzés törlése", f"Törlöm a {b.get('datum', '')} nyomtatás bejegyzését?",
                  igen="Törlés", veszely=True):
            self.p.naplo_torol(b["id"])
            self._json_ido = self.p.json_ido()
            self.app.sajat_iras()
            self._naplo_epit()

    def _verzio_torles(self, mappa: Path):
        n = len(self.p.csoport_fajlai(mappa))
        if not kerdez(self, f"{mappa.name} törlése",
                      (f"A(z) {mappa.name} mappa és benne {n} fájl a Lomtárba kerül. "
                       "Onnan szükség esetén visszaállíthatod." if n else
                       f"A(z) {mappa.name} üres, a Lomtárba kerül."),
                      igen="Törlés", veszely=True):
            return
        if not torles(self, mappa):
            return
        self.p.verzio_torolve(mappa.name)
        self._json_ido = self.p.json_ido()
        self.app.statusz(f"{mappa.name} a Lomtárba került")
        self.app.sajat_iras()
        self.app.frissit_mind()

    def _fajl_torles(self, fajl: Path):
        if not kerdez(self, "Fájl törlése",
                      f"A(z) {fajl.name} a Lomtárba kerül. Onnan szükség esetén "
                      "visszaállíthatod.", igen="Törlés", veszely=True):
            return
        if not torles(self, fajl):
            return
        self.app.statusz(f"{fajl.name} a Lomtárba került")
        self.app.sajat_iras()
        self.app.frissit_mind()

    def _vegleges(self, nev: str):
        self.p.adat["vegleges_verzio"] = nev
        self._piszkos = True
        self.ment()
        self._fa_epitese()

    def _verzio_megj(self, nev: str):
        regi = self.p.adat.setdefault("verzio_megjegyzesek", {}).get(nev, "")
        szoveg, ok = szoveget_ker(self, "Megjegyzés a verzióhoz", nev, regi)
        if ok:
            self.p.adat["verzio_megjegyzesek"][nev] = szoveg
            self._piszkos = True
            self.ment()
            self._fa_epitese()


__all__ = ["ProjektOldal", "kerdez"]
