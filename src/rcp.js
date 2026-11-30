// ================================================================ RCP : fiches mensuelles (PDF scannés avec texte reconnu)
// pdfMots(bytes)  → mots du PDF avec leur position : [{x, y, s, t}] (y vers le haut, comme dans le PDF)
// lireRcp(mots, medecins, alias) → {mois, an, colonnes, items, inconnus, avert}
// Les fiches sont des tableaux : une ligne par date (colonne de gauche), une colonne par RCP (service + horaire),
// dans chaque case le ou les radiologues, en initiales (« SA/OB ») ou en nom (« Mr ALPHA Paul, Poste 1234 »).

const RCP_MOIS = ["JANVIER", "FEVRIER", "MARS", "AVRIL", "MAI", "JUIN", "JUILLET", "AOUT", "SEPTEMBRE", "OCTOBRE", "NOVEMBRE", "DECEMBRE"];
const sansAccents = (s) => String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "");
const W1252 = { 0x80: "€", 0x91: "‘", 0x92: "’", 0x93: "“", 0x94: "”", 0x96: "–", 0x97: "—", 0x9C: "œ" };

function octetsEnTexte(u8, a = 0, b = u8.length) {
  let s = "";
  for (let i = a; i < b; i += 8192) s += String.fromCharCode.apply(null, u8.subarray(i, Math.min(b, i + 8192)));
  return s;
}

async function inflerZlib(u8) {
  const ds = new DecompressionStream("deflate");
  const flux = new Blob([u8]).stream().pipeThrough(ds);
  return new Uint8Array(await new Response(flux).arrayBuffer());
}

// Contenus des flux de texte du PDF (non compressés ou FlateDecode ; images ignorées)
async function pdfFlux(bytes) {
  const u8 = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const txt = octetsEnTexte(u8);
  if (!txt.startsWith("%PDF")) throw new Error("format non reconnu (PDF, Excel .xlsx ou photo attendus).");
  const out = [];
  const re = /\bstream\r?\n/g;
  let m;
  while ((m = re.exec(txt)) && out.length < 500) {
    const debut = m.index + m[0].length;
    const fin = txt.indexOf("endstream", debut);
    if (fin < 0) break;
    const objet = txt.lastIndexOf(" obj", m.index);
    const dict = txt.slice(objet < 0 ? Math.max(0, m.index - 400) : objet, m.index);
    re.lastIndex = fin + 9;
    if (/\/Subtype\s*\/Image|\/DCTDecode|\/JPXDecode|\/CCITTFax|\/JBIG2/.test(dict)) continue;
    let f2 = fin;
    while (f2 > debut && (u8[f2 - 1] === 10 || u8[f2 - 1] === 13)) f2--;   // fin de ligne avant « endstream »
    let brut = u8.subarray(debut, f2);
    if (/\/FlateDecode/.test(dict)) {
      try { brut = await inflerZlib(brut); } catch (e) { continue; }
    } else if (/\/Filter/.test(dict)) continue;
    if (brut.length > 5e6) continue;
    out.push(octetsEnTexte(brut));
  }
  return out;
}

// Lecture des opérateurs de texte d'un flux : Tf, Tm, Td, TD, T*, TL, Tj, TJ, ', "
function motsDuFlux(c, mots) {
  let i = 0, pile = [], fs = 10, tm = [1, 0, 0, 1, 0, 0], lm = [1, 0, 0, 1, 0, 0], tl = 0;
  const n = c.length;
  const emet = (t) => {
    const s = Math.abs(fs * (tm[0] || 1));
    const x = tm[4], y = tm[5];
    if (t.trim()) mots.push({ x, y, s, t });
  };
  const decode = (str) => [...str].map((ch) => W1252[ch.charCodeAt(0)] || ch).join("");
  const ligne = (tx, ty) => { lm = [lm[0], lm[1], lm[2], lm[3], lm[4] + tx * lm[0] + ty * lm[2], lm[5] + tx * lm[1] + ty * lm[3]]; tm = lm.slice(); };
  while (i < n) {
    const ch = c[i];
    if (/\s/.test(ch)) { i++; continue; }
    if (ch === "%") { while (i < n && c[i] !== "\n" && c[i] !== "\r") i++; continue; }
    if (ch === "(") {          // chaîne littérale
      let prof = 1, s = ""; i++;
      while (i < n && prof > 0) {
        const k = c[i];
        if (k === "\\") {
          const e = c[i + 1];
          const esc = { n: "\n", r: "\r", t: "\t", b: "\b", f: "\f", "(": "(", ")": ")", "\\": "\\" };
          if (e in esc) { s += esc[e]; i += 2; }
          else if (/[0-7]/.test(e)) { const o = /^[0-7]{1,3}/.exec(c.slice(i + 1, i + 4))[0]; s += String.fromCharCode(parseInt(o, 8)); i += 1 + o.length; }
          else { i += 2; }
          continue;
        }
        if (k === "(") prof++;
        if (k === ")" && --prof === 0) { i++; break; }
        s += k; i++;
      }
      pile.push({ str: decode(s) }); continue;
    }
    if (ch === "<" && c[i + 1] !== "<") {   // chaîne hexadécimale
      const fin = c.indexOf(">", i);
      const hex = c.slice(i + 1, fin < 0 ? n : fin).replace(/\s/g, "");
      let s = "";
      for (let k = 0; k < hex.length; k += 2) s += String.fromCharCode(parseInt(hex.substr(k, 2).padEnd(2, "0"), 16));
      pile.push({ str: decode(s) }); i = fin < 0 ? n : fin + 1; continue;
    }
    if (ch === "<" || ch === ">") { i += 2; continue; }   // dictionnaires en ligne : ignorés
    if (ch === "[") { pile.push("["); i++; continue; }
    if (ch === "]") {
      const k = pile.lastIndexOf("[");
      const arr = k < 0 ? [] : pile.splice(k);
      pile.push({ arr: arr.slice(1) }); i++; continue;
    }
    if (ch === "/") { let j = i + 1; while (j < n && !/[\s\/\[\]()<>%{}]/.test(c[j])) j++; pile.push({ name: c.slice(i + 1, j) }); i = j; continue; }
    if (/[0-9+\-.]/.test(ch)) { let j = i + 1; while (j < n && /[0-9.]/.test(c[j])) j++; pile.push(parseFloat(c.slice(i, j)) || 0); i = j; continue; }
    let j = i; while (j < n && !/[\s\/\[\]()<>%{}]/.test(c[j])) j++;
    const op = c.slice(i, j) || c[i]; i = Math.max(j, i + 1);
    const nb = (k) => { const v = pile[pile.length - k]; return typeof v === "number" ? v : 0; };
    switch (op) {
      case "BT": tm = [1, 0, 0, 1, 0, 0]; lm = tm.slice(); break;
      case "Tf": fs = nb(1) || fs; break;
      case "TL": tl = nb(1); break;
      case "Tm": lm = [nb(6), nb(5), nb(4), nb(3), nb(2), nb(1)]; tm = lm.slice(); break;
      case "Td": ligne(nb(2), nb(1)); break;
      case "TD": tl = -nb(1); ligne(nb(2), nb(1)); break;
      case "T*": ligne(0, -tl); break;
      case "Tj": { const v = pile[pile.length - 1]; if (v && v.str !== undefined) emet(v.str); break; }
      case "'": case '"': { ligne(0, -tl); const v = pile[pile.length - 1]; if (v && v.str !== undefined) emet(v.str); break; }
      case "TJ": { const v = pile[pile.length - 1]; if (v && v.arr) emet(v.arr.map((x) => (x && x.str !== undefined ? x.str : (typeof x === "number" && x < -200 ? " " : ""))).join("")); break; }
      default: break;
    }
    if (!/^(\[|\])$/.test(op)) pile = [];
  }
  return mots;
}

