"""
Mappafigyelő: ha a Google Drive egy másik gépről új vagy módosított fájlt hoz,
a program magától frissül.

- watchdog: azonnali jelzés a Windowstól,
- 15 másodpercenként ellenőrzés (biztonsági háló).

A mappa átnézése HÁTTÉRSZÁLON fut, így a felület soha nem fagy meg, és
frissítés csak akkor történik, ha tényleg változott valami.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal, Slot
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from .tarolo import ideiglenes


def lenyomat(mappa: Path) -> int:
    h = 0
    for gyoker, mappak, fajlnevek in os.walk(mappa):
        mappak[:] = [m for m in mappak if not ideiglenes(m)]
        for n in fajlnevek:
            if ideiglenes(n):
                continue
            try:
                st = os.stat(os.path.join(gyoker, n))
                h ^= hash((gyoker, n, st.st_mtime_ns, st.st_size))
            except OSError:
                pass
        h ^= hash((gyoker, len(mappak)))
    return h


class _Kezelo(FileSystemEventHandler):
    def __init__(self, jelzo):
        self.jelzo = jelzo

    def on_any_event(self, event):
        if event.is_directory and event.event_type == "modified":
            return
        nev = Path(event.src_path).name
        if ideiglenes(nev) and event.event_type != "moved":
            return
        self.jelzo()


class Figyelo(QObject):
    valtozas = Signal()
    _nyers = Signal()
    _kesz = Signal(object, bool)  # lenyomat (nagy egész), csendes

    def __init__(self, mappa: Path, parent=None):
        super().__init__(parent)
        self.mappa = Path(mappa)
        self._lenyomat: int | None = None
        self._fut = False
        self._ujra: bool | None = None  # futás közben jött kérés (True = csendes)

        self._kesleltetes = QTimer(self, singleShot=True, interval=1000)
        self._kesleltetes.timeout.connect(lambda: self._szamol_hatterben(False))
        self._nyers.connect(self._esemeny)
        self._kesz.connect(self._eredmeny)

        self._observer = None
        try:
            self._observer = Observer()
            self._observer.schedule(_Kezelo(self._nyers.emit), str(self.mappa), recursive=True)
            self._observer.daemon = True
            self._observer.start()
        except Exception:
            self._observer = None

        self._kerdezo = QTimer(self, interval=15000)
        self._kerdezo.timeout.connect(lambda: self._szamol_hatterben(False))
        self._kerdezo.start()
        self._szamol_hatterben(True)

    @property
    def aktiv(self) -> bool:
        return self._observer is not None

    @Slot()
    def _esemeny(self):
        self._kesleltetes.start()

    def _szamol_hatterben(self, csendes: bool):
        if self._fut:
            self._ujra = csendes if self._ujra is None else (self._ujra and csendes)
            return
        self._fut = True

        def munka():
            try:
                h = lenyomat(self.mappa)
            except Exception:
                h = 0
            self._kesz.emit(h, csendes)

        threading.Thread(target=munka, daemon=True).start()

    @Slot(object, bool)
    def _eredmeny(self, h: int, csendes: bool):
        self._fut = False
        valtozott = self._lenyomat is not None and h != self._lenyomat
        self._lenyomat = h
        if valtozott and not csendes:
            self.valtozas.emit()
        if self._ujra is not None:
            k, self._ujra = self._ujra, None
            self._szamol_hatterben(k)

    def tudomasul_vesz(self):
        """Saját írás után: az új állapotot csendben eltároljuk."""
        self._kesleltetes.stop()
        self._szamol_hatterben(True)

    def leallit(self):
        self._kerdezo.stop()
        self._kesleltetes.stop()
        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=2)
