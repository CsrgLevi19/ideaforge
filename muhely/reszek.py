"""
Összetett projektek: KÖZÖS ALKATRÉSZEK (pl. hátlap, mutatók) + VÁLTOZATOK
(pl. 20-féle előlap). Minden résznek saját adatai, fájljai; a változatoknak
saját borítójuk és áruk is van. A változat ára = közös alkatrészek + saját rész.
"""
from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QSizePolicy, QStyle,
                               QStyledItemDelegate, QVBoxLayout, QWidget)

from . import bambu, ikonok, kalkulacio, megnyito, modell
from .oldal_otletek import FolyoElrendezes
from .stilus import (BETU, HALVANY, KARTYA, KARTYA2, KARTYA_HOVER, KERET, NARANCS,
                     NARANCS_VIL, SZOVEG, SZOVEG2, borito_kep, helyettesito,
                     kep_betoltese, kitolt, pirula, sotet_cimsor)
from .tarolo import KEP_KITERJ, Projekt
from .vezerlok import (CsatChip, SorMezo, ikon_gomb, kerdez, mezo_cimke,
                       szoveget_ker, torles, uzen)

MODELL = {".stl", ".3mf"}


def _resz_szoveg(r: dict) -> str:
    l = r.get("adatlap", {})
    darabok = [x for x in (l.get("ido"), (f"{l['gramm']} g" if l.get("gramm") else ""),
                           l.get("anyag")) if x]
    return "  ·  ".join(darabok) or "nincs még adat"


# ===================================================================== ablak
class BoritoValaszto(QLabel):
    valasztva = Signal(Path)
    forgat = Signal(int)

    def __init__(self, w=240, h=160):
        super().__init__()
        self.w, self.h = w, h
        self.setFixedSize(w, h)
        self.setCursor(Qt.PointingHandCursor)
        self.setAcceptDrops(True)
        self.setToolTip("Kattints, vagy húzz ide egy képet")
        self.gombok = []
        for i, (jel, fok, sugo) in enumerate((("forgat_bal", -90, "Forgatás balra 90°"),
                                               ("forgat_jobb", 90, "Forgatás jobbra 90°"))):
            b = QPushButton(self)
            b.setIcon(ikonok.ikon(jel, "#ffffff", 16))
            b.setFixedSize(30, 30)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(sugo)
            b.setStyleSheet("QPushButton { background: rgba(0,0,0,150); color: white; border: none;"
                            f" border-radius: 15px; font-size: {13 * BETU:.0f}pt; font-weight: 700; }}"
                            f" QPushButton:hover {{ background: {NARANCS}; }}")
            b.move(w - 70 + i * 34, h - 38)
            b.clicked.connect(lambda _=False, f=fok: self.forgat.emit(f))
            b.hide()
            self.gombok.append(b)

    def gombok_lathatok(self, be: bool):
        for b in self.gombok:
            b.setVisible(be)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            QTimer.singleShot(0, self._tallozas)

    def _tallozas(self):
        ut, _ = QFileDialog.getOpenFileName(self.window(), "Borítókép", "",
                                            "Képek (*.jpg *.jpeg *.png *.webp *.bmp)")
        if ut:
            self.valasztva.emit(Path(ut))

    def dragEnterEvent(self, e):
        # csak képet fogad; minden más (pl. 3MF) a szokásos fájlok közé megy
        if e.mimeData().hasUrls() and any(Path(u.toLocalFile()).suffix.lower() in KEP_KITERJ
                                          for u in e.mimeData().urls()):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if Path(u.toLocalFile()).suffix.lower() in KEP_KITERJ:
                self.valasztva.emit(Path(u.toLocalFile()))
                return


def szines_e(f: Path) -> bool:
    """Fusionből mentett színes 3MF (webshop-kép): nincs benne Bambu-beállítás."""
    return f.suffix.lower() == ".3mf" and not bambu.beallitasok(f).get("bambu")


class SzinesMezo(QFrame):
    """A borító alatti mező: ide kell húzni a Fusionből mentett színes 3MF-et.
    Ebből készül a borító; ami máshova kerül, az a Bambu nyomtatási fájl."""
    ejtve = Signal(Path)
    torol = Signal(Path)
    megnyit = Signal(Path)
    fordit = Signal(Path)

    def __init__(self, w=240):
        super().__init__()
        self.setFixedSize(w, 58)
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.fajl: Path | None = None
        self._huzas = False
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 0, 6, 0)
        h.setSpacing(8)
        self.ik = QLabel()
        self.ik.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(self.ik)
        self.szoveg = QLabel()
        self.szoveg.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(self.szoveg, 1)
        self.x = QPushButton(objectName="ikongomb")
        self.x.setIcon(ikonok.ikon("x", HALVANY, 14))
        self.x.setFixedSize(28, 28)
        self.x.setCursor(Qt.PointingHandCursor)
        self.x.clicked.connect(lambda: self.fajl and self.torol.emit(self.fajl))
        h.addWidget(self.x)
        self.beallit(None)

    def beallit(self, f: Path | None):
        self.fajl = f
        self.x.setVisible(f is not None)
        if f:
            self.ik.setPixmap(ikonok.pixmap("kocka", NARANCS_VIL, 18))
            fm = self.szoveg.fontMetrics()
            self.szoveg.setText(fm.elidedText(f.name, Qt.ElideMiddle, self.width() - 84))
            self.szoveg.setStyleSheet(f"color: {SZOVEG2}; background: transparent;")
            self.setToolTip(f"Színes modell (borítókép): {f.name}\nKattintás: megnyitás")
        else:
            self.ik.setPixmap(ikonok.pixmap("kocka", HALVANY, 18))
            self.szoveg.setText("Színes 3MF – húzd ide\nneve: pl. golf4_szines.3mf")
            self.szoveg.setStyleSheet(f"color: {HALVANY}; background: transparent; "
                                      f"font-size: {9 * BETU:.1f}pt;")
            self.setToolTip("Ide a Fusionből színesen mentett 3MF-et húzd: ebből lesz a borítókép.")
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        ut = QPainterPath()
        ut.addRoundedRect(r, 10, 10)
        p.fillPath(ut, QColor(KARTYA2))
        if self.fajl and not self._huzas:
            p.setPen(QPen(QColor(KERET), 1.2))
        else:
            p.setPen(QPen(QColor(NARANCS if self._huzas else HALVANY), 1.3, Qt.DashLine))
        p.drawPath(ut)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.fajl and self.rect().contains(e.position().toPoint()):
            self.megnyit.emit(self.fajl)

    def contextMenuEvent(self, e):
        if not self.fajl:
            return
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction(ikonok.ikon("kep", SZOVEG2, 16), "Borító újrarajzolása ebből",
                    lambda: self.ejtve.emit(self.fajl))
        m.addAction(ikonok.ikon("vissza", SZOVEG2, 16), "Borító a modell másik oldaláról",
                    lambda: self.fordit.emit(self.fajl))
        m.addAction(ikonok.ikon("x", SZOVEG2, 16), "Eltávolítás", lambda: self.torol.emit(self.fajl))
        m.exec(e.globalPos())

    def _harommf(self, e) -> list[Path]:
        if not e.mimeData().hasUrls():
            return []
        return [Path(u.toLocalFile()) for u in e.mimeData().urls()
                if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() == ".3mf"]

    def dragEnterEvent(self, e):
        if self._harommf(e):
            e.acceptProposedAction()
            self._huzas = True
            self.update()
        else:
            e.ignore()  # nem 3MF → a szokásos fájlok közé kerül

    def dragLeaveEvent(self, e):
        self._huzas = False
        self.update()

    def dropEvent(self, e):
        self._huzas = False
        self.update()
        f = self._harommf(e)
        if f:
            e.acceptProposedAction()
            self.ejtve.emit(f[0])


