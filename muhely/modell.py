"""
3D modellfájlok beolvasása:
- Bambu Studio 3MF: szeletelési adatok (idő, gramm, filamentek) + tálca előnézeti kép
- STL / 3MF (Fusion, Bambu): háromszögháló SZÍNEKKEL → saját rajzolt borítókép

Csak olyan modulokat használ, amik a lefordított programban is benne vannak
(zipfile, json, re, math, lxml), így build nélkül frissíthető.
"""
from __future__ import annotations

import json
import math
import re
import struct
import threading
import zipfile
from pathlib import Path

from lxml import etree
from PySide6.QtCore import QObject, QPointF, QRect, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QImage, QPainter, QPen,
                           QPolygonF, QRadialGradient)

ALAP_SZIN = (200, 204, 212)
MAX_HAROMSZOG = 400_000


def _helyi(el) -> str:
    return etree.QName(el).localname


def _szin(s: str | None):
    if not s or not s.startswith("#") or len(s) < 7:
        return None
    try:
        return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
    except ValueError:
        return None


# ============================================================ Bambu 3MF adatok
def harommf_adatok(ut: Path) -> dict:
    """{'szeletelt', 'ido_mp', 'gramm', 'filamentek': [(típus, '#rrggbb', g)], 'kep': bytes|None}"""
    out = {"szeletelt": False, "ido_mp": 0, "gramm": 0.0, "filamentek": [], "kep": None}
    with zipfile.ZipFile(ut) as z:
        nevek = z.namelist()
        if "Metadata/slice_info.config" in nevek:
            try:
                gy = etree.fromstring(z.read("Metadata/slice_info.config"))
                filament: dict = {}
                for plate in gy.iter("plate"):
                    for m in plate.iter("metadata"):
                        k, v = m.get("key"), m.get("value") or "0"
                        if k == "prediction" and float(v) > 0:
                            out["ido_mp"] += int(float(v))
                            out["szeletelt"] = True
                        elif k == "weight":
                            out["gramm"] += float(v)
                    for f in plate.iter("filament"):
                        kulcs = (f.get("type") or "?", (f.get("color") or "")[:7].lower())
                        filament[kulcs] = filament.get(kulcs, 0.0) + float(f.get("used_g") or 0)
                out["filamentek"] = [(t, c, g) for (t, c), g in filament.items() if g > 0] or \
                                    [(t, c, g) for (t, c), g in filament.items()]
            except (etree.XMLSyntaxError, ValueError):
                pass
        for jelolt in ("Metadata/plate_1.png", "Metadata/thumbnail.png",
                       "Thumbnails/thumbnail.png", "Metadata/top_1.png"):
            if jelolt in nevek:
                out["kep"] = z.read(jelolt)
                break
        else:
            for n in nevek:
                if n.lower().endswith(".png") and ("thumbnail" in n.lower() or "plate_" in n):
                    out["kep"] = z.read(n)
                    break
    return out


SZINNEVEK = [((0, 0, 0), "fekete"), ((255, 255, 255), "fehér"), ((128, 128, 128), "szürke"),
             ((192, 192, 192), "világosszürke"), ((220, 30, 30), "piros"),
             ((255, 140, 0), "narancs"), ((250, 215, 0), "sárga"), ((30, 160, 60), "zöld"),
             ((130, 200, 60), "világoszöld"), ((30, 80, 200), "kék"), ((90, 170, 230), "világoskék"),
             ((130, 60, 180), "lila"), ((240, 120, 170), "rózsaszín"), ((120, 75, 40), "barna"),
             ((210, 180, 140), "bézs"), ((0, 150, 150), "türkiz")]


def szin_nev(hexa: str) -> str:
    c = _szin(hexa)
    if not c:
        return ""
    return min(SZINNEVEK, key=lambda x: sum((a - b) ** 2 for a, b in zip(c, x[0])))[1]


def ido_szoveg(mp: int) -> str:
    o, p = divmod(round(mp / 60), 60)
    return f"{o} ó {p} p" if o else f"{p} p"


