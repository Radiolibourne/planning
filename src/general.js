// ================================================================ Page Général en un seul tableau (26/12/2026)
// Réunit les anciens onglets « Postes » et « Général » : la même semaine, triée par poste ou par médecin,
// ou un jour en grand (tri par date), et un onglet RCP. Affichage seulement, à partir du planning publié :
// l'export PDF (weekPdf) et l'Excel sont ceux d'avant, inchangés.
//
// Qui la voit : config/apparence.general = "unique" → toute l'équipe ; "ancien" → personne ;
// absent → à l'essai, administrateurs seulement (Admin → Accueil → Apparence commune).
const EQ_TRIS = { poste: "Poste", medecin: "Médecin", date: "Date" };
const EQ_TRI_KEY = "planning-radio-tri", EQ_PAGE_KEY = "planning-radio-general";
// Libellés d'une vacation dans la case d'un médecin sur téléphone (le libellé complet reste en info-bulle)
const EQ_COURT = { SCAN: "Scan", SCI: "Scan I.", SI: "Salle I.", ARTH: "Arthro", IRM1: "IRM 1", IRM2: "IRM 2", IRM3T: "IRM 3T", IRMBL: "IRM Bl.",
  ECH1: "Écho 1", ECH2: "Écho 2", MAM: "Mammo", "SF-RE": "Ste-Foy", "BL-RE": "Écho Bl.", "BL-MAM": "Mam. Bl." };

function reglageGeneral(d) { return d && (d.general === "unique" || d.general === "ancien") ? d.general : "essai"; }
function generalUnique() {
  if (window.__GENERAL) return window.__GENERAL === "unique";   // tests
  if (!S.interfaceLue) return ls.get(EQ_PAGE_KEY) === "unique";   // réglage pas encore lu : dernier état connu sur cet appareil
  const g = reglageGeneral(S.interfaceConfig);
  return g === "unique" || (g === "essai" && !!S.admin);
}

