"""Ötletek: gyors jegyzet, csatolmány-kártyák, ötlet részletei, törlés."""
from __future__ import annotations

import datetime
from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import (QEvent, QObject, QPoint, QRect, QRectF, QSize,
                            QStandardPaths, Qt, QTimer, QUrl, Signal)
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QImage,
                           QKeySequence, QPainter, QPainterPath, QPen, QPixmap,
                           QShortcut)
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QLayout, QListWidget,
                               QListWidgetItem, QMenu, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from . import ikonok, megnyito
from .oldal_projektek import UresAllapot
from .stilus import (BETU, HALVANY, KARTYA2, KERET, NARANCS, NARANCS_VIL, SZOVEG2,
                     kep_betoltese, kitolt, sotet_cimsor)
from .tarolo import KEP_KITERJ, Otlet, egyedi_utvonal
from .vezerlok import (CsatChip, KeresoMezo, OtletKartya, SorMezo, SzovegMezo,
                       ikon_gomb, kerdez, mezo_cimke, torles, uzen)

MAX_CHIP = 4


def _chipek_kirakasa(doboz: QHBoxLayout, utak: list[Path], torolheto, megnyit, torol):
    while doboz.count():
        w = doboz.takeAt(0).widget()
        if w:
            w.hide()
            w.deleteLater()
    for u in utak[:MAX_CHIP]:
        c = CsatChip(u, torolheto)
        c.megnyit.connect(megnyit)
        c.torol.connect(torol)
        doboz.addWidget(c)
    if len(utak) > MAX_CHIP:
        tobb = QLabel(f"+{len(utak) - MAX_CHIP}")
        tobb.setStyleSheet(f"color: {SZOVEG2}; padding: 0 6px;")
        tobb.setToolTip("\n".join(u.name for u in utak[MAX_CHIP:]))
        doboz.addWidget(tobb)


# ============================== húzás / beillesztés: fájl VAGY nyers képadat
# A Mac képernyőkép-bélyege (jobb alul) és a böngészők sokszor nem fájlt, hanem
# képadatot adnak át – ezt ideiglenes PNG-be mentjük, és úgy kezeljük, mint egy fájlt.
def _ideiglenes_kep(img) -> Path | None:
    if isinstance(img, QPixmap):
        img = img.toImage()
    if not isinstance(img, QImage) or img.isNull():
        return None
    d = Path(QStandardPaths.writableLocation(QStandardPaths.TempLocation)) / "3D_Muhely_beillesztett"
    d.mkdir(exist_ok=True)
    ut = egyedi_utvonal(d / f"Képernyőkép {datetime.datetime.now():%Y-%m-%d %H.%M.%S}.png")
    return ut if img.save(str(ut), "PNG") else None


def _helyi_fajlok(mime) -> list[Path]:
    if not mime.hasUrls():
        return []
    return [Path(u.toLocalFile()) for u in mime.urls()
            if u.isLocalFile() and Path(u.toLocalFile()).is_file()]


def mime_van_fajl(mime) -> bool:
    return bool(_helyi_fajlok(mime)) or mime.hasImage()


def mime_van_kep(mime) -> bool:
    return any(u.suffix.lower() in KEP_KITERJ for u in _helyi_fajlok(mime)) or mime.hasImage()


def mime_fajlok(mime) -> list[Path]:
    """A húzott/beillesztett tartalom fájlokként (képadat → ideiglenes PNG)."""
    utak = _helyi_fajlok(mime)
    if not utak and mime.hasImage():
        k = _ideiglenes_kep(mime.imageData())
        if k:
            utak = [k]
    return utak


def _kepe(u: Path) -> bool:
    return u.suffix.lower() in KEP_KITERJ


class BeillesztoSzuro(QObject):
    """Szövegmezőben Ctrl/Cmd+V: ha a vágólapon kép vagy fájl van, nem szövegként
    illesztjük be, hanem a megadott függvény kapja meg (borító / csatolmány)."""

    def __init__(self, fuggveny, parent=None):
        super().__init__(parent)
        self.fuggveny = fuggveny

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.KeyPress and ev.matches(QKeySequence.Paste):
            if mime_van_fajl(QApplication.clipboard().mimeData()):
                self.fuggveny()
                return True
        return False


# =============================================================== link
class LinkChip(QFrame):
    """Lekerekített link-doboz: kattintás = megnyitás böngészőben, X = eltávolítás."""
    torol = Signal(str)

    def __init__(self, url: str, max_szel=300):
        super().__init__(objectName="csatchip")
        self.url = url
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(40)
        self.setMaximumWidth(max_szel)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 0, 4, 0)
        h.setSpacing(8)
        ik = QLabel()
        ik.setPixmap(ikonok.pixmap("kulso", NARANCS_VIL, 16))
        ik.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(ik)
        u = urlparse(url if "://" in url else "https://" + url)
        szoveg = (u.netloc.removeprefix("www.") + u.path.rstrip("/")) or url
        nev = QLabel()
        nev.setAttribute(Qt.WA_TransparentForMouseEvents)
        nev.setStyleSheet(f"color: {SZOVEG2}; background: transparent;")
        nev.setText(nev.fontMetrics().elidedText(szoveg, Qt.ElideRight, max_szel - 90))
        h.addWidget(nev, 1)
        x = QPushButton(objectName="ikongomb")
        x.setIcon(ikonok.ikon("x", HALVANY, 14))
        x.setFixedSize(28, 28)
        x.setCursor(Qt.PointingHandCursor)
        x.clicked.connect(lambda: self.torol.emit(self.url))
        h.addWidget(x)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            link_megnyitasa(self.url)


