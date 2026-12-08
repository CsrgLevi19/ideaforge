"""
Tesztadatok: mintaprojektek és ötletek VALÓDI, megnyitható STL/3MF fájlokkal
és generált borítóképekkel. Minden létrehozott elem bekerül a fő mappa
rejtett .teszt_adatok.json jegyzékébe, így egy gombbal törölhető.
"""
from __future__ import annotations

import json
import math
import shutil
import zipfile
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF

from .tarolo import Tarolo

# ------------------------------------------------------------- hálók (mm)
def doboz(x, y, z):
    v = [(0, 0, 0), (x, 0, 0), (x, y, 0), (0, y, 0),
         (0, 0, z), (x, 0, z), (x, y, z), (0, y, z)]
    t = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
         (2, 3, 7), (2, 7, 6), (0, 4, 7), (0, 7, 3), (1, 2, 6), (1, 6, 5)]
    return v, t


def henger(r, h, n=48):
    v = [(0, 0, 0), (0, 0, h)]
    for i in range(n):
        a = 2 * math.pi * i / n
        v.append((r * math.cos(a), r * math.sin(a), 0))
        v.append((r * math.cos(a), r * math.sin(a), h))
    t = []
    for i in range(n):
        b0, t0 = 2 + 2 * i, 3 + 2 * i
        b1, t1 = 2 + 2 * ((i + 1) % n), 3 + 2 * ((i + 1) % n)
        t += [(0, b1, b0), (1, t0, t1), (b0, b1, t1), (b0, t1, t0)]
    return v, t


