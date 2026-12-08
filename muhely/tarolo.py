"""
Tároló: minden adat valódi fájlként a fő mappában él.

Fő mappa/
├── Otletek/
│   ├── 2026-12-02_Mini CRT monitor.docx          (csak szöveg)
│   └── 2026-12-02_Golf II ora/                   (csatolmánnyal)
│       ├── jegyzet.docx
│       └── vazlat.jpg
└── Projektek/
    └── Teknos figura/
        ├── adatlap.json
        ├── borito.jpg
        ├── jegyzet.docx
        ├── v1/ ...
        └── v2/ ...
"""
from __future__ import annotations

import datetime
import json
import os
import re
import shutil
from pathlib import Path

from docx import Document

ALLAPOTOK = ["Tervezve", "Folyamatban", "Kész"]
EREDMENYEK = ["Sikeres", "Részben sikerült", "Sikertelen"]

KEP_KITERJ = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
MODELL_KITERJ = {".stl", ".3mf", ".f3d", ".step", ".stp", ".obj",
                 ".gcode", ".svg", ".dxf", ".blend"}

ADATLAP_MEZOK = [
    ("anyag", "Anyag (típus, szín)"),
    ("gramm", "Felhasznált anyag (g)"),
    ("koltseg", "Anyagköltség (Ft)"),
    ("ido", "Nyomtatási idő"),
    ("reteg", "Rétegvastagság (mm)"),
    ("kitoltes", "Kitöltés (%)"),
    ("nyomtato", "Nyomtató"),
    ("ar", "Eladási ár (Ft)"),
]

JEGYZET_CIM = "Leírás / jegyzet"
KOZOS_MAPPA = "Közös alkatrészek"
VALTOZAT_MAPPA = "Változatok"
ADATLAP_CIM = "Nyomtatási adatlap"

VERZIO_MINTA = re.compile(r"^v(\d+)$", re.IGNORECASE)
TILTOTT_KAR = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
BEJOVO = "_Bejovo"
BORITO_NEVEK = ["borito.jpg", "borito.jpeg", "borito.png", "borito.webp"]
KIHAGYOTT = {"desktop.ini", "thumbs.db", ".ds_store", "adatlap.json",
             "jegyzet.docx"}


