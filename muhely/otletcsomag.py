"""Ötletcsomag (.otletek): ötletek átvitele az On My Own Way és az IdeaForge között (mindkét irányba).

Ugyanez a fájl van mindkét programban – ha változik, mindkettőben ugyanúgy kell átírni.

A csomag egy zip:
    otletek.json   {"formatum": "otletcsomag", "verzio": 1, "forras": "On My Own Way", "keszult": "…",
                    "otletek": [{"mappa": "001", "cim", "szoveg", "cimkek": [], "linkek": [], "datum": "2026-12-15",
                                 "borito": "borito.jpg" | "", "fajlok": ["vazlat.jpg", "modell.3mf"],
                                 "extra": {…a forrásprogram saját mezői, pl. értékelés, állapot…}}]}
    001/borito.jpg, 001/vazlat.jpg, …
Csak beépített modulokat használ (zipfile, json), így build nélkül frissíthető.
"""
from __future__ import annotations

import datetime
import json
import re
import zipfile
from pathlib import Path

KITERJESZTES = ".otletek"
SZURO = "Ötletcsomag (*.otletek);;Minden fájl (*)"
FORMATUM = "otletcsomag"


def _biztonsagos(nev: str) -> str:
    nev = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", Path(nev).name).strip(" .")
    return nev or "fajl"


def irj(cel: Path, otletek: list[dict], forras: str) -> int:
    """otletek: [{"cim", "szoveg", "cimkek", "linkek", "datum", "borito": Path|None, "fajlok": [Path], "extra": {}}]"""
    cel = Path(cel)
    if cel.suffix.lower() != KITERJESZTES:
        cel = cel.with_name(cel.name + KITERJESZTES)
    lista = []
    tmp = cel.with_name(cel.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for i, o in enumerate(otletek, 1):
            m = f"{i:03d}"
            hasznalt: set[str] = set()

            def betesz(ut: Path, nev: str | None = None) -> str:
                n = _biztonsagos(nev or ut.name)
                alap, kit = Path(n).stem, Path(n).suffix
                k = 2
                while n.lower() in hasznalt:
                    n = f"{alap} ({k}){kit}"
                    k += 1
                hasznalt.add(n.lower())
                z.write(ut, f"{m}/{n}")
                return n

            borito = ""
            b = o.get("borito")
            if b and Path(b).is_file():
                borito = betesz(Path(b), "borito" + Path(b).suffix.lower())
            fajlok = [betesz(Path(f)) for f in o.get("fajlok", []) if Path(f).is_file()]
            lista.append({"mappa": m, "cim": o.get("cim", ""), "szoveg": o.get("szoveg", ""),
                          "cimkek": list(o.get("cimkek", [])), "linkek": list(o.get("linkek", [])),
                          "datum": o.get("datum", ""), "borito": borito, "fajlok": fajlok,
                          "extra": o.get("extra", {})})
        z.writestr("otletek.json", json.dumps(
            {"formatum": FORMATUM, "verzio": 1, "forras": forras,
             "keszult": datetime.datetime.now().isoformat(timespec="seconds"), "otletek": lista},
            ensure_ascii=False, indent=2))
    tmp.replace(cel)
    return len(lista)


def olvas(ut: Path) -> dict:
    """{"forras", "otletek": […]} – hibás / idegen fájlnál ValueError."""
    try:
        with zipfile.ZipFile(ut) as z:
            d = json.loads(z.read("otletek.json").decode("utf-8"))
    except (OSError, KeyError, zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError("Ez nem ötletcsomag (.otletek) fájl.") from e
    if d.get("formatum") != FORMATUM:
        raise ValueError("Ez nem ötletcsomag (.otletek) fájl.")
    out = []
    for o in d.get("otletek", []):
        datum = str(o.get("datum") or "")[:10]
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", datum):
            datum = ""
        out.append({"mappa": str(o.get("mappa", "")), "cim": str(o.get("cim") or "").strip(),
                    "szoveg": str(o.get("szoveg") or "").strip(),
                    "cimkek": [str(c).strip() for c in o.get("cimkek", []) if str(c).strip()],
                    "linkek": [str(c).strip() for c in o.get("linkek", []) if str(c).strip()],
                    "datum": datum, "borito": str(o.get("borito") or ""),
                    "fajlok": [str(f) for f in o.get("fajlok", [])], "extra": o.get("extra") or {}})
    return {"forras": str(d.get("forras") or "?"), "otletek": out}


def kibont(ut: Path, o: dict, cel_mappa: Path) -> tuple[Path | None, list[Path]]:
    """Egy ötlet fájljait kicsomagolja a cél mappába. Visszaad: (borító útja | None, [csatolmányok])."""
    cel_mappa = Path(cel_mappa)
    cel_mappa.mkdir(parents=True, exist_ok=True)
    borito, fajlok = None, []
    with zipfile.ZipFile(ut) as z:
        for nev in ([o["borito"]] if o.get("borito") else []) + o.get("fajlok", []):
            biztos = _biztonsagos(nev)
            try:
                adat = z.read(f"{o['mappa']}/{nev}")
            except KeyError:
                continue
            c = cel_mappa / biztos
            k = 2
            while c.exists():
                c = cel_mappa / f"{Path(biztos).stem} ({k}){Path(biztos).suffix}"
                k += 1
            c.write_bytes(adat)
            if nev == o.get("borito") and borito is None:
                borito = c
            else:
                fajlok.append(c)
    return borito, fajlok


def azonos(a_cim: str, a_szoveg: str, b_cim: str, b_szoveg: str) -> bool:
    """Már megvan-e (ugyanaz a cím és szöveg) – importnál ezeket alapból nem pipáljuk be."""
    n = lambda s: re.sub(r"\s+", " ", (s or "").strip().lower())  # noqa: E731
    return n(a_cim) == n(b_cim) and n(a_szoveg) == n(b_szoveg)
