"""Gyorskereső (Ctrl+K / Cmd+K): egyetlen mező, ami egyszerre keres a projektekben,
a változatokban/alkatrészekben, az ötletekben és a modellfájlok nevében.
Enter: megnyitás (projekt → projekt oldal, változat → a változat ablaka,
ötlet → az ötlet ablaka, fájl → megnyitás a hozzá tartozó programban)."""
from __future__ import annotations

import unicodedata
from pathlib import Path

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import (QDialog, QLabel, QListWidget, QListWidgetItem,
                               QStyle, QStyledItemDelegate, QVBoxLayout)

from . import ikonok
from .stilus import (BETU, HALVANY, KARTYA_HOVER, NARANCS_HATTER, NARANCS_VIL, SZOVEG,
                     SZOVEG2, sotet_cimsor)
from .tarolo import MODELL_KITERJ
from .vezerlok import SorMezo

TIPUS = {  # sorrend, ikon, felirat
    "projekt": (0, "racs", "Projekt"),
    "resz": (1, "kocka", ""),
    "otlet": (2, "otlet", "Ötlet"),
    "fajl": (3, "fajl_plusz", "Fájl"),
}


class _Sor(QStyledItemDelegate):
    """Találati sor: ikon + félkövér cím + halvány alcím."""

    def sizeHint(self, opt, idx):
        return QSize(0, int(54 * BETU))

    def paint(self, p: QPainter, opt, idx):
        x = idx.data(Qt.UserRole)
        if not x:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(opt.rect).adjusted(2, 2, -2, -2)
        kij = opt.state & QStyle.State_Selected
        if kij or opt.state & QStyle.State_MouseOver:
            ut = QPainterPath()
            ut.addRoundedRect(r, 10, 10)
            p.fillPath(ut, QColor(NARANCS_HATTER if kij else KARTYA_HOVER))
        _, ik, _ = TIPUS[x["tipus"]]
        szin = NARANCS_VIL if (kij or x["tipus"] == "projekt") else SZOVEG2
        p.drawPixmap(int(r.x() + 12), int(r.center().y() - 10), ikonok.pixmap(ik, szin, 20))
        f = QFont(p.font())
        f.setPointSizeF(10.5 * BETU)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(NARANCS_VIL if kij else SZOVEG))
        szel = int(r.width() - 60)
        p.drawText(QRectF(r.x() + 44, r.y() + 6, szel, r.height() / 2 - 4),
                   Qt.AlignLeft | Qt.AlignBottom,
                   p.fontMetrics().elidedText(x["cim"], Qt.ElideRight, szel))
        f.setPointSizeF(8.5 * BETU)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(HALVANY))
        p.drawText(QRectF(r.x() + 44, r.center().y() + 2, szel, r.height() / 2 - 6),
                   Qt.AlignLeft | Qt.AlignTop,
                   p.fontMetrics().elidedText(x["al"], Qt.ElideRight, szel))
        p.restore()


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


