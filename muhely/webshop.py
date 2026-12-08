"""Webshop-export: projektből (vagy annak egyes modelljeiből) WooCommerce CSV.

Minden kiválasztott modell KÜLÖN CSV-fájlba kerül a saját adataival, mellé egy
képmappa. A WooCommerce beépített termékimportálója (Termékek → Importálás)
ezeket a CSV-ket közvetlenül beolvassa.

- Egyrészes projekt → egyszerű termék.
- Összetett projekt változata (pl. Golf 4 előlap) → egyszerű termék a SAJÁT
  részének adataival és árával (csak az előlap).
- Közös alkatrész (pl. hátlap + óraszerkezet) → egyszerű termék.
A vevő a webshopban maga válogatja össze, mit vesz (pl. hátlap + egy előlap).
"""
from __future__ import annotations

import csv
import re
import shutil
import unicodedata
from pathlib import Path

from .kalkulacio import perc, szam, szamol_szam
from .tarolo import KEP_KITERJ, Projekt, biztonsagos_nev, egyedi_utvonal

OSZLOPOK = [
    "Type", "SKU", "Name", "Published", "Is featured?", "Visibility in catalog",
    "Short description", "Description", "In stock?", "Weight (kg)", "Regular price",
    "Categories", "Tags", "Images",
]


def _slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").upper()[:40] or "TERMEK"


def _g_p(lap: dict) -> tuple[float, float]:
    return szam(lap.get("gramm")) or 0.0, perc(lap.get("ido")) or 0.0


def _ar(lap: dict, g: float, p: float, kalk: dict) -> float | None:
    sajat = szam(lap.get("ar"))
    if sajat is not None:
        return sajat
    return szamol_szam(g, p, kalk)["javasolt"] if (g or p) else None


def _kepek_mappabol(mappa: Path, borito: Path | None) -> list[Path]:
    out = [borito] if borito else []
    try:
        out += sorted((f for f in mappa.iterdir() if f.is_file()
                       and f.suffix.lower() in KEP_KITERJ and f != borito
                       and not f.name.lower().startswith("borito")),
                      key=lambda f: f.name.lower())
    except OSError:
        pass
    return out


# ----------------------------------------------------------------- modellek
def modellek(p: Projekt, kalk: dict) -> list[dict]:
    """A projektből exportálható modellek listája (a választó ablakhoz)."""
    out = []
    if not p.osszetett:
        lap = p.adat.get("adatlap", {})
        g, pp = _g_p(lap)
        kepek = _kepek_mappabol(p.mappa / "kepek", p.borito())
        out.append({"kulcs": "projekt", "tipus": "egyszeru", "nev": p.nev,
                    "ar": _ar(lap, g, pp, kalk), "gramm": g, "lap": lap, "kepek": kepek})
        return out

    for v in p.valtozatok():
        lap = v.get("adatlap", {})
        g, pp = _g_p(lap)
        kepek = _kepek_mappabol(p.resz_mappa(v), p.resz_borito(v))
        out.append({"kulcs": "v:" + v["id"], "tipus": "valtozat",
                    "nev": f"{p.nev} – {v.get('nev', '')}", "ar": _ar(lap, g, pp, kalk),
                    "gramm": g, "lap": lap, "kepek": kepek})
    for a in p.alkatreszek():
        lap = a.get("adatlap", {})
        g, pp = _g_p(lap)
        kepek = _kepek_mappabol(p.resz_mappa(a), p.resz_borito(a))
        out.append({"kulcs": "a:" + a["id"], "tipus": "alkatresz",
                    "nev": f"{p.nev} – {a.get('nev', '')}", "ar": _ar(lap, g, pp, kalk),
                    "gramm": g, "lap": lap, "kepek": kepek})
    return out


# ------------------------------------------------------------------- export
def _ar_szoveg(x: float | None) -> str:
    return str(int(round(x))) if x is not None else ""


def _suly(g: float) -> str:
    return f"{g / 1000:.3f}".rstrip("0").rstrip(".") if g else ""


def exportal(p: Projekt, valasztott: list[dict], cel: Path, kep_url: str = "",
             kozzetesz: bool = False) -> list[Path]:
    """Minden kiválasztott modell → <cel>/<név>.csv + <cel>/<név>_kepek/.
    Visszaadja a létrehozott CSV-k listáját."""
    cel.mkdir(parents=True, exist_ok=True)
    kep_url = kep_url.strip()
    if kep_url and not kep_url.endswith("/"):
        kep_url += "/"
    leiras = (p.adat.get("leiras") or "").strip()
    cimkek = ", ".join(p.adat.get("cimkek", []))
    kategoria = p.adat.get("gyujtemeny") or ""
    csv_k = []
    for m in valasztott:
        sku = _slug(m["nev"])
        fajlnev = biztonsagos_nev(m["nev"])
        kep_mappa = egyedi_utvonal(cel / f"{fajlnev}_kepek")
        kep_nevek = []
        if m["kepek"]:
            kep_mappa.mkdir(parents=True)
            for i, k in enumerate(m["kepek"], 1):
                nev = f"{sku.lower()}-{i}{k.suffix.lower()}"
                shutil.copy2(k, kep_mappa / nev)
                kep_nevek.append(nev)
        kepek = ", ".join(kep_url + n for n in kep_nevek) if kep_url else ""
        anyag = (m["lap"].get("anyag") or "").strip()
        rovid = f"3D nyomtatott termék. Anyag: {anyag}." if anyag else ""
        alap = {"SKU": sku, "Name": m["nev"], "Published": "1" if kozzetesz else "-1",
                "Is featured?": "0", "Visibility in catalog": "visible",
                "Short description": rovid, "Description": leiras, "In stock?": "1",
                "Categories": kategoria, "Tags": cimkek, "Images": kepek}
        sorok = [{**alap, "Type": "simple", "Regular price": _ar_szoveg(m["ar"]),
                  "Weight (kg)": _suly(m["gramm"])}]
        ut = egyedi_utvonal(cel / f"{fajlnev}.csv")
        with open(ut, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=OSZLOPOK)
            w.writeheader()
            for s in sorok:
                w.writerow({k: s.get(k, "") for k in OSZLOPOK})
        csv_k.append(ut)
    _utmutato(cel, bool(kep_url))
    return csv_k


def _utmutato(cel: Path, van_url: bool) -> None:
    kep = ("A CSV-kben a képek a megadott webcímre mutatnak: előbb töltsd fel a *_kepek "
           "mappák tartalmát pontosan erre a címre (pl. FTP-vel, vagy a Média → Új "
           "hozzáadása menüben, és ellenőrizd, hogy a fájl címe egyezik-e)."
           if van_url else
           "A CSV-kben nincs kép (nem adtál meg képek webcímét). Importálás után a termék "
           "szerkesztésénél add hozzá a *_kepek mappában lévő képeket.")
    szoveg = f"""WEBSHOP-EXPORT – IdeaForge

Minden termék külön CSV-fájlban van. Egyenként importáld őket:

1. WordPress admin → Termékek → Importálás
2. Válaszd ki a termék CSV-fájlját → Folytatás
3. Az oszlopokat a WooCommerce magától felismeri → Importálás indítása

{kep}

A termékek alapból PISZKOZATKÉNT jönnek létre (ha nem kérted a közzétételt),
így importálás után még átnézheted és közzéteheted őket.

Összetett projektnél (pl. falióra) minden rész külön termék: a közös alkatrész
(pl. hátlap) és minden előlap-változat a saját árával. A vevő maga válogatja össze.
"""
    (cel / "OLVASS_EL.txt").write_text(szoveg, encoding="utf-8")