def piramis(a, h):
    v = [(0, 0, 0), (a, 0, 0), (a, a, 0), (0, a, 0), (a / 2, a / 2, h)]
    t = [(0, 2, 1), (0, 3, 2), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return v, t


def _normal(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    w = [c[i] - a[i] for i in range(3)]
    n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
    h = math.sqrt(sum(x * x for x in n)) or 1
    return tuple(x / h for x in n)


def stl_iras(ut: Path, nev: str, halo) -> None:
    v, t = halo
    sorok = [f"solid {nev}"]
    for i, j, k in t:
        n = _normal(v[i], v[j], v[k])
        sorok.append(f" facet normal {n[0]:.6f} {n[1]:.6f} {n[2]:.6f}\n  outer loop")
        for p in (v[i], v[j], v[k]):
            sorok.append(f"   vertex {p[0]:.4f} {p[1]:.4f} {p[2]:.4f}")
        sorok.append("  endloop\n endfacet")
    sorok.append(f"endsolid {nev}")
    ut.write_text("\n".join(sorok), encoding="ascii")


def mf3_iras(ut: Path, halo) -> None:
    v, t = halo
    csucs = "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in v)
    har = "".join(f'<triangle v1="{i}" v2="{j}" v3="{k}"/>' for i, j, k in t)
    modell = ('<?xml version="1.0" encoding="UTF-8"?>'
              '<model unit="millimeter" xml:lang="en-US" '
              'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
              f'<resources><object id="1" type="model"><mesh><vertices>{csucs}'
              f'</vertices><triangles>{har}</triangles></mesh></object></resources>'
              '<build><item objectid="1"/></build></model>')
    tipusok = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.'
               'openxmlformats.org/package/2006/content-types"><Default Extension="rels" '
               'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
               '<Default Extension="model" ContentType="application/vnd.ms-package.'
               '3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://'
            'schemas.openxmlformats.org/package/2006/relationships"><Relationship '
            'Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/'
            '3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(ut, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", tipusok)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", modell)


# ---------------------------------------------------------- borítóképek
def kep_rajz(ut: Path, alak: str, szin: str, hatter: str, w=960, h=640) -> None:
    im = QImage(w, h, QImage.Format_RGB32)
    im.fill(QColor(hatter))
    p = QPainter(im)
    p.setRenderHint(QPainter.Antialiasing)
    # nyomtatóasztal rács
    p.setPen(QPen(QColor(255, 255, 255, 18), 2))
    for i in range(-10, 30):
        p.drawLine(QPointF(i * 70, h), QPointF(i * 70 + 420, h * 0.55))
        p.drawLine(QPointF(i * 70, h), QPointF(i * 70 - 420, h * 0.55))
    c = QColor(szin)
    vil, sot, kozep = c.lighter(135), c.darker(150), c
    cx, cy = w / 2, h / 2 + 40
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 70))
    p.drawEllipse(QPointF(cx, cy + 150), 230, 50)
    if alak == "henger":
        rx, ry, mag = 170, 60, 240
        p.setBrush(kozep)
        p.drawRect(QRectF(cx - rx, cy - mag / 2, 2 * rx, mag))
        p.setBrush(sot)
        p.drawEllipse(QPointF(cx, cy + mag / 2), rx, ry)
        p.setBrush(kozep)
        p.drawRect(QRectF(cx - rx, cy - mag / 2, 2 * rx, mag))
        p.setBrush(vil)
        p.drawEllipse(QPointF(cx, cy - mag / 2), rx, ry)
    elif alak == "piramis":
        csucs = QPointF(cx, cy - 230)
        bal, elol, jobb = QPointF(cx - 220, cy + 60), QPointF(cx, cy + 140), QPointF(cx + 220, cy + 60)
        p.setBrush(kozep)
        p.drawPolygon(QPolygonF([csucs, bal, elol]))
        p.setBrush(sot)
        p.drawPolygon(QPolygonF([csucs, elol, jobb]))
    else:  # kocka / lap
        lapos = alak == "lap"
        s = 200
        m = 70 if lapos else 210
        felso = [QPointF(cx, cy - s * 0.55 - m / 2), QPointF(cx + s, cy - m / 2),
                 QPointF(cx, cy + s * 0.55 - m / 2), QPointF(cx - s, cy - m / 2)]
        bal = [felso[3], felso[2], QPointF(cx, cy + s * 0.55 + m / 2), QPointF(cx - s, cy + m / 2)]
        jobb = [felso[2], felso[1], QPointF(cx + s, cy + m / 2), QPointF(cx, cy + s * 0.55 + m / 2)]
        p.setBrush(vil)
        p.drawPolygon(QPolygonF(felso))
        p.setBrush(kozep)
        p.drawPolygon(QPolygonF(bal))
        p.setBrush(sot)
        p.drawPolygon(QPolygonF(jobb))
        if lapos:  # óra-lap: számlap jelölések
            p.setPen(QPen(QColor(255, 255, 255, 160), 6))
            for i in range(12):
                a = 2 * math.pi * i / 12
                p.drawPoint(QPointF(cx + 120 * math.cos(a), cy - m / 2 + 66 * math.sin(a)))
    # rétegvonalak
    p.setPen(QPen(QColor(255, 255, 255, 22), 2))
    for i in range(12):
        y = cy - 120 + i * 20
        p.drawLine(QPointF(cx - 240, y), QPointF(cx + 240, y))
    p.end()
    im.save(str(ut), quality=88)