# ------------------------------------------------------------------ segédek
def most() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def _ascii(s: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def biztonsagos_nev(nev: str) -> str:
    """Windowson is érvényes fájl-/mappanév (ékezet maradhat)."""
    nev = TILTOTT_KAR.sub("", nev)
    nev = re.sub(r"\s+", " ", nev).strip().strip(".")
    return nev[:80] or "Névtelen"


def egyedi_utvonal(ut: Path) -> Path:
    """Ha már létezik, ' (2)', ' (3)' ... utótagot kap."""
    if not ut.exists():
        return ut
    alap, kit = (ut.name, "") if ut.is_dir() else (ut.stem, ut.suffix)
    i = 2
    while True:
        uj = ut.with_name(f"{alap} ({i}){kit}")
        if not uj.exists():
            return uj
        i += 1


def ideiglenes(nev: str) -> bool:
    n = nev.lower()
    return (n.startswith("~$") or n.startswith(".") or n.endswith(".tmp")
            or ".tmp." in n or n in KIHAGYOTT)


def fajlok(mappa: Path) -> list[Path]:
    try:
        return sorted((f for f in mappa.iterdir()
                       if f.is_file() and not ideiglenes(f.name)),
                      key=lambda f: f.name.lower())
    except OSError:
        return []


def masol(forras: Path, cel_mappa: Path) -> Path:
    cel_mappa.mkdir(parents=True, exist_ok=True)
    cel = egyedi_utvonal(cel_mappa / forras.name)
    shutil.copy2(forras, cel)
    return cel


# ------------------------------------------------------------ Word jegyzetek
def jegyzet_irasa(ut: Path, cim: str, cimkek: list[str], szoveg: str,
                  linkek: list[str] | None = None) -> None:
    doc = Document()
    doc.add_heading(cim or "Jegyzet", level=1)
    if cimkek:
        doc.add_paragraph("Címkék: " + ", ".join(cimkek))
    for l in linkek or []:
        doc.add_paragraph("Link: " + l)
    for sor in szoveg.splitlines():
        doc.add_paragraph(sor)
    doc.add_paragraph("")
    doc.add_paragraph("Létrehozva: " + datetime.datetime.now()
                      .strftime("%Y.%m.%d %H:%M"))
    doc.save(str(ut))


_jegyzet_cache: dict = {}


def jegyzet_olvasasa(ut: Path) -> tuple[str, list[str], str]:
    """(cím, címkék, szöveg) – ha a fájl épp szinkronizál, üres értékek."""
    return jegyzet_olvasasa_teljes(ut)[:3]


def jegyzet_olvasasa_teljes(ut: Path) -> tuple[str, list[str], str, list[str]]:
    """(cím, címkék, szöveg, linkek). Gyorsítótárazva: csak akkor olvassa újra,
    ha a fájl változott."""
    try:
        st = ut.stat()
        kulcs = (str(ut), st.st_mtime_ns, st.st_size)
    except OSError:
        return "", [], "", []
    if kulcs in _jegyzet_cache:
        return _jegyzet_cache[kulcs]
    try:
        sorok = [p.text for p in Document(str(ut)).paragraphs]
    except Exception:
        return "", [], "", []
    eredmeny = _jegyzet_feldolgozas4(sorok)
    _jegyzet_cache[kulcs] = eredmeny
    return eredmeny


def _jegyzet_feldolgozas(sorok: list[str]) -> tuple[str, list[str], str]:
    return _jegyzet_feldolgozas4(sorok)[:3]


def _jegyzet_feldolgozas4(sorok: list[str]) -> tuple[str, list[str], str, list[str]]:
    cim, cimkek, torzs, linkek = "", [], [], []
    for s in sorok:
        if not cim and s.strip():
            cim = s.strip()
        elif s.startswith("Címkék:"):
            cimkek = [c.strip() for c in s[7:].split(",") if c.strip()]
        elif s.startswith("Link:") and s[5:].strip():
            linkek.append(s[5:].strip())
        elif s.startswith("Létrehozva:"):
            continue
        elif cim:
            torzs.append(s)
    return cim, cimkek, "\n".join(torzs).strip(), linkek


# ------------------------------------------------------------------ Projekt
class Projekt:
    def __init__(self, mappa: Path):
        self.mappa = mappa
        self.adat = self._betolt()
        self._osszegzes: dict | None = None

    @property
    def osszegzes(self) -> dict:
        """Egyszer kiszámolt adatok a kártyához (nem olvas lemezt minden rajzoláskor)."""
        if self._osszegzes is None:
            borito = self.borito()
            if not borito:  # összetett projektnél az első változat képe
                for v in self.valtozatok():
                    borito = self.resz_borito(v)
                    if borito:
                        break
            self._osszegzes = {
                "formatumok": self.formatumok(),
                "borito": borito,
                "verziok": len(self.verziok()),
                "valtozatok": len(self.valtozatok()),
                "alkatreszek": len(self.alkatreszek()),
                "kereso": self.keresheto_szoveg(),
            }
        return self._osszegzes

    # --- összetett projekt: közös alkatrészek + változatok
    def alkatreszek(self) -> list[dict]:
        # másolatot adunk vissza: a felület szabadon szerkesztheti, a mentés a resz_ment()
        return [json.loads(json.dumps(r)) for r in self.adat.get("alkatreszek", [])
                if isinstance(r, dict)]

    def valtozatok(self) -> list[dict]:
        v = [json.loads(json.dumps(r)) for r in self.adat.get("valtozatok", []) if isinstance(r, dict)]
        return sorted(v, key=lambda r: r.get("nev", "").lower())

    @property
    def osszetett(self) -> bool:
        return bool(self.alkatreszek() or self.valtozatok())

    @property
    def valtozat_resz(self) -> str:
        return self.adat.get("valtozat_resz") or "Előlap"

    def resz_tipus(self, r: dict) -> str:
        return "valtozat" if any(x.get("id") == r.get("id") for x in self.valtozatok()) else "alkatresz"

    def resz_mappa(self, r: dict) -> Path:
        alap = KOZOS_MAPPA if self.resz_tipus(r) == "alkatresz" else VALTOZAT_MAPPA
        return self.mappa / alap / (r.get("mappa") or biztonsagos_nev(r.get("nev", "Névtelen")))

    def resz_fajlok(self, r: dict) -> list[Path]:
        m = self.resz_mappa(r)
        try:
            return sorted((f for f in m.rglob("*") if f.is_file() and not ideiglenes(f.name)
                           and f.name.lower() not in BORITO_NEVEK),
                          key=lambda f: str(f).lower())
        except OSError:
            return []

    def resz_borito(self, r: dict) -> Path | None:
        m = self.resz_mappa(r)
        for n in BORITO_NEVEK:
            if (m / n).exists():
                return m / n
        return None

    def _uj_resz(self, lista_kulcs: str, mappa_alap: str, nev: str) -> dict:
        import datetime as _dt
        nev = nev.strip() or "Névtelen"
        mappa = egyedi_utvonal(self.mappa / mappa_alap / biztonsagos_nev(nev))
        mappa.mkdir(parents=True)
        r = {"id": _dt.datetime.now().strftime("%Y%m%d%H%M%S%f"), "nev": nev,
             "mappa": mappa.name, "adatlap": {}}
        self.adat.setdefault(lista_kulcs, []).append(r)
        self.ment()
        return json.loads(json.dumps(r))

    def uj_alkatresz(self, nev: str) -> dict:
        return self._uj_resz("alkatreszek", KOZOS_MAPPA, nev)

    def uj_valtozat(self, nev: str) -> dict:
        return self._uj_resz("valtozatok", VALTOZAT_MAPPA, nev)

    def resz_ment(self, r: dict) -> dict:
        """Módosított rész mentése; ha a neve változott, a mappája is követi."""
        kulcs = "valtozatok" if self.resz_tipus(r) == "valtozat" else "alkatreszek"
        regi = next((x for x in self.adat.get(kulcs, []) if x.get("id") == r["id"]), None)
        if regi and regi.get("nev") != r.get("nev"):
            alap = VALTOZAT_MAPPA if kulcs == "valtozatok" else KOZOS_MAPPA
            regi_m = self.mappa / alap / regi.get("mappa", "")
            cel = egyedi_utvonal(self.mappa / alap / biztonsagos_nev(r["nev"]))
            try:
                if regi_m.exists():
                    regi_m.rename(cel)
                r["mappa"] = cel.name
            except OSError:
                r["mappa"] = regi.get("mappa")
        r = json.loads(json.dumps(r))
        self.adat[kulcs] = [r if x.get("id") == r["id"] else x for x in self.adat.get(kulcs, [])]
        self.ment()
        return r

    def resz_eltavolit(self, r: dict) -> None:
        for kulcs in ("alkatreszek", "valtozatok"):
            self.adat[kulcs] = [x for x in self.adat.get(kulcs, []) if x.get("id") != r.get("id")]
        self.ment()

    @staticmethod
    def _g_p(r: dict) -> tuple[float, float]:
        from .kalkulacio import perc, szam
        lap = r.get("adatlap", {})
        return szam(lap.get("gramm")) or 0.0, perc(lap.get("ido")) or 0.0

    def kozos_osszeg(self) -> tuple[float, float]:
        g = p = 0.0
        for r in self.alkatreszek():
            a, b = self._g_p(r)
            g, p = g + a, p + b
        return g, p

    def valtozat_osszeg(self, v: dict) -> tuple[float, float]:
        g, p = self.kozos_osszeg()
        a, b = self._g_p(v)
        return g + a, p + b

    @property
    def json_ut(self) -> Path:
        return self.mappa / "adatlap.json"

    def json_ido(self) -> float:
        try:
            return self.json_ut.stat().st_mtime
        except OSError:
            return 0.0

    def _betolt(self) -> dict:
        adat = {
            "nev": self.mappa.name, "allapot": "Tervezve", "cimkek": [],
            "gyujtemeny": "", "leiras": "", "vegleges_verzio": "",
            "adatlap": {k: "" for k, _ in ADATLAP_MEZOK},
            "verzio_megjegyzesek": {}, "letrehozva": most(),
            "modositva": most(),
        }
        try:
            beolvasott = json.loads(self.json_ut.read_text(encoding="utf-8"))
            if isinstance(beolvasott, dict):
                lap = {**adat["adatlap"], **beolvasott.get("adatlap", {})}
                adat.update(beolvasott)
                adat["adatlap"] = lap
        except (OSError, ValueError):
            pass
        return adat

    def ujratolt(self) -> None:
        self.adat = self._betolt()
        self._osszegzes = None

    def ment(self) -> None:
        self.adat["modositva"] = most()
        self._ir()

    @property
    def kedvenc(self) -> bool:
        return bool(self.adat.get("kedvenc"))

    def kedvenc_beallit(self, be: bool) -> None:
        """Csillag – a „módosítva” időt NEM változtatja (a sorrend ne ugorjon)."""
        self.adat["kedvenc"] = bool(be)
        self._ir()

    def _ir(self) -> None:
        tmp = self.mappa / "adatlap.json.tmp"
        tmp.write_text(json.dumps(self.adat, ensure_ascii=False, indent=2),
                       encoding="utf-8")
        os.replace(tmp, self.json_ut)

    # --- tulajdonságok
    @property
    def nev(self) -> str:
        return self.adat.get("nev") or self.mappa.name

    @property
    def allapot(self) -> str:
        a = self.adat.get("allapot", "Tervezve")
        return a if a in ALLAPOTOK else "Tervezve"

    def borito(self) -> Path | None:
        for n in BORITO_NEVEK:
            if (self.mappa / n).exists():
                return self.mappa / n
        return None

    # --- Word jegyzet (kétirányú: program ⇄ jegyzet.docx)
    def jegyzet_ut(self) -> Path:
        ut = self.mappa / "jegyzet.docx"
        if not ut.exists():
            self.jegyzet_irasa()
        return ut

    def jegyzet_irasa(self) -> None:
        """A jegyzet.docx újraírása a program adataiból. Ha a Word nyitva tartja,
        OSError-t dob, és megjelöli, hogy később frissíteni kell."""
        a = self.adat
        doc = Document()
        doc.add_heading(self.nev, level=1)
        info = [f"Állapot: {self.allapot}"]
        if a.get("gyujtemeny"):
            info.append(f"Gyűjtemény: {a['gyujtemeny']}")
        if a.get("cimkek"):
            info.append("Címkék: " + ", ".join(a["cimkek"]))
        bek = doc.add_paragraph(" · ".join(info))
        for r in bek.runs:
            r.italic = True
        doc.add_heading(JEGYZET_CIM, level=2)
        for sor in (a.get("leiras") or "").splitlines() or [""]:
            doc.add_paragraph(sor)
        lap = [(c, str(a["adatlap"].get(k, ""))) for k, c in ADATLAP_MEZOK
               if str(a["adatlap"].get(k, "")).strip()]
        if self.osszetett:
            lap = [(c, v) for c, v in lap if c not in ("Felhasznált anyag (g)", "Nyomtatási idő",
                                                       "Anyagköltség (Ft)", "Eladási ár (Ft)")]
        if lap:
            doc.add_heading(ADATLAP_CIM, level=2)
            t = doc.add_table(rows=0, cols=2)
            t.style = "Table Grid"
            for c, v in lap:
                cellak = t.add_row().cells
                cellak[0].text, cellak[1].text = c, v
        for cim, lista, ar in (("Közös alkatrészek", self.alkatreszek(), False),
                               (f"Változatok ({self.valtozat_resz})", self.valtozatok(), True)):
            if not lista:
                continue
            doc.add_heading(cim, level=2)
            t = doc.add_table(rows=1, cols=5 if ar else 4)
            t.style = "Table Grid"
            fej = ["Név", "Idő", "Anyag (g)", "Anyag"] + (["Eladási ár (Ft)"] if ar else [])
            for i, f in enumerate(fej):
                t.rows[0].cells[i].text = f
            for r in lista:
                l = r.get("adatlap", {})
                ert = [r.get("nev", ""), l.get("ido", ""), l.get("gramm", ""), l.get("anyag", "")]
                if ar:
                    ert.append(l.get("ar", ""))
                cellak = t.add_row().cells
                for i, e in enumerate(ert):
                    cellak[i].text = str(e)
        ut = self.mappa / "jegyzet.docx"
        tmp = self.mappa / "jegyzet.tmp.docx"
        doc.save(str(tmp))
        try:
            os.replace(tmp, ut)
        except OSError:
            tmp.unlink(missing_ok=True)
            a["jegyzet_fuggo"] = True
            raise
        a["jegyzet_ido"] = ut.stat().st_mtime
        a.pop("jegyzet_fuggo", None)

    def _jegyzet_beolvasasa(self) -> str | None:
        try:
            bek = Document(str(self.mappa / "jegyzet.docx")).paragraphs
        except Exception:
            return None
        szovegek = [p.text for p in bek]
        if JEGYZET_CIM in [s.strip() for s in szovegek]:
            i = [s.strip() for s in szovegek].index(JEGYZET_CIM) + 1
            sorok = []
            for p in bek[i:]:
                if p.text.strip() == ADATLAP_CIM or (p.style is not None and
                                                    p.style.name.startswith("Heading")):
                    break
                sorok.append(p.text)
            return "\n".join(sorok).strip()
        return _jegyzet_feldolgozas(szovegek)[2]  # régi formátum

    def jegyzet_szinkron(self) -> bool:
        """Ha a Wordben módosítottad a jegyzetet, átveszi a program.
        Visszaadja, változott-e a leírás."""
        ut = self.mappa / "jegyzet.docx"
        a = self.adat
        if not ut.exists():
            return False
        m = ut.stat().st_mtime
        if "jegyzet_ido" not in a:          # régebbi projekt: a program adata nyer
            if a.get("leiras"):
                try:
                    self.jegyzet_irasa()
                    self.ment()
                except OSError:
                    pass
                return False
            a["jegyzet_ido"] = 0
        if m > float(a.get("jegyzet_ido", 0)) + 1:
            szoveg = self._jegyzet_beolvasasa()
            if szoveg is None:
                return False
            valtozott = szoveg != (a.get("leiras") or "")
            a["leiras"] = szoveg
            a["jegyzet_ido"] = m
            a.pop("jegyzet_fuggo", None)
            self.ment()
            return valtozott
        if a.get("jegyzet_fuggo"):            # korábban nyitva volt a Wordben
            try:
                self.jegyzet_irasa()
                self.ment()
            except OSError:
                pass
        return False

    # --- verziók és fájlcsoportok
    def verziok(self) -> list[Path]:
        try:
            v = [d for d in self.mappa.iterdir()
                 if d.is_dir() and VERZIO_MINTA.match(d.name)]
        except OSError:
            return []
        return sorted(v, key=lambda d: int(VERZIO_MINTA.match(d.name)[1]))

    def csoportok(self) -> list[tuple[str, Path]]:
        """Verziók (legújabb elöl), egyéb almappák, végül a gyökér fájljai."""
        out = [(d.name, d) for d in reversed(self.verziok())]
        try:
            egyeb = sorted((d for d in self.mappa.iterdir()
                            if d.is_dir() and not VERZIO_MINTA.match(d.name)
                            and not ideiglenes(d.name)),
                           key=lambda d: d.name.lower())
        except OSError:
            egyeb = []
        out += [(d.name, d) for d in egyeb]
        out.append(("Egyéb (projekt mappa)", self.mappa))
        return out

    def csoport_fajlai(self, mappa: Path) -> list[Path]:
        if mappa == self.mappa:
            return [x for x in fajlok(mappa)
                    if x.name.lower() not in BORITO_NEVEK]
        if VERZIO_MINTA.match(mappa.name):
            return fajlok(mappa)
        # egyéb almappa (pl. kepek, _otlet): a mélyebb fájlokat is mutatjuk
        try:
            return sorted((x for x in mappa.rglob("*") if x.is_file()
                           and not ideiglenes(x.name)),
                          key=lambda x: str(x).lower())
        except OSError:
            return []

    def osszes_fajl(self) -> list[Path]:
        out = []
        for _, m in self.csoportok():
            out += self.csoport_fajlai(m)
        return out

    def formatumok(self) -> list[str]:
        k = {f.suffix.lower() for f in self.osszes_fajl()}
        return sorted(x[1:].upper() for x in k & MODELL_KITERJ)

    def uj_verzio(self) -> Path:
        v = self.verziok()
        n = int(VERZIO_MINTA.match(v[-1].name)[1]) + 1 if v else 1
        uj = self.mappa / f"v{n}"
        uj.mkdir(exist_ok=True)
        return uj

    def legujabb_verzio(self) -> Path:
        v = self.verziok()
        return v[-1] if v else self.uj_verzio()

    def fajlok_hozzaadasa(self, utak: list[Path], cel: Path | None = None):
        cel = cel or self.legujabb_verzio()
        return [masol(Path(u), cel) for u in utak if Path(u).is_file()]

    # --- nyomtatási napló
    def naplo(self) -> list[dict]:
        n = [b for b in self.adat.get("naplo", []) if isinstance(b, dict)]
        return sorted(n, key=lambda b: (b.get("datum", ""), b.get("id", "")), reverse=True)

    def naplo_ment(self, b: dict, foto: Path | None = None) -> dict:
        """Új vagy módosított bejegyzés. A fotó a projekt naplo/ mappájába másolódik."""
        import datetime as _dt
        b = dict(b)
        if not b.get("id"):
            b["id"] = _dt.datetime.now().strftime("%Y%m%d%H%M%S%f")
        if foto and Path(foto).is_file():
            cel = self.mappa / "naplo"
            cel.mkdir(exist_ok=True)
            nev = f"{b.get('datum', '').replace('.', '').replace(' ', '')}_{b['id'][-6:]}{Path(foto).suffix.lower()}"
            uj = egyedi_utvonal(cel / nev)
            shutil.copy2(foto, uj)
            b["foto"] = uj.relative_to(self.mappa).as_posix()
        lista = [x for x in self.adat.get("naplo", []) if x.get("id") != b["id"]]
        lista.append(b)
        self.adat["naplo"] = lista
        self.ment()
        return b

    def naplo_torol(self, azon: str) -> None:
        self.adat["naplo"] = [x for x in self.adat.get("naplo", []) if x.get("id") != azon]
        self.ment()

    def naplo_osszesites(self) -> dict:
        n = self.naplo()
        db = lambda b: max(1, int(float(str(b.get("darab") or 1).replace(",", ".")) or 1))  # noqa: E731
        ossz = sum(db(b) for b in n)
        jo = sum(db(b) for b in n if b.get("eredmeny") == "Sikeres")
        rossz = sum(db(b) for b in n if b.get("eredmeny") == "Sikertelen")
        gramm = 0.0
        for b in n:
            try:
                gramm += float(str(b.get("gramm") or 0).replace(",", ".").replace(" ", ""))
            except ValueError:
                pass
        return {"bejegyzes": len(n), "darab": ossz, "sikeres": jo, "sikertelen": rossz,
                "selejt": (rossz / ossz * 100) if ossz else 0.0, "gramm": gramm}

    def borito_kepbol(self, kep) -> None:
        """QImage (pl. modellből rajzolt előnézet) mentése borítónak."""
        tmp = self.mappa / "borito.tmp.png"
        kep.save(str(tmp))
        try:
            self.borito_beallitasa(tmp)
        finally:
            tmp.unlink(missing_ok=True)

    def borito_bajtokbol(self, adat: bytes, kit: str = ".png") -> None:
        tmp = self.mappa / f"borito.tmp{kit}"
        tmp.write_bytes(adat)
        try:
            self.borito_beallitasa(tmp)
        finally:
            tmp.unlink(missing_ok=True)

    def verzio_torolve(self, nev: str) -> None:
        """Törölt verzió nyomainak eltávolítása az adatlapról."""
        if self.adat.get("vegleges_verzio") == nev:
            self.adat["vegleges_verzio"] = ""
        self.adat.get("verzio_megjegyzesek", {}).pop(nev, None)
        self.ment()

    def borito_beallitasa(self, kep: Path) -> None:
        for n in BORITO_NEVEK:
            (self.mappa / n).unlink(missing_ok=True)
        kit = kep.suffix.lower() if kep.suffix.lower() in {
            ".jpg", ".jpeg", ".png", ".webp"} else ".jpg"
        shutil.copy2(kep, self.mappa / f"borito{kit}")

    def atnevez(self, uj_nev: str) -> None:
        """A mappát is átnevezi, hogy a Drive-ban is egyezzen."""
        self.adat["nev"] = uj_nev.strip() or self.nev
        cel = self.mappa.with_name(biztonsagos_nev(self.adat["nev"]))
        if cel != self.mappa:
            cel = egyedi_utvonal(cel)
            self.mappa.rename(cel)
            self.mappa = cel
        try:
            self.jegyzet_irasa()
        except OSError:
            pass
        self.ment()

    def keresheto_szoveg(self) -> str:
        a = self.adat
        return " ".join([self.nev, a.get("gyujtemeny", ""), a.get("leiras", ""),
                         " ".join(a.get("cimkek", [])),
                         " ".join(r.get("nev", "") for r in self.alkatreszek() + self.valtozatok()),
                         " ".join(f.name for f in self.osszes_fajl())]).lower()


# -------------------------------------------------------------------- Ötlet
class Otlet:
    def __init__(self, ut: Path):
        self.ut = ut  # .docx fájl VAGY mappa
        self.teszt = False
        self.cim, self.cimkek, self.szoveg, self.linkek = jegyzet_olvasasa_teljes(self.docx)
        if not self.cim:
            self.cim = self._nev_datum_nelkul()
        self._csat_frissit()

    @property
    def docx(self) -> Path:
        return self.ut / "jegyzet.docx" if self.ut.is_dir() else self.ut

    def _nev_datum_nelkul(self) -> str:
        nev = self.ut.stem if self.ut.is_file() else self.ut.name
        return re.sub(r"^\d{4}-\d{2}-\d{2}_", "", nev)

    @property
    def datum(self) -> str:
        m = re.match(r"^(\d{4}-\d{2}-\d{2})_", self.ut.name)
        return m[1].replace("-", ".") if m else ""

    def csatolmanyok(self) -> list[Path]:
        return self._csat

    def _csat_frissit(self):
        # A borítókép nem csatolmány – külön mezőben látszik.
        self._csat = ([f for f in fajlok(self.ut) if f.name.lower() not in BORITO_NEVEK]
                      if self.ut.is_dir() else [])

    # --- borítókép (borito.jpg/png/… az ötlet mappájában)
    def borito(self) -> Path | None:
        if not self.ut.is_dir():
            return None
        for n in BORITO_NEVEK:
            if (self.ut / n).exists():
                return self.ut / n
        return None

    def borito_beallitasa(self, kep: Path, athelyez: bool = False) -> None:
        """Új borító. athelyez=True: egy meglévő csatolmányból lesz a borító."""
        self.mappava()
        kep = Path(kep)
        for n in BORITO_NEVEK:
            if (self.ut / n) != kep:
                (self.ut / n).unlink(missing_ok=True)
        kit = kep.suffix.lower() if kep.suffix.lower() in {
            ".jpg", ".jpeg", ".png", ".webp"} else ".jpg"
        cel = self.ut / f"borito{kit}"
        if athelyez:
            shutil.move(str(kep), str(cel))
        else:
            shutil.copy2(kep, cel)
        self._csat_frissit()

    def borito_torlese(self) -> None:
        b = self.borito()
        if b:
            b.unlink(missing_ok=True)

    def kartyakep(self) -> Path | None:
        """A csempén ez látszik: a borító, ha nincs, az első képcsatolmány."""
        b = self.borito()
        if b:
            return b
        k = self.kepek()
        return k[0] if k else None

    def mappava(self) -> None:
        """Egyfájlos (csak .docx) ötletből mappa lesz, hogy csatolmány kerülhessen bele."""
        if self.ut.is_file():
            mappa = egyedi_utvonal(self.ut.parent / self.ut.stem)
            mappa.mkdir()
            shutil.move(str(self.ut), str(mappa / "jegyzet.docx"))
            self.ut = mappa

    def csatolmany_hozzaad(self, utak: list[Path]) -> None:
        self.mappava()
        for u in utak:
            if Path(u).is_file():
                masol(Path(u), self.ut)
        self._csat_frissit()

    def mentes(self, cim: str, cimkek: list[str], szoveg: str,
               linkek: list[str] | None = None) -> None:
        """Jegyzet újraírása; ha a cím változott, a fájl/mappa neve is követi."""
        if linkek is None:
            linkek = self.linkek
        jegyzet_irasa(self.docx, cim, cimkek, szoveg, linkek)
        self.linkek = list(linkek)
        if cim and cim != self.cim:
            elotag = f"{self.datum.replace('.', '-')}_" if self.datum else ""
            uj_nev = elotag + biztonsagos_nev(cim) + ("" if self.ut.is_dir() else ".docx")
            cel = self.ut.with_name(uj_nev)
            if cel != self.ut:
                try:
                    cel = egyedi_utvonal(cel)
                    self.ut.rename(cel)
                    self.ut = cel
                except OSError:
                    pass
        self.cim, self.cimkek, self.szoveg = cim, cimkek, szoveg
        self._csat_frissit()

    def kepek(self) -> list[Path]:
        return [f for f in self.csatolmanyok()
                if f.suffix.lower() in KEP_KITERJ]

    def ido(self) -> float:
        try:
            return self.ut.stat().st_mtime
        except OSError:
            return 0.0


# ------------------------------------------------------------------- Tároló
class Tarolo:
    def __init__(self, fo_mappa: Path):
        self.fo = Path(fo_mappa)
        self.projektek_mappa = self.fo / "Projektek"
        self.otletek_mappa = self.fo / "Otletek"
        self.projektek_mappa.mkdir(parents=True, exist_ok=True)
        self.otletek_mappa.mkdir(parents=True, exist_ok=True)

    # --- projektek
    def projektek(self) -> list[Projekt]:
        try:
            d = [x for x in self.projektek_mappa.iterdir()
                 if x.is_dir() and not ideiglenes(x.name)]
        except OSError:
            return []
        p = [Projekt(x) for x in d]
        # csillagozott projektek mindig elöl, azon belül a legutóbb módosított
        p.sort(key=lambda x: (x.kedvenc, x.adat.get("modositva", "")), reverse=True)
        return p

    def gyujtemenyek(self, projektek: list[Projekt] | None = None) -> list[str]:
        if projektek is None:
            projektek = self.projektek()
        return sorted({p.adat.get("gyujtemeny", "") for p in projektek}
                      - {""}, key=str.lower)

    def uj_projekt(self, nev: str, gyujtemeny: str = "",
                   allapot: str = "Tervezve") -> Projekt:
        mappa = egyedi_utvonal(self.projektek_mappa / biztonsagos_nev(nev))
        mappa.mkdir(parents=True)
        (mappa / "v1").mkdir()
        p = Projekt(mappa)
        p.adat.update({"nev": nev.strip() or mappa.name,
                       "gyujtemeny": gyujtemeny.strip(),
                       "allapot": allapot, "letrehozva": most()})
        try:
            p.jegyzet_irasa()
        except OSError:
            pass
        p.ment()
        return p

    # --- tesztadatok jegyzéke (rejtett fájl a fő mappában)
    @property
    def teszt_jegyzek(self) -> Path:
        return self.fo / ".teszt_adatok.json"

    def teszt_utak(self) -> set[str]:
        try:
            return set(json.loads(self.teszt_jegyzek.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return set()

    def teszt_van(self) -> bool:
        return any((self.fo / u).exists() for u in self.teszt_utak())

    # --- ötletek
    def otletek(self) -> list[Otlet]:
        out = []
        try:
            elemek = list(self.otletek_mappa.iterdir())
        except OSError:
            return []
        for e in elemek:
            if ideiglenes(e.name):
                continue
            if e.is_file() and e.suffix.lower() == ".docx":
                out.append(Otlet(e))
            elif e.is_dir() and (e / "jegyzet.docx").exists():
                out.append(Otlet(e))
        teszt = self.teszt_utak()
        for o in out:
            o.teszt = o.ut.relative_to(self.fo).as_posix() in teszt
        out.sort(key=lambda o: (o.datum, o.ido()), reverse=True)
        return out

    def uj_otlet(self, cim: str, szoveg: str, cimkek: list[str],
                 csatolmanyok: list[Path], borito: Path | None = None,
                 linkek: list[str] | None = None) -> Otlet:
        nev = (f"{datetime.date.today().isoformat()}_"
               f"{biztonsagos_nev(cim or szoveg[:40] or 'Ötlet')}")
        if csatolmanyok or borito:
            mappa = egyedi_utvonal(self.otletek_mappa / nev)
            mappa.mkdir()
            jegyzet_irasa(mappa / "jegyzet.docx", cim, cimkek, szoveg, linkek)
            for c in csatolmanyok:
                masol(Path(c), mappa)
            o = Otlet(mappa)
            if borito:
                o.borito_beallitasa(Path(borito))
            return o
        ut = egyedi_utvonal(self.otletek_mappa / f"{nev}.docx")
        jegyzet_irasa(ut, cim, cimkek, szoveg, linkek)
        return Otlet(ut)

    # --- telefonról érkezett ötletek (Google Apps Script űrlap → _Bejovo)
    @property
    def bejovo_mappa(self) -> Path:
        return self.fo / BEJOVO

    def bejovo_feldolgozas(self) -> list[str]:
        """A _Bejovo mappában lévő kész beküldésekből ötletet csinál.
        Egy beküldés = egy almappa: otlet.json (szöveg + fájllista) és a képek.
        Csak akkor dolgozza fel, ha a Drive már minden fájlt teljes méretben lehozott."""
        m = self.bejovo_mappa
        if not m.is_dir():
            return []
        kesz: list[str] = []
        try:
            elemek = sorted(m.iterdir())
        except OSError:
            return []
        for d in elemek:
            if not d.is_dir() or ideiglenes(d.name):
                continue
            try:
                adat = json.loads((d / "otlet.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue  # még nem érkezett meg teljesen
            if not self._bejovo_teljes(d, adat):
                continue
            try:
                if adat.get("tipus") == "naplo":
                    kesz.append(self._bejovo_naplo(d, adat))
                else:
                    kesz.append(self._bejovobol(d, adat).cim)
            except (OSError, ValueError, KeyError):
                continue
        return [k for k in kesz if k]

    def _bejovo_naplo(self, d: Path, adat: dict) -> str:
        """Telefonról küldött nyomtatási napló-bejegyzés (eredmény, megjegyzés, fotó)."""
        pm = self.projektek_mappa / str(adat.get("projekt", ""))
        if not (pm / "adatlap.json").exists():
            return ""  # a projekt még nem szinkronizált / nem létezik – később újra próbáljuk
        # „lefoglaljuk” (rejtett névre nevezzük), hogy két gép ne vegye fel kétszer
        fogl = d.with_name("." + d.name)
        d.rename(fogl)
        p = Projekt(pm)
        datum = str(adat.get("datum") or "")[:10]
        try:
            datum = datetime.date.fromisoformat(datum).strftime("%Y. %m. %d.")
        except ValueError:
            datum = datetime.date.today().strftime("%Y. %m. %d.")
        b = {"datum": datum, "verzio": str(adat.get("verzio") or ""),
             "eredmeny": adat.get("eredmeny") if adat.get("eredmeny") in EREDMENYEK else "Sikeres",
             "darab": str(adat.get("darab") or "1"),
             "gramm": str(adat.get("gramm") or p.adat.get("adatlap", {}).get("gramm", "")),
             "megjegyzes": str(adat.get("megjegyzes") or "").strip()}
        kepek = [fogl / str(f.get("nev")) for f in adat.get("fajlok", [])
                 if (fogl / str(f.get("nev"))).is_file()]
        p.naplo_ment(b, kepek[0] if kepek else None)
        shutil.rmtree(fogl, ignore_errors=True)
        return f"napló: {p.nev} – {b['eredmeny'].lower()}"

    @staticmethod
    def _bejovo_teljes(d: Path, adat: dict) -> bool:
        for f in adat.get("fajlok", []):
            ut = d / str(f.get("nev", ""))
            try:
                if not ut.is_file():
                    return False
                if f.get("meret") and ut.stat().st_size != int(f["meret"]):
                    return False
            except (OSError, ValueError):
                return False
        return True

    def _bejovobol(self, d: Path, adat: dict) -> Otlet:
        cim = str(adat.get("cim") or "").strip()
        szoveg = str(adat.get("szoveg") or "").strip()
        cimkek = [c.strip() for c in str(adat.get("cimkek") or "").split(",") if c.strip()]
        linkek = [l.strip() for l in adat.get("linkek", []) if str(l).strip()]
        datum = str(adat.get("datum") or "")[:10]
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", datum):
            datum = datetime.date.today().isoformat()
        cel = egyedi_utvonal(self.otletek_mappa /
                             f"{datum}_{biztonsagos_nev(cim or szoveg[:40] or 'Ötlet')}")
        # Átnevezés: ha két gép egyszerre próbálná, csak az egyiknek sikerül.
        d.rename(cel)
        (cel / "otlet.json").unlink(missing_ok=True)
        jegyzet_irasa(cel / "jegyzet.docx", cim, cimkek, szoveg, linkek)
        kepek = [cel / str(f.get("nev")) for f in adat.get("fajlok", [])
                 if Path(str(f.get("nev"))).suffix.lower() in KEP_KITERJ
                 and (cel / str(f.get("nev"))).is_file()]
        o = Otlet(cel)
        if kepek:
            o.borito_beallitasa(kepek[0], athelyez=True)
        return o

    def otletbol_resz(self, o: Otlet, p: "Projekt", tipus: str = "valtozat") -> dict:
        """Ötletből egy meglévő (összetett) projekt új változata vagy közös alkatrésze.
        A csatolmányok a rész mappájába kerülnek, a borító a rész borítója lesz; a Fusionből
        mentett „szines” 3MF a színes-modell mezőbe kerül. Az ötlet a projekt _otlet
        mappájába költözik, nem vész el."""
        r = p.uj_valtozat(o.cim) if tipus == "valtozat" else p.uj_alkatresz(o.cim)
        mappa = p.resz_mappa(r)
        mappa.mkdir(parents=True, exist_ok=True)
        szines = ""
        for c in o.csatolmanyok():
            uj = masol(c, mappa)
            if (not szines and uj.suffix.lower() == ".3mf"
                    and "szines" in _ascii(uj.stem.lower())):
                szines = uj.name
        b = o.borito() or (o.kepek()[0] if o.kepek() else None)
        if b:
            kit = b.suffix.lower() if b.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} else ".jpg"
            shutil.copy2(b, mappa / f"borito{kit}")
        if szines:
            r["szines_modell"] = szines
        if o.szoveg:
            r["megjegyzes"] = o.szoveg
        r = p.resz_ment(r)
        cel = p.mappa / "_otlet"
        cel.mkdir(exist_ok=True)
        shutil.move(str(o.ut), str(egyedi_utvonal(cel / o.ut.name)))
        return r

    def otletbol_projekt(self, o: Otlet) -> Projekt:
        p = self.uj_projekt(o.cim)
        p.adat["leiras"] = o.szoveg
        p.adat["cimkek"] = o.cimkek
        kepek = o.kepek()
        modellek = [c for c in o.csatolmanyok() if c not in kepek]
        if modellek:
            p.fajlok_hozzaadasa(modellek, p.mappa / "v1")
        for k in kepek:
            masol(k, p.mappa / "kepek")
        if o.borito():
            masol(o.borito(), p.mappa / "kepek")
            p.borito_beallitasa(o.borito())
        elif kepek:
            p.borito_beallitasa(kepek[0])
        try:
            p.jegyzet_irasa()
        except OSError:
            pass
        p.ment()
        # Az eredeti ötlet nem vész el: átkerül a projekt _otlet mappájába.
        cel = p.mappa / "_otlet"
        cel.mkdir(exist_ok=True)
        shutil.move(str(o.ut), str(egyedi_utvonal(cel / o.ut.name)))
        return p