async function pdfMots(bytes) {
  const mots = [];
  for (const f of await pdfFlux(bytes)) if (/\b(Tj|TJ)\b/.test(f)) motsDuFlux(f, mots);
  return mots;
}

// ---------------------------------------------------------------- Photos des fiches (préparation avant la reconnaissance)
// Image en niveaux de gris (RGBA → 1 octet par pixel)
function grisDe(rgba, n) {
  const g = new Uint8Array(n);
  for (let i = 0, j = 0; i < n; i++, j += 4) g[i] = (rgba[j] * 77 + rgba[j + 1] * 150 + rgba[j + 2] * 29) >> 8;
  return g;
}
// Seuil local (Bradley) : 1 = encre, quand le pixel est nettement plus sombre que la moyenne autour de lui
// (éclairage inégal d'une photo). Somme cumulée en entiers 32 bits (jusqu'à 16 millions de pixels).
function seuilLocal(g, w, h, fen, T = 0.15) {
  const W = w + 1, I = new Uint32Array(W * (h + 1));
  for (let y = 0; y < h; y++) { let s = 0; for (let x = 0; x < w; x++) { s += g[y * w + x]; I[(y + 1) * W + x + 1] = I[y * W + x + 1] + s; } }
  const b = new Uint8Array(w * h), r = fen >> 1;
  for (let y = 0; y < h; y++) {
    const y0 = Math.max(0, y - r), y1 = Math.min(h - 1, y + r);
    for (let x = 0; x < w; x++) {
      const x0 = Math.max(0, x - r), x1 = Math.min(w - 1, x + r), n = (x1 - x0 + 1) * (y1 - y0 + 1);
      const s = I[(y1 + 1) * W + x1 + 1] - I[y0 * W + x1 + 1] - I[(y1 + 1) * W + x0] + I[y0 * W + x0];
      b[y * w + x] = g[y * w + x] * n <= s * (1 - T) ? 1 : 0;
    }
  }
  return b;
}
// Inclinaison des lignes de texte (radians, ± 10°) par profil de projection ; debout = faux si la fiche est couchée
function inclinaison(b, w, h) {
  const pts = [], pas = Math.max(1, Math.round(Math.max(w, h) / 700));
  for (let y = 0; y < h; y += pas) for (let x = 0; x < w; x += pas) if (b[y * w + x]) pts.push(x, y);
  const score = (a, q) => {
    const sn = Math.sin(a), cs = Math.cos(a), H = new Float64Array(Math.ceil(2 * (w + h) / pas) + 4);
    for (let i = 0; i < pts.length; i += 2) {
      const x = q ? pts[i + 1] : pts[i], y = q ? pts[i] : pts[i + 1];
      H[Math.round((-x * sn + y * cs) / pas + (w + h) / pas)]++;
    }
    let s = 0; for (const v of H) s += v * v;
    return s;
  };
  let best = 0, bestS = -1, bestQ = -1;
  for (let d = -80; d <= 80; d++) {
    const a = d * 0.125 * Math.PI / 180, sc = score(a, false);
    if (sc > bestS) { bestS = sc; best = a; }
    if (d % 4 === 0) bestQ = Math.max(bestQ, score(a, true));
  }
  return { angle: best, debout: bestS >= bestQ * 0.9 };
}
// Traits du tableau effacés (passages d'encre très longs, petits trous comblés) : la reconnaissance lit mal le texte encadré
function effacerTraits(b, w, h) {
  const m = new Uint8Array(w * h), trou = 3, minH = Math.round(w / 6), minV = Math.round(h / 8);
  for (let y = 0; y < h; y++) {
    let x = 0;
    while (x < w) {
      if (!b[y * w + x]) { x++; continue; }
      let e = x, vide = 0;
      while (e < w && vide <= trou) { if (b[y * w + e]) vide = 0; else vide++; e++; }
      const fin = e - vide;
      if (fin - x >= minH) for (let k = x; k < fin; k++) m[y * w + k] = 1;
      x = Math.max(e, x + 1);
    }
  }
  for (let x = 0; x < w; x++) {
    let y = 0;
    while (y < h) {
      if (!b[y * w + x]) { y++; continue; }
      let e = y, vide = 0;
      while (e < h && vide <= trou) { if (b[e * w + x]) vide = 0; else vide++; e++; }
      const fin = e - vide;
      if (fin - y >= minV) for (let k = y; k < fin; k++) m[k * w + x] = 1;
      y = Math.max(e, y + 1);
    }
  }
  const out = b.slice();
  for (let i = 0; i < w * h; i++) if (m[i]) {
    out[i] = 0; const x = i % w;
    if (x > 0) out[i - 1] = 0; if (x < w - 1) out[i + 1] = 0; if (i >= w) out[i - w] = 0; if (i + w < w * h) out[i + w] = 0;
  }
  return out;
}
// Hauteur des lettres (pixels) : taches d'encre de taille de caractère, 60e centile ; 0 si trop peu de taches
function hauteurLettres(b, w, h) {
  const vu = new Uint8Array(w * h), hs = [];
  for (let i = 0; i < w * h; i++) {
    if (!b[i] || vu[i]) continue;
    let y0 = h, y1 = 0, x0 = w, x1 = 0, n = 0; const pile = [i]; vu[i] = 1;
    while (pile.length) {
      const j = pile.pop(), x = j % w, y = (j - x) / w; n++;
      if (y < y0) y0 = y; if (y > y1) y1 = y; if (x < x0) x0 = x; if (x > x1) x1 = x;
      if (x > 0 && b[j - 1] && !vu[j - 1]) { vu[j - 1] = 1; pile.push(j - 1); }
      if (x < w - 1 && b[j + 1] && !vu[j + 1]) { vu[j + 1] = 1; pile.push(j + 1); }
      if (y > 0 && b[j - w] && !vu[j - w]) { vu[j - w] = 1; pile.push(j - w); }
      if (y < h - 1 && b[j + w] && !vu[j + w]) { vu[j + w] = 1; pile.push(j + w); }
    }
    const hh = y1 - y0 + 1, ww = x1 - x0 + 1;
    if (hh >= 3 && hh <= h / 20 && ww <= 3 * hh && ww >= hh / 6 && n >= 4) hs.push(hh);
  }
  hs.sort((a, c) => a - c);
  return hs.length >= 20 ? hs[Math.floor(hs.length * 0.6)] : 0;
}