# ----------------------------------------------------------- mintaadatok
PROJEKTEK = [
    {"nev": "Teknős figura", "gy": "Figurák", "all": "Kész", "alak": "kocka",
     "szin": "#22c55e", "hat": "#13241b", "vegleges": "v3",
     "verziok": [["teknos_proba.stl"], ["teknos_v2.stl"], ["teknos_v3.stl", "teknos_v3_PLA.3mf"]],
     "halo": doboz(60, 40, 25), "kepek": ["kesz_nyomat.jpg"],
     "cimkek": ["figura", "ajándék"], "leiras": "Mozgatható fejjel. A v3 támasz nélkül nyomtatható.",
     "megj": {"v1": "első próba", "v2": "túl vastag páncél"},
     "lap": {"anyag": "PLA – zöld", "gramm": "42", "koltseg": "260", "ido": "3 ó 20 p",
             "reteg": "0,2", "kitoltes": "15", "nyomtato": "Bambu P1S", "ar": "2 500"}},
    {"nev": "Kábelrendező klipsz", "gy": "Otthon", "all": "Kész", "alak": "henger",
     "szin": "#3b82f6", "hat": "#121a2b",
     "verziok": [["klipsz.stl", "klipsz_5db.3mf"]], "halo": henger(8, 12),
     "cimkek": ["otthon"], "leiras": "Asztal szélére pattintható.",
     "lap": {"anyag": "PETG – fekete", "gramm": "4", "koltseg": "30", "ido": "18 p",
             "reteg": "0,2", "kitoltes": "20", "nyomtato": "Bambu P1S", "ar": "300"}},
    {"nev": "Autós falióra", "gy": "Autós órák", "all": "Folyamatban", "alak": None,
     "verziok": [], "cimkek": ["autós", "eladható"],
     "leiras": "Közös hátlap és mutatók, autónként más előlap. Több darabból álló projekt mintája.",
     "lap": {"reteg": "0,2", "kitoltes": "15", "nyomtato": "Bambu P1S"},
     "osszetett": {
         "resz": "Előlap",
         "alkatreszek": [
             ("Hátlap", "5 ó 10 p", "100", "PLA fekete", "hatlap.stl", "henger150"),
             ("Mutatók", "40 p", "8", "PLA piros", "mutatok.stl", "mutato")],
         "valtozatok": [
             ("BMW E30", "3 ó 10 p", "52", "PLA kék + fehér", "#1d4ed8", "9 900"),
             ("VW Golf II", "3 ó 40 p", "58", "PLA piros + fehér", "#dc2626", ""),
             ("Trabant 601", "2 ó 50 p", "47", "PLA zöld + fehér", "#16a34a", "")]}},
    {"nev": "Filament-tároló doboz", "gy": "Műhely", "all": "Tervezve", "alak": "kocka",
     "szin": "#a855f7", "hat": "#1f1430", "verziok": [["doboz_vazlat.stl"]],
     "halo": doboz(220, 210, 90), "cimkek": ["műhely"],
     "leiras": "Páramentes, higrométer hellyel, 4 tekercsnek."},
    {"nev": "PS2 állvány talp", "gy": "Pótalkatrészek", "all": "Folyamatban", "alak": "piramis",
     "szin": "#64748b", "hat": "#161a20", "verziok": [["talp_v1.stl"], ["talp_v2.3mf"]],
     "halo": piramis(50, 18), "cimkek": ["retró", "PS2"]},
    {"nev": "Fali fejhallgató tartó", "gy": "Otthon", "all": "Kész", "alak": "henger",
     "szin": "#f59e0b", "hat": "#2a2010", "verziok": [["tarto.stl", "tarto.3mf"]],
     "halo": henger(20, 60), "cimkek": ["otthon"],
     "lap": {"anyag": "PETG – narancs", "gramm": "38", "koltseg": "230", "ido": "2 ó 05 p",
             "reteg": "0,2", "kitoltes": "25", "nyomtato": "Bambu P1S", "ar": "1 900"}},
    {"nev": "Kulcstartó logóval", "gy": "Megrendelések", "all": "Kész", "alak": "lap",
     "szin": "#06b6d4", "hat": "#0f2428", "verziok": [["kulcstarto.stl", "kulcstarto_10db.3mf"]],
     "halo": doboz(40, 25, 3), "cimkek": ["eladható"]},
    {"nev": "Mini CRT monitor ház", "gy": "Retró", "all": "Tervezve", "alak": None,
     "verziok": [[]], "cimkek": ["nosztalgia", "ESP32"],
     "leiras": "Még nincs borítókép – így néz ki kép nélkül."},
]

OTLETEK = [
    {"cim": "Mini CRT monitor + PC", "szoveg": "ESP32 kijelzővel, régi Windows indulóképpel. "
     "Nosztalgia ajándék 90-es évekbeli gyerekeknek.", "cimkek": ["nosztalgia"],
     "kep": ("vazlat.jpg", "kocka", "#eab308", "#28220f")},
    {"cim": "Golf II óra", "szoveg": "Ugyanaz a technika, mint az E30-nál. Számlap "
     "kétszínű, a mutató külön.", "cimkek": ["autós"],
     "kep": ("referencia.jpg", "lap", "#f97316", "#2a1a0e")},
    {"cim": "Asztali kábelklipsz sor", "szoveg": "5-ös sor egyben, az asztal szélére "
     "pattintható. Több asztalvastagsághoz.", "cimkek": ["otthon"]},
    {"cim": "Memóriakártya tartó", "szoveg": "A PS2 házhoz illő stílusban, 8 kártyának.",
     "cimkek": ["retró"], "kep": ("otlet.jpg", "henger", "#64748b", "#161a20"),
     "stl": True},
    {"cim": "Szerszámtartó a falra", "szoveg": "Moduláris, csavarhúzóknak és fogóknak. "
     "Pegboard-kompatibilis akasztókkal.", "cimkek": ["műhely"]},
]


