"""
IdeaForge (korábban 3D Műhely) – indító.

Ez a fájl ritkán változik. A program kódja (muhely mappa) frissíthető a
weboldalról: ha a gép beállításmappájában van újabb letöltött
kód (kod/aktiv.json), azt indítja, különben a beépítettet.
"""
import json
import os
import platform
import re
import sys
from pathlib import Path

# Csak akkor kell emelni, ha a frissítéshez új Python-csomag kell
# (ilyenkor minden gépen újra kell futtatni a build scriptet).
INDITO_VERZIO = 2


def _v(s):
    return tuple(int(x) for x in re.findall(r"\d+", s or "0"))


def _beall_mappa() -> Path:
    if platform.system() == "Windows" and os.environ.get("APPDATA"):
        alap = Path(os.environ["APPDATA"])
    elif platform.system() == "Darwin":
        alap = Path.home() / "Library" / "Application Support"
    else:
        alap = Path(os.environ.get("APPDATA") or Path.home() / ".config")
    return alap / "3D_Muhely"


def _kiurit():
    for k in list(sys.modules):
        if k == "muhely" or k.startswith("muhely."):
            del sys.modules[k]


def _frissitett_kod() -> str | None:
    """Ha van újabb letöltött kód, azt teszi elérhetővé; visszaadja a mappáját."""
    try:
        import muhely
        beepitett = muhely.VERZIO
        a = json.loads((_beall_mappa() / "kod" / "aktiv.json").read_text(encoding="utf-8"))
        mappa = Path(a["mappa"])
        if (int(a.get("min_indito", 1)) > INDITO_VERZIO or _v(a["verzio"]) <= _v(beepitett)
                or not (mappa / "muhely" / "__init__.py").exists()):
            return None
        _kiurit()
        sys.path.insert(0, str(mappa))
        import muhely as uj
        if _v(uj.VERZIO) != _v(a["verzio"]):
            raise ImportError("verzió eltérés")
        return str(mappa)
    except Exception:
        return None


def _visszaallas(kod: str):
    if kod in sys.path:
        sys.path.remove(kod)
    _kiurit()


def main():
    if platform.system() == "Windows" and not getattr(sys, "frozen", False):
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Bela.IdeaForge")
        except Exception:
            pass

    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    app.setApplicationName("IdeaForge")

    kod = _frissitett_kod()
    try:
        from muhely import beallitasok, ikonok, stilus
        from muhely.ablak import Ablak
    except Exception:
        if not kod:
            raise
        _visszaallas(kod)  # hibás frissítés → beépített kód
        from muhely import beallitasok, ikonok, stilus
        from muhely.ablak import Ablak

    if "--selftest" in sys.argv:
        # a GitHub-os kiadás ezzel ellenőrzi, hogy a lefordított program elindul-e
        import importlib
        import pkgutil
        import muhely
        for m in pkgutil.iter_modules(muhely.__path__):
            importlib.import_module(f"muhely.{m.name}")
        from PySide6.QtNetwork import QNetworkAccessManager  # noqa: F401 – frissítéshez kell
        assert ikonok.eroforras("assets/ikon.png").exists()
        print("IDEAFORGE-SELFTEST-OK", flush=True)
        sys.exit(0)

    if platform.system() != "Darwin":
        # Macen a Dock a .app saját (helyes margójú) ikonját használja; ha itt felülírnánk a
        # margó nélküli PNG-vel, induláskor a Dockban nagyobbra „ugrana” az ikon.
        app.setWindowIcon(QIcon(str(ikonok.eroforras(
            "assets/ikon.ico" if platform.system() == "Windows" else "assets/ikon.png"))))
    stilus.alkalmaz(app, beallitasok.UT.parent)
    w = Ablak()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