// Lignes reconnues dans une photo (Tesseract.js : data.blocks → paragraphes → lignes → mots, ou data.lines)
function ocrLignes(data) {
  if (data && Array.isArray(data.blocks) && data.blocks.length) return data.blocks.flatMap((b) => (b.paragraphs || []).flatMap((p) => p.lines || []));
  return (data && data.lines) || [];
}

// Mots d'une photo dans le repère des fiches PDF (comme pdfMots) : x vers la droite, y vers le haut, en « points »,
// l'échelle étant fixée par la hauteur médiane des mots (≈ texte en corps 10, comme les fiches scannées),
// la photo redressée d'après l'inclinaison médiane des lignes de texte. lignes : [{ baseline, words: [{ text, bbox, baseline, confidence }] }]
function motsDepuisOcr(lignes) {
  const angles = [];
  for (const l of lignes) {
    const b = l.baseline, w = l.words || [];
    if (!b || !(b.x1 - b.x0 > 0)) continue;
    const h = w.length ? Math.max(1, ...w.map((m) => m.bbox.y1 - m.bbox.y0)) : 1;
    if (b.x1 - b.x0 >= 4 * h) angles.push(Math.atan2(b.y1 - b.y0, b.x1 - b.x0));
  }
  angles.sort((a, b) => a - b);
  let a = angles.length ? angles[angles.length >> 1] : 0;
  if (Math.abs(a) > 0.2) a = 0;   // plus de 11° : photo à remettre droite (essayé ailleurs par quart de tour)
  const cos = Math.cos(a), sin = Math.sin(a);
  const bruts = [];
  for (const l of lignes) for (const w of l.words || []) {
    const t = String(w.text || "").trim(), b = w.bbox;
    const conf = w.confidence ?? 100;
    if (!t || !b || /^[|_\-—–=~.,:;'"`°*]+$/.test(t) || conf < 10) continue;   // restes de traits, taches
    const bl = w.baseline && w.baseline.has_baseline !== false && w.baseline.x1 > w.baseline.x0 ? w.baseline : null;
    const yb = bl ? bl.y0 + (bl.y1 - bl.y0) * ((b.x0 - bl.x0) / (bl.x1 - bl.x0)) : b.y1;
    const larg = (b.x1 - b.x0) * cos, haut = Math.max(1, (b.y1 - b.y0) * cos - Math.abs((b.x1 - b.x0) * sin));
    const maj = (t.match(/[A-ZÀ-Þ]/g) || []).length, min = (t.match(/[a-zß-ÿ]/g) || []).length;
    const tt = maj >= 2 && maj >= min ? t.toUpperCase() : t;   // « sENO » → « SENO » (reconnaissance d'une photo)
    bruts.push({ x: b.x0 * cos + yb * sin, y: -b.x0 * sin + yb * cos, larg, haut, t: tt, n: t.replace(/[^0-9A-Za-zÀ-ÿ]/g, "").length, conf });
  }
  if (!bruts.length) return [];
  let hs = bruts.filter((m) => m.n >= 2 && m.conf >= 60).map((m) => m.haut);
  if (hs.length < 5) hs = bruts.filter((m) => m.n >= 2).map((m) => m.haut);
  hs.sort((p, q) => p - q);
  const k = 7.5 / (hs.length ? hs[hs.length >> 1] : bruts[0].haut);
  const yMax = Math.max(...bruts.map((m) => m.y));
  return bruts.map((m) => ({ x: m.x * k, y: (yMax - m.y) * k + 40, s: (m.haut * k) / 0.75, l: m.larg * k, t: m.t }));
}

// Jour du mois lu dans une date abîmée par la reconnaissance : « 0t/70/2026 » → 1, « 73/LO/2026 » → 13, « 7s/70 » → 15
function jourRcp(t) {
  const m = /^\s*([0-3OoQDtlLIi|\]!7Zz])\s*([0-9OoQDtlLIi|\]!SsZzgB?])\s*(?:[\/.]|[17lLI|](?=[0-9OoLlt]{2}\s*[\/.]))/.exec(t);
  if (!m) return null;
  const d1 = { O: 0, o: 0, Q: 0, D: 0, t: 1, l: 1, L: 1, I: 1, i: 1, "|": 1, "]": 1, "!": 1, 7: 1, Z: 2, z: 2 }[m[1]] ?? +m[1];
  const d2 = { O: 0, o: 0, Q: 0, D: 0, t: 1, l: 1, L: 1, I: 1, i: 1, "|": 1, "]": 1, "!": 1, S: 5, s: 5, Z: 2, z: 2, g: 9, B: 8, "?": null }[m[2]] ?? +m[2];
  if (d2 === null || Number.isNaN(d1) || Number.isNaN(d2)) return null;
  const j = d1 * 10 + d2;
  return j >= 1 && j <= 31 ? j : null;
}