def mf3_szines_iras(ut: Path, testek) -> None:
    """Színes 3MF (mint a Fusion exportja): testek = [(háló, '#rrggbb', z_eltolás)]."""
    anyag = "".join(f'<base name="szin{i}" displaycolor="{c}FF"/>' for i, (_, c, _) in enumerate(testek))
    obj, build = [], []
    for i, ((v, t), _, z) in enumerate(testek):
        cs = "".join(f'<vertex x="{a:.3f}" y="{b:.3f}" z="{c + z:.3f}"/>' for a, b, c in v)
        hr = "".join(f'<triangle v1="{x}" v2="{y}" v3="{w}"/>' for x, y, w in t)
        obj.append(f'<object id="{i + 2}" type="model" pid="1" pindex="{i}"><mesh><vertices>{cs}'
                   f'</vertices><triangles>{hr}</triangles></mesh></object>')
        build.append(f'<item objectid="{i + 2}"/>')
    modell = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" '
              'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>'
              f'<basematerials id="1">{anyag}</basematerials>{"".join(obj)}</resources>'
              f'<build>{"".join(build)}</build></model>')
    with zipfile.ZipFile(ut, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://'
                   'schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" '
                   'ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default '
                   'Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://'
                   'schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/'
                   '3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
                   '</Relationships>')
        z.writestr("3D/3dmodel.model", modell)


def _eltol(halo, dx, dy):
    v, t = halo
    return [(a + dx, b + dy, c) for a, b, c in v], t


def _osszetett(p, d) -> None:
    from . import modell
    o = d["osszetett"]
    p.adat["valtozat_resz"] = o["resz"]
    for nev, ido, g, anyag, fajl, alak in o["alkatreszek"]:
        r = p.uj_alkatresz(nev)
        r["adatlap"] = {"ido": ido, "gramm": g, "anyag": anyag}
        r = p.resz_ment(r)
        m = p.resz_mappa(r)
        stl_iras(m / fajl, Path(fajl).stem, henger(150, 4, 96) if alak == "henger150" else doboz(90, 6, 2))
    hatlap = henger(150, 4, 96)
    for nev, ido, g, anyag, szin, ar in o["valtozatok"]:
        r = p.uj_valtozat(nev)
        r["adatlap"] = {"ido": ido, "gramm": g, "anyag": anyag, "ar": ar}
        r = p.resz_ment(r)
        m = p.resz_mappa(r)
        elolap = henger(140, 3, 96)
        stl_iras(m / "elolap.stl", "elolap", elolap)
        jelek = []
        for i in range(12):
            a = 2 * math.pi * i / 12
            jelek.append((_eltol(doboz(10, 10, 2), 110 * math.cos(a) - 5, 110 * math.sin(a) - 5), "#f8fafc", 7))
        testek = [(hatlap, "#111111", 0), (elolap, szin, 4)] + jelek + [
            (_eltol(doboz(80, 6, 2), -5, -3), "#f8fafc", 9), (_eltol(doboz(6, 60, 2), -3, -5), "#f8fafc", 11)]
        mf3_szines_iras(m / f"{nev.replace(' ', '_')}_webshop.3mf", testek)
        modell.elonezet(modell.haromszogek(m / f"{nev.replace(' ', '_')}_webshop.3mf")).save(str(m / "borito.png"))