class GyorsKereso(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.setWindowTitle("Gyorskeresés")
        self.setMinimumSize(720, 520)
        l = QVBoxLayout(self)
        l.setContentsMargins(22, 20, 22, 16)
        l.setSpacing(10)
        self.mezo = SorMezo(placeholderText="Keresés: projekt, változat, ötlet, fájlnév…")
        self.mezo.setMinimumHeight(48)
        self.mezo.setStyleSheet(f"font-size: {13 * BETU:.0f}pt;")
        self.mezo.textChanged.connect(lambda *_: self._idozito.start())
        self.mezo.installEventFilter(self)
        l.addWidget(self.mezo)
        self.lista = QListWidget(objectName="kereso_lista")
        self.lista.setItemDelegate(_Sor(self.lista))
        self.lista.setUniformItemSizes(True)
        self.lista.setMouseTracking(True)
        self.lista.setStyleSheet(
            "QListWidget#kereso_lista { background: transparent; border: none; outline: 0; }")
        self.lista.itemActivated.connect(self._megnyit)
        self.lista.itemDoubleClicked.connect(self._megnyit)
        l.addWidget(self.lista, 1)
        self.info = QLabel("↑ ↓ választás  ·  Enter megnyitás  ·  Esc bezárás",
                           objectName="halvany")
        self.info.setStyleSheet(f"color: {HALVANY};")
        l.addWidget(self.info)
        self._idozito = QTimer(self, singleShot=True, interval=120)
        self._idozito.timeout.connect(self._keres)
        self._index = self._indexel()
        self._keres()
        self.mezo.setFocus()

    def showEvent(self, e):
        super().showEvent(e)
        sotet_cimsor(self)

    # ---------------------------------------------------------------- index
    def _indexel(self) -> list[dict]:
        t = self.app.tarolo
        out = []
        if not t:
            return out
        try:
            projektek = t.projektek()
        except OSError:
            projektek = []
        for p in projektek:
            gy = p.adat.get("gyujtemeny") or ""
            out.append({"tipus": "projekt", "cim": ("★ " if p.kedvenc else "") + p.nev,
                        "al": " · ".join(x for x in ("Projekt", gy, p.allapot) if x),
                        "szoveg": _norm(f"{p.nev} {gy} {p.adat.get('leiras', '')} "
                                        f"{' '.join(p.adat.get('cimkek', []))}"),
                        "nev": _norm(p.nev), "p": p, "kedvenc": p.kedvenc})
            if p.osszetett:
                for r in p.valtozatok() + p.alkatreszek():
                    tip = "Változat" if p.resz_tipus(r) == "valtozat" else "Közös alkatrész"
                    out.append({"tipus": "resz", "cim": r.get("nev", ""),
                                "al": f"{tip} · {p.nev}",
                                "szoveg": _norm(f"{r.get('nev', '')} {p.nev}"),
                                "nev": _norm(r.get("nev", "")), "p": p, "r": r})
            try:
                fajlok = [f for f in p.osszes_fajl() if f.suffix.lower() in MODELL_KITERJ]
                if p.osszetett:
                    for r in p.valtozatok() + p.alkatreszek():
                        fajlok += [f for f in p.resz_fajlok(r) if f.suffix.lower() in MODELL_KITERJ]
            except OSError:
                fajlok = []
            for f in dict.fromkeys(fajlok):
                out.append({"tipus": "fajl", "cim": f.name, "al": f"Fájl · {p.nev}",
                            "szoveg": _norm(f"{f.name} {p.nev}"), "nev": _norm(f.name),
                            "p": p, "f": f})
        try:
            otletek = t.otletek()
        except OSError:
            otletek = []
        for o in otletek:
            cimkek = " ".join("#" + c for c in o.cimkek)
            out.append({"tipus": "otlet", "cim": o.cim,
                        "al": " · ".join(x for x in ("Ötlet", o.datum, cimkek) if x),
                        "szoveg": _norm(f"{o.cim} {o.szoveg} {cimkek} {' '.join(o.linkek)}"),
                        "nev": _norm(o.cim), "o": o})
        return out

    # --------------------------------------------------------------- keresés
    def _keres(self):
        q = _norm(self.mezo.text().strip())
        szavak = q.split()
        if not szavak:
            talalat = [x for x in self._index if x["tipus"] == "projekt"][:12]
            talalat.sort(key=lambda x: not x.get("kedvenc"))
            self.info.setText("Kedvencek és legutóbbi projektek  ·  írj be valamit a kereséshez")
        else:
            talalat = []
            for x in self._index:
                if all(sz in x["szoveg"] for sz in szavak):
                    pont = 0 if x["nev"].startswith(q) else 1 if q in x["nev"] else 2
                    talalat.append((pont, TIPUS[x["tipus"]][0], x["nev"], x))
            talalat.sort(key=lambda t: t[:3])
            talalat = [t[3] for t in talalat[:60]]
            self.info.setText(f"{len(talalat)} találat  ·  ↑ ↓ választás  ·  Enter megnyitás"
                              if talalat else "Nincs találat")
        self.lista.clear()
        for x in talalat:
            it = QListWidgetItem()
            it.setData(Qt.UserRole, x)
            it.setSizeHint(QSize(0, int(54 * BETU)))
            self.lista.addItem(it)
        if self.lista.count():
            self.lista.setCurrentRow(0)

    def eventFilter(self, obj, ev):
        if obj is self.mezo and ev.type() == QEvent.KeyPress:
            k = ev.key()
            if k in (Qt.Key_Down, Qt.Key_Up):
                n = self.lista.count()
                if n:
                    i = self.lista.currentRow() + (1 if k == Qt.Key_Down else -1)
                    self.lista.setCurrentRow(max(0, min(n - 1, i)))
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter):
                it = self.lista.currentItem()
                if it:
                    self._megnyit(it)
                return True
        return super().eventFilter(obj, ev)

    # -------------------------------------------------------------- megnyitás
    def _megnyit(self, it):
        x = it.data(Qt.UserRole)
        self.accept()
        app = self.app
        if x["tipus"] == "projekt":
            app.projekt_megnyitasa(x["p"])
        elif x["tipus"] == "resz":
            app.projekt_megnyitasa(x["p"])

            def szerk():
                from .reszek import ReszDialog
                ReszDialog(app, x["p"], x["r"]).exec()
                x["p"].ujratolt()
                app.frissit_mind()
                if app.oldalak.currentWidget() is app.o_projekt:
                    app.o_projekt.mutat(x["p"])
            QTimer.singleShot(0, szerk)
        elif x["tipus"] == "otlet":
            app._navigal(("otletek", ""))
            QTimer.singleShot(0, lambda: app.o_otletek.reszletek(x["o"]))
        elif x["tipus"] == "fajl":
            app.megnyit(Path(x["f"]))
