"""
Árkalkulátor: anyag + áram + gépidő (+ egyéb) = önköltség → haszonkulccsal javasolt ár.
A beállítások a fő mappában (Drive) vannak, így minden gépen ugyanazok.
"""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path

FAJL = "_kalkulacio.json"

MEZOK = [  # kulcs, címke, alapérték, mértékegység
    ("filament_ft_kg", "Filament ára", 7000, "Ft/kg"),
    ("aram_ft_kwh", "Áramdíj", 70, "Ft/kWh"),
    ("watt", "Nyomtató átlagos fogyasztása", 120, "W"),
    ("gep_ft_ora", "Gép kopása / amortizáció", 80, "Ft/óra"),
    ("egyeb_ft", "Egyéb költség darabonként (csomagolás stb.)", 0, "Ft"),
    ("haszon_szazalek", "Haszonkulcs", 100, "%"),
    ("kerekites", "Kerekítés", 50, "Ft"),
]


def betolt(fo: Path) -> dict:
    k = {kulcs: alap for kulcs, _, alap, _ in MEZOK}
    try:
        k.update(json.loads((Path(fo) / FAJL).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return k


def ment(fo: Path, k: dict) -> None:
    ut = Path(fo) / FAJL
    tmp = ut.with_suffix(".tmp")
    tmp.write_text(json.dumps(k, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, ut)


def szam(s) -> float | None:
    """'1 100' → 1100, '42,5' → 42.5, '' → None"""
    if s is None:
        return None
    t = str(s).replace(" ", "").replace(" ", "").replace(",", ".")
    m = re.search(r"-?\d+(\.\d+)?", t)
    return float(m.group()) if m else None


def perc(s: str) -> float | None:
    """'3 ó 20 p', '3h 20m', '3:20', '200 p', '2,5 óra' → percek"""
    if not s or not str(s).strip():
        return None
    t = str(s).lower().replace(",", ".")
    m = re.fullmatch(r"\s*(\d+):(\d{1,2})\s*", t)
    if m:
        return int(m[1]) * 60 + int(m[2])
    ora = re.search(r"(\d+(?:\.\d+)?)\s*(ó|h|óra)", t)
    pp = re.search(r"(\d+(?:\.\d+)?)\s*(p|m|perc|min)", t)
    if ora or pp:
        return (float(ora[1]) * 60 if ora else 0) + (float(pp[1]) if pp else 0)
    n = szam(t)
    return n  # puszta szám = perc


def szamol(gramm, ido_szoveg, k: dict) -> dict | None:
    g = szam(gramm)
    p = perc(ido_szoveg)
    if g is None and p is None:
        return None
    return szamol_szam(g or 0.0, p or 0.0, k)


def ido_formazas(perc_: float) -> str:
    o, p = divmod(round(perc_), 60)
    return f"{o} ó {p} p" if o else f"{p} p"


def szamol_szam(g: float, p: float, k: dict) -> dict:
    """Számokból: g = gramm, p = perc."""
    ora = p / 60
    anyag = g / 1000 * float(k["filament_ft_kg"])
    aram = ora * float(k["watt"]) / 1000 * float(k["aram_ft_kwh"])
    gep = ora * float(k["gep_ft_ora"])
    egyeb = float(k["egyeb_ft"])
    onk = anyag + aram + gep + egyeb
    ker = max(1.0, float(k.get("kerekites") or 1))
    javasolt = math.ceil(onk * (1 + float(k["haszon_szazalek"]) / 100) / ker) * ker
    return {"anyag": anyag, "aram": aram, "gep": gep, "egyeb": egyeb,
            "onkoltseg": onk, "javasolt": javasolt, "hianyzik_ido": p == 0, "hianyzik_gramm": g == 0}


def ft(x: float) -> str:
    return f"{round(x):,}".replace(",", " ") + " Ft"
