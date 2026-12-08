"""Saját vezérlők: menügomb, keresőmező, kártyák, sötét párbeszédablakok."""
from __future__ import annotations

import datetime
import shutil
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QListView,
                               QPlainTextEdit, QPushButton,
                               QStyledItemDelegate, QStyle, QVBoxLayout,
                               QWidget)

from . import ikonok
from .stilus import (BETU, ALLAPOT_SZIN, FORMATUM_SZIN, HALVANY, KARTYA, KARTYA2,
                     KARTYA_HOVER, KERET, NARANCS, NARANCS_VIL, SZOVEG,
                     SZOVEG2, helyettesito, kep_betoltese, kitolt, pirula,
                     sotet_cimsor, szin_nevbol)
from .tarolo import ALLAPOTOK, KEP_KITERJ


# ====================================================== fájltípus ikon
def fajl_ikon_adat(fajl: Path) -> tuple[str, str]:
    kit = fajl.suffix.lower()
    K = kit[1:].upper()
    if kit in KEP_KITERJ:
        return "kep", "#a5b4fc"
    if K in FORMATUM_SZIN:
        return "kocka", FORMATUM_SZIN[K]
    if kit in {".doc", ".docx", ".odt", ".rtf"}:
        return "jegyzet", "#60a5fa"
    if kit == ".pdf":
        return "jegyzet", "#f87171"
    if kit in {".xls", ".xlsx", ".csv", ".ods"}:
        return "racs", "#4ade80"
    if kit in {".txt", ".md"}:
        return "jegyzet", SZOVEG2
    return "jegyzet", HALVANY


def fajl_ikon(fajl: Path, meret=16):
    n, sz = fajl_ikon_adat(fajl)
    return ikonok.ikon(n, sz, meret)


# ============================================== szövegmezők fájlejtéssel
class SorMezo(QLineEdit):
    """Ráhúzott fájl NEM kerül be szövegként – a szülő (csatolás) kapja meg."""
    def dragEnterEvent(self, e):
        e.ignore() if e.mimeData().hasUrls() else super().dragEnterEvent(e)


class SzovegMezo(QPlainTextEdit):
    def dragEnterEvent(self, e):
        e.ignore() if e.mimeData().hasUrls() else super().dragEnterEvent(e)

    def canInsertFromMimeData(self, m):
        return False if m.hasUrls() else super().canInsertFromMimeData(m)


# ======================================================= csatolmány chip
class CsatChip(QFrame):
    """Lekerekített doboz: fájltípus ikon + név (+ opcionális X)."""
    megnyit = Signal(Path)
    torol = Signal(Path)

    def __init__(self, ut: Path, torolheto=True, max_szel=230):
        super().__init__(objectName="csatchip")
        self.ut = Path(ut)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{self.ut.name}\n\nKattintás: megnyitás")
        self.setFixedHeight(40)
        self.setMaximumWidth(max_szel)
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 0, 4 if torolheto else 12, 0)
        h.setSpacing(8)
        ik = QLabel()
        n, sz = fajl_ikon_adat(self.ut)
        ik.setPixmap(ikonok.pixmap(n, sz, 18))
        ik.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(ik)
        nev = QLabel()
        nev.setAttribute(Qt.WA_TransparentForMouseEvents)
        nev.setStyleSheet(f"color: {SZOVEG2}; background: transparent;")
        fm = nev.fontMetrics()
        nev.setText(fm.elidedText(self.ut.name, Qt.ElideMiddle, max_szel - (104 if torolheto else 64)))
        h.addWidget(nev, 1)
        if torolheto:
            x = QPushButton(objectName="ikongomb")
            x.setIcon(ikonok.ikon("x", HALVANY, 14))
            x.setFixedSize(28, 28)
            x.setToolTip("Eltávolítás")
            x.setCursor(Qt.PointingHandCursor)
            x.clicked.connect(lambda: self.torol.emit(self.ut))
            h.addWidget(x)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.megnyit.emit(self.ut)