// Jour d'une date « a/b/aaaa » lue en clair, d'après le mois de la fiche : jour/mois (« 07/12/2026 ») ou
// mois/jour (fiche Excel affichée à l'américaine : « 12/7/2026 ») ; sinon lecture tolérante (jourRcp)
function jourDate(t, mois) {
  const m = /^\s*(\d{1,2})\s*[\/.-]\s*(\d{1,2})\s*[\/.-]\s*(?:\d{4}|\d{2})\b/.exec(String(t));
  if (m && mois) {
    const a = +m[1], b = +m[2];
    if (b === mois && a >= 1 && a <= 31) return a;
    if (a === mois && b >= 1 && b <= 31) return b;
  }
  return jourRcp(t);
}

// Initiales collées ou mal lues (« OBISA », « IBlSD », « sA/1B/OB ») découpées selon les initiales connues
function decouperInitiales(brut, connues) {
  const s = sansAccents(brut).toUpperCase().replace(/\]/g, "J").replace(/\^/g, "A").replace(/[72]/g, "Z").replace(/0/g, "O").replace(/5/g, "S").replace(/8/g, "B").replace(/[^A-Z\/|1!]/g, "");
  const set = new Set(connues.map((x) => x.toUpperCase()));
  const sep = new Set(["/", "|", "1", "!", "I", "L", "J"]);   // J : barre lue « J » (« DAJOA », « DA/JOA »)
  // confusions de la reconnaissance : lettre attendue → lettres lues à sa place
  const conf = { J: "IT", I: "LT", B: "E8RS", D: "OQ", O: "DQC", C: "GO", G: "C", E: "BF", S: "5", Z: "27", A: "4" };
  const best = new Array(s.length + 1).fill(null);   // best[i] = {res, saut} pour s[0..i)
  best[0] = { res: [], saut: 0 };
  for (let i = 0; i < s.length; i++) {
    if (!best[i]) continue;
    const cand = (j, res, saut) => { if (!best[j] || saut < best[j].saut || (saut === best[j].saut && res.length < best[j].res.length)) best[j] = { res, saut }; };
    if (sep.has(s[i])) cand(i + 1, best[i].res, best[i].saut + (s[i] === "/" ? 0 : 1));
    if (/[A-Z]/.test(s[i]) && s[i] === s[i + 1]) cand(i + 1, best[i].res, best[i].saut + 1);   // lettre doublée (« SSB/IB »)
    for (let L = 2; L <= 5 && i + L <= s.length; L++) {
      const w = s.slice(i, i + L);
      const proche = !set.has(w) && [...set].find((x) => x.length === L && [...x].every((ch, q) => ch === w[q] || (conf[ch] || "").includes(w[q])));
      if (set.has(w)) cand(i + L, [...best[i].res, w], best[i].saut);
      else if (proche) cand(i + L, [...best[i].res, proche], best[i].saut + 0.5 * [...proche].filter((ch, q) => ch !== w[q]).length);   // « IB », « TB » → JB ; « SE » → SB
      else if (L === 2 && /^[A-Z]{2}$/.test(w)) cand(i + L, [...best[i].res, w], best[i].saut + 1);   // initiales inconnues du site (ex. médecin parti)
    }
    cand(i + 1, best[i].res, best[i].saut + 3);   // caractère illisible
  }
  const r = best[s.length];
  return r && r.saut < 3 ? r.res : null;
}

// Jours des lignes : croissants de haut en bas ; un jour illisible ou incohérent est déduit des lignes voisines,
// sur les jours de la semaine déjà vus dans la fiche (ex. fiche des lundis : 0 entre le 9 et ... → 2).
function deduireJours(lignes, an, mois) {
  const nbJ = new Date(Date.UTC(an, mois, 0)).getUTCDate(), jds = (j) => new Date(Date.UTC(an, mois - 1, j)).getUTCDay();
  // jours lus mais incohérents (pas croissants) : oubliés
  for (let i = 0; i < lignes.length; i++) {
    const l = lignes[i]; if (!l.jour) continue;
    const av = lignes.slice(0, i).filter((x) => x.jour).pop(), ap = lignes.slice(i + 1).find((x) => x.jour);
    if ((av && l.jour <= av.jour) || (ap && l.jour >= ap.jour && (!av || ap.jour > av.jour)) || l.jour > nbJ) l.jour = 0;
  }
  const vus = new Set(lignes.filter((l) => l.jour).map((l) => jds(l.jour)));
  for (let i = 0; i < lignes.length; i++) {
    if (lignes[i].jour) continue;
    const av = lignes.slice(0, i).filter((x) => x.jour).pop(), ap = lignes.slice(i + 1).find((x) => x.jour);
    const restants = lignes.slice(i + 1).filter((x) => !x.jour && (!ap || lignes.indexOf(x) < lignes.indexOf(ap))).length;
    const de = av ? av.jour + 1 : 1, a = ap ? ap.jour - 1 : nbJ;
    const cand = [];
    for (let j = de; j <= a; j++) { const w = jds(j); if (w >= 1 && w <= 5 && (!vus.size || vus.has(w))) cand.push(j); }
    // plus proche de la ligne précédente (ou de la suivante pour la première), en laissant la place aux suivantes
    lignes[i].jour = (av ? cand[0] : cand[Math.max(0, cand.length - 1 - restants)]) || 0;
    lignes[i].deduit = true;
  }
  for (let i = lignes.length - 1; i >= 0; i--) if (!lignes[i].jour) lignes.splice(i, 1);
}

