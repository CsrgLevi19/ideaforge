"""
Bambu Studio 3MF beállításainak kiolvasása – magyarul, emberi nyelven.

- fő beállítások (nyomtató, tálca, profil, filament, réteg, falak, kitöltés,
  támasz, perem …)
- „módosítva a gyári profilhoz képest” (different_settings_to_system)
- tárgyra külön beállított értékek (model_settings.config)
- idő és gramm: szeletelt fájlból (.gcode.3mf / slice_info), különben a
  fájlnévből (pl. „hátlap 4ó10p 15%, 154g.3mf”)
"""
from __future__ import annotations

import json
import re
import unicodedata
import zipfile
from pathlib import Path

from lxml import etree

from . import modell

CIMKEK = {
    "printer_settings_id": "Nyomtató", "curr_bed_type": "Tálca", "nozzle_diameter": "Fúvóka",
    "print_settings_id": "Folyamat profil", "filament_settings_id": "Filament",
    "layer_height": "Rétegvastagság", "initial_layer_print_height": "Első réteg",
    "wall_loops": "Falak száma", "top_shell_layers": "Felső héj rétegek",
    "bottom_shell_layers": "Alsó héj rétegek", "top_shell_thickness": "Felső héj vastagság",
    "bottom_shell_thickness": "Alsó héj vastagság",
    "sparse_infill_density": "Kitöltés sűrűsége", "sparse_infill_pattern": "Kitöltési minta",
    "top_surface_pattern": "Felső felület mintázata", "bottom_surface_pattern": "Alsó felület mintázata",
    "internal_solid_infill_pattern": "Belső tömör kitöltés mintája",
    "enable_support": "Támasz", "support_type": "Támasz típusa", "support_style": "Támasz stílusa",
    "support_on_build_plate_only": "Támasz csak a tálcán", "support_threshold_angle": "Támasz küszöbszög",
    "support_top_z_distance": "Támasz felső Z-távolság", "support_interface_top_layers": "Támasz felső interfész rétegek",
    "tree_support_branch_angle": "Fa támasz ágszög",
    "brim_type": "Perem (brim)", "brim_width": "Perem szélessége", "brim_object_gap": "Perem–tárgy rés",
    "raft_layers": "Tutaj rétegek", "skirt_loops": "Szoknya körök",
    "seam_position": "Varrat helye", "ironing_type": "Vasalás", "fuzzy_skin": "Bolyhos felület",
    "enable_prime_tower": "Törlőtorony", "print_sequence": "Nyomtatási sorrend",
    "wall_generator": "Falgenerátor", "wall_sequence": "Falak sorrendje",
    "detect_thin_wall": "Vékony fal észlelése", "elefant_foot_compensation": "Elefántláb-kompenzáció",
    "xy_contour_compensation": "XY kontúr kompenzáció", "xy_hole_compensation": "XY lyuk kompenzáció",
    "infill_direction": "Kitöltés iránya", "enable_arc_fitting": "Ívillesztés",
    "nozzle_temperature": "Fúvóka hőmérséklet", "nozzle_temperature_initial_layer": "Fúvóka hőm. (első réteg)",
    "hot_plate_temp": "Tálca hőm. (High Temp)", "textured_plate_temp": "Tálca hőm. (Textured PEI)",
    "cool_plate_temp": "Tálca hőm. (Cool Plate)", "eng_plate_temp": "Tálca hőm. (Engineering)",
    "hot_plate_temp_initial_layer": "Tálca hőm. első réteg (High Temp)",
    "textured_plate_temp_initial_layer": "Tálca hőm. első réteg (Textured PEI)",
    "fan_max_speed": "Ventilátor max.", "fan_min_speed": "Ventilátor min.",
    "slow_down_layer_time": "Lassítás rétegidő alatt", "filament_max_volumetric_speed": "Max. térfogatáram",
    "outer_wall_speed": "Külső fal sebesség", "inner_wall_speed": "Belső fal sebesség",
    "sparse_infill_speed": "Kitöltés sebesség", "initial_layer_speed": "Első réteg sebesség",
    "travel_speed": "Mozgási sebesség", "top_surface_speed": "Felső felület sebesség",
    "timelapse_type": "Timelapse", "spiral_mode": "Spirál (váza) mód",
    "only_one_wall_top": "Csak egy fal a tetőn", "reduce_crossing_wall": "Falkeresztezés kerülése",
    "wall_infill_order": "Fal/kitöltés sorrend", "infill_wall_overlap": "Kitöltés–fal átfedés",
    "line_width": "Vonalszélesség", "outer_wall_line_width": "Külső fal vonalszélesség",
    "filament_flow_ratio": "Anyagáramlás arány", "filament_retraction_length": "Visszahúzás hossza",
    "retraction_length": "Visszahúzás hossza", "z_hop": "Z-emelés",
    "extruder": "Extruder", "wipe_tower_x": "Törlőtorony X", "wipe_tower_y": "Törlőtorony Y",
}

