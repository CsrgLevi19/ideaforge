/**
 * 3D Műhely – Gyors ötlet telefonról
 *
 * Egy kis webes űrlap (cím, leírás, címkék, link, fotók). Beküldéskor a
 * Saját meghajtó / 3D_Muhely / _Bejovo mappába egy almappa kerül a képekkel és
 * egy otlet.json fájllal. A 3D Műhely program ebből EGY ötletet csinál
 * (az első kép lesz a borító).
 *
 * Telepítés: lásd TELEPITES.md
 */
const FO_MAPPA = '3D_Muhely';   // a Saját meghajtó gyökerében
const BEJOVO = '_Bejovo';

function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index')
    .setTitle('Gyors ötlet')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1, maximum-scale=1')
    .setXFrameOptionsMode(HtmlService.XFrameOptionsMode.DEFAULT);
}

function bejovoMappa_() {
  const it = DriveApp.getRootFolder().getFoldersByName(FO_MAPPA);
  if (!it.hasNext()) {
    throw new Error('Nem találom a „' + FO_MAPPA + '” mappát a Saját meghajtó gyökerében.');
  }
  const fo = it.next();
  const b = fo.getFoldersByName(BEJOVO);
  return b.hasNext() ? b.next() : fo.createFolder(BEJOVO);
}

/** Az űrlap hívja meg. adat = {cim, szoveg, cimkek, link, kepek:[{adat(base64), tipus}]} */
function bekuldes(adat) {
  const tz = Session.getScriptTimeZone() || 'Europe/Budapest';
  const most = new Date();
  const cim = String(adat.cim || '').trim();
  const szoveg = String(adat.szoveg || '').trim();
  const kepek = adat.kepek || [];
  if (!cim && !szoveg && !kepek.length) {
    throw new Error('Üres ötletet nem küldök be.');
  }
  const tisztaNev = (cim || 'Otlet').replace(/[\\/:*?"<>|#%]/g, '').slice(0, 60);
  const mappa = bejovoMappa_().createFolder(
    Utilities.formatDate(most, tz, 'yyyyMMdd-HHmmss') + '_' + tisztaNev);

  const fajlok = [];
  kepek.forEach(function (k, i) {
    const bajtok = Utilities.base64Decode(k.adat);
    const kit = k.tipus === 'image/png' ? 'png' : 'jpg';
    const nev = (i + 1) + '.' + kit;
    mappa.createFile(Utilities.newBlob(bajtok, k.tipus || 'image/jpeg', nev));
    fajlok.push({ nev: nev, meret: bajtok.length });
  });

  // Az otlet.json készül UTOLJÁRA: a program csak akkor dolgozza fel a beküldést,
  // ha ez megvan, és minden benne felsorolt kép teljes méretben megérkezett.
  const json = {
    cim: cim,
    szoveg: szoveg,
    cimkek: String(adat.cimkek || ''),
    linkek: adat.link ? [String(adat.link).trim()] : [],
    datum: Utilities.formatDate(most, tz, 'yyyy-MM-dd'),
    fajlok: fajlok
  };
  mappa.createFile('otlet.json', JSON.stringify(json, null, 2), MimeType.PLAIN_TEXT);
  return { ok: true, kepek: fajlok.length };
}

// ======================================================= nyomtatási napló
/** A projektek listája a napló űrlaphoz: név, mappa, és hogy „Mi készült?”. */
function projektLista() {
  const it = DriveApp.getRootFolder().getFoldersByName(FO_MAPPA);
  if (!it.hasNext()) throw new Error('Nem találom a „' + FO_MAPPA + '” mappát.');
  const pm = it.next().getFoldersByName('Projektek');
  if (!pm.hasNext()) return [];
  const mappak = pm.next().getFolders();
  const out = [];
  while (mappak.hasNext()) {
    const m = mappak.next();
    const fj = m.getFilesByName('adatlap.json');
    if (!fj.hasNext()) continue;
    let a = {};
    try { a = JSON.parse(fj.next().getBlob().getDataAsString('UTF-8')); } catch (e) { continue; }
    const alk = a.alkatreszek || [], valt = a.valtozatok || [];
    let lehet = [], alap = '';
    if (alk.length || valt.length) {
      const resz = (a.valtozat_resz || 'Előlap').toLowerCase();
      lehet = alk.map(function (r) { return r.nev + ' (közös)'; })
        .concat(valt.map(function (v) { return v.nev + ' – ' + resz; }))
        .concat(['Teljes darab (összeszerelve)']);
    } else {
      const vk = [], al = m.getFolders();
      while (al.hasNext()) { const n = al.next().getName(); if (/^v\d+/.test(n)) vk.push(n); }
      vk.sort(function (x, y) { return parseInt(y.slice(1)) - parseInt(x.slice(1)); });
      lehet = vk.length ? vk : ['—'];
      alap = a.vegleges_verzio || lehet[0];
    }
    out.push({ mappa: m.getName(), nev: a.nev || m.getName(), kedvenc: !!a.kedvenc,
               lehet: lehet, alap: alap, gramm: (a.adatlap || {}).gramm || '' });
  }
  out.sort(function (x, y) { return (y.kedvenc - x.kedvenc) || x.nev.localeCompare(y.nev, 'hu'); });
  return out;
}

/** adat = {projekt (mappanév), verzio, eredmeny, darab, megjegyzes, kepek:[{adat, tipus}]} */
function naploBekuldes(adat) {
  const tz = Session.getScriptTimeZone() || 'Europe/Budapest';
  const most = new Date();
  if (!adat.projekt) throw new Error('Válassz projektet.');
  const mappa = bejovoMappa_().createFolder(
    Utilities.formatDate(most, tz, 'yyyyMMdd-HHmmss') + '_naplo');
  const fajlok = [];
  (adat.kepek || []).slice(0, 1).forEach(function (k, i) {
    const bajtok = Utilities.base64Decode(k.adat);
    const nev = 'foto' + (i + 1) + (k.tipus === 'image/png' ? '.png' : '.jpg');
    mappa.createFile(Utilities.newBlob(bajtok, k.tipus || 'image/jpeg', nev));
    fajlok.push({ nev: nev, meret: bajtok.length });
  });
  const json = {
    tipus: 'naplo', projekt: String(adat.projekt), verzio: String(adat.verzio || ''),
    eredmeny: String(adat.eredmeny || 'Sikeres'), darab: String(adat.darab || '1'),
    megjegyzes: String(adat.megjegyzes || ''), datum: Utilities.formatDate(most, tz, 'yyyy-MM-dd'),
    fajlok: fajlok
  };
  mappa.createFile('otlet.json', JSON.stringify(json, null, 2), MimeType.PLAIN_TEXT);
  return { ok: true };
}