def gramm_szoveg(g: float) -> str:
    return (f"{g:.1f}".rstrip("0").rstrip(".")).replace(".", ",")


# ============================================================ háromszögháló
def _stl(ut: Path):
    adat = ut.read_bytes()
    if len(adat) >= 84:
        n = struct.unpack_from("<I", adat, 80)[0]
        if 84 + n * 50 == len(adat):
            out = []
            for i in range(min(n, MAX_HAROMSZOG)):
                v = struct.unpack_from("<12f", adat, 84 + i * 50)
                out.append(((v[3:6], v[6:9], v[9:12]), None))
            return out
    szoveg = adat.decode("latin-1", errors="ignore")
    pontok = re.findall(r"vertex\s+([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)", szoveg)
    p = [tuple(map(float, x)) for x in pontok]
    return [((p[i], p[i + 1], p[i + 2]), None) for i in range(0, min(len(p) - 2, MAX_HAROMSZOG * 3), 3)]


def _matrix(s: str | None):
    if not s:
        return None
    m = [float(x) for x in s.split()]
    return m if len(m) == 12 else None


def _alkalmaz(m, p):
    if not m:
        return p
    x, y, z = p
    return (x * m[0] + y * m[3] + z * m[6] + m[9],
            x * m[1] + y * m[4] + z * m[7] + m[10],
            x * m[2] + y * m[5] + z * m[8] + m[11])


