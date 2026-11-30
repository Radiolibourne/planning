# -*- coding: utf-8 -*-
"""
Télétravail « en appoint » (médecins fictifs) : deux référents de l'interventionnel (IA, IB) peuvent faire l'IRM
de Blaye à distance (en journée entière), sans jamais découvrir la salle ni le scanner interventionnel (leurs postes
« Préféré ») ; pas de jour visé pour cet appoint.
- IA : ancienne écriture « Oui ; IRMB ; si couvert » = seulement l'IRM de Blaye, en appoint ;
- IB : « Jeu AM ; SCAN ; IRMB si couvert » = télétravail habituel fixe le jeudi après-midi au scanner, plus l'IRM
  de Blaye en appoint ;
les autres médecins gardent leur télétravail habituel.
"""
import base64, io, os
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright
from commun import Bilan, DIST, EXEMPLE, chromium, mois_suivant

B = Bilan("Télétravail en appoint (IRM de Blaye)")
d1, d2 = mois_suivant()
wb = load_workbook(EXEMPLE)
ws = wb["Paramètres"]
for r in range(5, 40):
    if ws.cell(r, 1).value == "Début de période": ws.cell(r, 2).value = d1
    if ws.cell(r, 1).value == "Fin de période": ws.cell(r, 2).value = d2
po = wb["Postes"]
hp = [po.cell(4, c).value for c in range(1, po.max_column + 1)]
r = po.max_row + 1
while not po.cell(r - 1, 1).value: r -= 1
# priorité maximale (1) : même ainsi, la salle et le scanner interventionnel passent avant
for c, v in enumerate(["IRMB", "IRM Blaye", "Blaye", "IRM", 1, 1, 1, 1, "lue à distance"], 1): po.cell(r, c, v)
for k in ("Lun M", "Lun AM", "Mer M", "Mer AM", "Ven M", "Ven AM"): po.cell(r, hp.index(k) + 1, "X")
po.cell(r, hp.index("Télétravail possible") + 1, "Toujours")
po.cell(r, hp.index("Matin + après-midi") + 1, "Journée entière obligatoire")
me = wb["Médecins"]
hm = [me.cell(4, c).value for c in range(1, me.max_column + 1)]
col = me.max_column + 1
me.cell(4, col, "IRMB")
for rr in range(5, me.max_row + 1):
    ini = me.cell(rr, 1).value
    if ini in ("IA", "IB"):
        me.cell(rr, col, "Oui")
        for k in (() if ini == "IB" else ("SCAN",)) + ("ARTH", "IRM1", "IRM2", "ECH1", "ECH2", "MAM", "SF-RE", "BL-MAM", "BL-RE"): me.cell(rr, hm.index(k) + 1).value = None   # libres hors interventionnel
        me.cell(rr, hm.index("SI") + 1, "Préféré"); me.cell(rr, hm.index("SCI") + 1, "Préféré")
        if ini == "IA": me.cell(rr, 7, "Lun M")   # indisponible le lundi matin : jamais l'IRM de Blaye le lundi (pas de demi-journée)
        me.cell(rr, hm.index("Télétravail") + 1, "Oui ; IRMB ; si couvert" if ini == "IA" else "Jeu AM ; SCAN ; IRMB si couvert")
buf = io.BytesIO(); wb.save(buf); b64 = base64.b64encode(buf.getvalue()).decode()