def link_megnyitasa(url: str):
    QDesktopServices.openUrl(QUrl(url if "://" in url else "https://" + url))


def _kepek(e) -> list[Path]:
    return [u for u in mime_fajlok(e.mimeData()) if _kepe(u)]


# ========================================================= borítókép mező
class BoritoMezo(QWidget):
    """Külön mező az ötlet borítóképének: ide húzott kép = borító (nem csatolmány)."""
    valasztva = Signal(Path)
    torolve = Signal()

    def __init__(self, w: int, h: int):
        super().__init__()
        self.setFixedSize(w, h)
        self.kep: Path | None = None
        self._hover = self._huzas = False
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.x = QPushButton(self)
        self.x.setIcon(ikonok.ikon("x", "#ffffff", 14))
        self.x.setFixedSize(26, 26)
        self.x.setCursor(Qt.PointingHandCursor)
        self.x.setStyleSheet("QPushButton { background: rgba(0,0,0,160); border: none;"
                             " border-radius: 13px; } QPushButton:hover { background:"
                             f" {NARANCS}; }}")
        self.x.move(w - 32, 6)
        self.x.clicked.connect(self.torolve.emit)
        self.x.hide()

    def beallit(self, ut: Path | None):
        self.kep = Path(ut) if ut else None
        self.x.setVisible(self.kep is not None)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        ut = QPainterPath()
        ut.addRoundedRect(r, 12, 12)
        k = kep_betoltese(self.kep) if self.kep else None
        kiemel = self._huzas or self._hover
        if k:
            p.save()
            p.setClipPath(ut)
            kitolt(p, k, r)
            p.restore()
            p.setPen(QPen(QColor(NARANCS if self._huzas else KERET), 1.5))
            p.drawPath(ut)
            return
        p.fillPath(ut, QColor(KARTYA2))
        toll = QPen(QColor(NARANCS if kiemel else HALVANY), 1.4, Qt.DashLine)
        p.setPen(toll)
        p.drawPath(ut)
        ik = ikonok.pixmap("kep", NARANCS_VIL if kiemel else HALVANY, 24)
        felso = r.center().y() - 26
        p.drawPixmap(int(r.center().x() - 12), int(felso), ik)
        f = QFont(p.font())
        f.setPointSizeF(8.5 * BETU)
        p.setFont(f)
        p.setPen(QColor(SZOVEG2))
        p.drawText(QRectF(r.x() + 6, felso + 28, r.width() - 12, 40),
                   Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap,
                   "Borítókép\nhúzd ide, vagy kattints")

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            QTimer.singleShot(0, self._tallozas)

    def _tallozas(self):
        ut, _ = QFileDialog.getOpenFileName(self.window(), "Borítókép választása", "",
                                            "Képek (*.jpg *.jpeg *.png *.webp *.bmp *.gif)")
        if ut:
            self.valasztva.emit(Path(ut))

    def dragEnterEvent(self, e):
        if mime_van_kep(e.mimeData()):
            e.acceptProposedAction()
            self._huzas = True
            self.update()
        else:
            e.ignore()  # nem kép: a szülő csatolmányként veszi fel

    def contextMenuEvent(self, e):
        m = QMenu(self)
        a = m.addAction(ikonok.ikon("kep", SZOVEG2, 16), "Beillesztés a vágólapról",
                        self._beillesztes)
        a.setEnabled(mime_van_kep(QApplication.clipboard().mimeData()))
        if self.kep:
            m.addAction(ikonok.ikon("x", SZOVEG2, 16), "Borító eltávolítása", self.torolve.emit)
        m.exec(e.globalPos())

    def _beillesztes(self):
        kepek = [u for u in mime_fajlok(QApplication.clipboard().mimeData()) if _kepe(u)]
        if kepek:
            self.valasztva.emit(kepek[0])

    def dragLeaveEvent(self, e):
        self._huzas = False
        self.update()

    def dropEvent(self, e):
        self._huzas = False
        self.update()
        kepek = _kepek(e)
        if kepek:
            e.acceptProposedAction()
            self.valasztva.emit(kepek[0])