// Case « SERVICE » non lue (photo) : repère déduit de la colonne des dates (mots « JJ/MM/AAAA » alignés à gauche)
// et de la ligne d'en-tête (la plus haute du tableau à droite de cette colonne, sous le titre).
function repereSansService(M, yTitre) {
  const dates = M.filter((w) => /20\d\d|2O\d\d/.test(w.u) && /^\s*\S{1,3}\s*[\/.|1lI]/.test(w.u) && w.u.replace(/\s/g, "").length >= 7 && (yTitre === null || w.y < yTitre));
  if (dates.length < 2) return null;
  // colonne la plus fournie (dates alignées à gauche, ± 40 points)
  let col = [];
  for (const d of dates) { const c = dates.filter((x) => Math.abs(x.x - d.x) < 40); if (c.length > col.length) col = c; }
  if (col.length < 2) return null;
  const x1 = Math.min(...col.map((w) => w.x)), x2 = Math.max(...col.map((w) => w.x + w.w)), yHaut = Math.max(...col.map((w) => w.y));
  const entete = M.filter((w) => w.x > x2 + 5 && w.y > yHaut + 5 && (yTitre === null || w.y < yTitre - 5));
  if (!entete.length) return null;
  return { x: x1, w: x2 - x1, y: Math.max(...entete.map((w) => w.y)), u: "SERVICE", t: "SERVICE", s: 8 };
}