MERTEK = {"layer_height": "mm", "initial_layer_print_height": "mm", "brim_width": "mm",
          "brim_object_gap": "mm", "nozzle_diameter": "mm", "support_threshold_angle": "°",
          "tree_support_branch_angle": "°", "infill_direction": "°", "elefant_foot_compensation": "mm",
          "xy_contour_compensation": "mm", "xy_hole_compensation": "mm",
          "nozzle_temperature": "°C", "nozzle_temperature_initial_layer": "°C",
          "hot_plate_temp": "°C", "textured_plate_temp": "°C", "cool_plate_temp": "°C",
          "eng_plate_temp": "°C", "fan_max_speed": "%", "fan_min_speed": "%",
          "slow_down_layer_time": "s", "filament_max_volumetric_speed": "mm³/s",
          "outer_wall_speed": "mm/s", "inner_wall_speed": "mm/s", "sparse_infill_speed": "mm/s",
          "initial_layer_speed": "mm/s", "travel_speed": "mm/s", "top_surface_speed": "mm/s",
          "top_shell_thickness": "mm", "bottom_shell_thickness": "mm", "support_top_z_distance": "mm",
          "line_width": "mm", "outer_wall_line_width": "mm", "z_hop": "mm", "retraction_length": "mm",
          "filament_retraction_length": "mm"}

ERTEKEK = {
    "gyroid": "Gyroid", "grid": "Rács", "cubic": "Kocka", "triangles": "Háromszög",
    "rectilinear": "Egyenes vonalas", "zig-zag": "Cikcakk", "alignedrectilinear": "Igazított egyenes",
    "line": "Vonalak", "honeycomb": "Méhsejt", "3dhoneycomb": "3D méhsejt", "adaptivecubic": "Adaptív kocka",
    "lightning": "Villám", "crosshatch": "Keresztsraffozás", "concentric": "Koncentrikus",
    "monotonic": "Monoton", "monotonicline": "Monoton vonal", "hilbertcurve": "Hilbert-görbe",
    "tree(auto)": "Fa (automatikus)", "tree(manual)": "Fa (kézi)", "normal(auto)": "Normál (automatikus)",
    "normal(manual)": "Normál (kézi)", "default": "Alapértelmezett", "snug": "Szoros", "organic": "Organikus",
    "auto_brim": "Automatikus", "outer_only": "Csak külső", "inner_only": "Csak belső",
    "outer_and_inner": "Külső és belső", "no_brim": "Nincs", "brim_ears": "Fülek",
    "aligned": "Igazított", "nearest": "Legközelebbi", "back": "Hátul", "random": "Véletlen",
    "no ironing": "Nincs", "top": "Felső felületek", "topmost": "Legfelső felület", "solid": "Minden tömör",
    "by layer": "Rétegenként", "by object": "Tárgyanként", "classic": "Klasszikus", "arachne": "Arachne",
    "inner wall/outer wall": "Belső → külső", "outer wall/inner wall": "Külső → belső",
    "inner-outer-inner wall": "Belső–külső–belső", "none": "Nincs",
    "Textured PEI Plate": "Textured PEI", "Cool Plate": "Cool Plate", "Engineering Plate": "Engineering",
    "High Temp Plate": "High Temp (sima PEI)", "Supertack Plate": "Supertack",
}
IGEN_NEM = {"enable_support", "support_on_build_plate_only", "enable_prime_tower", "detect_thin_wall",
            "enable_arc_fitting", "spiral_mode", "reduce_crossing_wall"}

# Alapadatok: mindig látszanak. Minden más (perem, támasz, varrat…) csak akkor,
# ha a gyári profilhoz képest módosítva lett – azok a „Módosítva” részben jelennek meg.
FO_KULCSOK = ["printer_settings_id", "curr_bed_type", "nozzle_diameter", "print_settings_id",
              "filament_settings_id", "layer_height", "sparse_infill_density"]

KIHAGY_TARGY = {"name", "extruder", "matrix", "source_file", "source_object_id", "source_volume_id",
                "source_offset_x", "source_offset_y", "source_offset_z", "face_count"}


def ertek(kulcs: str, v) -> str:
    if isinstance(v, list):
        v = [x for x in v if x not in ("", None)]
        egyedi = list(dict.fromkeys(str(x) for x in v))
        v = egyedi[0] if len(egyedi) == 1 else " / ".join(egyedi)
    v = "" if v is None else str(v)
    if kulcs == "printer_settings_id":
        return v.replace(" nozzle", " fúvóka")
    if kulcs in IGEN_NEM:
        return "Igen" if v in ("1", "true", "True") else "Nem"
    if kulcs == "timelapse_type":
        return "Nincs" if v == "0" else "Van"
    v = ERTEKEK.get(v, v)
    m = MERTEK.get(kulcs)
    if m and v and not v.endswith(("%", m)):
        v = f"{v} {m}"
    return v


def cimke(kulcs: str) -> str:
    return CIMKEK.get(kulcs, kulcs.replace("_", " "))


IDO_MINTA = re.compile(r"(\d+)\s*(?:ó|h|óra)\s*(\d+)?\s*(?:p|m|perc|min)?", re.I)
PERC_MINTA = re.compile(r"(?<![\d.,])(\d+)\s*(?:p|perc|min)\b", re.I)
GRAMM_MINTA = re.compile(r"(\d+(?:[.,]\d+)?)\s*g(?:r|ramm)?\b", re.I)