class ReszDialog(QDialog):
    """Közös alkatrész vagy változat szerkesztése."""
    TOROLVE = 10

    def __init__(self, app, p: Projekt, r: dict):
        super().__init__(app)
        self.app, self.p, self.r = app, p, r
        self.valtozat = p.resz_tipus(r) == "valtozat"
        self.setWindowTitle(r.get("nev", ""))
        self.setMinimumSize(1180, 640)
        self.setAcceptDrops(True)
        kulso = QHBoxLayout(self)
        kulso.setContentsMargins(28, 22, 20, 20)
        kulso.setSpacing(20)
        bal = QWidget()
        l = QVBoxLayout(bal)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(8)
        kulso.addWidget(bal, 1)

        from PySide6.QtWidgets import QScrollArea
        from .bambu_panel import BambuPanel
        from .vezerlok import ModernCombo
        jobb_d = QWidget()
        jl = QVBoxLayout(jobb_d)
        jl.setContentsMargins(0, 0, 0, 0)
        jl.setSpacing(8)
        self.harommf_valaszto = ModernCombo()
        self.harommf_valaszto.currentIndexChanged.connect(self._panel_frissit)
        jl.addWidget(self.harommf_valaszto)
        self.panel = BambuPanel(app, bezarhato=False)
        self.panel.atvetel.connect(self._atvetel)
        jl.addWidget(self.panel)
        self.panel_ures = QLabel("Ha behúzol egy Bambu Studióból mentett 3MF-et, itt látod az összes "
                                 "nyomtatási beállítását és azt, mit módosítottál a gyári profilhoz képest.",
                                 wordWrap=True)
        self.panel_ures.setStyleSheet(f"color: {HALVANY}; padding: 8px;")
        jl.addWidget(self.panel_ures)
        jl.addStretch()
        gorgo = QScrollArea()
        gorgo.setWidgetResizable(True)
        gorgo.setFrameShape(QFrame.NoFrame)
        gorgo.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        gorgo.setWidget(jobb_d)
        gorgo.setFixedWidth(400)
        kulso.addWidget(gorgo)

        tipus = QLabel((f"VÁLTOZAT  ·  saját rész: {p.valtozat_resz}" if self.valtozat
                        else "KÖZÖS ALKATRÉSZ  ·  minden változathoz kell"), objectName="mezocimke")
        l.addWidget(tipus)

        fej = QHBoxLayout()
        fej.setSpacing(20)
        bal_oszlop = QVBoxLayout()
        bal_oszlop.setSpacing(8)
        self.borito = BoritoValaszto()
        self.borito.valasztva.connect(self._borito_kepbol)
        self.borito.forgat.connect(self._forgat)
        bal_oszlop.addWidget(self.borito)
        self.szines = SzinesMezo(self.borito.w)
        self.szines.ejtve.connect(self._szines_be)
        self.szines.torol.connect(self._szines_torol)
        self.szines.megnyit.connect(self.app.megnyit)
        self.szines.fordit.connect(self._masik_oldal)
        bal_oszlop.addWidget(self.szines)
        bal_oszlop.addStretch()
        fej.addLayout(bal_oszlop)
        jobb = QVBoxLayout()
        jobb.setSpacing(6)
        lap = r.get("adatlap", {})
        self.nev = SorMezo(r.get("nev", ""), objectName="nevmezo")
        jobb.addWidget(self.nev)
        sor = QGridLayout()
        sor.setHorizontalSpacing(10)
        sor.setVerticalSpacing(4)
        self.ido = SorMezo(lap.get("ido", ""), placeholderText="pl. 3 ó 20 p")
        self.gramm = SorMezo(lap.get("gramm", ""), placeholderText="pl. 50")
        self.anyag = SorMezo(lap.get("anyag", ""), placeholderText="pl. PLA fehér")
        mezok = [("Nyomtatási idő", self.ido), ("Anyag (g)", self.gramm), ("Anyag", self.anyag)]
        self.ar = SorMezo(lap.get("ar", ""), placeholderText="pl. 9 900")
        mezok.append(("Eladási ár (Ft)" if self.valtozat else "Ár, ha külön veszik (Ft)", self.ar))
        for i, (c, w) in enumerate(mezok):
            w.setMinimumHeight(38)
            sor.addWidget(mezo_cimke(c), (i // 2) * 2, i % 2)
            sor.addWidget(w, (i // 2) * 2 + 1, i % 2)
            if w is not self.anyag and w is not self.ar:
                w.textChanged.connect(self._kalk)
            if w is not self.ar:
                w.textChanged.connect(lambda *_: hasattr(self, "panel") and self._egyezes())
        jobb.addLayout(sor)
        self.kalk = QLabel("", wordWrap=True)
        self.kalk.setStyleSheet(f"color: {SZOVEG2}; font-size: 9pt; padding-top: 4px;")
        jobb.addWidget(self.kalk)
        jb = ikon_gomb("pipa", "Javasolt ár beírása", nev="link")
        jb.setIcon(ikonok.ikon("pipa", NARANCS_VIL, 14))
        jb.clicked.connect(self._javasolt_be)
        jobb.addWidget(jb, 0, Qt.AlignLeft)
        fej.addLayout(jobb, 1)
        l.addLayout(fej)

        l.addSpacing(8)
        fs = QHBoxLayout()
        fs.addWidget(mezo_cimke("Fájlok"))
        fs.addStretch()
        fs.addWidget(QLabel("Ide a Bambuból mentett 3MF  ·  a színes 3MF a borító alá",
                            objectName="halvany"))
        l.addLayout(fs)
        self.racs_doboz = QWidget()
        self.racs_doboz.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.racs = FolyoElrendezes(self.racs_doboz, tav=8)
        l.addWidget(self.racs_doboz)
        fg = QHBoxLayout()
        b = ikon_gomb("fajl_plusz", "Fájlok hozzáadása")
        b.setFixedHeight(40)
        b.clicked.connect(self._tallozas)
        fg.addWidget(b)
        fg.addStretch()
        l.addLayout(fg)

        l.addStretch(1)
        l.addSpacing(12)
        g = QHBoxLayout()
        t = ikon_gomb("kuka", "Törlés", nev="veszely")
        t.setIcon(ikonok.ikon("kuka", "#f87171", 16))
        t.clicked.connect(self._torles)
        g.addWidget(t)
        g.addStretch()
        m = QPushButton("Mégse")
        m.setMinimumHeight(38)
        m.clicked.connect(self.reject)
        g.addWidget(m)
        ok = ikon_gomb("pipa", "Mentés", fo=True)
        ok.clicked.connect(self._ment)
        g.addWidget(ok)
        l.addLayout(g)

        self._racs_epit()
        self._borito_frissit()
        self._kalk()
        self._harommf_lista()

    # ------------------------------------------------- színes modell mező
    # Csak AZ a fájl a színes modell, amit a borító alatti mezőbe húztak
    # (self.r["szines_modell"]). Máshova húzott 3MF mindig sima nyomtatási fájl.
    def _resz_ment(self, **kv):
        self.r.update(kv)
        try:
            self.r = self.p.resz_ment(dict(self.r))
        except OSError:
            pass

    def _szines_fajl(self) -> Path | None:
        if "szines_modell" not in self.r:  # régi változat: a „szines” nevű 3MF
            regi = [f for f in self.p.resz_fajlok(self.r)
                    if szines_e(f) and modell._szines_nev(f)]
            self._resz_ment(szines_modell=regi[0].name if regi else "")
        nev = self.r.get("szines_modell") or ""
        f = self.p.resz_mappa(self.r) / nev if nev else None
        return f if f and f.is_file() else None

    def _szines_frissit(self):
        self.szines.beallit(self._szines_fajl())

    def _szines_be(self, f: Path):
        from .tarolo import masol
        if bambu.beallitasok(f).get("bambu"):
            uzen(self, "Ez Bambu-fájl", "Ebben a 3MF-ben nyomtatási beállítások vannak, ezért a "
                 "nyomtatási fájlok közé tettem. A borító alatti mezőbe a Fusionből színesen "
                 "mentett 3MF-et húzd.")
            self._hozzaad([f])
            return
        regi = self._szines_fajl()
        if regi and regi != f:
            if not megnyito.lomtarba(regi):
                regi.unlink(missing_ok=True)
        try:
            helyben = self._mappa() / f.name  # már bent van a fájlok között → azt használjuk
            uj = helyben if helyben.is_file() else masol(f, self._mappa())
        except OSError as e:
            uzen(self, "Másolás sikertelen", str(e))
            return
        self._resz_ment(szines_modell=uj.name, borito_forgatas=0, borito_masik=False)
        self._borito_modellbol(uj)
        self.app.sajat_iras()
        self._racs_epit()

    def _szines_torol(self, f: Path):
        # X: a fájl a Lomtárba, a mező üres lesz, és a belőle készült borító is eltűnik
        from .tarolo import BORITO_NEVEK
        if f.exists() and not megnyito.lomtarba(f):
            f.unlink(missing_ok=True)
        m = self.p.resz_mappa(self.r)
        for n in BORITO_NEVEK:
            (m / n).unlink(missing_ok=True)
        self._resz_ment(szines_modell="", borito_forgatas=0, borito_masik=False)
        self.app.sajat_iras()
        self._borito_frissit()
        QTimer.singleShot(0, self._racs_epit)

    def _masik_oldal(self, f: Path):
        self._resz_ment(borito_masik=not self.r.get("borito_masik", False))
        self._borito_modellbol(f)

    def _forgat(self, fok: int):
        from .tarolo import BORITO_NEVEK
        b = self.p.resz_borito(self.r)
        if not b:
            return
        from PySide6.QtGui import QImage
        kep = QImage(str(b))
        if kep.isNull():
            return
        uj = modell.forgat_kep(kep, fok)
        m = self._mappa()
        for n in BORITO_NEVEK:
            (m / n).unlink(missing_ok=True)
        uj.save(str(m / "borito.png"))
        self._resz_ment(borito_forgatas=(int(self.r.get("borito_forgatas", 0)) + fok) % 360)
        self.app.sajat_iras()
        self._borito_frissit()

    # ------------------------------------------------------ Bambu panel
    def _harommf_lista(self, valaszt: Path | None = None):
        fajlok = sorted((f for f in self.p.resz_fajlok(self.r) if f.suffix.lower() == ".3mf"),
                        key=lambda f: (not bambu.beallitasok(f).get("bambu"),
                                       -(f.stat().st_mtime if f.exists() else 0)))
        if valaszt and not bambu.beallitasok(valaszt).get("bambu"):
            valaszt = None  # elsőként a Bambu-fájl beállításait mutatjuk
        self._harommf_fajlok = fajlok
        self.harommf_valaszto.blockSignals(True)
        self.harommf_valaszto.clear()
        self.harommf_valaszto.addItems([f.name for f in fajlok])
        if valaszt in fajlok:
            self.harommf_valaszto.setCurrentIndex(fajlok.index(valaszt))
        self.harommf_valaszto.blockSignals(False)
        self.harommf_valaszto.setVisible(len(fajlok) > 1)
        self.panel.setVisible(bool(fajlok))
        self.panel_ures.setVisible(not fajlok)
        self._panel_frissit()

    def _panel_frissit(self, *_):
        i = self.harommf_valaszto.currentIndex()
        if 0 <= i < len(getattr(self, "_harommf_fajlok", [])):
            self.panel.mutat(self._harommf_fajlok[i])
            self._egyezes()

    def _egyezes(self, *_):
        self.panel.egyezes({"ido": self.ido.text(), "gramm": self.gramm.text(),
                            "anyag": self.anyag.text()})

    def _atvetel(self, a: dict):
        if a.get("ido_perc"):
            self.ido.setText(kalkulacio.ido_formazas(a["ido_perc"]))
        if a.get("gramm"):
            self.gramm.setText(modell.gramm_szoveg(a["gramm"]))
        if a.get("anyag"):
            self.anyag.setText(a["anyag"])

    def showEvent(self, e):
        super().showEvent(e)
        sotet_cimsor(self)

    # ------------------------------------------------------------------
    def _borito_frissit(self):
        b = self.p.resz_borito(self.r)
        self.borito.setPixmap(borito_kep(self.nev.text() or "?", b, self.borito.w, self.borito.h))
        self.borito.gombok_lathatok(b is not None)

    def _racs_epit(self):
        while self.racs.count():
            w = self.racs.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        self._szines_frissit()
        szines = {self._szines_fajl()}
        for f in self.p.resz_fajlok(self.r):
            if f in szines:
                continue  # a színes modell a borító alatti mezőben látszik
            c = CsatChip(f, True, max_szel=340)
            c.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
            c.megnyit.connect(self.app.megnyit)
            c.torol.connect(self._fajl_torles)
            self.racs.addWidget(c)
        self.racs_doboz.setVisible(self.racs.count() > 0)
        self.racs_doboz.updateGeometry()
        self.racs.invalidate()

    def _g_p(self):
        return kalkulacio.szam(self.gramm.text()) or 0.0, kalkulacio.perc(self.ido.text()) or 0.0

    def _kalk(self, *_):
        k = self.app.kalk
        g, p = self._g_p()
        if self.valtozat:
            r = kalkulacio.szamol_szam(g, p, k)
            self._javasolt = r["javasolt"]
            self.kalk.setText(
                f"{self.p.valtozat_resz} önköltsége: {kalkulacio.ft(r['onkoltseg'])},  javasolt ár: "
                f"{kalkulacio.ft(r['javasolt'])}\n"
                "Ez csak ennek a résznek az ára. A teljes darab árát (közös alkatrészekkel) a "
                "projekt oldalán látod, ha bepipálod.")
        else:
            r = kalkulacio.szamol_szam(g, p, k)
            self._javasolt = r["javasolt"]
            self.kalk.setText(f"Önköltség: {kalkulacio.ft(r['onkoltseg'])}  (minden változat árába "
                              f"beleszámít)\nJavasolt ár, ha külön veszik: {kalkulacio.ft(r['javasolt'])}")

    def _javasolt_be(self):
        self.ar.setText(f"{round(self._javasolt):,}".replace(",", " "))

    def _adatok(self) -> dict:
        r = dict(self.r)
        r["nev"] = self.nev.text().strip() or r.get("nev") or "Névtelen"
        lap = dict(r.get("adatlap", {}))
        lap.update({"ido": self.ido.text().strip(), "gramm": self.gramm.text().strip(),
                    "anyag": self.anyag.text().strip(), "ar": self.ar.text().strip()})
        r["adatlap"] = lap
        return r

    def _ment(self):
        try:
            self.r = self.p.resz_ment(self._adatok())
        except OSError as e:
            uzen(self, "Nem sikerült menteni", str(e))
            return
        try:
            self.p.jegyzet_irasa()
            self.p.ment()
        except OSError:
            pass
        self.app.sajat_iras()
        self.accept()

    # --------------------------------------------------------------- fájlok
    def _mappa(self) -> Path:
        m = self.p.resz_mappa(self.r)
        m.mkdir(parents=True, exist_ok=True)
        return m

    def _tallozas(self):
        utak, _ = QFileDialog.getOpenFileNames(
            self, "Fájlok hozzáadása", "", "3D fájlok (*.stl *.3mf *.f3d *.step *.obj *.gcode);;Minden (*)")
        self._hozzaad([Path(u) for u in utak])

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self._hozzaad([Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()])

    def _hozzaad(self, utak: list[Path]):
        from .tarolo import masol
        utak = [u for u in utak if u.is_file()]
        if not utak:
            return
        uj = []
        try:
            for u in utak:
                uj.append(masol(u, self._mappa()))
        except OSError as e:
            uzen(self, "Másolás sikertelen", str(e))
        for f in uj:
            if f.suffix.lower() == ".3mf":
                self._harommf(f)
        modellek = [f for f in uj if f.suffix.lower() in MODELL]
        # A borító csak a színes mezőből jön; ha még nincs borító, az első modellből rajzolunk.
        webshop = [f for f in uj if f.suffix.lower() == ".3mf"
                   and not bambu.beallitasok(f).get("bambu")]
        if modellek and not self.p.resz_borito(self.r):
            self._borito_modellbol(modellek[0])
        self.app.sajat_iras()
        self._racs_epit()
        uj3 = [f for f in uj if f.suffix.lower() == ".3mf"]
        # a jobb oldali panelen a Bambuból mentett 3MF látszódjon (nem a színes webshop-kép)
        bambus = [f for f in uj3 if f not in webshop]
        self._harommf_lista((bambus or uj3)[-1] if uj3 else None)

    def _harommf(self, f: Path):
        try:
            a = bambu.beallitasok(f)
        except Exception:  # noqa: BLE001
            return
        if a.get("ido_perc") and not self.ido.text().strip():
            self.ido.setText(kalkulacio.ido_formazas(a["ido_perc"]))
        if a.get("gramm") and not self.gramm.text().strip():
            self.gramm.setText(modell.gramm_szoveg(a["gramm"]))
        if a.get("anyag") and not self.anyag.text().strip():
            self.anyag.setText(a["anyag"])
        # a projekt közös adatlapjának üres mezői (réteg, kitöltés, nyomtató)
        lap = self.p.adat.setdefault("adatlap", {})
        for k in ("reteg", "kitoltes", "nyomtato"):
            if a.get(k) and not str(lap.get(k, "")).strip():
                lap[k] = a[k]
        if a.get("kep") and a.get("bambu") and not self.p.resz_borito(self.r):
            try:
                (self._mappa() / "borito.png").write_bytes(a["kep"])
                self._borito_frissit()
            except OSError:
                pass

    def _borito_kepbol(self, kep: Path):
        import shutil
        from .tarolo import BORITO_NEVEK
        m = self._mappa()
        for n in BORITO_NEVEK:
            (m / n).unlink(missing_ok=True)
        kit = kep.suffix.lower() if kep.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} else ".png"
        try:
            shutil.copy2(kep, m / f"borito{kit}")
        except OSError as e:
            uzen(self, "Hiba", str(e))
        self.app.sajat_iras()
        self._borito_frissit()

    def _borito_modellbol_valaszt(self):
        modellek = [f for f in self.p.resz_fajlok(self.r) if f.suffix.lower() in MODELL]
        if not modellek:
            uzen(self, "Nincs modell", "Előbb adj hozzá egy STL vagy 3MF fájlt (pl. a webshop-képhez "
                 "készült 3MF-et), abból rajzolom meg a borítót.")
            return
        cel = modellek[0]
        three = sorted((f for f in modellek if f.suffix.lower() == ".3mf"),
                       key=lambda f: bool(bambu.beallitasok(f).get("bambu")))  # Fusion-színes előre
        if three:
            cel = three[0]
        self._borito_modellbol(cel)

    def _borito_modellbol(self, f: Path):
        from .tarolo import BORITO_NEVEK
        self.kalk.setText(self.kalk.text() + f"\nBorító készül: {f.name} …")
        mappa = self._mappa()

        def kesz(kep, hiba):
            if kep is None:
                if hiba:
                    try:
                        uzen(self, "Nem sikerült a borító", hiba)
                    except RuntimeError:
                        pass
                return
            if szines:
                kep = modell.forgat_kep(kep, int(self.r.get("borito_forgatas", 0)))
            for n in BORITO_NEVEK:
                (mappa / n).unlink(missing_ok=True)
            kep.save(str(mappa / "borito.png"))
            self.app.sajat_iras()
            try:
                self._borito_frissit()
                self._kalk()
            except RuntimeError:  # az ablakot közben bezárták
                pass
        szines = f == self._szines_fajl()
        modell.elonezet_hatterben(f, kesz, fordit=szines and bool(self.r.get("borito_masik")),
                                  szembol_kell=True if szines else None)

    def _fajl_torles(self, f: Path):
        if kerdez(self, "Fájl törlése", f"A(z) {f.name} a Lomtárba kerül.", igen="Törlés",
                  veszely=True) and torles(self, f):
            self.app.sajat_iras()
            QTimer.singleShot(0, self._racs_epit)
            QTimer.singleShot(0, self._harommf_lista)

    def _torles(self):
        mit = "változat" if self.valtozat else "közös alkatrész"
        if not kerdez(self, f"{self.r.get('nev')} törlése",
                      f"A(z) „{self.r.get('nev')}” {mit} a fájljaival együtt a Lomtárba kerül.",
                      igen="Törlés", veszely=True):
            return
        m = self.p.resz_mappa(self.r)
        if m.exists() and not torles(self, m):
            return
        self.p.resz_eltavolit(self.r)
        self.app.sajat_iras()
        self.done(self.TOROLVE)


# ============================================================ változat kártya
class ValtozatKartya(QStyledItemDelegate):
    W, H, B = 212, 226, 122

    def sizeHint(self, o, i):
        return QSize(self.W, self.H)

    def paint(self, p: QPainter, opt, idx):
        d = idx.data(Qt.UserRole)
        if not d:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(opt.rect).adjusted(6, 6, -6, -6)
        hover = opt.state & QStyle.State_MouseOver
        ut = QPainterPath()
        ut.addRoundedRect(r, 12, 12)
        p.fillPath(ut, QColor(KARTYA_HOVER if hover else KARTYA2))
        p.save()
        p.setClipPath(ut)
        b = QRectF(r.x(), r.y(), r.width(), self.B)
        k = kep_betoltese(d["borito"])
        if k:
            kitolt(p, k, b)
        else:
            helyettesito(p, b, d["nev"])
        p.restore()
        x0, w0 = r.x() + 12, r.width() - 24
        f = QFont(p.font())
        f.setPointSizeF(10 * BETU)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(SZOVEG))
        p.drawText(QRectF(x0, r.y() + self.B + 8, w0, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(d["nev"], Qt.ElideRight, int(w0)))
        f.setPointSizeF(8 * BETU)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(HALVANY))
        p.drawText(QRectF(x0, r.y() + self.B + 30, w0, 16), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(d["sajat"], Qt.ElideRight, int(w0)))
        ar, becsult = d["ar"]
        if ar:
            pirula(p, x0, r.bottom() - 32, ar, "#2a1d12" if not becsult else KARTYA,
                   NARANCS_VIL if not becsult else SZOVEG2, 8, True, 22)
        p.setPen(QPen(QColor(NARANCS if opt.state & QStyle.State_Selected else
                             ("#3a3f4a" if hover else KERET)), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 12, 12)
        p.restore()


class ValtozatLista(QListWidget):
    """Annyira magas, amennyi tartalom van (a külső görgetősáv görget)."""

    def __init__(self):
        super().__init__(objectName="racs")
        self.setViewMode(QListWidget.IconMode)
        self.setItemDelegate(ValtozatKartya(self))
        self.setGridSize(QSize(ValtozatKartya.W, ValtozatKartya.H))
        self.setResizeMode(QListWidget.Adjust)
        self.setMovement(QListWidget.Static)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def magassag(self):
        oszl = max(1, self.viewport().width() // ValtozatKartya.W)
        sor = max(1, math.ceil(self.count() / oszl)) if self.count() else 0
        self.setFixedHeight(sor * ValtozatKartya.H + 6 if sor else 0)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.magassag()


# ======================================================= kijelölt elem kártya
class KijeloltKartya(QFrame):
    """Jobb oldali kártya: a kiválasztott alkatrész / változat adatai, ára, Bambu-beállításai."""
    szerkeszt = Signal(dict)

    def __init__(self, oldal):
        super().__init__(objectName="kartya")
        from .bambu_panel import BambuPanel
        from .vezerlok import ModernCombo
        self.oldal = oldal
        self.p: Projekt | None = None
        self.r: dict | None = None
        l = QVBoxLayout(self)
        l.setContentsMargins(20, 14, 20, 16)
        l.setSpacing(6)
        self.cim = mezo_cimke("Nyomtatási adatlap")
        l.addWidget(self.cim)
        self.ures = QLabel("Kattints egy közös alkatrészre vagy változatra – itt látod az adatait, "
                           "az árát és a Bambu-beállításait. Dupla kattintás: szerkesztés.", wordWrap=True)
        self.ures.setStyleSheet(f"color: {HALVANY};")
        l.addWidget(self.ures)
        self.tartalom = QWidget()
        tl = QVBoxLayout(self.tartalom)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(6)
        fej = QHBoxLayout()
        self.nev = QLabel("")
        self.nev.setStyleSheet(f"color: {SZOVEG}; font-size: 15pt; font-weight: 700;")
        fej.addWidget(self.nev, 1)
        sz = ikon_gomb("jegyzet", "Szerkesztés")
        sz.clicked.connect(lambda: self.r and self.szerkeszt.emit(self.r))
        fej.addWidget(sz)
        tl.addLayout(fej)
        self.egyutt = QCheckBox("Közös alkatrészekkel együtt (teljes darab)")
        self.egyutt.setCursor(Qt.PointingHandCursor)
        self.egyutt.setStyleSheet(f"color: {SZOVEG2}; spacing: 8px;")
        self.egyutt.toggled.connect(lambda *_: self.p and self.mutat(self.p, self.r))
        tl.addWidget(self.egyutt)
        self.racs = QGridLayout()
        self.racs.setHorizontalSpacing(12)
        self.racs.setVerticalSpacing(3)
        self.racs.setColumnStretch(1, 1)
        tl.addLayout(self.racs)
        ar = QHBoxLayout()
        self.ar_cimke = QLabel("Javasolt eladási ár")
        self.ar_cimke.setStyleSheet(f"color: {SZOVEG2};")
        ar.addWidget(self.ar_cimke)
        ar.addStretch()
        self.ar = QLabel("")
        self.ar.setStyleSheet(f"color: {NARANCS_VIL}; font-size: 18pt; font-weight: 700;")
        ar.addWidget(self.ar)
        tl.addSpacing(4)
        tl.addLayout(ar)
        self.megj = QLabel("", wordWrap=True)
        self.megj.setStyleSheet(f"color: {HALVANY}; font-size: 8.5pt;")
        tl.addWidget(self.megj)
        tl.addSpacing(6)
        self.valaszto = ModernCombo()
        self.valaszto.currentIndexChanged.connect(self._panel)
        tl.addWidget(self.valaszto)
        self.panel = BambuPanel(oldal.app, bezarhato=False)
        self.panel.setStyleSheet("QFrame#kartya { background: #21242c; }")
        self.panel.atvetel.connect(self._atvetel)
        tl.addWidget(self.panel)
        l.addWidget(self.tartalom)
        self.tartalom.hide()

    def _sor(self, i, c, e, kiemelt=False):
        a = QLabel(c)
        a.setStyleSheet(f"color: {SZOVEG2 if kiemelt else HALVANY};" + ("font-weight:700;" if kiemelt else ""))
        b = QLabel(e, alignment=Qt.AlignRight | Qt.AlignVCenter, wordWrap=True)
        b.setStyleSheet(f"color: {SZOVEG if kiemelt else SZOVEG2};" + ("font-weight:700;" if kiemelt else ""))
        self.racs.addWidget(a, i, 0)
        self.racs.addWidget(b, i, 1)
        return i + 1

    def mutat(self, p: Projekt, r: dict | None):
        self.p, self.r = p, r
        while self.racs.count():
            w = self.racs.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        if not r:
            self.cim.setText("NYOMTATÁSI ADATLAP")
            self.ures.show()
            self.tartalom.hide()
            return
        self.ures.hide()
        self.tartalom.show()
        valtozat = p.resz_tipus(r) == "valtozat"
        self.cim.setText(("VÁLTOZAT" if valtozat else "KÖZÖS ALKATRÉSZ") + "  ·  NYOMTATÁSI ADATLAP")
        self.nev.setText(r.get("nev", ""))
        lap = r.get("adatlap", {})
        k = self.oldal.app.kalk
        g, perc = p._g_p(r)
        resz = p.valtozat_resz
        egyutt = valtozat and self.egyutt.isChecked() and bool(p.alkatreszek())
        self.egyutt.setVisible(valtozat and bool(p.alkatreszek()))
        i = 0
        if not egyutt:
            i = self._sor(i, "Nyomtatási idő", lap.get("ido") or "—")
            i = self._sor(i, "Anyag (g)", lap.get("gramm") or "—")
            i = self._sor(i, "Anyag", lap.get("anyag") or "—")
        else:
            i = self._sor(i, resz, " · ".join(x for x in (lap.get("ido"), f"{lap['gramm']} g"
                                                     if lap.get("gramm") else "") if x) or "—")
            for a in p.alkatreszek():
                i = self._sor(i, f"+ {a.get('nev')}", _resz_szoveg(a).replace("  ·  ", " · "))
            kg, kp = p.kozos_osszeg()
            g, perc = g + kg, perc + kp
            i = self._sor(i, "Teljes darab", f"{kalkulacio.ido_formazas(perc)} · {modell.gramm_szoveg(g)} g", True)
        r_k = kalkulacio.szamol_szam(g, perc, k)
        i = self._sor(i, "Anyagköltség", kalkulacio.ft(r_k["anyag"]))
        i = self._sor(i, "Áram + gépidő", kalkulacio.ft(r_k["aram"] + r_k["gep"]))
        if r_k["egyeb"]:
            i = self._sor(i, "Egyéb", kalkulacio.ft(r_k["egyeb"]))
        i = self._sor(i, "Önköltség", kalkulacio.ft(r_k["onkoltseg"]), True)

        sajat_ar = kalkulacio.szam(lap.get("ar"))
        if egyutt:
            arak = [sajat_ar] + [kalkulacio.szam(a.get("adatlap", {}).get("ar")) for a in p.alkatreszek()]
            if all(x is not None for x in arak):
                self.ar_cimke.setText("Teljes darab ára")
                self.ar.setText(kalkulacio.ft(sum(arak)))
                self.megj.setText(f"{resz} {kalkulacio.ft(sajat_ar)}"
                                  + "".join(f" + {a.get('nev')} {kalkulacio.ft(kalkulacio.szam(a['adatlap']['ar']))}"
                                            for a in p.alkatreszek())
                                  + f"   ·   javasolt: {kalkulacio.ft(r_k['javasolt'])}")
            else:
                self.ar_cimke.setText("Teljes darab javasolt ára")
                self.ar.setText(kalkulacio.ft(r_k["javasolt"]))
                self.megj.setText("Nem minden résznek van saját ára, ezért a javasolt árat mutatom.")
        elif sajat_ar is not None:
            self.ar_cimke.setText(f"{resz} ára" if valtozat else "Ár, ha külön veszik")
            self.ar.setText(f"{lap['ar']} Ft")
            self.megj.setText(f"Javasolt ár: {kalkulacio.ft(r_k['javasolt'])}")
        else:
            self.ar_cimke.setText(f"{resz} javasolt ára" if valtozat else "Javasolt ár (külön)")
            self.ar.setText(kalkulacio.ft(r_k["javasolt"]) if (g or perc) else "—")
            self.megj.setText("Saját árat a szerkesztésnél adhatsz meg (dupla kattintás).")
        self._fajlok = sorted((f for f in p.resz_fajlok(r) if f.suffix.lower() == ".3mf"),
                              key=lambda f: (not bambu.beallitasok(f).get("bambu"),
                                             -(f.stat().st_mtime if f.exists() else 0)))
        self.valaszto.blockSignals(True)
        self.valaszto.clear()
        self.valaszto.addItems([f.name for f in self._fajlok])
        self.valaszto.blockSignals(False)
        self.valaszto.setVisible(len(self._fajlok) > 1)
        self.panel.setVisible(bool(self._fajlok))
        self._panel()

    def _panel(self, *_):
        i = self.valaszto.currentIndex()
        if 0 <= i < len(getattr(self, "_fajlok", [])):
            self.panel.mutat(self._fajlok[i])
            lap = (self.r or {}).get("adatlap", {})
            self.panel.egyezes({k: lap.get(k, "") for k in ("ido", "gramm", "anyag")})

    def _atvetel(self, a: dict):
        if not self.r:
            return
        r = dict(self.r)
        lap = dict(r.get("adatlap", {}))
        if a.get("ido_perc"):
            lap["ido"] = kalkulacio.ido_formazas(a["ido_perc"])
        if a.get("gramm"):
            lap["gramm"] = modell.gramm_szoveg(a["gramm"])
        if a.get("anyag"):
            lap["anyag"] = a["anyag"]
        r["adatlap"] = lap
        self.r = self.p.resz_ment(r)
        self.oldal.app.sajat_iras()
        self.oldal.reszek.frissit()


# ============================================================ nézet
class ReszekNezet(QWidget):
    valtozott = Signal()
    kijelolve = Signal(object)   # dict vagy None

    def __init__(self, oldal):
        super().__init__(objectName="oldal")
        self.oldal = oldal
        self.p: Projekt | None = None
        self._kijelolt_id = None
        l = QVBoxLayout(self)
        l.setContentsMargins(0, 0, 8, 0)
        l.setSpacing(8)

        self.bevezeto = QLabel(
            "Ha a projekt több darabból áll – pl. falióra: közös hátlap + lábak és sokféle "
            "előlap –, itt add hozzá a közös alkatrészeket és a változatokat. Mindegyiknek saját "
            "ideje, anyaga, fájljai és ára lesz.  Kattintás: adatok jobb oldalt · dupla kattintás: szerkesztés.",
            wordWrap=True)
        self.bevezeto.setStyleSheet(f"color: {SZOVEG2};")
        l.addWidget(self.bevezeto)

        fej = QHBoxLayout()
        self.a_cim = mezo_cimke("Közös alkatrészek")
        fej.addWidget(self.a_cim)
        fej.addStretch()
        b = ikon_gomb("plusz", "Közös alkatrész", nev="link")
        b.setIcon(ikonok.ikon("plusz", NARANCS_VIL, 14))
        b.clicked.connect(lambda: self._uj("alkatresz"))
        fej.addWidget(b)
        l.addLayout(fej)
        self.alk_lista = ValtozatLista()
        l.addWidget(self.alk_lista)
        self.a_ures = QLabel("Nincs közös alkatrész.", objectName="halvany")
        l.addWidget(self.a_ures)

        l.addSpacing(10)
        fej2 = QHBoxLayout()
        self.v_cim = mezo_cimke("Változatok")
        fej2.addWidget(self.v_cim)
        fej2.addSpacing(10)
        fej2.addWidget(QLabel("saját rész neve:", objectName="halvany"))
        self.v_resz = SorMezo(placeholderText="Előlap")
        self.v_resz.setFixedWidth(150)
        self.v_resz.setMinimumHeight(32)
        self.v_resz.editingFinished.connect(self._resz_nev)
        fej2.addWidget(self.v_resz)
        fej2.addStretch()
        b = ikon_gomb("plusz", "Változat", nev="link")
        b.setIcon(ikonok.ikon("plusz", NARANCS_VIL, 14))
        b.clicked.connect(lambda: self._uj("valtozat"))
        fej2.addWidget(b)
        l.addLayout(fej2)
        self.lista = ValtozatLista()
        l.addWidget(self.lista)
        self.v_ures = QLabel("Még nincs változat.", objectName="halvany")
        l.addWidget(self.v_ures)
        l.addStretch()

        for lst, masik in ((self.alk_lista, self.lista), (self.lista, self.alk_lista)):
            lst.itemClicked.connect(lambda it, m=masik: self._valaszt(it, m))
            lst.itemDoubleClicked.connect(lambda it: self._szerk(it.data(Qt.UserRole)["r"]))
            lst.setContextMenuPolicy(Qt.CustomContextMenu)
            lst.customContextMenuRequested.connect(lambda pos, l=lst: self._menu(l, pos))

    def _menu(self, lst, pos):
        it = lst.itemAt(pos)
        if not it:
            return
        r = it.data(Qt.UserRole)["r"]
        from PySide6.QtWidgets import QMenu
        I = lambda n: ikonok.ikon(n, SZOVEG2, 16)  # noqa: E731
        m = QMenu(self)
        m.addAction(I("kulso"), "Megnyitás", lambda: self._szerk(r))
        m.addAction(I("mappa_nyit"), "Megjelenítés a mappában",
                    lambda: megnyito.mutat_mappaban(self.p.resz_mappa(r)))
        m.addSeparator()
        m.addAction(ikonok.ikon("kuka", "#f87171", 16), "Törlés…", lambda: self._torles(r))
        m.exec(lst.viewport().mapToGlobal(pos))

    def _torles(self, r: dict):
        mit = "változat" if self.p.resz_tipus(r) == "valtozat" else "közös alkatrész"
        if not kerdez(self, f"{r.get('nev')} törlése",
                      f"A(z) „{r.get('nev')}” {mit} a fájljaival együtt a Lomtárba kerül.",
                      igen="Törlés", veszely=True):
            return
        m = self.p.resz_mappa(r)
        if m.exists() and not torles(self, m):
            return
        self.oldal.ment()
        self.p.resz_eltavolit(r)
        self.oldal.app.sajat_iras()
        if r.get("id") == self._kijelolt_id:
            self._kijelolt_id = None
        self.p.ujratolt()
        self.frissit()
        self.valtozott.emit()

    def mutat(self, p: Projekt):
        if self.p is not p:
            self._kijelolt_id = None
        self.p = p
        self.v_resz.setText(p.adat.get("valtozat_resz", ""))
        self.frissit()

    def _elem(self, r: dict, sajat: str, ar):
        it = QListWidgetItem()
        it.setData(Qt.UserRole, {"r": r, "nev": r.get("nev", ""), "borito": self.p.resz_borito(r),
                                 "sajat": sajat, "ar": ar})
        it.setSizeHint(QSize(ValtozatKartya.W, ValtozatKartya.H))
        return it

    def frissit(self):
        p = self.p
        if not p:
            return
        self.bevezeto.setVisible(not p.osszetett)
        k = self.oldal.app.kalk
        kijelolt = None
        alk = p.alkatreszek()
        self.a_cim.setText(f"KÖZÖS ALKATRÉSZEK ({len(alk)})" if alk else "KÖZÖS ALKATRÉSZEK")
        self.alk_lista.clear()
        for r in alk:
            l = r.get("adatlap", {})
            g, pp = p._g_p(r)
            if l.get("ar"):
                ar = (f"{l['ar']} Ft", False)
            elif g or pp:
                ar = ("≈ " + kalkulacio.ft(kalkulacio.szamol_szam(g, pp, k)["javasolt"]), True)
            else:
                ar = ("", True)
            it = self._elem(r, _resz_szoveg(r), ar)
            self.alk_lista.addItem(it)
            if r.get("id") == self._kijelolt_id:
                self.alk_lista.setCurrentItem(it)
                kijelolt = r
        self.alk_lista.setVisible(bool(alk))
        self.a_ures.setVisible(not alk)
        self.alk_lista.magassag()

        vs = p.valtozatok()
        self.v_cim.setText(f"VÁLTOZATOK ({len(vs)})" if vs else "VÁLTOZATOK")
        self.lista.clear()
        for v in vs:
            l = v.get("adatlap", {})
            g, pp = p._g_p(v)
            if l.get("ar"):
                ar = (f"{l['ar']} Ft", False)
            elif g or pp:
                ar = ("≈ " + kalkulacio.ft(kalkulacio.szamol_szam(g, pp, k)["javasolt"]), True)
            else:
                ar = ("", True)
            it = self._elem(v, f"{p.valtozat_resz}: {_resz_szoveg(v)}", ar)
            self.lista.addItem(it)
            if v.get("id") == self._kijelolt_id:
                self.lista.setCurrentItem(it)
                kijelolt = v
        self.lista.setVisible(bool(vs))
        self.v_ures.setVisible(not vs)
        self.lista.magassag()
        if kijelolt is None:
            self._kijelolt_id = None
        self.kijelolve.emit(kijelolt)

    def _valaszt(self, it, masik):
        masik.clearSelection()
        masik.setCurrentItem(None)
        r = it.data(Qt.UserRole)["r"]
        self._kijelolt_id = r.get("id")
        self.kijelolve.emit(r)

    def _resz_nev(self):
        if self.p and self.v_resz.text().strip() != self.p.adat.get("valtozat_resz", ""):
            self.p.adat["valtozat_resz"] = self.v_resz.text().strip()
            self.p.ment()
            self.oldal.app.sajat_iras()
            self.frissit()

    def _uj(self, tipus: str):
        cim = "Új közös alkatrész" if tipus == "alkatresz" else "Új változat"
        pelda = "pl. Hátlap" if tipus == "alkatresz" else "pl. BMW E30"
        nev, ok = szoveget_ker(self, cim, f"Név ({pelda})")
        if not ok or not nev:
            return
        try:
            r = self.p.uj_alkatresz(nev) if tipus == "alkatresz" else self.p.uj_valtozat(nev)
        except OSError as e:
            uzen(self, "Hiba", str(e))
            return
        self.oldal.app.sajat_iras()
        self._kijelolt_id = r.get("id")
        self.frissit()
        self._szerk(r)

    def _szerk(self, r: dict):
        self.oldal.ment()  # a projekt mentetlen változásai ne vesszenek el
        self._kijelolt_id = r.get("id")
        eredmeny = ReszDialog(self.oldal.app, self.p, r).exec()
        if eredmeny == ReszDialog.TOROLVE:
            self._kijelolt_id = None
        self.p.ujratolt()
        self.frissit()
        self.valtozott.emit()