// Tableau RCP lu depuis les mots du PDF
// medecins : {INI: nom complet ou ""} ; alias : {NOM_EN_MAJUSCULES: INI} retenus lors des imports précédents
function lireRcp(mots, medecins = {}, alias = {}) {
  const avert = [];
  const M = mots.map((w) => ({ ...w, u: sansAccents(w.t).toUpperCase().trim(), w: w.l > 0 ? w.l : Math.max(4, 0.52 * w.s * w.t.length) }));
  // titre : « RCP OCTOBRE 2026 »
  const groupes = [];
  for (const w of M.slice().sort((a, b) => b.y - a.y)) {
    const g = groupes.find((x) => Math.abs(x.y - w.y) < 3);
    if (g) g.mots.push(w); else groupes.push({ y: w.y, mots: [w] });
  }
  const lignesTitre = groupes.map((g) => g.mots.sort((a, b) => a.x - b.x).map((w) => w.u).join(" "));
  let mois = null, an = null, yTitre = null;
  for (let i = 0; i < lignesTitre.length; i++) {
    const m = /RCP\s+([A-Z]+)\s+(\d{4})/.exec(lignesTitre[i].replace(/\s+/g, " "));
    if (m && RCP_MOIS.includes(m[1])) { mois = RCP_MOIS.indexOf(m[1]) + 1; an = +m[2]; yTitre = groupes[i].y; break; }
  }
  if (!mois) throw new Error("Mois introuvable : le titre « RCP <MOIS> <ANNÉE> » n'a pas été reconnu.");
  const svc = M.find((w) => w.u === "SERVICE") || M.find((w) => /^.?ERV.?CE?$|^SERV.?.?E$/.test(w.u.replace(/5/g, "S").replace(/[0Q]/g, "O")) && w.u.length >= 6 && w.u.length <= 8)
    || repereSansService(M, yTitre);
  if (!svc) throw new Error("Tableau introuvable : la case « SERVICE » n'a pas été reconnue.");
  const date = M.find((w) => w.u === "DATE" && w.x < svc.x + 60);
  // colonne des dates : mots à gauche dont le texte commence comme une date
  const xMaxDates = svc.x + svc.w + 25;
  const lignesDates = [];
  const gauche = M.filter((w) => w.x < xMaxDates && w.y < (date ? date.y : svc.y) - 2).sort((a, b) => b.y - a.y);
  for (const w of gauche) {
    const voisins = gauche.filter((v) => Math.abs(v.y - w.y) < 3 && v !== w && v.x > w.x).sort((a, b) => a.x - b.x);
    // numéro de ligne d'Excel à gauche de la date (capture d'écran) : la date est lue avec son propre mot
    if (/^\s*\d{1,2}\s*$/.test(w.t) && voisins.some((v) => /^\s*\S{1,3}\s*[\/.]\s*\S{1,3}\s*[\/.]\s*(20\d\d|2O\d\d)/.test(v.t))) continue;
    const txt = /20\d\d|2O\d\d/.test(w.t) ? w.t : w.t + voisins.map((v) => v.t).join("");
    let j = jourDate(txt, mois);
    // « 0217112026 » : barres lues comme des chiffres ; « B/rÿ2026 » : jour illisible (déduit plus bas des lignes voisines)
    if (!j && /^\s*[0-3OoDQ]?[0-9OoQD]?.{0,6}(20\d\d|2O\d\d)\s*$/.test(txt.replace(/\s+/g, "")) && txt.replace(/\s+/g, "").length >= 7) {
      const m = /^([0-3OoQD])([0-9OoQD])(?:[17lI|\/])/.exec(txt.replace(/\s+/g, ""));
      j = m ? (jourRcp(m[1] + m[2] + "/") || 0) : 0;
    }
    if (j !== null && !lignesDates.some((l) => Math.abs(l.y - w.y) < 6)) lignesDates.push({ y: w.y + w.s * 0.3, jour: j || 0 });
  }
  if (!lignesDates.some((l) => l.jour)) throw new Error("Aucune date reconnue dans la colonne de gauche.");
  lignesDates.sort((a, b) => b.y - a.y);
  deduireJours(lignesDates, an, mois);
  // en-têtes : mots de la ligne SERVICE (et leur seconde ligne, ex. NEURO- / VASCULAIRE), à droite de « SERVICE »
  const heure = M.find((w) => w.u === "HEURE" || w.u === "EURE");
  const yBasEntete = heure ? heure.y + 2 : svc.y - 12;
  const entetes = M.filter((w) => w.x > svc.x + svc.w + 5 && w.y <= svc.y + 11 && w.y > yBasEntete).sort((a, b) => a.x - b.x);
  const cols = [];
  for (const w of entetes) {
    const c = cols.find((k) => w.x < k.x2 + 4 && w.x + w.w > k.x1 - 4);
    if (c) { c.mots.push(w); c.x1 = Math.min(c.x1, w.x); c.x2 = Math.max(c.x2, w.x + w.w); }
    else cols.push({ x1: w.x, x2: w.x + w.w, mots: [w] });
  }
  cols.sort((a, b) => a.x1 - b.x1);
  for (const c of cols) {
    c.xc = (c.x1 + c.x2) / 2;
    c.service = c.mots.sort((a, b) => b.y - a.y || a.x - b.x).map((w) => w.t.trim()).join(" ").replace(/[-.]\s+(?=[A-Z])/g, "-").replace(/\s+/g, " ");
  }
  if (!cols.length) throw new Error("Aucune colonne (service) reconnue.");
  const bornes = cols.map((c, i) => [i ? (cols[i - 1].xc + c.xc) / 2 : c.x1 - 60, i < cols.length - 1 ? (c.xc + cols[i + 1].xc) / 2 : c.x2 + 80]);
  const colDe = (w) => { const xc = w.x + w.w / 2; return bornes.findIndex(([a, b]) => xc >= a && xc < b); };
  // horaires : entre l'en-tête et la première date
  const yHaut = Math.min(...cols.flatMap((c) => c.mots.map((w) => w.y))) - 2;
  const yPremiere = lignesDates[0].y + (lignesDates.length > 1 ? (lignesDates[0].y - lignesDates[1].y) / 2 : 30);
  const ordre = (a, b) => (Math.abs(a.y - b.y) < 4 ? a.x - b.x : b.y - a.y);
  for (const w of M.filter((w) => w.y < yHaut && w.y > yPremiere && w.x > xMaxDates - 10).sort(ordre)) {
    const k = colDe(w); if (k < 0) continue;
    cols[k].horaire = ((cols[k].horaire || "") + " " + w.t).trim();
  }
  const colonnes = cols.map((c) => ({ service: c.service, horaire: propreHoraire(c.horaire) }));
  // cases
  const ctx = contexteCases(medecins, alias);
  const items = [];
  const bandes = lignesDates.map((l, r) => ({
    haut: r ? (lignesDates[r - 1].y + l.y) / 2 : yPremiere,
    bas: r < lignesDates.length - 1 ? (l.y + lignesDates[r + 1].y) / 2 : l.y - (r ? (lignesDates[r - 1].y - l.y) / 2 : 30) }));
  const ligneDe = new Map();   // mot -> rang de la ligne (date)
  const corps = M.filter((w) => w.x > xMaxDates - 10 && w.y < yPremiere && w.y >= bandes[bandes.length - 1].bas);
  for (const w of corps) { const r = bandes.findIndex((b) => w.y < b.haut && w.y >= b.bas); if (r >= 0) ligneDe.set(w, r); }
  // Une fiche « Mr NOM Prénom … Poste 1234 » est rangée d'un bloc dans la ligne dont la date est la plus proche de son centre :
  // les lignes du tableau n'ont pas toutes la même hauteur, un nom en haut de case peut déborder dans la bande de la ligne voisine.
  const pas = lignesDates.length > 1 ? (lignesDates[0].y - lignesDates[lignesDates.length - 1].y) / (lignesDates.length - 1) : 60;
  const titre = (w, suiv) => /^(M[RT]\.?|MME|MLLE|DR\.?|M\.)$/.test(w.u.split(/\s+/)[0]) || /^M[RT][A-Z]{3,}/.test(w.u) || (w.u === "M" && suiv && /^[RT]\b/.test(suiv.u));
  cols.forEach((c, k) => {
    const ws = corps.filter((w) => colDe(w) === k).sort(ordre);
    let bloc = null;
    const fermer = () => {
      if (!bloc) return;
      const ys = bloc.map((w) => w.y), yc = (Math.max(...ys) + Math.min(...ys)) / 2;
      let r = 0; lignesDates.forEach((l, i) => { if (Math.abs(l.y - yc) < Math.abs(lignesDates[r].y - yc)) r = i; });
      for (const w of bloc) ligneDe.set(w, r);
      bloc = null;
    };
    ws.forEach((w, i) => {
      if (titre(w, ws[i + 1])) { fermer(); bloc = [w]; }
      else if (bloc && bloc[0].y - w.y < pas * 0.9) bloc.push(w);
      else fermer();
      if (bloc && /po[s5]i?te\s*[\d.,O]{3,}|^[\d.,O]{3,}$/i.test(w.t.trim()) && bloc.length > 1) fermer();
    });
    fermer();
  });
  lignesDates.forEach((l, r) => {
    const dansLigne = corps.filter((w) => ligneDe.get(w) === r);
    cols.forEach((c, k) => {
      const ws = dansLigne.filter((w) => colDe(w) === k).sort(ordre);
      if (!ws.length) return;
      const brut = ws.map((w) => w.t.trim()).join(" ").replace(/\s+/g, " ");
      const { ini, inc } = lireCase(brut, ctx, `${l.jour}/${mois} ${c.service}`);
      items.push({ jour: l.jour, col: k, brut, ini, inconnus: inc });
    });
  });
  return { mois, an, colonnes, items, inconnus: [...ctx.inconnus], avert: avert.concat(ctx.avert) };
}