JS = r"""
async (b64) => {
  const P = readParams(await readXlsx(Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)).buffer));
  const pr = buildProblem(P);
  const R = await solve(pr, 6);
  const items = checks(pr, R);
  const at = (s, code) => R.assign.get(s + "|" + pr.pIdx[code]) || [];
  const ttDe = {}, manque = [], moities = [];
  pr.slots.forEach((sl, s) => pr.postes.forEach((code, p) => {
    if (!pr.pTT[p]) return;
    for (const ini of R.assign.get(s + "|" + p) || []) (ttDe[ini] = ttDe[ini] || []).push(code + " " + JABR[weekday(sl.d)] + " " + sl.h);
  }));
  // IRM de Blaye : la même personne le matin et l'après-midi
  pr.days.forEach((d, di) => {
    const [s1, s2] = pr.slotsOfDay[di];
    const m = at(s1, "IRMB-TT").concat(at(s1, "IRMB")), a = at(s2, "IRMB-TT").concat(at(s2, "IRMB"));
    if (pr.open[s1][pr.pIdx["IRMB"]] && pr.open[s2][pr.pIdx["IRMB"]])
      for (const ini of m.concat(a)) if (!(m.includes(ini) && a.includes(ini))) moities.push([ini, fmtDay(d, false)]);
  });
  // jeudis après-midi d'IB : télétravail au scanner chaque fois qu'il est disponible
  const ib = pr.docs.indexOf("IB"), jeudis = [];
  pr.slots.forEach((sl, s) => { if (weekday(sl.d) === 3 && sl.h === "AM" && pr.status[ib][s] === "" && pr.open[s][pr.pIdx["SCAN"]]) jeudis.push(at(s, "SCAN-TT").includes("IB")); });
  // jours de télétravail d'IA / IB : salle et scanner interventionnel tenus comme prévu ?
  pr.days.forEach((d, di) => {
    for (const ini of ["IA", "IB"]) {
      // jours de télétravail en appoint seulement (le jeudi après-midi d'IB est son télétravail habituel)
      const tt = pr.slotsOfDay[di].some((s) => pr.postes.some((code, p) => pr.pTT[p] && (R.assign.get(s + "|" + p) || []).includes(ini)));
      if (!tt || (ini === "IB" && weekday(d) === 3)) continue;
      for (const s of pr.slotsOfDay[di]) for (const code of ["SI", "SCI"]) {
        const p = pr.pIdx[code];
        if (pr.open[s][p] && at(s, code).length < pr.po[p].need) manque.push([ini, fmtDay(d, false), code]);
      }
    }
  });
  const fiche = (x) => ({ tt: x.tt instanceof Set ? [...x.tt] : x.tt, postes: x.ttPostes ? [...x.ttPostes] : null, app: x.ttApp ? [...x.ttApp] : null,
                          libre: x.ttLibre, scanTT: !!x.comp["SCAN-TT"], irmbTT: !!x.comp["IRMB-TT"] });
  const lundisIA = (ttDe.IA || []).filter((c) => c.includes("Lun"));
  return { ia: fiche(P.docs.IA), ib: fiche(P.docs.IB), moities, jeudis, lundisIA, mode: P.postes.IRMB.journee,
           alerteDemi: items.filter((i) => i[1].includes("journée entière obligatoire")).map((i) => i[1]),
           possibleIB: pr.ttPossible[ib].some(Boolean),
           da: { libre: P.docs.DA.ttLibre, postes: P.docs.DA.ttPostes },
           ttIA: ttDe.IA || [], ttIB: ttDe.IB || [], autres: Object.keys(ttDe).filter((x) => x !== "IA" && x !== "IB").length,
           manque, alerte: items.filter((i) => i[1].includes("si couvert")).map((i) => i[1]),
           possible: pr.ttPossible[pr.docs.indexOf("IA")].some(Boolean) };
}"""

with sync_playwright() as p:
    b = chromium(p)
    pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("file://" + os.path.join(DIST, "demo.html"))
    pg.wait_for_function("typeof readParams === 'function'")
    r = pg.evaluate(JS, b64)
    B.ok(r["ia"] == {"tt": None, "postes": None, "app": ["IRMB"], "libre": True, "scanTT": False, "irmbTT": True} and r["da"] == {"libre": False, "postes": None},
         f"ancienne écriture « Oui ; IRMB ; si couvert » : seulement l'IRM de Blaye, en appoint ({r['ia']})")
    B.ok(r["ib"] == {"tt": ["3AM"], "postes": ["SCAN"], "app": ["IRMB"], "libre": True, "scanTT": True, "irmbTT": True},
         f"« Jeu AM ; SCAN ; IRMB si couvert » : jeudi après-midi au scanner + IRM de Blaye en appoint ({r['ib']})")
    B.ok(not r["possible"] and r["possibleIB"], "jour de télétravail visé seulement pour le télétravail habituel (IB le jeudi), pas pour l'appoint")
    B.ok(all(c.startswith("IRMB-TT") for c in r["ttIA"]), f"IA ne télétravaille que sur l'IRM de Blaye ({sorted(set(r['ttIA']))})")
    B.ok(all(c.startswith("IRMB-TT") or c == "SCAN-TT Jeu AM" for c in r["ttIB"]), f"IB : scanner le jeudi après-midi, sinon IRM de Blaye ({sorted(set(r['ttIB']))})")
    B.ok(r["jeudis"] and all(r["jeudis"]), f"IB garde son jeudi après-midi fixe chaque semaine (télétravail habituel imposé) ({r['jeudis']})")
    irmb = [c for c in r["ttIA"] + r["ttIB"] if c.startswith("IRMB-TT")]
    B.ok(len(irmb) >= 2, f"l'IRM de Blaye leur est confiée quand ils sont libres ({len(irmb)} demi-journées)")
    B.ok(r["mode"] == "entiere" and not r["moities"] and not r["alerteDemi"], f"IRM de Blaye en journée entière obligatoire : jamais en demi-journée ({r['moities'][:4]} {r['alerteDemi'][:2]})")
    B.ok(not r["lundisIA"], f"IA, indisponible le lundi matin, ne prend pas l'IRM de Blaye le lundi après-midi seul ({r['lundisIA']})")
    B.ok(not r["manque"] and not r["alerte"], f"jamais au détriment de la salle ni du scanner interventionnel, même avec l'IRM de Blaye en priorité 1 ({r['manque'][:4]} {r['alerte'][:2]})")
    B.ok(r["autres"] >= 3, f"les autres médecins gardent leur télétravail habituel ({r['autres']} médecins)")
    B.ok(not errs, "aucune erreur JavaScript" + (f" : {errs[:3]}" if errs else ""))
    b.close()
raise SystemExit(0 if B.fin() else 1)
