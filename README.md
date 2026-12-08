# IdeaForge – ötlet- és projektrendező 3D nyomtatáshoz (Windows + Mac)

*(Korábbi neve: 3D Műhely.)*

Minden, amit a programban csinálsz, valódi fájlként kerül a **fő mappába**. Ha ez
a mappa a Google Drive-on van, minden géped ugyanazt látja, és a változások
maguktól megjelennek.

Letöltés és leírás: https://leventecsorgo.art/ideaforge.html

## 1. Telepítés

**Windows:** csomagold ki az `IdeaForge-Windows.zip`-et, és a kibontott mappában
indítsd el a `Telepites.bat`-ot. A program a `%LOCALAPPDATA%\Programs\IdeaForge`
mappába kerül, Start menü- és asztali ikonnal. Ha előtte a 3D Műhely volt fent, a
telepítő eltávolítja a régi programot és a parancsikonjait.

**Mac:** nyisd meg az `IdeaForge-Mac.dmg`-t, és húzd az IdeaForge-ot az Alkalmazások
mappába. Első indításkor: jobb klikk → *Megnyitás*. (A régi „3D Muhely” appot dobd a Kukába.)

A beállítások (`%APPDATA%\3D_Muhely`, Macen `~/Library/Application Support/3D_Muhely`)
és a fő mappa megmaradnak, nem kell semmit újra beállítani.

## 2. Frissítés

A program induláskor és félóránként megnézi a weboldalt
(`https://leventecsorgo.art/letoltes/IdeaForge-frissites.json`). Ha új verzió van,
a tetején megjelenik: *„Új verzió érhető el” → **Frissítés most***. A kód letöltődik,
és a program újraindul az új verzióval. Ha egy frissítéshez új telepítő kell, a sávon
a **Letöltés** gomb a programoldalt nyitja meg.

**Kiadás (fejlesztőknek):** a `muhely/__init__.py` verziószámának emelése + `KIADAS.md`
(az első „> ” sor lesz a sávon látszó rövid megjegyzés) → push a `main` ágra. A GitHub
Actions elkészíti a Windows-zipet, a Mac-dmg-t, a kódcsomagot (`IdeaForge-kod.zip`)
és a frissítésleírót (`IdeaForge-frissites.json`). A weboldalra a Portfólió-feltöltő
„Frissítés és feltöltés” gombja viszi ki őket; a programok csak ezután látják az új verziót.
Ha egy frissítéshez új Python-csomag kell, a `main.py` `INDITO_VERZIO` értékét is emelni kell.

## 3. Telefonos űrlap

A `telefon_urlap` mappában van a Google Apps Script-es telefonos ötlet- és
nyomtatásinapló-űrlap (leírás: `telefon_urlap/TELEPITES.md`).

## 4. Mi hova kerül

```
3D_Muhely\
├── Otletek\
│   ├── 2026-12-02_Fali tarto.docx        ← gyors jegyzet csatolmány nélkül
│   └── 2026-12-02_Golf II ora\           ← csatolmánnyal: mappa
└── Projektek\
    └── Teknos figura\
        ├── adatlap.json                  ← állapot, címkék, nyomtatási adatlap
        ├── borito.jpg
        ├── jegyzet.docx
        └── v1\  v2\  v3\  kepek\ …
```

## 5. Használat

| Művelet | Hogyan |
|---|---|
| Gyors ötlet | Ötletek → írd be → Mentés. Fájlt rá is húzhatsz a beviteli dobozra, a csatolmányok kártyaként jelennek meg. |
| Ötlet megnyitása | Dupla katt a kártyán: szöveg, címkék és csatolmányok a programban (a csatolmányra kattintva az megnyílik) |
| Ötlet törlése | Jobb klikk → *Ötlet törlése…*, vagy a megnyitott ötletben az *Ötlet törlése* gomb |
| Ötletből projekt | Jobb klikk az ötlet kártyáján → *Projektté alakítás* |
| Fájlok hozzáadása | Húzd a fájlokat a fájllistára (arra a verzióra, ahová kell), vagy *Fájlok hozzáadása* |
| Borítókép | Kattints a nagy képre, vagy húzz rá egy képet |
| STL / 3MF / OBJ / STEP | Dupla katt → Bambu Studio, a modell a tálcán |
| Bambu beállítások | Egy 3MF-re kattintva (Minden fájl fül, vagy alkatrész/változat ablak) jobb oldalt látszik: nyomtató, tálca, profil, filament, réteg, falak, kitöltés, támasz, perem… és **mit módosítottál a gyári profilhoz képest**. Az idő és a gramm a fájlnévből jön (pl. „hátlap 4ó10p 154g.3mf”), mert a Bambu projektmentéskor ezt nem menti el. |
| Bambu 3MF beolvasás | Szeletelt és projektként mentett 3MF-et húzz a projektbe → kitölti az időt, grammot, anyagot, és a tálca képe lesz a borító (ha még nincs). Jobb klikk a 3MF-en → *Adatok beolvasása* felülírja. |
| Borító a modellből | STL-t vagy Fusion 3MF-et húzol be és nincs borító → a program megrajzolja a modellt (a Fusion-színekkel). Jobb klikk → *Borítókép készítése ebből a modellből*. |
| Árkalkuláció | A projekt adatlapja alatt: anyag + áram + gépidő → önköltség → javasolt ár. *Beírás az adatlapba*. Az árak a Beállításokban (közösek minden gépen). |
| Több darabból álló projekt | Projekt → *Alkatrészek és változatok* fül. **Közös alkatrészek** (pl. hátlap, mutatók): minden változathoz kellenek. **Változatok** (pl. 20-féle előlap): saját idő, gramm, anyag, fájlok, borító és ár. A változat ára = közös alkatrészek + saját rész. Webshop-3MF-et behúzva a változatnál a borító magától elkészül. |
| Nyomtatási napló | *Nyomtatás rögzítése*: dátum, verzió, eredmény, darab, gramm, megjegyzés, fotó. Felül összesítés (db, selejt %, gramm). Jobb klikk egy bejegyzésen: szerkesztés, fotó, törlés. |
| F3D | Dupla katt → Fusion 360 importálja |
| Végleges verzió | Jobb klikk egy verzión → *Legyen ez a végleges verzió* |
| Verzió / fájl törlése | Jobb klikk → *Törlés…* → a Lomtárba kerül (visszaállítható) |
| Vissza a listára | Egér oldalsó „vissza” gombja, vagy Alt+Balra |
| Adatlap, jegyzet, címkék | Maguktól mentődnek. A jegyzet és az adatlap a projekt `jegyzet.docx` fájljába is bekerül; ha a Wordben írsz bele, a program átveszi. |

## 6. Jó tudni

- **Fusion:** az `.f3d` megnyitása *importálás*, vagyis új dizájn lesz belőle a Fusion felhőjében.
- A projekt nevének átírása a mappát is átnevezi.
- A program csak akkor töröl, ha te kéred (jobb klikk → Törlés), és akkor is a Lomtárba tesz.
- Eltávolítás: töröld a `%LOCALAPPDATA%\Programs\IdeaForge` mappát és a két parancsikont.
  A fő mappádhoz (Drive) ez nem nyúl.

## 7. Gyakori hibák

| Hiba | Megoldás |
|---|---|
| A Bambu Studio nem nyílik meg | *Beállítások* → add meg a `bambu-studio.exe` helyét |
| Minden STL új Bambu ablakot nyit | Bambu Studio → Beállítások (Preferences) → kapcsold be: *Keep only one Bambu Studio instance* |