// Horaire d'une colonne remis au propre : « 16H - 17H » → « 16h-17h », chiffres mal lus (« t7H », « 1OH »)
function propreHoraire(h) {
  return String(h || "").replace(/(^|[\s-])([0-9OoZzlLtI]{1,2})(?=\s*[hH](?:\b|\d|-))/g, (m, p, d) => p + d.replace(/[Oo]/g, "0").replace(/[Zz]/g, "2").replace(/[lLtI]/g, "1")).replace(/(\d\s*H\s*\d*)\s*\.\s*(?=\d)/gi, "$1-").replace(/(^|[\s-])t(?=\d)/g, "$11").replace(/(\d)\s*H\s*-\s*(\d)/gi, "$1h-$2").replace(/(\d)H\b/gi, "$1h").replace(/(\d)H(\d)/gi, "$1h$2")
    .replace(/\s*-\s*/g, "-").replace(/(\d+h)\.?\s+(\d+h)/g, "$1-$2").replace(/\s+/g, " ").replace(/TUNDI/i, "LUNDI").trim();
}

// Ce qu'il faut pour lire les cases : initiales connues, noms de famille des fiches médecins, alias des imports précédents
function contexteCases(medecins, alias) {
  const parNom = {};   // NOM → INI d'après le nom saisi dans les paramètres
  for (const [ini, nom] of Object.entries(medecins)) for (const p of sansAccents(nom).toUpperCase().split(/[^A-Z]+/)) if (p.length >= 3) (parNom[p] = parNom[p] || []).push(ini);
  return { connues: Object.keys(medecins), parNom, alias: alias || {}, inconnus: new Set(), avert: [] };
}