# ============================================================== törlés
def torles(parent, ut: Path) -> bool:
    """Lomtárba tesz; ha az nem megy, külön megerősítéssel véglegesen töröl."""
    from . import megnyito
    if megnyito.lomtarba(ut):
        return True
    if not kerdez(parent, "A Lomtár nem érhető el",
                  f"A(z) {ut.name} nem tehető a Lomtárba. Töröljem véglegesen?\n\n"
                  "Ha a fő mappa a Google Drive-on van, a Drive Kukájában még 30 napig "
                  "visszaállítható.", igen="Végleges törlés", veszely=True):
        return False
    try:
        if ut.is_dir():
            shutil.rmtree(ut)
        else:
            ut.unlink()
    except OSError as e:
        uzen(parent, "Nem sikerült törölni",
             "Lehet, hogy egy fájl nyitva van egy másik programban (pl. Bambu Studio, Word). "
             f"Zárd be, és próbáld újra.\n\n{e}")
        return False
    return True


# ============================================================ legördülő
class ModernCombo(QComboBox):
    """Lefelé nyíló, lekerekített lista – szögletes ablakkeret nélkül."""

    def __init__(self, editable=False):
        super().__init__()
        self.setEditable(editable)
        self.setView(QListView())
        self.view().setVerticalScrollMode(QListView.ScrollPerPixel)
        tarolo = self.view().window()
        tarolo.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        tarolo.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumHeight(40)
        self.setCursor(Qt.PointingHandCursor)

    def showPopup(self):
        super().showPopup()
        # mindig a mező ALÁ, 4 px réssel
        t = self.view().window()
        lent = self.mapToGlobal(self.rect().bottomLeft())
        t.move(lent.x(), lent.y() + 4)
        t.setMinimumWidth(self.width())


# ================================================================ menügomb
class NavGomb(QPushButton):
    def __init__(self, ikon_nev: str, szoveg: str, db: int | None = None):
        super().__init__(objectName="nav")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(40)
        self.ikon_nev = ikon_nev
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 0, 12, 0)
        h.setSpacing(12)
        self.ik = QLabel()
        self.ik.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.szov = QLabel(szoveg)
        self.szov.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.db = QLabel("" if db is None else str(db))
        self.db.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(self.ik)
        h.addWidget(self.szov, 1)
        h.addWidget(self.db)
        self.toggled.connect(self._szinez)
        self._szinez(False)

    def darab(self, n: int | None):
        self.db.setText("" if n is None else str(n))

    def _szinez(self, be: bool):
        szin = NARANCS_VIL if be else SZOVEG2
        self.ik.setPixmap(ikonok.pixmap(self.ikon_nev, szin, 18))
        suly = "600" if be else "400"
        self.szov.setStyleSheet(f"color: {szin}; font-weight: {suly}; background: transparent;")
        self.db.setStyleSheet(f"color: {NARANCS_VIL if be else HALVANY}; background: transparent;")


# ============================================================== keresőmező
class KeresoMezo(QLineEdit):
    def __init__(self, hely: str):
        super().__init__(objectName="kereso", placeholderText=hely)
        self.setClearButtonEnabled(True)
        self.setMinimumHeight(40)
        ik = QLabel(self)
        ik.setPixmap(ikonok.pixmap("kereses", HALVANY, 16))
        ik.move(13, 12)
        ik.setAttribute(Qt.WA_TransparentForMouseEvents)


def ikon_gomb(ikon_nev: str, szoveg: str = "", fo=False, nev=None) -> QPushButton:
    b = QPushButton(szoveg, objectName=nev or ("fo" if fo else ""))
    b.setIcon(ikonok.ikon(ikon_nev, "#1a1208" if fo else SZOVEG2, 16))
    b.setIconSize(QSize(16, 16))
    b.setCursor(Qt.PointingHandCursor)
    b.setMinimumHeight(38)
    return b


def mezo_cimke(szoveg: str) -> QLabel:
    return QLabel(szoveg.upper(), objectName="mezocimke")


