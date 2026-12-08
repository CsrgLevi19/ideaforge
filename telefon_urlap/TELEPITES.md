# Gyors ötlet telefonról – telepítés (egyszer kell)

Az űrlap a te Google-fiókodban fut (Google Apps Script), ingyen, szerver nélkül.
Amit beküldesz, a `Saját meghajtó / 3D_Muhely / _Bejovo` mappába kerül, és a
3D Műhely (amelyik gépen épp fut) egy ötletet csinál belőle.

## 1. A script létrehozása (számítógépen)
1. Nyisd meg: https://script.google.com → **Új projekt**.
2. Bal fent kattints a „Névtelen projekt” feliratra → nevezd át: **3D Műhely – Gyors ötlet**.
3. A `Kód.gs` tartalmát töröld ki, és másold be helyette a **Code.gs** teljes tartalmát.
4. Bal oldalt a **Fájlok** melletti **+** → **HTML** → név: `Index` (pontosan így, nagy I-vel,
   kiterjesztés nélkül) → a tartalmát cseréld le az **Index.html** teljes tartalmára.
5. Mentés (Ctrl+S / Cmd+S).

## 2. Közzététel webalkalmazásként
1. Jobb fent **Telepítés (Deploy) → Új telepítés**.
2. A fogaskerékre kattintva típus: **Webalkalmazás**.
3. Végrehajtás mint: **Én (a te e-mail címed)**.
   Ki férhet hozzá: **Csak én**.
4. **Telepítés** → engedélyt kér a Drive-hoz:
   *Hozzáférés engedélyezése* → válaszd a fiókod → ha „A Google nem ellenőrizte ezt az
   alkalmazást” üzenet jön: **Speciális → Ugrás a(z) 3D Műhely – Gyors ötlet oldalra** →
   **Engedélyezés**. (Ez a saját scripted, ezért nincs „ellenőrizve”.)
5. Kimásolod a **Webalkalmazás URL**-t (…/exec végű).

## 3. A telefonon
1. Küldd el magadnak az URL-t, és nyisd meg a telefon böngészőjében
   (ugyanazzal a Google-fiókkal legyél bejelentkezve).
2. **iPhone (Safari):** Megosztás gomb → **Főképernyőhöz adás**.
   **Android (Chrome):** ⋮ menü → **Hozzáadás a kezdőképernyőhöz**.
3. Kész: ikonként ott van a telefonodon.

## Használat
- Cím, leírás, címkék, link, és **Fotó** gomb (kamera vagy galéria, több kép is mehet).
- Az első kép lesz a borító – koppints egy másik képre, ha azt szeretnéd.
- **Küldés** → a gépen, amint a Google Drive lehozta, magától megjelenik az Ötletek között
  (a státuszsorban: „Telefonról érkezett ötlet: …”).

## Ha módosítani kell a scriptet
Módosítás után: **Telepítés → Telepítések kezelése → ceruza → Verzió: Új verzió → Telepítés**.
Így az URL ugyanaz marad.