// Nom court d'un poste sans son site ; site donné seulement s'il n'est pas le site principal
function eqPoste(pub, c) {
  const p = pub.postes[c] || { label: c, site: "" }, site = p.site || "", court = libelleCourt(p.label);
  const k = site ? court.toLowerCase().indexOf(" " + site.split(/[-\s]/)[0].toLowerCase()) : -1;
  const nom = (k > 0 ? court.slice(0, k) : court).replace(/(\S)-(\S)/g, "$1\u2011$2"), principal = site === (pub.mainSite || pub.sites[0]);
  return { nom, complet: principal ? nom : court, site: principal ? "" : site.replace(/-la-Grande$/i, "").replace(/-/g, "\u2011") };
}
const eqCouleur = (pub, c) => { const k = siteClass(pub, (pub.postes[c] || {}).site); return `--sc:var(--site${k === "tt" ? "-tt" : k ? k.slice(1) : "0"})`; };
const eqAstreinte = (pub, d) => notesDuJour(pub, d).filter((t) => /^astreinte/i.test(t)).map((t) => t.replace(/^astreinte\s*:\s*/i, "").trim()).filter(Boolean);
const eqNotes = (pub, d) => notesDuJour(pub, d).filter((t) => !/^astreinte/i.test(t));
const eqJ = (d) => ymd(d).d;
// Interne, remplaçant ou ancien collègue : placé dans le planning mais absent du classeur. Montré seulement là où il travaille.
const eqExterne = (ini) => !!(S.P && S.P.docs) && !S.P.docs[ini];
// Interne ou remplaçant placé par son prénom : « Prénom » plutôt que « PRÉNOM ». À taille égale, il tient dans la case
// et se distingue des initiales. Initiales (jusqu'à 3 lettres) inchangées, sauf un prénom de 3 lettres hors classeur (« Léa »).
function eqNom(ini) {
  const t = String(ini), nu = t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase();
  const prenom = nu.length > 3 || (nu.length === 3 && eqExterne(t) && /^(?:[^AEIOUY][AEIOUY][A-Z]|[AEIOUY][^AEIOUY][AEIOUY])$/.test(nu));
  return prenom ? t.toLowerCase().replace(/(^|[\s'-])(\p{L})/gu, (m, a, b) => a + b.toUpperCase()) : t;
}
const eqNoms = (l) => l.map((i) => esc(eqNom(i)));
// « 4 – 8 janvier », « 30 nov. – 4 déc. »
const EQ_MOIS = ["janv.", "févr.", "mars", "avril", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
function eqPeriode(js) {
  const a = ymd(js[0]), b = ymd(js[js.length - 1]);
  return a.m === b.m ? `${a.d}${b.d !== a.d ? ` – ${b.d}` : ""} ${MOIS[a.m - 1]}` : `${a.d} ${EQ_MOIS[a.m - 1]} – ${b.d} ${EQ_MOIS[b.m - 1]}`;
}

// Semaine et jour affichés. lundi / jour à null : suivent la date du jour (prochain jour travaillé le week-end).
function eqEtat(pub) {
  const e = (S.eq = S.eq || { vue: "planning", tri: EQ_TRIS[ls.get(EQ_TRI_KEY)] ? ls.get(EQ_TRI_KEY) : "poste", lundi: null, jour: null, mois: null });
  const auj = todayDay(), ref = pub.jours.find((d) => d >= auj) ?? pub.jours[pub.jours.length - 1];
  const sems = [...new Set(pub.jours.map(mondayOf))].sort((a, b) => a - b);
  if (e.lundi !== null && !sems.includes(e.lundi)) { e.lundi = null; e.jour = null; }
  if (e.mois !== null && !pub.jours.some((d) => moisDeJour(d) === e.mois)) e.mois = null;
  const lundi = e.lundi ?? mondayOf(ref), js = pub.jours.filter((d) => mondayOf(d) === lundi);
  const jour = js.includes(e.jour) ? e.jour : js.includes(ref) ? ref : js[0];
  return { e, sems, ref, lundi, jour };
}

// Tableau d'une semaine : dans le coin, le tri ; en colonnes, les jours (toucher un jour l'ouvre en grand)
function eqSemaine(pub, lundi, tri, jour, me) {
  const cols = premiumJours(pub, lundi), auj = todayDay();
  const choix = `<label class="eq-tri"><small>Trier par</small><b>${EQ_TRIS[tri]}</b><select data-eqtri aria-label="Trier par">${Object.entries(EQ_TRIS).map(([k, l]) => `<option value="${k}"${k === tri ? " selected" : ""}>${l}</option>`).join("")}</select></label>`;
  const tete = `<div class="eq-l eq-h" role="row"><div role="columnheader">${choix}</div>${cols.map(({ d, ferie }) => {
    const nom = `${JOURS[weekday(d)]} ${eqJ(d)} ${MOIS[ymd(d).m - 1]}`;
    return ferie ? `<div role="columnheader" class="j fe" title="${esc(nom + " : " + ferie)}">${JC[weekday(d)]}<b>${pad2(eqJ(d))}</b></div>`
      : `<div role="columnheader"><button type="button" class="j${tri === "date" && d === jour ? " sel" : d === auj ? " auj" : ""}" data-eqjour="${d}" aria-pressed="${tri === "date" && d === jour}" aria-label="${esc(nom)} : ouvrir la journée">${JC[weekday(d)]}<b>${pad2(eqJ(d))}</b></button></div>`;
  }).join("")}</div>`;
  const style = `--cols:${cols.map((c) => (c.ferie ? "minmax(30px,.5fr)" : "minmax(0,1fr)")).join(" ")}`;
  const cadre = (corps, nom) => `<div class="eq-cadre" role="table" aria-label="${esc(nom)}" style="${style}">${tete}${corps}</div>`;
  if (tri === "date") return `<div class="eq-cadre" style="${style}"><div role="group" aria-label="Jours de la semaine">${tete.replace(/ role="(row|columnheader)"/g, "")}</div>${eqJournee(pub, jour, me)}</div>`;

  const connues = cols.some((c) => c.ferie) ? astreintesConnues() : null;
  const ast = cols.map(({ d, ferie }) => (ferie ? connues.get(d) || [] : eqAstreinte(pub, d)));
  const infos = cols.flatMap(({ d, ferie }) => (ferie ? [`${JC[weekday(d)]} ${eqJ(d)} : ${ferie} (férié)`] : eqNotes(pub, d).length ? [`${JC[weekday(d)]} ${eqJ(d)} : ${eqNotes(pub, d).join(", ")}`] : []));
  let corps = `<div class="eq-l eq-sh" aria-hidden="true"><div></div>${cols.map((c) => (c.ferie ? `<div class="fe"></div>` : '<div><span class="ma">matin</span><span class="am">après-midi</span></div>')).join("")}</div>`
    + (ast.some((x) => x.length) ? `<div class="eq-l eq-ast" role="row"><div class="n" role="rowheader">Astreinte</div>${ast.map((x) => `<div role="cell" class="${me && x.includes(me) ? "moi" : ""}">${eqNoms(x).join(" ") || "—"}</div>`).join("")}</div>` : "")
    + (tri === "poste" && infos.length ? `<div class="eq-note" role="row"><span role="cell">${infos.map(esc).join(" · ")}</span></div>` : "");
  const colonne = (f) => cols.map(({ d, ferie }) => (ferie ? '<div class="eq-c fe" role="cell"></div>' : `<div class="eq-c" role="cell">${f(d)}</div>`)).join("");

  if (tri === "poste") {
    const demi = (d, h, c) => {
      if (!caseOuverte(pub, d, h, c)) return { t: "—", c: "v" };
      const occ = occupants(pub, d, h, c);
      if (!occ.length) return { t: "fermé", c: "f" };
      return { t: occ.map((o) => `<span class="i${o.tt ? " tt" : ""}${o.ini === me ? " me" : ""}"${o.tt ? ' title="Télétravail"' : ""}>${esc(eqNom(o.ini))}${o.tt ? "*" : ""}</span>`).join(""),
        c: (occ.some((o) => o.ini === me) ? "moi" : "") + (occ.length < ((pub.postes[c] || {}).need || 1) ? " part" : "") };
    };
    const bloc = (x, per) => `<div class="eq-d ${x.c}${per}"${/part/.test(x.c) ? ' title="Effectif sous le minimum"' : ""}>${x.t}</div>`;
    for (const c of postesAffiches(pub)) {
      if (!cols.some(({ d, ferie }) => !ferie && HALVES.some((h) => caseOuverte(pub, d, h, c)))) continue;   // poste sans ouverture cette semaine
      const p = eqPoste(pub, c);
      corps += `<div class="eq-l" role="row"><div class="n" role="rowheader" style="${eqCouleur(pub, c)}" title="${esc((pub.postes[c] || { label: c }).label)}"><span>${esc(p.nom)}</span>${p.site ? `<small>${esc(p.site)}</small>` : ""}</div>${colonne((d) => {
        const m = demi(d, "M", c), a = demi(d, "AM", c);
        return m.t === a.t ? bloc(m, "") : bloc(m, " ma") + bloc(a, " am");
      })}</div>`;
    }
    return cadre(corps, `Semaine du ${fmtDay(lundi)}, par poste`);
  }
  // par médecin : le sien d'abord, puis l'ordre alphabétique, internes et remplaçants de la semaine à la fin
  const pd = perDoctor(pub), docs = Object.keys(pd).filter((i) => !eqExterne(i) || cols.some(({ d }) => HALVES.some((h) => pd[i][`${d}_${h}`])))
    .sort((a, b) => (b === me) - (a === me) || eqExterne(a) - eqExterne(b) || a.localeCompare(b, "fr"));
  const vac = (ini, d, h) => {
    const v = pd[ini][`${d}_${h}`];
    if (v && v.code) {
      const tele = v.code.endsWith(TT_SUFFIX), base = tele ? v.code.slice(0, -TT_SUFFIX.length) : v.code, p = pub.postes[v.code] || pub.postes[base] || { label: base };
      if (v.doublon) return { t: "Doublon", c: "dbl", l: "Placé à deux endroits" };
      const long = eqPoste(pub, pub.postes[base] ? base : v.code).complet;
      return { t: `<span class="petit">${esc(EQ_COURT[base] || long)}</span><span class="grand">${esc(long)}</span>${tele ? "*" : ""}`, c: "m-" + modaliteVisuelle(base, p.label), l: `${p.label}${tele ? " (télétravail)" : ""}` };
    }
    const st = v && v.statut;
    if (!st && eqExterne(ini)) return { t: "", c: "rep", l: "—" };
    return { t: st === "OFF" ? "repos" : st === "ABS" ? "absent" : st === "INDISPO" ? "indispo" : st ? esc(st) : "libre", c: st === "ABS" ? "abs" : "rep", l: st ? STATUT_LABEL[st] || st : "Sans poste" };
  };
  const case2 = (x, per, cl) => `<div class="eq-v ${x.c}${cl}" title="${esc(per + " : " + x.l)}">${x.t}</div>`;
  for (const ini of docs) corps += `<div class="eq-l eq-m${ini === me ? " me" : ""}" role="row"><div class="n" role="rowheader">${esc(eqNom(ini))}</div>${colonne((d) => {
    const m = vac(ini, d, "M"), a = vac(ini, d, "AM");
    return m.t === a.t && m.c === a.c ? case2(m, "Journée", "") : case2(m, "Matin", " ma") + case2(a, "Après-midi", " am");
  })}</div>`;
  return cadre(corps, `Semaine du ${fmtDay(lundi)}, par médecin`);
}

// Un jour en grand : tous les postes ouverts, puis les RCP du jour et les médecins sans vacation
function eqJournee(pub, d, me) {
  const ast = eqAstreinte(pub, d), notes = eqNotes(pub, d), pd = perDoctor(pub);
  const demi = (h, c) => {
    if (!caseOuverte(pub, d, h, c)) return '<span class="v">—</span>';
    return occupants(pub, d, h, c).map((o) => `<span class="eq-p${o.tt ? " tt" : ""}${o.ini === me ? " me" : ""}"${o.tt ? ' title="Télétravail"' : ""}>${esc(eqNom(o.ini))}${o.tt ? "*" : ""}</span>`).join("") || '<span class="f">fermé</span>';
  };
  let html = `<div class="eq-jt"><b>${JOURS[weekday(d)]} ${eqJ(d)} ${MOIS[ymd(d).m - 1]}</b>${ast.length ? `<span class="a${ast.includes(me) ? " moi" : ""}">Astreinte ${eqNoms(ast).join(" ")}</span>` : ""}<button type="button" data-eqfermer aria-label="Revenir à la semaine">✕</button></div>`
    + (notes.length ? `<div class="eq-note">${notes.map(esc).join(" · ")}</div>` : "")
    + `<div role="table" aria-label="Postes du ${fmtDay(d)}"><div class="eq-g tete" role="row"><div role="columnheader"></div><div role="columnheader" class="ma">Matin</div><div role="columnheader" class="am">Après-midi</div></div>`;
  for (const c of postesAffiches(pub)) {
    if (!HALVES.some((h) => caseOuverte(pub, d, h, c))) continue;
    const p = eqPoste(pub, c), m = demi("M", c), a = demi("AM", c);
    html += `<div class="eq-g" role="row" style="${eqCouleur(pub, c)}"><div class="n" role="rowheader" title="${esc((pub.postes[c] || { label: c }).label)}"><span>${esc(p.nom)}</span>${p.site ? `<small>${esc(p.site)}</small>` : ""}</div>${m === a ? `<div class="p j" role="cell">${m}</div>` : `<div class="p" role="cell">${m}</div><div class="p am" role="cell">${a}</div>`}</div>`;
  }
  const rcp = rcpDuJour(d).slice().sort((x, y) => horaireRcp(x.horaire, d).localeCompare(horaireRcp(y.horaire, d)));
  const absents = {};
  html += "</div>";
  for (const ini of Object.keys(pd).filter((i) => !eqExterne(i)).sort((x, y) => x.localeCompare(y, "fr"))) {
    const e = HALVES.map((h) => { const v = pd[ini][`${d}_${h}`]; return v && v.code ? "" : v && v.statut === "ABS" ? "Absents" : v && v.statut === "INDISPO" ? "Indisponibles" : v && v.statut ? "Repos" : "Sans poste"; });
    if (e[0] && e[1]) (absents[e[0] === e[1] ? e[0] : e.includes("Absents") ? "Absents" : e[0]] ||= []).push(ini);
  }
  return html + (rcp.length ? `<div class="eq-bas rcp"><b>RCP</b> ${rcp.map((x) => `<span class="rcp-teinte${me && x.ini.includes(me) ? " mien" : ""}" ${rcpStyle(x.service)}>${esc(libRcp(x.service))} ${esc((horaireRcp(x.horaire, d).match(/\d{1,2}h\d{0,2}/) || [""])[0])} <b>${eqNoms(x.ini).join("/") || "—"}</b></span>`).join(" · ")}</div>` : "")
    + (Object.keys(absents).length ? `<div class="eq-bas">${["Repos", "Absents", "Indisponibles", "Sans poste"].filter((k) => absents[k]).map((k) => `${k} : <b>${eqNoms(absents[k]).join(", ")}</b>`).join(" · ")}</div>` : "");
}

const EQ_FLECHE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11m0 0-4-4m4 4 4-4M5 19h14"/></svg>';
function renderGeneralUnique() {
  const pub = S.published, body = $("genBody");
  if (!pub && !rcpItems().length) { body.innerHTML = `<div class="card empty">Aucun planning publié pour l'instant.</div>`; return; }
  const etat = pub ? eqEtat(pub) : null, e = etat ? etat.e : (S.eq = S.eq || { vue: "planning", tri: "poste", lundi: null, jour: null, mois: null });
  const rcp = !pub || e.vue === "rcp";
  const onglets = `<div class="seg" role="group" aria-label="Vue">${pub ? `<button type="button" data-eqvue="planning" aria-pressed="${!rcp}">Planning</button>` : ""}<button type="button" class="r" data-eqvue="rcp" aria-pressed="${rcp}">RCP</button></div>`;
  const barre = (avant, apres, noms, milieu, droite) => `<div class="eq-b2"><button type="button" class="ar" id="eqPrec" aria-label="${noms[0]}"${avant ? "" : " disabled"}>‹</button>${milieu}<button type="button" class="ar" id="eqSuiv" aria-label="${noms[1]}"${apres ? "" : " disabled"}>›</button>${droite}</div>`;
  if (rcp) {
    const liste = moisRcp(), mois = S.genView.rcpMois, k = liste.indexOf(mois);
    body.innerHTML = `<div class="eq"><div class="eq-b1">${onglets}</div>`
      + (liste.length ? barre(k > 0, k < liste.length - 1, ["Mois précédent", "Mois suivant"], `<label class="eq-per"><span>${libMoisNum(mois)}</span><select id="eqMois" aria-label="Mois affiché">${liste.map((m) => `<option value="${m}"${m === mois ? " selected" : ""}>${libMoisNum(m)}</option>`).join("")}</select></label>`,
        S.admin ? `<button class="x" type="button" id="rcpModifGen">Modifier</button>` : "") + `<div class="eq-rcp">${rcpTable(mois, S.me)}</div>` : `<div class="empty small">Aucune fiche RCP importée pour l'instant.</div>`) + "</div>";
    const aller = (m) => { S.genView.rcpMois = m; renderGeneral(); };
    if (liste.length) {
      $("eqPrec").onclick = () => aller(liste[k - 1]); $("eqSuiv").onclick = () => aller(liste[k + 1]);
      $("eqMois").onchange = (ev) => aller(+ev.target.value);
    }
    if ($("rcpModifGen")) $("rcpModifGen").onclick = () => { location.hash = "#admin"; setTimeout(() => { S.rcpMode = "modif"; ouvrirRcpEdition(S.genView.rcpMois); allerCarte("rcpModif"); }, 50); };
  } else {
    const { sems, ref, lundi, jour } = etat, tri = e.tri, auj = todayDay();
    const jours = (l) => pub.jours.filter((d) => mondayOf(d) === l);
    const mois = [...new Set(sems.map((l) => moisDeJour(jours(l)[0])))];
    const duMois = e.mois !== null && tri !== "date" ? sems.filter((l) => jours(l).some((d) => moisDeJour(d) === e.mois)) : null;
    const k = sems.indexOf(lundi), km = mois.indexOf(e.mois);
    const ab = (l) => { const w = pub.semaines.find((x) => x.lundi === l); return w && w.type ? ` (semaine ${w.type})` : ""; };
    const options = mois.map((m) => `<optgroup label="${libMoisNum(m)}">${sems.filter((l) => moisDeJour(jours(l)[0]) === m).map((l) => `<option value="${l}"${!duMois && l === lundi ? " selected" : ""}>${eqPeriode(jours(l))}${ab(l)}</option>`).join("")}${tri !== "date" ? `<option value="m${m}"${duMois && m === e.mois ? " selected" : ""}>Tout ${libMoisNum(m)}</option>` : ""}</optgroup>`).join("");
    const ici = !duMois && lundi === mondayOf(ref) && (tri !== "date" || jour === ref);
    // retour à la date du jour (le week-end : prochain jour travaillé ; planning terminé : dernier jour)
    const retour = tri === "date" ? (ref === auj ? "Aujourd'hui" : ref > auj ? "Prochain jour" : "Dernier jour") : mondayOf(ref) === mondayOf(auj) ? "Cette semaine" : ref > auj ? "Semaine à venir" : "Dernière semaine";
    // légende : couleurs du matin et de l'après-midi, puis journée entière et télétravail, ou le retour à la semaine en cours
    const droite = `<div class="eq-leg">${tri === "poste" ? '<div><i class="ma">matin</i><i class="am">après-midi</i></div>' : tri === "medecin" ? '<div class="petit" aria-label="Matin en haut, après-midi en bas">↑ matin &nbsp;↓ après-midi</div>' : ""}${ici ? `<div>${tri === "poste" ? '<i class="jr">journée</i>' : ""}<span>* télétravail</span></div>` : `<button class="x" type="button" id="eqAuj">${retour}</button>`}</div>`;
    body.innerHTML = `<div class="eq" data-tri="${tri}"><div class="eq-b1">${onglets}<div class="eq-exp"><button class="b mini" id="genPdf" type="button" title="PDF de la semaine">${EQ_FLECHE}PDF</button>${S.P ? `<button class="b mini" id="genXlsx" type="button" title="Tout le planning publié en Excel">${EQ_FLECHE}Excel</button>` : ""}</div></div>`
      + barre(duMois ? km > 0 : k > 0, duMois ? km < mois.length - 1 : k < sems.length - 1, duMois ? ["Mois précédent", "Mois suivant"] : ["Semaine précédente", "Semaine suivante"],
        `<label class="eq-per"><span>${duMois ? libMoisNum(e.mois) : eqPeriode(jours(lundi))}</span><select id="eqSem" aria-label="Semaine affichée">${options}</select></label>`, droite)
      + `<div class="msg" id="genMsg" role="status"></div>${(duMois || [lundi]).map((l) => eqSemaine(pub, l, tri, jour, S.me)).join("")}</div>`;
    const semaine = (l) => { const w = weekday(jour); e.mois = null; e.lundi = l === mondayOf(ref) ? null : l; e.jour = l + w; renderGeneral(); };
    const vers = (pas) => { if (duMois) { e.mois = mois[km + pas]; renderGeneral(); } else semaine(sems[k + pas]); };
    $("eqPrec").onclick = () => vers(-1); $("eqSuiv").onclick = () => vers(1);
    $("eqSem").onchange = (ev) => { const v = ev.target.value; if (v[0] === "m") { e.mois = +v.slice(1); renderGeneral(); } else semaine(+v); };
    if ($("eqAuj")) $("eqAuj").onclick = () => { e.mois = null; e.lundi = null; e.jour = null; renderGeneral(); };
    const trier = (t) => { if (t !== "date") e.triSemaine = t; e.tri = t; renderGeneral(); };
    body.querySelectorAll("[data-eqtri]").forEach((s) => s.onchange = () => { ls.set(EQ_TRI_KEY, s.value); trier(s.value); if (GLISSER) $("genBody").querySelector("[data-eqtri]").focus(); });
    const semaineDavant = () => trier(e.triSemaine || (e.tri === "date" ? "poste" : e.tri));
    body.querySelectorAll("[data-eqjour]").forEach((b) => b.onclick = () => {
      const d = +b.dataset.eqjour;
      if (tri === "date" && d === jour) return semaineDavant();   // toucher à nouveau le jour ouvert : retour à la semaine
      if (tri !== "date") e.triSemaine = tri;
      e.mois = null; e.lundi = mondayOf(d) === mondayOf(ref) ? null : mondayOf(d); e.jour = d; e.tri = "date"; renderGeneral();
    });
    body.querySelectorAll("[data-eqfermer]").forEach((b) => b.onclick = semaineDavant);
    if ($("genXlsx")) $("genXlsx").onclick = () => downloadPublishedXlsx($("genMsg"));
    $("genPdf").onclick = () => {
      const l = duMois ? duMois[0] : lundi;
      try {
        saveFile(weekPdf(pub, l), `planning_semaine_${toInput(l)}.pdf`, "application/pdf");
        setMsg($("genMsg"), duMois ? `PDF de la semaine du ${fmtDay(l, false)} (choisissez une semaine pour une autre).` : "");
      } catch (err) { console.error(err); setMsg($("genMsg"), "PDF impossible : " + err.message, "err"); }
    };
  }
  body.querySelectorAll("[data-eqvue]").forEach((b) => b.onclick = () => { e.vue = b.dataset.eqvue; renderGeneral(); });
  ajusterGeneral();
}

// Tout sur un écran : la taille du texte ne change jamais, seul l'espacement des lignes (--h) s'ajuste à la place disponible
function ajusterGeneral() {
  const eq = $("genBody").querySelector(".eq[data-tri]");
  if (!eq || !eq.offsetParent) return;
  eq.style.removeProperty("--h");
  // prénom plus large que sa case (rare) : lettres un peu resserrées, sinon abrégé (« Maxim. »), jamais plus petit ;
  // le nom entier reste visible dans la journée et par médecin
  for (const x of eq.querySelectorAll(".eq-d .i")) {
    const place = x.parentElement.clientWidth, nom = x.textContent;
    if (x.offsetWidth > place) x.classList.add("serre");
    for (let n = 5; n > 2 && x.offsetWidth > place; n--) { x.textContent = nom.slice(0, n) + "."; x.title = nom; }
  }
  if (eq.querySelectorAll(".eq-cadre").length !== 1) return;   // tout le mois : espacement normal, la page défile
  const nav = $("tabs").getBoundingClientRect(), ordi = matchMedia("(min-width: 1000px)").matches;
  const bas = !ordi && nav.top > innerHeight / 2 ? nav.top : innerHeight;
  const dispo = bas - 6 - (eq.getBoundingClientRect().top + window.scrollY), f = parseFloat(getComputedStyle(eq).fontSize);
  const [min, max] = ordi ? [17.5, 32] : eq.dataset.tri === "date" ? [f * 0.8, f * 1.45] : [f, f * 1.75], pas = 0.1;
  const tient = (k) => { eq.style.setProperty("--h", (min + k * pas).toFixed(2) + "px"); return eq.offsetHeight <= dispo; };
  let bon = 0, trop = Math.round((max - min) / pas) + 1;   // recherche par moitiés : peu de mises en page successives
  while (trop - bon > 1) { const k = (bon + trop) >> 1; if (tient(k)) bon = k; else trop = k; }
  tient(bon);
}