def _szoroz(a, b):
    """Két 3MF transzformáció egymás után: először a, aztán b."""
    if not a:
        return b
    if not b:
        return a
    A = [a[0:3] + [0], a[3:6] + [0], a[6:9] + [0], a[9:12] + [1]]
    B = [b[0:3] + [0], b[3:6] + [0], b[6:9] + [0], b[9:12] + [1]]
    C = [[sum(A[i][k] * B[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
    return [C[0][0], C[0][1], C[0][2], C[1][0], C[1][1], C[1][2],
            C[2][0], C[2][1], C[2][2], C[3][0], C[3][1], C[3][2]]


def _harommf(ut: Path):
    with zipfile.ZipFile(ut) as z:
        nevek = z.namelist()
        modellek = {}
        for n in nevek:
            if n.lower().endswith(".model"):
                try:
                    modellek["/" + n.lstrip("/")] = etree.fromstring(z.read(n))
                except etree.XMLSyntaxError:
                    pass
        # Bambu: objektum → extruder → filament szín
        filament_szinek, extruder = [], {}
        if "Metadata/project_settings.config" in nevek:
            try:
                ps = json.loads(z.read("Metadata/project_settings.config"))
                filament_szinek = [_szin(c) for c in ps.get("filament_colour", [])]
            except ValueError:
                pass
        if "Metadata/model_settings.config" in nevek:
            try:
                ms = etree.fromstring(z.read("Metadata/model_settings.config"))
                for obj in ms.iter("object"):
                    for m in obj.findall("metadata"):
                        if m.get("key") == "extruder":
                            extruder[obj.get("id")] = int(m.get("value") or 1)
            except (etree.XMLSyntaxError, ValueError):
                pass

    fo_ut = "/3D/3dmodel.model" if "/3D/3dmodel.model" in modellek else next(iter(modellek), None)
    if not fo_ut:
        return []

    cache: dict = {}

    def eroforrasok(fajl):
        if fajl in cache:
            return cache[fajl]
        gy = modellek.get(fajl)
        anyag, objektum = {}, {}
        if gy is not None:
            for el in gy.iter():
                if not isinstance(el.tag, str):
                    continue
                nev = _helyi(el)
                if nev == "basematerials":
                    anyag[el.get("id")] = [_szin(b.get("displaycolor")) for b in el if isinstance(b.tag, str)]
                elif nev == "colorgroup":
                    anyag[el.get("id")] = [_szin(c.get("color")) for c in el if isinstance(c.tag, str)]
                elif nev == "object":
                    objektum[el.get("id")] = el
        cache[fajl] = (anyag, objektum)
        return cache[fajl]

    out = []

    def kiir(fajl, obj_id, m, orokolt_szin, mely=0):
        if mely > 10 or len(out) >= MAX_HAROMSZOG:
            return
        anyag, objektum = eroforrasok(fajl)
        obj = objektum.get(obj_id)
        if obj is None:
            return
        obj_szin = orokolt_szin
        if obj.get("pid") in anyag:
            lista = anyag[obj.get("pid")]
            i = int(obj.get("pindex") or 0)
            obj_szin = (lista[i] if i < len(lista) else None) or obj_szin
        for gyerek in obj:
            if not isinstance(gyerek.tag, str):
                continue
            nev = _helyi(gyerek)
            if nev == "mesh":
                csucsok, harom = [], []
                for el in gyerek:
                    if not isinstance(el.tag, str):
                        continue
                    if _helyi(el) == "vertices":
                        csucsok = [(float(v.get("x")), float(v.get("y")), float(v.get("z")))
                                   for v in el if isinstance(v.tag, str)]
                    elif _helyi(el) == "triangles":
                        harom = [t for t in el if isinstance(t.tag, str)]
                csucsok = [_alkalmaz(m, p) for p in csucsok]
                for t in harom:
                    if len(out) >= MAX_HAROMSZOG:
                        break
                    szin = obj_szin
                    pid = t.get("pid")
                    if pid in anyag and t.get("p1") is not None:
                        lista = anyag[pid]
                        i = int(t.get("p1"))
                        szin = (lista[i] if i < len(lista) else None) or szin
                    try:
                        out.append(((csucsok[int(t.get("v1"))], csucsok[int(t.get("v2"))],
                                     csucsok[int(t.get("v3"))]), szin))
                    except (IndexError, TypeError, ValueError):
                        pass
            elif nev == "components":
                for c in gyerek:
                    if not isinstance(c.tag, str):
                        continue
                    utvonal = next((v for k, v in c.attrib.items() if k.endswith("path")), None)
                    kiir(utvonal or fajl, c.get("objectid"), _szoroz(_matrix(c.get("transform")), m),
                         obj_szin, mely + 1)

    _, objektumok = eroforrasok(fo_ut)
    gyoker = modellek[fo_ut]
    elemek = [el for el in gyoker.iter() if isinstance(el.tag, str) and _helyi(el) == "item"]
    for item in elemek:
        oid = item.get("objectid")
        szin = None
        if oid in extruder and 0 < extruder[oid] <= len(filament_szinek):
            szin = filament_szinek[extruder[oid] - 1]
        kiir(fo_ut, oid, _matrix(item.get("transform")), szin)
    if not elemek:
        for oid in objektumok:
            kiir(fo_ut, oid, None, None)
    return out


def haromszogek(ut: Path):
    k = ut.suffix.lower()
    if k == ".stl":
        return _stl(ut)
    if k == ".3mf":
        return _harommf(ut)
    return []


# ============================================================ előnézet rajzolás
def elonezet(hsz, w=960, h=640) -> QImage:
    im = QImage(w, h, QImage.Format_RGB32)
    im.fill(QColor("#1b1e25"))
    if not hsz:
        return im
    xs = [p[0] for t, _ in hsz for p in t]
    ys = [p[1] for t, _ in hsz for p in t]
    zs = [p[2] for t, _ in hsz for p in t]
    cx, cy, cz = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2

    a, f = math.radians(-35), math.radians(28)  # forgatás Z körül, rálátás felülről
    ca, sa, cf, sf = math.cos(a), math.sin(a), math.cos(f), math.sin(f)

    def forgat(p):
        x, y, z = p[0] - cx, p[1] - cy, p[2] - cz
        return x * ca - y * sa, x * sa + y * ca, z

    kamera = (0.0, -cf, sf)           # a modelltől a kamera felé mutató irány
    feny = (-0.45, -0.55, 0.70)
    fh = math.sqrt(sum(c * c for c in feny))
    feny = tuple(c / fh for c in feny)

    lista = []
    hatul = 0
    for t, szin in hsz:
        r = [forgat(q) for q in t]
        ux, uy, uz = (r[1][i] - r[0][i] for i in range(3))
        vx, vy, vz = (r[2][i] - r[0][i] for i in range(3))
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        nh = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1
        n = (n[0] / nh, n[1] / nh, n[2] / nh)
        lathato = n[0] * kamera[0] + n[1] * kamera[1] + n[2] * kamera[2] > 0
        hatul += not lathato
        p = [(q[0], q[1] * sf + q[2] * cf, q[1] * cf - q[2] * sf) for q in r]  # x, fel, mélység
        lista.append((sum(q[2] for q in p) / 3, p, n, szin, lathato))

    # ha a háromszögek többsége „hátat fordít”, a fájl normálisai fordítottak: nem vágunk
    vagas = hatul < len(lista) * 0.75
    sx = [q[0] for _, p, _, _, _ in lista for q in p]
    sy = [q[1] for _, p, _, _, _ in lista for q in p]
    szel, mag = (max(sx) - min(sx)) or 1, (max(sy) - min(sy)) or 1
    s = min(w * 0.78 / szel, h * 0.74 / mag)
    ox = w / 2 - (max(sx) + min(sx)) / 2 * s
    oy = h * 0.47 + (max(sy) + min(sy)) / 2 * s

    pt = QPainter(im)
    pt.setRenderHint(QPainter.Antialiasing)
    alja = oy - min(sy) * s                       # a modell legalsó pontja a képen
    arny = QPointF(w / 2, min(h * 0.93, alja - h * 0.02))
    g = QRadialGradient(arny, szel * s * 0.55)
    g.setColorAt(0, QColor(0, 0, 0, 130))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    pt.setBrush(QBrush(g))
    pt.setPen(QPen(QColor(0, 0, 0, 0)))
    pt.drawEllipse(arny, szel * s * 0.55, h * 0.06)

    lista.sort(key=lambda x: -x[0])
    for _, p, n, szin, lathato in lista:
        if vagas and not lathato:
            continue
        nn = n if lathato else (-n[0], -n[1], -n[2])
        k = max(0.0, nn[0] * feny[0] + nn[1] * feny[1] + nn[2] * feny[2])
        fenyero = 0.38 + 0.62 * k
        r, gg, b = szin or ALAP_SZIN
        c = QColor(min(255, int(r * fenyero)), min(255, int(gg * fenyero)), min(255, int(b * fenyero)))
        pt.setBrush(c)
        pt.setPen(QPen(c, 0.6))
        pt.drawPolygon(QPolygonF([QPointF(ox + q[0] * s, oy - q[1] * s) for q in p]))
    pt.end()
    return im


class _Jelzo(QObject):
    kesz = Signal(object, object)  # QImage vagy None, hibaüzenet vagy None


def szembol(hsz, W=1200, H=800, kenyszer=False, fordit=False) -> QImage | None:
    """Lapos, többszínű modell (pl. falióra-előlap) szemből, merőlegesen nézve,
    fehér háttéren – így jól látszik a minta. None, ha a modell nem ilyen.
    kenyszer=True: mindenképp szemből (pl. „színes” a fájl nevében).
    fordit=True: a másik oldalról, mint amit magától választana."""
    if not hsz:
        return None
    pts = [p for t, _ in hsz for p in t]
    mn = [min(p[i] for p in pts) for i in range(3)]
    mx = [max(p[i] for p in pts) for i in range(3)]
    ext = [mx[i] - mn[i] for i in range(3)]
    v = min(range(3), key=lambda i: ext[i])          # a vékony tengely
    a, b = [i for i in range(3) if i != v]
    if not kenyszer and (ext[v] > 0.25 * min(ext[a], ext[b]) or len({c for _, c in hsz}) < 2):
        return None

    def oldal(fentrol: bool):
        jel = 1 if fentrol else -1
        out = []
        for t, szin in hsz:
            u = [t[1][i] - t[0][i] for i in range(3)]
            w = [t[2][i] - t[0][i] for i in range(3)]
            n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
            nh = math.sqrt(sum(c * c for c in n)) or 1
            if n[v] / nh * jel > 0.05:
                out.append((sum(q[v] for q in t) / 3 * jel, t, szin, abs(n[v]) / 2))
        return out

    def rajzol(lista, fentrol: bool, W: int, H: int) -> QImage:
        lista = sorted(lista, key=lambda x: x[0])
        im = QImage(W, H, QImage.Format_RGB32)
        im.fill(QColor("#ffffff"))
        s = min(W * 0.86 / (ext[a] or 1), H * 0.86 / (ext[b] or 1))
        kx, ky = (mn[a] + mx[a]) / 2, (mn[b] + mx[b]) / 2
        tukor = 1 if fentrol else -1
        pt = QPainter(im)
        pt.setRenderHint(QPainter.Antialiasing)
        for _, t, szin, _ter in lista:
            r, g, bb = szin or ALAP_SZIN
            c = QColor(r, g, bb)
            pt.setBrush(c)
            pt.setPen(QPen(c, 0.6))
            pt.drawPolygon(QPolygonF([QPointF(W / 2 + tukor * (q[a] - kx) * s,
                                              H / 2 - (q[b] - ky) * s) for q in t]))
        pt.end()
        return im

    def minta(im: QImage) -> float:
        """Mennyi látszik a mintából: a modell képpontjai közül hány NEM az uralkodó szín."""
        kis = im.scaled(150, 100)
        db: dict = {}
        for y in range(kis.height()):
            for x in range(kis.width()):
                c = kis.pixel(x, y) & 0xFFFFFF
                if c != 0xFFFFFF:
                    k = ((c >> 16) // 32, ((c >> 8) & 255) // 32, (c & 255) // 32)
                    db[k] = db.get(k, 0) + 1
        ossz = sum(db.values())
        return 1 - max(db.values()) / ossz if ossz else 0.0

    # Melyik az eleje? Mindkét oldalt kicsiben megrajzoljuk, és az az eleje,
    # amelyiken több látszik a mintából (a hátoldal többnyire egyszínű lap).
    elol, hatul = oldal(True), oldal(False)
    fentrol = minta(rajzol(elol, True, 300, 200)) >= minta(rajzol(hatul, False, 300, 200))
    if fordit:
        fentrol = not fentrol
    return rajzol(elol if fentrol else hatul, fentrol, W, H)


def ujrakeretez(kep: QImage, W=1200, H=800) -> QImage:
    """A kép tartalmát (ami eltér a sarok színétől) kivágja, és W×H vászon közepére
    teszi, kb. 85%-os méretben. A háttér a sarok színe marad (pl. fehér)."""
    kep = kep.convertToFormat(QImage.Format_RGB32)
    hatter = kep.pixelColor(0, 0)
    kis = kep.scaled(256, 256, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    x0, y0, x1, y1 = kis.width(), kis.height(), -1, -1
    for y in range(kis.height()):
        for x in range(kis.width()):
            c = kis.pixelColor(x, y)
            if (abs(c.red() - hatter.red()) + abs(c.green() - hatter.green())
                    + abs(c.blue() - hatter.blue())) > 40:
                x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
    tart = kep.rect()
    if x1 >= 0:
        sx, sy = kep.width() / kis.width(), kep.height() / kis.height()
        tart = QRect(int(x0 * sx), int(y0 * sy), int((x1 - x0 + 1) * sx),
                     int((y1 - y0 + 1) * sy)).intersected(kep.rect())
    arany = min(W * 0.86 / tart.width(), H * 0.84 / tart.height())
    w, h = int(tart.width() * arany), int(tart.height() * arany)
    ki = QImage(W, H, QImage.Format_RGB32)
    ki.fill(hatter)
    p = QPainter(ki)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage(QRect((W - w) // 2, (H - h) // 2, w, h), kep, tart)
    p.end()
    return ki


def forgat_kep(kep: QImage, fok: int) -> QImage:
    """Borító elforgatása 90°-onként, utána újra középre igazítva."""
    if not fok % 360:
        return kep
    from PySide6.QtGui import QTransform
    return ujrakeretez(kep.transformed(QTransform().rotate(fok), Qt.SmoothTransformation))


def fusion_kep(ut: Path) -> QImage | None:
    """A Fusion a színes 3MF-be beleteszi a saját előnézeti képét
    (Metadata/thumbnail.png, fehér háttér). Ez sokkal szebb, mint a saját
    rajzolásunk, ezért ha van (és nem Bambu-projekt), ezt használjuk:
    a fehér szélt levágjuk, és 3:2 arányú, fehér hátterű képet adunk vissza."""
    try:
        with zipfile.ZipFile(ut) as z:
            nevek = set(z.namelist())
            if "Metadata/project_settings.config" in nevek:
                return None  # Bambu-projekt: ott a tálcakép a jobb
            nev = next((n for n in ("Metadata/thumbnail.png", "Metadata/Thumbnail.png")
                        if n in nevek), None)
            if not nev:
                return None
            adat = z.read(nev)
    except (OSError, zipfile.BadZipFile):
        return None
    kep = QImage()
    if not kep.loadFromData(adat) or kep.isNull():
        return None
    kep = kep.convertToFormat(QImage.Format_RGB32)
    # tartalom határa egy kicsinyített képen (gyors)
    kis = kep.scaled(256, 256, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    x0, y0, x1, y1 = kis.width(), kis.height(), -1, -1
    for y in range(kis.height()):
        for x in range(kis.width()):
            c = kis.pixelColor(x, y)
            if c.red() < 238 or c.green() < 238 or c.blue() < 238:
                x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
    if x1 < 0:
        return kep
    sx, sy = kep.width() / kis.width(), kep.height() / kis.height()
    tart = QRect(int(x0 * sx), int(y0 * sy), int((x1 - x0 + 1) * sx), int((y1 - y0 + 1) * sy))
    tart = tart.intersected(kep.rect())
    # 3:2 vászon, a tartalom kb. 82%-át tölti ki
    W, H = 1200, 800
    arany = min(W * 0.86 / tart.width(), H * 0.82 / tart.height())
    w, h = int(tart.width() * arany), int(tart.height() * arany)
    ki = QImage(W, H, QImage.Format_RGB32)
    ki.fill(QColor("#ffffff"))
    from PySide6.QtGui import QPainter as _P
    p = _P(ki)
    p.setRenderHint(_P.SmoothPixmapTransform)
    p.drawImage(QRect((W - w) // 2, (H - h) // 2, w, h), kep, tart)
    p.end()
    return ki


def _szines_nev(ut: Path) -> bool:
    import unicodedata
    n = unicodedata.normalize("NFKD", Path(ut).stem.lower()).encode("ascii", "ignore").decode()
    return "szines" in n


def elonezet_hatterben(ut: Path, visszahivas, fordit: bool = False,
                       szembol_kell: bool | None = None) -> None:
    """A rajzolás háttérszálon fut, a felület nem fagy le."""
    j = _Jelzo()
    aktiv = elonezet_hatterben.__dict__.setdefault("_aktiv", set())
    aktiv.add(j)  # életben tartjuk, amíg az eredmény meg nem érkezik

    def cb(kep, hiba):
        aktiv.discard(j)
        visszahivas(kep, hiba)
    j.kesz.connect(cb)

    def munka():
        try:
            hsz = haromszogek(ut)
            # 1. lapos, többszínű modell (előlap) → szemből
            kenyszer = _szines_nev(Path(ut)) if szembol_kell is None else szembol_kell
            kep = szembol(hsz, kenyszer=kenyszer, fordit=fordit)
            # 2. Fusion színes 3MF → a Fusion saját előnézeti képe
            if kep is None and Path(ut).suffix.lower() == ".3mf":
                kep = fusion_kep(Path(ut))
            if kep is not None:
                j.kesz.emit(kep, None)
            elif not hsz:
                j.kesz.emit(None, "A fájlban nem találtam modellt.")
            else:
                j.kesz.emit(elonezet(hsz), None)
        except Exception as e:  # noqa: BLE001
            j.kesz.emit(None, str(e))

    threading.Thread(target=munka, daemon=True).start()