def fajlnevbol(nev: str) -> tuple[int | None, float | None]:
    """'hátlap 4ó10p 15%, nz0.20 supportal 154g' → (250 perc, 154.0)"""
    # Macen a fájlnevek felbontott ékezettel jönnek (ó = o + ´), ezért egységesítjük
    t = unicodedata.normalize("NFC", Path(nev).name)
    t = re.sub(r"\.(gcode\.)?3mf$", "", t, flags=re.I)
    perc = None
    m = IDO_MINTA.search(t)
    if m:
        perc = int(m[1]) * 60 + int(m[2] or 0)
    else:
        m = PERC_MINTA.search(t)
        if m:
            perc = int(m[1])
    g = None
    gm = GRAMM_MINTA.findall(t)
    if gm:
        g = float(gm[-1].replace(",", "."))
    return perc, g


_cache: dict = {}


def beallitasok(ut: Path) -> dict:
    ut = Path(ut)
    try:
        st = ut.stat()
        kulcs = (str(ut), st.st_mtime_ns, st.st_size)
    except OSError:
        return {"hiba": "A fájl nem érhető el."}
    if kulcs in _cache:
        return _cache[kulcs]
    out = {"fo": [], "modositott": [], "targy": [], "ido_perc": None, "gramm": None,
           "forras": None, "anyag": "", "reteg": "", "kitoltes": "", "nyomtato": "", "hiba": None,
           "bambu": False}
    try:
        adat = modell.harommf_adatok(ut)
        with zipfile.ZipFile(ut) as z:
            nevek = set(z.namelist())
            ps = {}
            if "Metadata/project_settings.config" in nevek:
                try:
                    ps = json.loads(z.read("Metadata/project_settings.config"))
                    out["bambu"] = True
                except ValueError:
                    ps = {}
            ms = None
            if "Metadata/model_settings.config" in nevek:
                try:
                    ms = etree.fromstring(z.read("Metadata/model_settings.config"))
                except etree.XMLSyntaxError:
                    ms = None
    except (OSError, zipfile.BadZipFile) as e:
        out["hiba"] = f"Nem olvasható 3MF: {e}"
        _cache[kulcs] = out
        return out

    # idő / gramm
    out["kep"] = adat["kep"]
    if adat["szeletelt"]:
        out["ido_perc"] = round(adat["ido_mp"] / 60)
        out["gramm"] = adat["gramm"]
        out["forras"] = "szeletelés"
    else:
        p, g = fajlnevbol(ut.name)
        if p or g:
            out["ido_perc"], out["gramm"], out["forras"] = p, g, "fájlnév"

    if ps:
        for k in FO_KULCSOK:
            if k in ps:
                if k == "brim_width" and str(ps.get("brim_type")) == "no_brim":
                    continue
                if k == "support_type" and str(ps.get("enable_support")) != "1":
                    continue
                out["fo"].append((cimke(k), ertek(k, ps[k])))
        # filament típus + szín
        tip = ps.get("filament_type", [])
        szin = [modell.szin_nev(c) for c in ps.get("filament_colour", [])]
        if tip:
            par = [f"{t} {s}".strip() for t, s in zip(tip, szin + [""] * len(tip))]
            out["anyag"] = ", ".join(dict.fromkeys(par))
        out["reteg"] = str(ps.get("layer_height", "")).replace(".", ",")
        out["kitoltes"] = str(ps.get("sparse_infill_density", "")).replace("%", "")
        out["nyomtato"] = str(ps.get("printer_settings_id", "")).replace(" nozzle", " fúvóka")
        # módosítva a gyári profilhoz képest
        latott = set()
        for csoport in ps.get("different_settings_to_system", []) or []:
            for k in str(csoport).split(";"):
                k = k.strip()
                if (str(ps.get("enable_support")) != "1" and k != "enable_support"
                        and (k.startswith("support_") or k.startswith("tree_support"))):
                    continue  # kikapcsolt támasznál a támasz-beállítások nem számítanak
                if k and k not in latott and k in ps:
                    latott.add(k)
                    out["modositott"].append((cimke(k), ertek(k, ps[k])))
    # tárgyra külön beállítva
    if ms is not None:
        for obj in ms.iter("object"):
            nev = ""
            for m in obj.findall("metadata"):
                if m.get("key") == "name":
                    nev = m.get("value") or ""
            for m in obj.findall("metadata"):
                k = m.get("key")
                if k and k not in KIHAGY_TARGY:
                    out["targy"].append((nev, cimke(k), ertek(k, m.get("value"))))
            for part in obj.iter("part"):
                pnev = next((m.get("value") for m in part.findall("metadata") if m.get("key") == "name"), nev)
                for m in part.findall("metadata"):
                    k = m.get("key")
                    if k and k not in KIHAGY_TARGY:
                        out["targy"].append((pnev, cimke(k), ertek(k, m.get("value"))))
    _cache[kulcs] = out
    return out