# ========================================= sorról sorra törő elrendezés
class FolyoElrendezes(QLayout):
    """Balról jobbra rakja az elemeket, és ha nem férnek ki, új sort kezd."""

    def __init__(self, parent=None, tav=8):
        super().__init__(parent)
        self._elemek = []
        self._tav = tav
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._elemek.append(item)

    def count(self):
        return len(self._elemek)

    def itemAt(self, i):
        return self._elemek[i] if 0 <= i < len(self._elemek) else None

    def takeAt(self, i):
        return self._elemek.pop(i) if 0 <= i < len(self._elemek) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._rendez(QRect(0, 0, w, 0), csak_meres=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._rendez(rect, csak_meres=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._elemek:
            s = s.expandedTo(it.minimumSize())
        return s

    def _rendez(self, rect, csak_meres):
        x, y, sor_mag = rect.x(), rect.y(), 0
        for it in self._elemek:
            if it.widget() and it.widget().isHidden():
                continue
            m = it.sizeHint()
            if x + m.width() > rect.right() + 1 and sor_mag > 0:
                x, y = rect.x(), y + sor_mag + self._tav
                sor_mag = 0
            if not csak_meres:
                it.setGeometry(QRect(QPoint(x, y), m))
            x += m.width() + self._tav
            sor_mag = max(sor_mag, m.height())
        return y + sor_mag - rect.y()


# ============================================================ gyors ötlet
class GyorsOtlet(QFrame):
    mentes = Signal(str, str, list, list, object, list)

    def __init__(self, app):
        super().__init__(objectName="gyors")
        self.app = app
        self.setAcceptDrops(True)
        self.csatolmanyok: list[Path] = []
        self.borito: Path | None = None
        l = QVBoxLayout(self)
        l.setContentsMargins(20, 16, 20, 16)
        l.setSpacing(10)
        fej = QHBoxLayout()
        ik = QLabel()
        ik.setPixmap(ikonok.pixmap("otlet", NARANCS_VIL, 18))
        fej.addWidget(ik)
        c = QLabel("Gyors ötlet")
        c.setStyleSheet(f"color: {NARANCS_VIL}; font-weight: 700;")
        fej.addWidget(c)
        fej.addStretch()
        fej.addWidget(QLabel("Borítókép a bal oldali mezőbe · minden más bárhova a dobozra "
                             "= csatolmány · Ctrl/Cmd+V: kép beillesztése", objectName="halvany"))
        l.addLayout(fej)
        kozep = QHBoxLayout()
        kozep.setSpacing(12)
        self.borito_mezo = BoritoMezo(150, 116)
        self.borito_mezo.valasztva.connect(self._borito_be)
        self.borito_mezo.torolve.connect(lambda: self._borito_be(None))
        kozep.addWidget(self.borito_mezo, 0, Qt.AlignTop)
        jobb = QVBoxLayout()
        jobb.setSpacing(10)
        sor = QHBoxLayout()
        sor.setSpacing(10)
        self.cim = SorMezo(placeholderText="Cím, pl. Mini CRT monitor")
        self.cim.setMinimumHeight(40)
        sor.addWidget(self.cim, 3)
        self.cimkek = SorMezo(placeholderText="Címkék vesszővel")
        self.cimkek.setMinimumHeight(40)
        sor.addWidget(self.cimkek, 2)
        self.link = SorMezo(placeholderText="Link (MakerWorld, YouTube…)")
        self.link.setMinimumHeight(40)
        sor.addWidget(self.link, 2)
        jobb.addLayout(sor)
        self.szoveg = SzovegMezo(placeholderText="Írd le az ötletet…")
        self.szoveg.setFixedHeight(66)
        jobb.addWidget(self.szoveg)
        kozep.addLayout(jobb, 1)
        l.addLayout(kozep)
        self._szuro = BeillesztoSzuro(self.beillesztes, self)
        for w in (self.cim, self.cimkek, self.link, self.szoveg):
            w.installEventFilter(self._szuro)
        sor2 = QHBoxLayout()
        sor2.setSpacing(8)
        self.csat_gomb = ikon_gomb("gemkapocs", "Csatolás")
        self.csat_gomb.setFixedHeight(40)
        self.csat_gomb.clicked.connect(self._tallozas)
        sor2.addWidget(self.csat_gomb)
        self.chipek = QHBoxLayout()
        self.chipek.setSpacing(8)
        sor2.addLayout(self.chipek)
        sor2.addStretch()
        ment = ikon_gomb("pipa", "Mentés", fo=True)
        ment.setFixedHeight(40)
        ment.clicked.connect(self._ment)
        sor2.addWidget(ment)
        l.addLayout(sor2)

    def _borito_be(self, ut):
        self.borito = Path(ut) if ut else None
        self.borito_mezo.beallit(self.borito)

    def beillesztes(self):
        """Vágólapról: az első kép a borító (ha még nincs), minden más csatolmány."""
        utak = mime_fajlok(QApplication.clipboard().mimeData())
        if not utak:
            return
        if not self.borito and _kepe(utak[0]):
            self._borito_be(utak.pop(0))
        if utak:
            self._hozzaad(utak)

    def _chipek(self):
        _chipek_kirakasa(self.chipek, self.csatolmanyok, True,
                         lambda u: self.app.megnyit(u), self._csat_le)

    def _csat_le(self, u: Path):
        self.csatolmanyok = [c for c in self.csatolmanyok if c != u]
        QTimer.singleShot(0, self._chipek)

    def _hozzaad(self, utak):
        for u in utak:
            if u.is_file() and u not in self.csatolmanyok:
                self.csatolmanyok.append(u)
        self._chipek()

    def _tallozas(self):
        utak, _ = QFileDialog.getOpenFileNames(self.window(), "Csatolás")
        self._hozzaad([Path(u) for u in utak])

    def _aktiv(self, be: bool):
        self.setProperty("aktiv", be)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, e):
        if mime_van_fajl(e.mimeData()):
            e.acceptProposedAction()
            self._aktiv(True)

    def dragLeaveEvent(self, e):
        self._aktiv(False)

    def dropEvent(self, e):
        self._aktiv(False)
        self._hozzaad(mime_fajlok(e.mimeData()))

    def _ment(self):
        cim = self.cim.text().strip()
        szoveg = self.szoveg.toPlainText().strip()
        link = self.link.text().strip()
        if not cim and not szoveg and not self.csatolmanyok and not self.borito and not link:
            self.cim.setFocus()
            return
        cimkek = [c.strip() for c in self.cimkek.text().split(",") if c.strip()]
        self.mentes.emit(cim, szoveg, cimkek, list(self.csatolmanyok), self.borito,
                         [link] if link else [])

    def urit(self):
        self.cim.clear()
        self.cimkek.clear()
        self.link.clear()
        self.szoveg.clear()
        self.csatolmanyok = []
        self._borito_be(None)
        self._chipek()


# ========================================================= ötlet részletei
class OtletReszlet(QDialog):
    """Egy ötlet megnyitása a programon belül: szöveg, címkék, csatolmányok."""

    TOROLVE, PROJEKT, RESZ = 10, 11, 12

    def __init__(self, app, o: Otlet):
        super().__init__(app)
        self.app, self.o = app, o
        self.setWindowTitle(o.cim)
        self.setMinimumSize(720, 620)
        self.setAcceptDrops(True)
        l = QVBoxLayout(self)
        l.setContentsMargins(28, 22, 28, 20)
        l.setSpacing(10)

        felso = QHBoxLayout()
        felso.setSpacing(18)
        self.borito_mezo = BoritoMezo(208, 156)
        self.borito_mezo.valasztva.connect(self._borito_be)
        self.borito_mezo.torolve.connect(self._borito_le)
        felso.addWidget(self.borito_mezo, 0, Qt.AlignTop)
        jobb = QVBoxLayout()
        jobb.setSpacing(6)
        self.cim = SorMezo(o.cim, objectName="nevmezo")
        jobb.addWidget(self.cim)
        info = QLabel(f"{o.datum}   ·   {o.ut.name}", objectName="halvany")
        info.setStyleSheet(f"color: {HALVANY}; font-size: {9 * BETU:.1f}pt;")
        jobb.addWidget(info)
        jobb.addSpacing(8)
        jobb.addWidget(mezo_cimke("Címkék"))
        self.cimkek = SorMezo(", ".join(o.cimkek), placeholderText="pl. otthon, ajándék")
        self.cimkek.setMinimumHeight(40)
        jobb.addWidget(self.cimkek)
        jobb.addStretch()
        felso.addLayout(jobb, 1)
        l.addLayout(felso)

        l.addSpacing(6)
        l.addWidget(mezo_cimke("Leírás"))
        self.szoveg = SzovegMezo(o.szoveg, placeholderText="Írd le az ötletet…")
        self.szoveg.setMinimumHeight(150)
        l.addWidget(self.szoveg, 1)

        l.addSpacing(6)
        ls = QHBoxLayout()
        ls.addWidget(mezo_cimke("Linkek"))
        ls.addStretch()
        ls.addWidget(QLabel("Kattintás: megnyitás böngészőben", objectName="halvany"))
        l.addLayout(ls)
        self.linkek = list(o.linkek)
        self.link_doboz = QWidget()
        self.link_doboz.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.link_sor = FolyoElrendezes(self.link_doboz, tav=8)
        l.addWidget(self.link_doboz)

        l.addSpacing(6)
        fs = QHBoxLayout()
        fs.addWidget(mezo_cimke("Csatolmányok"))
        fs.addStretch()
        fs.addWidget(QLabel("Kattintás: megnyitás  ·  jobb klikk egy képen: legyen borító",
                            objectName="halvany"))
        l.addLayout(fs)
        self.racs_doboz = QWidget()
        self.racs_doboz.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.racs = FolyoElrendezes(self.racs_doboz, tav=8)
        l.addWidget(self.racs_doboz)

        l.addSpacing(10)
        g = QHBoxLayout()
        g.setSpacing(8)
        t = ikon_gomb("kuka", "Ötlet törlése", nev="veszely")
        t.setIcon(ikonok.ikon("kuka", "#f87171", 16))
        t.clicked.connect(self._torles)
        g.addWidget(t)
        g.addStretch()
        w = ikon_gomb("jegyzet", "Megnyitás Wordben")
        w.clicked.connect(self._word)
        g.addWidget(w)
        v = ikon_gomb("retegek", "Változat projekthez")
        v.setToolTip("Az ötletből egy meglévő projekt (pl. Autós faliórák) új változata lesz")
        v.clicked.connect(self._reszke)
        g.addWidget(v)
        p = ikon_gomb("kocka", "Projektté alakítás")
        p.clicked.connect(self._projektte)
        g.addWidget(p)
        m = ikon_gomb("pipa", "Mentés és bezárás", fo=True)
        m.clicked.connect(self._ment_bezar)
        g.addWidget(m)
        l.addLayout(g)
        # Régi (0.3.3 előtti) ötlet: még nem volt külön borító, a csempén az első
        # képcsatolmány látszott → ez lesz a borító, és kikerül a csatolmányok közül.
        if not o.borito() and o.kepek():
            try:
                o.borito_beallitasa(o.kepek()[0], athelyez=True)
                app.sajat_iras()
            except OSError:
                pass
        self.borito_mezo.beallit(o.borito())
        self._racs_epit()
        self._linkek_epit()
        self._szuro = BeillesztoSzuro(self.beillesztes, self)
        for w in (self.cim, self.cimkek, self.szoveg):
            w.installEventFilter(self._szuro)
        QShortcut(QKeySequence.Paste, self, self.beillesztes)

    # --- linkek
    def _linkek_epit(self):
        while self.link_sor.count():
            w = self.link_sor.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        for u in self.linkek:
            c = LinkChip(u)
            c.torol.connect(self._link_le)
            self.link_sor.addWidget(c)
        self.uj_link = SorMezo(placeholderText="Link beillesztése, majd Enter")
        self.uj_link.setMinimumHeight(40)
        self.uj_link.setFixedWidth(300)
        self.uj_link.returnPressed.connect(self._link_be)
        self.link_sor.addWidget(self.uj_link)
        self.link_doboz.updateGeometry()
        self.link_sor.invalidate()

    def _link_be(self):
        u = self.uj_link.text().strip()
        if u and u not in self.linkek:
            self.linkek.append(u)
            QTimer.singleShot(0, self._linkek_epit)
        else:
            self.uj_link.clear()

    def _link_le(self, u: str):
        self.linkek = [x for x in self.linkek if x != u]
        QTimer.singleShot(0, self._linkek_epit)

    def beillesztes(self):
        utak = mime_fajlok(QApplication.clipboard().mimeData())
        if not utak:
            return
        if not self.o.borito() and _kepe(utak[0]):
            self._borito_be(utak.pop(0))
        if utak:
            self._hozzaad(utak)

    def showEvent(self, e):
        super().showEvent(e)
        sotet_cimsor(self)

    # ---------------------------------------------------------------
    def _racs_epit(self):
        while self.racs.count():
            w = self.racs.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        for u in self.o.csatolmanyok():
            c = CsatChip(u, True, max_szel=300)
            c.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
            c.megnyit.connect(self.app.megnyit)
            c.torol.connect(self._csat_torles)
            if u.suffix.lower() in KEP_KITERJ:
                c.setContextMenuPolicy(Qt.CustomContextMenu)
                c.customContextMenuRequested.connect(
                    lambda pos, u=u, c=c: self._kep_menu(u, c.mapToGlobal(pos)))
            self.racs.addWidget(c)
        csat = ikon_gomb("gemkapocs", "Csatolás")
        csat.setFixedHeight(40)
        csat.clicked.connect(self._tallozas)
        self.racs.addWidget(csat)
        self.racs_doboz.updateGeometry()
        self.racs.invalidate()

    # --- borító
    def _borito_be(self, kep: Path):
        self._ment()
        regi = self.o.borito()
        if regi:
            megnyito.lomtarba(regi)
        try:
            self.o.borito_beallitasa(kep)
        except OSError as e:
            uzen(self, "Nem sikerült a borítót beállítani", str(e))
        self.app.sajat_iras()
        self.borito_mezo.beallit(self.o.borito())

    def _borito_le(self):
        b = self.o.borito()
        if b and not megnyito.lomtarba(b):
            self.o.borito_torlese()
        self.app.sajat_iras()
        self.borito_mezo.beallit(None)

    def _kep_menu(self, u: Path, hol):
        m = QMenu(self)
        m.addAction(ikonok.ikon("kep", SZOVEG2, 16), "Legyen ez a borítókép",
                    lambda: self._csatbol_borito(u))
        m.exec(hol)

    def _csatbol_borito(self, u: Path):
        self._ment()
        regi = self.o.borito()
        if regi:
            megnyito.lomtarba(regi)
        try:
            self.o.borito_beallitasa(u, athelyez=True)
        except OSError as e:
            uzen(self, "Nem sikerült a borítót beállítani", str(e))
        self.app.sajat_iras()
        self.borito_mezo.beallit(self.o.borito())
        QTimer.singleShot(0, self._racs_epit)

    def _valtozott(self) -> bool:
        uj_link = getattr(self, "uj_link", None)
        if uj_link and uj_link.text().strip() and uj_link.text().strip() not in self.linkek:
            self.linkek.append(uj_link.text().strip())  # Enter nélkül is mentjük
        return (self.cim.text().strip() != self.o.cim
                or self._cimkek() != self.o.cimkek
                or self.szoveg.toPlainText().strip() != self.o.szoveg
                or self.linkek != self.o.linkek)

    def _cimkek(self):
        return [c.strip() for c in self.cimkek.text().split(",") if c.strip()]

    def _ment(self) -> bool:
        if not self._valtozott():
            return True
        try:
            self.o.mentes(self.cim.text().strip() or self.o.cim, self._cimkek(),
                          self.szoveg.toPlainText().strip(), list(self.linkek))
        except OSError as e:
            uzen(self, "Nem sikerült menteni", f"Lehet, hogy a jegyzet nyitva van a Wordben.\n\n{e}")
            return False
        self.app.sajat_iras()
        return True

    def _ment_bezar(self):
        if self._ment():
            self.accept()

    def _word(self):
        if self._ment():
            self.app.megnyit(self.o.docx)

    def _hozzaad(self, utak: list[Path]):
        utak = [u for u in utak if u.is_file()]
        if not utak:
            return
        self._ment()
        try:
            self.o.csatolmany_hozzaad(utak)
        except OSError as e:
            uzen(self, "Hiba", str(e))
        self.app.sajat_iras()
        self._racs_epit()

    def _tallozas(self):
        utak, _ = QFileDialog.getOpenFileNames(self, "Csatolás")
        self._hozzaad([Path(u) for u in utak])

    def dragEnterEvent(self, e):
        if mime_van_fajl(e.mimeData()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self._hozzaad(mime_fajlok(e.mimeData()))

    def _csat_torles(self, u: Path):
        if kerdez(self, "Csatolmány törlése", f"A(z) {u.name} a Lomtárba kerül.",
                  igen="Törlés", veszely=True) and torles(self, u):
            self.o._csat_frissit()
            self.app.sajat_iras()
            QTimer.singleShot(0, self._racs_epit)

    def _torles(self):
        if not kerdez(self, "Ötlet törlése",
                      f"A(z) „{self.o.cim}” ötlet a csatolmányaival együtt a Lomtárba kerül.",
                      igen="Törlés", veszely=True):
            return
        if torles(self, self.o.ut):
            self.app.sajat_iras()
            self.done(self.TOROLVE)

    def _projektte(self):
        if self._ment():
            self.done(self.PROJEKT)

    def _reszke(self):
        if self._ment():
            self.done(self.RESZ)


class ReszkeDialog(QDialog):
    """Melyik projekt melyik részévé váljon az ötlet."""

    def __init__(self, parent, o: Otlet, projektek):
        from .vezerlok import ModernCombo, ModernDialog  # noqa: F401
        super().__init__(parent)
        self.setWindowTitle("Változat egy meglévő projekthez")
        self.setMinimumWidth(520)
        self.projektek = projektek
        l = QVBoxLayout(self)
        l.setContentsMargins(28, 24, 28, 22)
        l.setSpacing(10)
        c = QLabel("Változat egy meglévő projekthez")
        c.setStyleSheet(f"font-size: {15 * BETU:.0f}pt; font-weight: 700;")
        l.addWidget(c)
        d = QLabel(f"A(z) „{o.cim}” ötletből a kiválasztott projekt új része lesz. A borító, a "
                   "fájlok és a leírás átkerülnek, az ötlet pedig a projekt _otlet mappájába "
                   "költözik.", wordWrap=True)
        d.setStyleSheet(f"color: {SZOVEG2};")
        l.addWidget(d)
        l.addWidget(mezo_cimke("Projekt"))
        self.projekt = ModernCombo()
        self.projekt.setMinimumHeight(40)
        self.projekt.addItems([("★ " if p.kedvenc else "") + p.nev for p in projektek])
        l.addWidget(self.projekt)
        l.addWidget(mezo_cimke("Mi legyen?"))
        self.tipus = ModernCombo()
        self.tipus.setMinimumHeight(40)
        self.tipus.addItems(["Új változat (pl. új előlap)", "Új közös alkatrész"])
        l.addWidget(self.tipus)
        l.addSpacing(8)
        g = QHBoxLayout()
        g.addStretch()
        m = QPushButton("Mégse")
        m.setMinimumHeight(38)
        m.clicked.connect(self.reject)
        g.addWidget(m)
        ok = ikon_gomb("pipa", "Létrehozás", fo=True)
        ok.clicked.connect(self.accept)
        g.addWidget(ok)
        l.addLayout(g)

    def showEvent(self, e):
        super().showEvent(e)
        sotet_cimsor(self)

    def valasztas(self):
        return (self.projektek[self.projekt.currentIndex()],
                "valtozat" if self.tipus.currentIndex() == 0 else "alkatresz")


# =================================================================== oldal
class OtletekOldal(QWidget):
    projekt_lett = Signal(object)

    def __init__(self, app):
        super().__init__(objectName="oldal")
        self.app = app
        fo = QVBoxLayout(self)
        fo.setContentsMargins(32, 28, 32, 12)
        fo.setSpacing(18)

        fej = QHBoxLayout()
        cimek = QVBoxLayout()
        cimek.setSpacing(0)
        cimek.addWidget(QLabel("Ötletek", objectName="cim"))
        self.alcim = QLabel("", objectName="halvany")
        cimek.addWidget(self.alcim)
        fej.addLayout(cimek, 1)
        self.kereso = KeresoMezo("Keresés az ötletekben…")
        self.kereso.setFixedWidth(340)
        self.kereso.textChanged.connect(self.szur)
        fej.addWidget(self.kereso)
        # ötletcsomag: átvitel az On My Own Way-be és vissza (ha rossz helyre írtad)
        atv = QPushButton("⇅  Export / Import")
        atv.setMinimumHeight(40)
        atv.setStyleSheet("QPushButton::menu-indicator { width: 0; image: none; }")
        atv.setCursor(Qt.PointingHandCursor)
        atv.setToolTip("Ötletek átvitele .otletek fájlban – pl. az On My Own Way-be és vissza")
        m = QMenu(atv)
        m.addAction(ikonok.ikon("kulso", SZOVEG2, 16), "Exportálás… (pl. az On My Own Way-be)", self._exportal)
        m.addAction(ikonok.ikon("mappa_nyit", SZOVEG2, 16), "Importálás… (.otletek fájlból)", self._importal)
        atv.setMenu(m)
        fej.addWidget(atv)
        fo.addLayout(fej)

        self.gyors = GyorsOtlet(app)
        self.gyors.mentes.connect(self._uj)
        fo.addWidget(self.gyors)
        QShortcut(QKeySequence.Paste, self, self.gyors.beillesztes)

        self.aktiv_cimke = ""
        self.cimke_doboz = QWidget()
        self.cimke_doboz.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.cimke_sor = FolyoElrendezes(self.cimke_doboz, tav=6)
        fo.addWidget(self.cimke_doboz)

        self.lista = QListWidget(objectName="racs")
        self.lista.setViewMode(QListWidget.IconMode)
        self.kartya = OtletKartya(self.lista)
        self.lista.setItemDelegate(self.kartya)
        self.lista.setGridSize(QSize(OtletKartya.W, OtletKartya.H))
        self.lista.setResizeMode(QListWidget.Adjust)
        self.lista.setMovement(QListWidget.Static)
        self.lista.setUniformItemSizes(True)
        self.lista.setMouseTracking(True)
        self.lista.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.lista.verticalScrollBar().setSingleStep(24)
        self.lista.itemDoubleClicked.connect(lambda it: self.reszletek(it.data(Qt.UserRole)))
        self.lista.setContextMenuPolicy(Qt.CustomContextMenu)
        self.lista.customContextMenuRequested.connect(self._menu)
        self.lista.viewport().installEventFilter(self)
        fo.addWidget(self.lista, 1)
        self.ures = UresAllapot("otlet", "Még nincs ötlet", "Írd be az elsőt fent, és nyomj "
                                "a Mentés gombra.", [])
        fo.addWidget(self.ures, 1)
        self.ures.hide()

    def frissit(self, otletek=None):
        self.lista.setUpdatesEnabled(False)
        self.lista.clear()
        for o in (otletek if otletek is not None else self.app.tarolo.otletek()):
            it = QListWidgetItem()
            it.setData(Qt.UserRole, o)
            it.setSizeHint(QSize(OtletKartya.W, OtletKartya.H))
            self.lista.addItem(it)
        self._cimkesav()
        self.szur()
        self.lista.setUpdatesEnabled(True)

    # --- kattintható címkék
    def _osszes_cimke(self) -> list[str]:
        db: dict[str, list] = {}
        for i in range(self.lista.count()):
            for c in self.lista.item(i).data(Qt.UserRole).cimkek:
                db.setdefault(c.lower(), [c, 0])[1] += 1
        return [v[0] for v in sorted(db.values(), key=lambda v: (-v[1], v[0].lower()))]

    def _cimkesav(self):
        while self.cimke_sor.count():
            w = self.cimke_sor.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        cimkek = self._osszes_cimke()
        if self.aktiv_cimke.lower() not in {c.lower() for c in cimkek}:
            self.aktiv_cimke = ""
        self.cimke_doboz.setVisible(bool(cimkek))
        for c in cimkek:
            b = QPushButton("#" + c, objectName="cimkegomb")
            b.setCheckable(True)
            b.setChecked(c.lower() == self.aktiv_cimke.lower())
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(30)
            b.setStyleSheet(
                f"QPushButton#cimkegomb {{ background: {KARTYA2}; color: {SZOVEG2}; border: 1px solid "
                f"{KERET}; border-radius: 15px; padding: 0 12px; }}"
                f"QPushButton#cimkegomb:hover {{ border-color: {NARANCS}; }}"
                f"QPushButton#cimkegomb:checked {{ background: {NARANCS}; color: #1a1208; "
                f"border-color: {NARANCS}; font-weight: 700; }}")
            b.clicked.connect(lambda _=False, c=c: self.cimke_valt(c))
            self.cimke_sor.addWidget(b)
        self.cimke_doboz.updateGeometry()
        self.cimke_sor.invalidate()

    def cimke_valt(self, c: str):
        self.aktiv_cimke = "" if c.lower() == self.aktiv_cimke.lower() else c
        for i in range(self.cimke_sor.count()):
            w = self.cimke_sor.itemAt(i).widget()
            if isinstance(w, QPushButton):
                w.setChecked(w.text()[1:].lower() == self.aktiv_cimke.lower())
        self.szur()

    def eventFilter(self, obj, ev):
        if obj is self.lista.viewport() and ev.type() in (QEvent.MouseMove,
                                                         QEvent.MouseButtonRelease):
            pos = ev.position().toPoint()
            talalt = self._cimke_alatta(pos)
            if ev.type() == QEvent.MouseMove:
                self.lista.viewport().setCursor(Qt.PointingHandCursor if talalt else Qt.ArrowCursor)
            elif talalt and ev.button() == Qt.LeftButton:
                self.cimke_valt(talalt)
                return True
        return super().eventFilter(obj, ev)

    def _cimke_alatta(self, pos) -> str:
        it = self.lista.itemAt(pos)
        if not it:
            return ""
        o = it.data(Qt.UserRole)
        for r, c in self.kartya.cimke_teruletek(QRectF(self.lista.visualItemRect(it)), o,
                                                self.lista.font()):
            if r.contains(pos):
                return c
        return ""

    def szur(self):
        s = self.kereso.text().strip().lower()
        n = 0
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            o: Otlet = it.data(Qt.UserRole)
            ok = ((not s or s in f"{o.cim} {o.szoveg} {' '.join(o.cimkek)} "
                   f"{' '.join(o.linkek)}".lower())
                  and (not self.aktiv_cimke
                       or self.aktiv_cimke.lower() in (c.lower() for c in o.cimkek)))
            it.setHidden(not ok)
            n += ok
        self.kartya.aktiv_cimke = self.aktiv_cimke
        self.lista.viewport().update()
        self.alcim.setText(f"{self.lista.count()} ötlet"
                           + (f"  ·  szűrve: #{self.aktiv_cimke} ({n})" if self.aktiv_cimke else ""))
        self.lista.setVisible(n > 0)
        self.ures.setVisible(n == 0)

    def _exportal(self):
        from .otlet_atvitel import exportal
        if exportal(self, self.app.tarolo):
            self.app.sajat_iras()
            self.app.frissit_mind()

    def _importal(self):
        from .otlet_atvitel import importal
        db = importal(self, self.app.tarolo)
        if db:
            self.app.sajat_iras()
            self.app.frissit_mind()
            uzen(self, "Importálás kész", f"{db} ötlet bekerült az Ötletek közé.")

    def _uj(self, cim, szoveg, cimkek, csat, borito=None, linkek=None):
        try:
            o = self.app.tarolo.uj_otlet(cim, szoveg, cimkek, csat, borito, linkek)
        except OSError as e:
            uzen(self, "Nem sikerült menteni", str(e))
            return
        self.gyors.urit()
        self.app.statusz(f"Ötlet mentve: {o.ut.name}")
        self.app.sajat_iras()
        self.app.frissit_mind()

    def reszletek(self, o: Otlet):
        d = OtletReszlet(self.app, o)
        eredmeny = d.exec()
        if eredmeny == OtletReszlet.PROJEKT:
            self._projektte(o, kerdes=False)
            return
        if eredmeny == OtletReszlet.RESZ:
            self._reszke(o)
            return
        self.app.frissit_mind()

    def _reszke(self, o: Otlet):
        projektek = [p for p in self.app.tarolo.projektek() if p.osszetett]
        if not projektek:
            uzen(self, "Nincs összetett projekt",
                 "Változatot csak olyan projekthez lehet adni, amelynek már vannak változatai "
                 "vagy közös alkatrészei (pl. Autós faliórák).")
            self.app.frissit_mind()
            return
        d = ReszkeDialog(self, o, projektek)
        if d.exec() != QDialog.Accepted:
            self.app.frissit_mind()
            return
        p, tipus = d.valasztas()
        try:
            r = self.app.tarolo.otletbol_resz(o, p, tipus)
        except OSError as e:
            uzen(self, "Hiba", str(e))
            return
        self.app.sajat_iras()
        self.app.frissit_mind()
        self.app.statusz(f"„{r.get('nev')}” új {'változat' if tipus == 'valtozat' else 'közös alkatrész'}"
                         f" lett itt: {p.nev}")
        p.ujratolt()
        self.projekt_lett.emit(p)

    def _projektte(self, o: Otlet, kerdes=True):
        if kerdes and not kerdez(
                self, "Projektté alakítás",
                f"A(z) „{o.cim}” ötletből projekt lesz. A csatolmányok bekerülnek a projekt "
                "mappájába, a borítókép (ha nincs, az első kép) lesz a projekt borítója, az eredeti jegyzet pedig a projekt "
                "_otlet almappájába kerül.", igen="Projekt létrehozása"):
            return
        try:
            p = self.app.tarolo.otletbol_projekt(o)
        except OSError as e:
            uzen(self, "Hiba", str(e))
            return
        self.app.sajat_iras()
        self.app.frissit_mind()
        self.projekt_lett.emit(p)

    def _torles(self, o: Otlet):
        if kerdez(self, "Ötlet törlése",
                  f"A(z) „{o.cim}” ötlet a csatolmányaival együtt a Lomtárba kerül.",
                  igen="Törlés", veszely=True) and torles(self, o.ut):
            self.app.statusz(f"„{o.cim}” a Lomtárba került")
            self.app.sajat_iras()
            self.app.frissit_mind()

    def _menu(self, pos):
        it = self.lista.itemAt(pos)
        if not it:
            return
        o: Otlet = it.data(Qt.UserRole)
        I = lambda n: ikonok.ikon(n, SZOVEG2, 16)  # noqa: E731
        m = QMenu(self)
        m.addAction(I("kulso"), "Megnyitás", lambda: self.reszletek(o))
        m.addAction(I("jegyzet"), "Megnyitás Wordben", lambda: self.app.megnyit(o.docx))
        m.addAction(I("kocka"), "Projektté alakítás", lambda: self._projektte(o))
        m.addAction(I("retegek"), "Változat egy meglévő projekthez…", lambda: self._reszke(o))
        m.addAction(I("mappa_nyit"), "Megjelenítés a mappában", lambda: megnyito.mutat_mappaban(o.ut))
        m.addSeparator()
        m.addAction(ikonok.ikon("kuka", "#f87171", 16), "Ötlet törlése…", lambda: self._torles(o))
        m.exec(self.lista.mapToGlobal(pos))