# ======================================================= projekt kártya
def csillag_ut(kozep: QPointF, R: float) -> QPainterPath:
    ut = QPainterPath()
    import math as _m
    for i in range(10):
        r = R if i % 2 == 0 else R * 0.45
        a = _m.radians(-90 + i * 36)
        pt = QPointF(kozep.x() + r * _m.cos(a), kozep.y() + r * _m.sin(a))
        ut.moveTo(pt) if i == 0 else ut.lineTo(pt)
    ut.closeSubpath()
    return ut


class ProjektKartya(QStyledItemDelegate):
    W, H, BORITO = 252, 268, 156

    @staticmethod
    def csillag_terulet(rect) -> QRectF:
        r = QRectF(rect).adjusted(8, 8, -8, -8)
        return QRectF(r.x() + 10, r.y() + 10, 32, 32)

    def sizeHint(self, opt, idx):
        return QSize(self.W, self.H)

    def paint(self, p: QPainter, opt, idx):
        proj = idx.data(Qt.UserRole)
        if proj is None:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(opt.rect).adjusted(8, 8, -8, -8)
        hover = opt.state & QStyle.State_MouseOver
        kijelolt = opt.state & QStyle.State_Selected
        ut = QPainterPath()
        ut.addRoundedRect(r, 14, 14)
        p.fillPath(ut, QColor(KARTYA_HOVER if hover else KARTYA))

        p.save()
        p.setClipPath(ut)
        b = QRectF(r.x(), r.y(), r.width(), self.BORITO)
        ossz = proj.osszegzes
        k = kep_betoltese(ossz["borito"])
        if k:
            kitolt(p, k, b)
        else:
            helyettesito(p, b, proj.nev)
        p.restore()

        hatter, elo = ALLAPOT_SZIN.get(proj.allapot, ALLAPOT_SZIN["Tervezve"])
        f = QFont(p.font())
        f.setPointSizeF(8 * BETU)
        f.setBold(True)
        p.setFont(f)
        tw = p.fontMetrics().horizontalAdvance(proj.allapot) + 18
        pirula(p, r.right() - tw - 10, r.y() + 10, proj.allapot, hatter, elo)
        # csillag: kedvencnél mindig, egyébként csak ha fölötte az egér
        if proj.kedvenc or hover:
            cs = self.csillag_terulet(opt.rect)
            kor = QPainterPath()
            kor.addEllipse(cs)
            p.fillPath(kor, QColor(0, 0, 0, 120))
            ut2 = csillag_ut(cs.center(), 10)
            if proj.kedvenc:
                p.fillPath(ut2, QColor("#fbbf24"))
            else:
                p.setPen(QPen(QColor("#ffffff"), 1.5))
                p.setBrush(Qt.NoBrush)
                p.drawPath(ut2)

        y = r.y() + self.BORITO + 12
        f = QFont(p.font())
        f.setPointSizeF(11 * BETU)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(SZOVEG))
        nev = p.fontMetrics().elidedText(proj.nev, Qt.ElideRight, int(r.width() - 28))
        p.drawText(QRectF(r.x() + 14, y, r.width() - 28, 22), Qt.AlignLeft | Qt.AlignVCenter, nev)

        f.setPointSizeF(9 * BETU)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(HALVANY))
        gy = proj.adat.get("gyujtemeny") or "Nincs gyűjtemény"
        if ossz.get("valtozatok"):
            alsor = f"{gy}  ·  {ossz['valtozatok']} változat"
        else:
            alsor = f"{gy}  ·  {ossz['verziok']} verzió"
        p.drawText(QRectF(r.x() + 14, y + 22, r.width() - 28, 18),
                   Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(alsor, Qt.ElideRight, int(r.width() - 28)))

        x = r.x() + 14
        cy = y + 48
        formatumok = ossz["formatumok"] or ["NINCS FÁJL"]
        for fm in formatumok[:5]:
            szin = QColor(FORMATUM_SZIN.get(fm, HALVANY))
            h = QColor(szin)
            h.setAlpha(38)
            x += pirula(p, x, cy, fm, h.name(QColor.HexArgb), szin.name(), 7, True, 20) + 6

        if kijelolt or hover:
            p.setPen(QPen(QColor(NARANCS if kijelolt else "#3a3f4a"), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, 14, 14)
        else:
            p.setPen(QPen(QColor(KERET), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, 14, 14)
        p.restore()


# ========================================================== ötlet kártya
class OtletKartya(QStyledItemDelegate):
    W, H, FELSO = 276, 252, 112
    aktiv_cimke = ""

    def cimke_teruletek(self, rect: QRectF, o, alap_betu) -> list:
        """A csempén rajzolt címkék helye (kattintáshoz) – ugyanaz, mint a paint()-ben."""
        r = QRectF(rect).adjusted(8, 8, -8, -8)
        f = QFont(alap_betu)
        f.setPointSizeF(8 * BETU)
        f.setBold(False)
        fm = QFontMetrics(f)
        x, cy, out = r.x() + 14, r.bottom() - 34, []
        for c in o.cimkek[:3]:
            w = fm.horizontalAdvance("#" + c) + 18
            out.append((QRectF(x, cy, w, 22), c))
            x += w + 6
        return out

    def sizeHint(self, opt, idx):
        return QSize(self.W, self.H)

    def paint(self, p: QPainter, opt, idx):
        o = idx.data(Qt.UserRole)
        if o is None:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(opt.rect).adjusted(8, 8, -8, -8)
        hover = opt.state & QStyle.State_MouseOver
        ut = QPainterPath()
        ut.addRoundedRect(r, 14, 14)
        p.fillPath(ut, QColor(KARTYA_HOVER if hover else KARTYA))

        felso = QRectF(r.x(), r.y(), r.width(), self.FELSO)
        k = kep_betoltese(o.kartyakep())
        p.save()
        p.setClipPath(ut)
        if k:
            kitolt(p, k, felso)
        else:
            helyettesito(p, felso, o.cim, "otlet")
        p.restore()
        if o.teszt:
            pirula(p, r.x() + 10, r.y() + 10, "TESZT", "#3b0764", "#e9d5ff")

        x0, w0 = r.x() + 14, r.width() - 28
        y = r.y() + self.FELSO + 10
        f = QFont(p.font())
        f.setPointSizeF(11 * BETU)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(SZOVEG))
        p.drawText(QRectF(x0, y, w0, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(o.cim, Qt.ElideRight, int(w0)))
        f.setPointSizeF(9 * BETU)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(SZOVEG2))
        fm = p.fontMetrics()
        szoveg = o.szoveg.replace("\n", " ") or "—"
        sorok, maradek = [], szoveg
        for i in range(2):
            if not maradek:
                break
            if fm.horizontalAdvance(maradek) <= w0:
                sorok.append(maradek)
                maradek = ""
                break
            n = len(maradek)
            while n > 1 and fm.horizontalAdvance(maradek[:n]) > w0:
                n -= 1
            vag = maradek[:n].rfind(" ")
            n = vag if vag > n // 2 else n
            sorok.append(maradek[:n])
            maradek = maradek[n:].lstrip()
        if maradek and sorok:
            sorok[-1] = fm.elidedText(sorok[-1] + " " + maradek, Qt.ElideRight, int(w0))
        for i, s in enumerate(sorok):
            p.drawText(QRectF(x0, y + 26 + i * 19, w0, 19), Qt.AlignLeft | Qt.AlignVCenter, s)

        cy = r.bottom() - 34
        x = x0
        for c in o.cimkek[:3]:
            aktiv = self.aktiv_cimke and c.lower() == self.aktiv_cimke.lower()
            x += pirula(p, x, cy, "#" + c, NARANCS if aktiv else KARTYA2,
                        "#1a1208" if aktiv else SZOVEG2, 8, False, 22) + 6
        f.setPointSizeF(8 * BETU)
        p.setFont(f)
        p.setPen(QColor(HALVANY))
        jobb = o.datum
        n = len(o.csatolmanyok())
        if n:
            p.drawPixmap(int(r.right() - 14 - p.fontMetrics().horizontalAdvance(jobb) - 40),
                         int(cy + 3), ikonok.pixmap("gemkapocs", HALVANY, 15))
            p.drawText(QRectF(r.right() - 14 - p.fontMetrics().horizontalAdvance(jobb) - 24,
                              cy, 20, 22), Qt.AlignLeft | Qt.AlignVCenter, str(n))
        p.drawText(QRectF(x0, cy, w0, 22), Qt.AlignRight | Qt.AlignVCenter, jobb)

        p.setPen(QPen(QColor("#3a3f4a" if hover else KERET), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 14, 14)
        p.restore()


# ================================================== párbeszédablakok
class ModernDialog(QDialog):
    """Sötét ablak: nagy cím, opcionális leírás, tartalom, gombsor."""

    def __init__(self, parent, cim: str, leiras: str = "", ok="Rendben",
                 megse: str | None = "Mégse", veszely=False, szelesseg=460):
        super().__init__(parent)
        self.setWindowTitle(cim)
        self.setMinimumWidth(szelesseg)
        l = QVBoxLayout(self)
        l.setContentsMargins(28, 24, 28, 22)
        l.setSpacing(14)
        c = QLabel(cim)
        c.setStyleSheet("font-size: 15pt; font-weight: 700;")
        l.addWidget(c)
        if leiras:
            d = QLabel(leiras, objectName="halvany", wordWrap=True)
            d.setStyleSheet(f"color: {SZOVEG2}; font-size: 10pt; line-height: 140%;")
            l.addWidget(d)
        self.torzs = QVBoxLayout()
        self.torzs.setSpacing(6)
        l.addLayout(self.torzs)
        l.addSpacing(6)
        g = QHBoxLayout()
        g.addStretch()
        if megse:
            b = QPushButton(megse)
            b.setMinimumHeight(38)
            b.clicked.connect(self.reject)
            g.addWidget(b)
        self.ok_gomb = QPushButton(ok, objectName="veszely" if veszely else "fo")
        self.ok_gomb.setMinimumHeight(38)
        self.ok_gomb.setDefault(True)
        self.ok_gomb.clicked.connect(self._ok)
        g.addWidget(self.ok_gomb)
        l.addLayout(g)

    def showEvent(self, e):
        super().showEvent(e)
        if not self.property("_sotet"):
            self.setProperty("_sotet", True)
            sotet_cimsor(self)

    def mezo(self, cimke: str, w: QWidget):
        self.torzs.addSpacing(6)
        self.torzs.addWidget(mezo_cimke(cimke))
        self.torzs.addWidget(w)
        return w

    def ellenoriz(self) -> bool:
        return True

    def _ok(self):
        if self.ellenoriz():
            self.accept()


def kerdez(parent, cim, szoveg, igen="Igen", veszely=False) -> bool:
    return ModernDialog(parent, cim, szoveg, ok=igen, veszely=veszely).exec() == QDialog.Accepted


def uzen(parent, cim, szoveg):
    ModernDialog(parent, cim, szoveg, ok="Rendben", megse=None).exec()


def szoveget_ker(parent, cim, cimke, alap="") -> tuple[str, bool]:
    d = ModernDialog(parent, cim, ok="Mentés")
    m = d.mezo(cimke, QLineEdit(alap))
    m.setMinimumHeight(40)
    m.selectAll()
    ok = d.exec() == QDialog.Accepted
    return m.text().strip(), ok


class UjProjektDialog(ModernDialog):
    def __init__(self, parent, gyujtemenyek: list[str], gyujtemeny=""):
        super().__init__(parent, "Új projekt",
                         "Létrejön a projekt mappája a v1 verzióval, az adatlappal "
                         "és egy Word jegyzettel.", ok="Létrehozás")
        self.nev = self.mezo("Név", QLineEdit(placeholderText="pl. Teknős figura"))
        self.gyujt = self.mezo("Gyűjtemény", ModernCombo(editable=True))
        self.gyujt.addItems([""] + gyujtemenyek)
        self.gyujt.setCurrentText(gyujtemeny)
        self.gyujt.lineEdit().setPlaceholderText("pl. Figurák (nem kötelező)")
        self.allapot = self.mezo("Állapot", ModernCombo())
        self.allapot.addItems(ALLAPOTOK)
        for w in (self.nev, self.gyujt, self.allapot):
            w.setMinimumHeight(40)
        self.nev.setFocus()

    def ellenoriz(self):
        if not self.nev.text().strip():
            self.nev.setFocus()
            return False
        return True


class BeallitasokDialog(ModernDialog):

    def __init__(self, parent, b: dict, elso=False, verzio="", kalk=None):
        super().__init__(
            parent, "Üdv az IdeaForge-ban!" if elso else "Beállítások",
            ("Válaszd ki a fő mappát – ugyanazt a Google Drive-os 3D_Muhely mappát, amit a "
             "többi gépeden is használsz, így minden géped ugyanazt látja. "
             + ("Macen a Finderben: Google Drive → Saját meghajtó → 3D_Muhely. Lent már "
                "beírtam, ha megtaláltam." if __import__("platform").system() == "Darwin" else
                "Windowson pl. C:\\Users\\…\\Saját meghajtó\\3D_Muhely."))
            if elso else "", ok="Mentés", szelesseg=640)
        from . import beallitasok
        self.fo = QLineEdit(b.get("fo_mappa") or beallitasok.drive_javaslat())
        self.mezo("Fő mappa", self._tallozo(self.fo, True))
        self.bambu = QLineEdit(b.get("bambu", ""))
        import platform as _pl
        self.bambu.setPlaceholderText("/Applications/BambuStudio.app" if _pl.system() == "Darwin"
                                      else r"C:\Program Files\Bambu Studio\bambu-studio.exe")
        self.mezo("Bambu Studio", self._tallozo(self.bambu, False))
        self.kalk_mezok: dict[str, QLineEdit] = {}
        if kalk is not None:
            from . import kalkulacio
            from PySide6.QtWidgets import QGridLayout
            self.torzs.addSpacing(14)
            self.torzs.addWidget(mezo_cimke("Árkalkuláció  ·  közös minden gépen"))
            g = QGridLayout()
            g.setHorizontalSpacing(14)
            g.setVerticalSpacing(4)
            for i, (kulcs, cimke, _, egyseg) in enumerate(kalkulacio.MEZOK):
                sor, osz = divmod(i, 2)
                c = QLabel(f"{cimke} ({egyseg})")
                c.setStyleSheet(f"color: {HALVANY}; font-size: 8.5pt;")
                m = QLineEdit(f"{kalk.get(kulcs, 0):g}")
                m.setMinimumHeight(36)
                self.kalk_mezok[kulcs] = m
                g.addWidget(c, sor * 2, osz)
                g.addWidget(m, sor * 2 + 1, osz)
            self.torzs.addLayout(g)
        if not elso:
            v = QLabel(f"IdeaForge {verzio}", objectName="halvany")
            self.torzs.addSpacing(10)
            self.torzs.addWidget(v)

    def _tallozo(self, mezo: QLineEdit, mappa: bool) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        mezo.setMinimumHeight(40)
        h.addWidget(mezo, 1)
        b = ikon_gomb("mappa_nyit", "Tallózás")

        def tallo():
            if mappa:
                ut = QFileDialog.getExistingDirectory(self, "Fő mappa", mezo.text())
            else:
                import platform as _pl
                if _pl.system() == "Darwin":
                    ut, _ = QFileDialog.getOpenFileName(
                        self, "Bambu Studio", "/Applications", "Alkalmazás (*.app)")
                else:
                    ut, _ = QFileDialog.getOpenFileName(
                        self, "bambu-studio.exe", mezo.text(), "Program (*.exe);;Minden (*)")
            if ut:
                mezo.setText(str(Path(ut)))
        b.clicked.connect(tallo)
        h.addWidget(b)
        return w

    def ellenoriz(self):
        if not self.fo.text().strip():
            self.fo.setFocus()
            return False
        return True

    def ertekek(self) -> dict:
        return {"fo_mappa": self.fo.text().strip(), "bambu": self.bambu.text().strip()}

    def kalk_ertekek(self) -> dict:
        from . import kalkulacio
        out = {}
        for k, m in self.kalk_mezok.items():
            v = kalkulacio.szam(m.text())
            if v is not None:
                out[k] = v
        return out


def ido_szoveg(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts).strftime("%Y. %m. %d. %H:%M")