// Une case : noms (« Mr ALPHA Paul Poste 1234 ») ou initiales (« SA/OB/DA ») → { ini, inc }
function lireCase(brut, ctx, lieu) {
  const sans = brut.replace(/\b(po[s5]i?te|poste)\s*[\d.,O]+/gi, " ").replace(/\b[\d.,]{3,}\b/g, " ");
  const ini = [], inc = [];
  // 1. noms (« Mr ALPHA Paul ») : mot en majuscules d'au moins 3 lettres
  const noms = [], toks = sansAccents(sans).split(/\s+/).filter(Boolean).map((t) => t.replace(/^[a-z|!.,'’]+(?=M)/, ""));
  for (let t = 0; t < toks.length; t++) {
    let suite = -1;
    const colle = /^M[RT]([A-Z]{3,})$/.exec(toks[t]);   // « MTALPHA »
    if (colle) { toks[t] = colle[1]; suite = t; }
    else if (toks[t] === "M" && /^[rRtT]$/.test(toks[t + 1] || "")) suite = t + 2;
    else if (/^(MR|MT|MME|MLLE|DR|M\.)$/i.test(toks[t])) suite = t + 1;
    if (suite < 0) continue;
    let nom = "", u = suite;
    const parts = [];
    while (u < toks.length && /^[A-Z'-]+$/.test(toks[u]) && !(toks[u].length === 1 && /^[a-z]/.test(toks[u + 1] || ""))) { parts.push(toks[u]); nom += toks[u++]; }
    if (nom.length >= 3) { noms.push({ nom, parts }); t = u - 1; }
  }
  const trouve = (n) => ctx.alias[n] || ((ctx.parNom[n] || []).length === 1 ? ctx.parNom[n][0] : null);
  for (const { nom, parts } of noms) {
    // nom en plusieurs mots (« DE GAMMA ») : le nom entier, sinon un de ses mots (« GAMMA » de la fiche médecin)
    const a = trouve(nom) || parts.filter((p) => p.replace(/[^A-Z]/g, "").length >= 3).map(trouve).find(Boolean);
    if (a) ini.push(a); else { inc.push(nom); ctx.inconnus.add(nom); }
  }
  // 2. initiales (« SA/OB/DA »)
  if (!noms.length) {
    const d = decouperInitiales(sans, ctx.connues);
    if (d && d.length) ini.push(...d);
    else if (sans.trim()) { inc.push(sans.trim()); ctx.avert.push(`${lieu} : « ${brut} » non reconnu`); }
  }
  return { ini: [...new Set(ini)], inc };
}

// ---------------------------------------------------------------- Fiches RCP en Excel (lues case par case, sans approximation)
// Un onglet = une fiche : titre « RCP <MOIS> <ANNÉE> » (sinon mois du nom de fichier ou de l'onglet + année des dates),
// case « SERVICE » (en-têtes des colonnes à sa droite), horaires entre l'en-tête et la 1re date, dates dans la colonne
// de « SERVICE » (date Excel ou texte « 07/12/2026 » / « 12/7/2026 »), une date pouvant couvrir plusieurs lignes fusionnées.
// ws : onglet lu par readXlsx (get, getFusion, plages) ; defaut : texte où chercher le mois (nom du fichier).
function lireRcpFeuille(ws, medecins = {}, alias = {}, defaut = "") {
  const txt = (v) => (v === null || v === undefined ? "" : String(v)).replace(/\s+/g, " ").trim();
  const U = (v) => sansAccents(txt(v)).toUpperCase();
  const serie = (v) => (typeof v === "number" && v > 30000 && v < 80000 ? new Date(Math.round((v - 25569) * 864e5)) : null);
  let mois = null, an = null, rS = 0, cS = 0;
  for (const [k, v] of ws.cells) {
    const [r, c] = k.split(",").map(Number), u = U(v);
    const m = /RCP\s+([A-Z]+)\s+(\d{4})/.exec(u);
    if (m && RCP_MOIS.includes(m[1]) && !mois) { mois = RCP_MOIS.indexOf(m[1]) + 1; an = +m[2]; }
    if (u === "SERVICE" && (!rS || r < rS)) { rS = r; cS = c; }
  }
  if (!rS) return null;   // onglet sans fiche RCP
  // dates de la colonne de gauche
  const dates = [];
  for (let r = rS + 1; r <= ws.maxRow; r++) {
    const v = ws.get(r, cS);
    if (v === null) continue;
    const d = serie(v);
    if (d) dates.push({ r, d });
    else if (/\d{1,2}\s*[\/.-]\s*\d{1,2}\s*[\/.-]\s*\d{2,4}/.test(txt(v))) dates.push({ r, t: txt(v) });
  }
  if (!mois) {   // mois du nom du fichier ou de l'onglet, année des dates
    const m = new RegExp("\\b(" + RCP_MOIS.join("|") + ")\\b").exec(U(defaut));
    const d0 = dates.find((x) => x.d);
    if (m) { mois = RCP_MOIS.indexOf(m[1]) + 1; an = d0 ? d0.d.getUTCFullYear() : null; }
    if (!an) { const y = /\b(20\d\d)\b/.exec(U(defaut)) || dates.map((x) => /(20\d\d)/.exec(x.t || "")).find(Boolean); an = y ? +y[1] : null; }
    if (!mois && d0) { mois = d0.d.getUTCMonth() + 1; an = d0.d.getUTCFullYear(); }
  }
  if (!mois || !an) throw new Error("Mois introuvable : le titre « RCP <MOIS> <ANNÉE> » n'a pas été trouvé.");
  const avert = [];
  const lignes = [];
  for (const x of dates) {
    let jour = 0;
    if (x.d) {
      if (x.d.getUTCMonth() + 1 !== mois || x.d.getUTCFullYear() !== an) { avert.push(`date du ${x.d.getUTCDate()}/${x.d.getUTCMonth() + 1}/${x.d.getUTCFullYear()} hors du mois de la fiche : ignorée`); continue; }
      jour = x.d.getUTCDate();
    } else jour = jourDate(x.t, mois) || 0;
    lignes.push({ r: x.r, jour });
  }
  if (!lignes.some((l) => l.jour)) throw new Error("Aucune date reconnue dans la colonne de gauche.");
  deduireJours(lignes, an, mois);
  // lignes de chaque date : la zone fusionnée de la case date, sinon jusqu'à la date suivante (au plus la hauteur de la précédente)
  const plage = (r, c) => (ws.plages || []).find(([r1, c1, r2, c2]) => r >= r1 && r <= r2 && c >= c1 && c <= c2);
  lignes.sort((a, b) => a.r - b.r);
  lignes.forEach((l, i) => {
    const p = plage(l.r, cS), suiv = lignes[i + 1];
    l.r2 = p ? p[2] : suiv ? suiv.r - 1 : l.r + (i ? lignes[i - 1].r2 - lignes[i - 1].r : 0);
    if (suiv && l.r2 >= suiv.r) l.r2 = suiv.r - 1;
  });
  // colonnes : en-têtes à droite de « SERVICE » (une case fusionnée sur plusieurs colonnes ne compte qu'une fois)
  const r1 = lignes[0].r;
  const cols = [];
  for (let c = cS + 1; c <= ws.maxCol; c++) {
    const p = plage(rS, c);
    if (p && p[1] !== c) continue;
    const service = txt(ws.get(rS, c)).replace(/[-.]\s+(?=[A-Z])/g, "-");
    if (!service) continue;
    const horaire = [];
    for (let r = rS + 1; r < r1; r++) { const h = txt(ws.get(r, c)); if (h && !/^(HEURES?|DATE)$/i.test(h)) horaire.push(h); }
    cols.push({ c, c2: p ? p[3] : c, service, horaire: propreHoraire(horaire.join(" ")) });
  }
  if (!cols.length) throw new Error("Aucune colonne (service) trouvée à droite de « SERVICE ».");
  const ctx = contexteCases(medecins, alias);
  const items = [];
  for (const l of lignes) cols.forEach((col, k) => {
    const morceaux = [];
    for (let r = l.r; r <= l.r2; r++) for (let c = col.c; c <= col.c2; c++) { const v = txt(ws.get(r, c)); if (v) morceaux.push(v); }
    if (!morceaux.length) return;
    const brut = morceaux.join(" ");
    const { ini, inc } = lireCase(brut, ctx, `${l.jour}/${mois} ${col.service}`);
    items.push({ jour: l.jour, col: k, brut, ini, inconnus: inc });
  });
  return { mois, an, colonnes: cols.map((c) => ({ service: c.service, horaire: c.horaire })), items, inconnus: [...ctx.inconnus], avert: avert.concat(ctx.avert) };
}

// Toutes les fiches d'un classeur (un onglet par jour de RCP, par exemple) → [{ ...fiche, onglet }]
function lireRcpClasseur(sheets, medecins = {}, alias = {}, nomFichier = "") {
  const lots = [], erreurs = [];
  for (const [nom, ws] of Object.entries(sheets)) {
    try { const r = lireRcpFeuille(ws, medecins, alias, nomFichier + " " + nom); if (r) lots.push({ ...r, onglet: nom }); }
    catch (e) { erreurs.push(`onglet « ${nom} » : ${e.message}`); }
  }
  if (!lots.length) throw new Error(erreurs[0] || "aucune fiche RCP dans ce classeur (case « SERVICE » introuvable).");
  for (const e of erreurs) lots[0].avert.push(e);
  return lots;
}