def letrehoz(t: Tarolo) -> int:
    tmp = t.fo / ".teszt_tmp"
    tmp.mkdir(exist_ok=True)
    letrehozott: list[str] = []
    try:
        for d in PROJEKTEK:
            p = t.uj_projekt(d["nev"], d["gy"], d["all"])
            p.adat["teszt"] = True
            p.adat["cimkek"] = d.get("cimkek", [])
            p.adat["leiras"] = d.get("leiras", "")
            p.adat["adatlap"].update(d.get("lap", {}))
            p.adat["verzio_megjegyzesek"] = d.get("megj", {})
            p.adat["vegleges_verzio"] = d.get("vegleges", "")
            if d.get("osszetett"):
                _osszetett(p, d)
            for i, fajlok in enumerate(d["verziok"]):
                v = p.mappa / f"v{i + 1}"
                v.mkdir(exist_ok=True)
                for f in fajlok:
                    if f.endswith(".stl"):
                        stl_iras(v / f, Path(f).stem, d["halo"])
                    elif f.endswith(".3mf"):
                        mf3_iras(v / f, d["halo"])
            if d.get("alak"):
                b = tmp / "borito.jpg"
                kep_rajz(b, d["alak"], d["szin"], d["hat"])
                p.borito_beallitasa(b)
                for k in d.get("kepek", []):
                    (p.mappa / "kepek").mkdir(exist_ok=True)
                    kep_rajz(p.mappa / "kepek" / k, d["alak"], QColor(d["szin"]).lighter(115).name(),
                             d["hat"])
            p.jegyzet_irasa()
            p.ment()
            letrehozott.append(p.mappa.relative_to(t.fo).as_posix())

        for d in OTLETEK:
            csat = []
            if d.get("kep"):
                nev, alak, szin, hat = d["kep"]
                kep_rajz(tmp / nev, alak, szin, hat)
                csat.append(tmp / nev)
            if d.get("stl"):
                stl_iras(tmp / "minta.stl", "minta", henger(30, 10))
                csat.append(tmp / "minta.stl")
            o = t.uj_otlet(d["cim"], d["szoveg"], d["cimkek"], csat)
            letrehozott.append(o.ut.relative_to(t.fo).as_posix())
            for c in csat:
                c.unlink(missing_ok=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        regi = t.teszt_utak()
        t.teszt_jegyzek.write_text(json.dumps(sorted(regi | set(letrehozott)),
                                              ensure_ascii=False, indent=1), encoding="utf-8")
    return len(letrehozott)


def _ures(mappa: Path) -> bool:
    """Nincs benne valódi fájl (csak desktop.ini és hasonlók, vagy üres almappák)."""
    from .tarolo import ideiglenes
    try:
        return not any(f.is_file() and not ideiglenes(f.name) for f in mappa.rglob("*"))
    except OSError:
        return False


def _alap_nev(nev: str) -> str:
    import re
    return re.sub(r" \(\d+\)$", "", nev)


def maradekok(t: Tarolo) -> list[Path]:
    """Korábbi, félbemaradt törlésből visszamaradt ÜRES tesztmappák."""
    from .tarolo import biztonsagos_nev
    projekt_nevek = {biztonsagos_nev(d["nev"]) for d in PROJEKTEK}
    otlet_nevek = {biztonsagos_nev(d["cim"]) for d in OTLETEK}
    out = []
    for d in (t.projektek_mappa.iterdir() if t.projektek_mappa.exists() else []):
        if d.is_dir() and _alap_nev(d.name) in projekt_nevek and _ures(d):
            out.append(d)
    for d in (t.otletek_mappa.iterdir() if t.otletek_mappa.exists() else []):
        nev = _alap_nev(d.name.split("_", 1)[-1])
        if d.is_dir() and nev in otlet_nevek and _ures(d):
            out.append(d)
    return out


def van_valami(t: Tarolo) -> bool:
    return t.teszt_van() or bool(maradekok(t))


def torol(t: Tarolo, lomtarba=None) -> tuple[int, list[str]]:
    """Visszaadja: (törölt elemek száma, nem törölhető elemek nevei).
    A nem törölhető elemek a jegyzékben maradnak, így később újra próbálható."""
    fo = t.fo.resolve()
    torolt, hibas, marad = 0, [], []

    def egy(ut: Path) -> bool:
        if lomtarba and lomtarba(ut):
            return True
        try:
            if ut.is_dir():
                shutil.rmtree(ut)
            else:
                ut.unlink()
            return True
        except OSError:
            return False

    for rel in sorted(t.teszt_utak()):
        ut = t.fo / rel
        if not ut.exists():
            continue
        if fo not in ut.resolve().parents:
            continue
        if egy(ut):
            torolt += 1
        else:
            hibas.append(ut.name)
            marad.append(rel)
    for ut in maradekok(t):
        if egy(ut):
            torolt += 1
        else:
            hibas.append(ut.name)
    if marad:
        t.teszt_jegyzek.write_text(json.dumps(marad, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        t.teszt_jegyzek.unlink(missing_ok=True)
    return torolt, hibas
