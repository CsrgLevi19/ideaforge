"""Fájlok megnyitása a megfelelő programban."""
from __future__ import annotations

import contextlib
import os
import platform
import subprocess
import sys
from pathlib import Path

BAMBU_KITERJ = {".stl", ".3mf", ".obj", ".step", ".stp"}

BAMBU_HELYEK = [
    "/Applications/BambuStudio.app",
    "/Applications/Bambu Studio.app",
    os.path.expanduser("~/Applications/BambuStudio.app"),
    r"C:\Program Files\Bambu Studio\bambu-studio.exe",
    r"C:\Program Files (x86)\Bambu Studio\bambu-studio.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Bambu Studio\bambu-studio.exe"),
]

WINDOWS = platform.system() == "Windows"
MAC = platform.system() == "Darwin"
FAGYASZTOTT = getattr(sys, "frozen", False)  # PyInstaller exe-ből fut


def bambu_keresese() -> str:
    for h in BAMBU_HELYEK:
        if Path(h).exists():
            return h
    return ""


# ----------------------------------------------------------------------------
# A becsomagolt (PyInstaller) program a saját DLL-mappáját beállítja a
# Windows DLL-keresésébe, és Qt/Python környezeti változókat tesz be. Ezeket
# az elindított programok (Bambu Studio, Fusion, Word) is megörökölnék, és
# hibát dobnának: „LoadLibrary failed with error 126”. Indítás előtt ezért
# tiszta környezetet adunk nekik.
# ----------------------------------------------------------------------------
def _tiszta_kornyezet() -> dict:
    return _tiszta_kornyezet_ebbol(dict(os.environ))


def _tiszta_kornyezet_ebbol(env: dict) -> dict:
    env = dict(env)
    if not FAGYASZTOTT:
        return env
    meipass = getattr(sys, "_MEIPASS", "")
    for k in list(env):
        if k.upper().startswith(("QT_", "PYTHON", "_MEI", "_PYI", "DYLD_")) or k.upper() in {"TCL_LIBRARY", "TK_LIBRARY", "SSL_CERT_FILE"}:
            env.pop(k, None)
    if meipass and "PATH" in env:
        env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep)
                                      if p and not p.lower().startswith(meipass.lower()))
    return env


@contextlib.contextmanager
def _dll_kereses_alaphelyzetben():
    if not (WINDOWS and FAGYASZTOTT):
        yield
        return
    import ctypes
    k32 = ctypes.windll.kernel32
    try:
        k32.SetDllDirectoryW(None)
    except Exception:
        pass
    try:
        yield
    finally:
        try:
            k32.SetDllDirectoryW(getattr(sys, "_MEIPASS", None))
        except Exception:
            pass


def _inditas(parancs: list[str] | str, cwd: str | None = None) -> None:
    kw = {"env": _tiszta_kornyezet(), "cwd": cwd, "close_fds": True}
    if WINDOWS:
        kw["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    with _dll_kereses_alaphelyzetben():
        subprocess.Popen(parancs, **kw)


@contextlib.contextmanager
def _tiszta_os_environ():
    """os.startfile a saját környezetünket adja tovább – erre az időre kitakarítjuk."""
    if not FAGYASZTOTT:
        yield
        return
    regi = dict(os.environ)
    try:
        os.environ.clear()
        os.environ.update(_tiszta_kornyezet_ebbol(regi))
        yield
    finally:
        os.environ.clear()
        os.environ.update(regi)


def rendszerrel(ut: Path) -> None:
    """A Windowsban beállított alapértelmezett programmal nyit (mint a dupla katt)."""
    if WINDOWS:
        with _dll_kereses_alaphelyzetben(), _tiszta_os_environ():
            os.startfile(str(ut))  # noqa: S606
    elif MAC:
        _inditas(["open", str(ut)])
    else:
        _inditas(["xdg-open", str(ut)])


def bambuban(ut: Path, bambu: str) -> None:
    """A modell rögtön a Bambu Studio tálcáján jelenik meg."""
    if not bambu or not Path(bambu).exists():
        raise FileNotFoundError(
            "A Bambu Studio nem található. Add meg az útvonalát a Beállításokban.")
    if MAC:
        # a már futó Bambu Studio kapja meg a fájlt (ha „egy példány” be van kapcsolva)
        _inditas(["open", "-a", bambu, str(ut)])
    else:
        _inditas([bambu, str(ut)], cwd=str(Path(bambu).parent))


def megnyit(ut: Path, bambu: str) -> str:
    """Megnyitja a fájlt; visszaadja, mivel nyitotta meg."""
    kit = ut.suffix.lower()
    if kit in BAMBU_KITERJ and bambu and Path(bambu).exists():
        bambuban(ut, bambu)
        return "Bambu Studio"
    rendszerrel(ut)  # .f3d -> Fusion, .docx -> Word, kép -> képnézegető
    return "Fusion 360" if kit == ".f3d" else "alapértelmezett program"


def mutat_mappaban(ut: Path) -> None:
    if WINDOWS:
        if ut.is_dir():
            _inditas(["explorer.exe", str(ut)])
        else:
            _inditas(f'explorer.exe /select,"{ut}"')
    elif MAC:
        _inditas(["open", str(ut)] if ut.is_dir() else ["open", "-R", str(ut)])
    else:
        rendszerrel(ut if ut.is_dir() else ut.parent)


def lomtarba(ut: Path) -> bool:
    """Fájl vagy mappa áthelyezése a Lomtárba (visszaállítható)."""
    from PySide6.QtCore import QFile
    return bool(QFile.moveToTrash(str(ut)))
