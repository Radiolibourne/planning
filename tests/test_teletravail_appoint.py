# -*- coding: utf-8 -*-
"""
Télétravail « en appoint » (médecins fictifs) : deux référents de l'interventionnel (IA, IB) peuvent faire l'IRM
de Blaye à distance, et seulement elle (« Oui ; IRMB ; si couvert » dans la colonne Télétravail), sans jamais
découvrir la salle ni le scanner interventionnel (leurs postes « Préféré ») ; pas de jour de télétravail visé
pour eux ; les autres médecins gardent leur télétravail habituel.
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
for k in ("Lun M", "Mer M", "Ven M"): po.cell(r, hp.index(k) + 1, "X")
po.cell(r, hp.index("Télétravail possible") + 1, "Toujours")
me = wb["Médecins"]
hm = [me.cell(4, c).value for c in range(1, me.max_column + 1)]
col = me.max_column + 1
me.cell(4, col, "IRMB")
for rr in range(5, me.max_row + 1):
    ini = me.cell(rr, 1).value
    if ini in ("IA", "IB"):
        me.cell(rr, col, "Oui")
        for k in ("SCAN", "ARTH", "IRM1", "IRM2", "ECH1", "ECH2", "MAM", "SF-RE", "BL-MAM", "BL-RE"): me.cell(rr, hm.index(k) + 1).value = None   # libres hors interventionnel
        me.cell(rr, hm.index("SI") + 1, "Préféré"); me.cell(rr, hm.index("SCI") + 1, "Préféré")
        me.cell(rr, hm.index("Télétravail") + 1, "Oui ; IRMB ; si couvert")
buf = io.BytesIO(); wb.save(buf); b64 = base64.b64encode(buf.getvalue()).decode()

JS = r"""
async (b64) => {
  const P = readParams(await readXlsx(Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)).buffer));
  const pr = buildProblem(P);
  const R = await solve(pr, 6);
  const items = checks(pr, R);
  const at = (s, code) => R.assign.get(s + "|" + pr.pIdx[code]) || [];
  const ttDe = {}, manque = [];
  pr.slots.forEach((sl, s) => pr.postes.forEach((code, p) => {
    if (!pr.pTT[p]) return;
    for (const ini of R.assign.get(s + "|" + p) || []) (ttDe[ini] = ttDe[ini] || []).push(code);
  }));
  // jours de télétravail d'IA / IB : salle et scanner interventionnel tenus comme prévu ?
  pr.days.forEach((d, di) => {
    for (const ini of ["IA", "IB"]) {
      const tt = pr.slotsOfDay[di].some((s) => pr.postes.some((code, p) => pr.pTT[p] && (R.assign.get(s + "|" + p) || []).includes(ini)));
      if (!tt) continue;
      for (const s of pr.slotsOfDay[di]) for (const code of ["SI", "SCI"]) {
        const p = pr.pIdx[code];
        if (pr.open[s][p] && at(s, code).length < pr.po[p].need) manque.push([ini, fmtDay(d, false), code]);
      }
    }
  });
  return { ia: { postes: [...(P.docs.IA.ttPostes || [])], libre: P.docs.IA.ttLibre, scanTT: !!P.docs.IA.comp["SCAN-TT"], irmbTT: !!P.docs.IA.comp["IRMB-TT"] },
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
    B.ok(r["ia"] == {"postes": ["IRMB"], "libre": True, "scanTT": False, "irmbTT": True} and r["da"] == {"libre": False, "postes": None},
         f"colonne Télétravail « Oui ; IRMB ; si couvert » lue : seulement l'IRM de Blaye, en appoint ({r['ia']})")
    B.ok(not r["possible"], "pas de jour de télétravail visé chaque semaine pour un télétravail en appoint")
    tt = r["ttIA"] + r["ttIB"]
    B.ok(all(c == "IRMB-TT" for c in tt), f"IA et IB ne télétravaillent que sur l'IRM de Blaye ({sorted(set(tt))})")
    B.ok(len(tt) >= 1, f"l'IRM de Blaye leur est confiée quand ils sont libres ({len(tt)} demi-journées)")
    B.ok(not r["manque"] and not r["alerte"], f"jamais au détriment de la salle ni du scanner interventionnel, même avec l'IRM de Blaye en priorité 1 ({r['manque'][:4]} {r['alerte'][:2]})")
    B.ok(r["autres"] >= 3, f"les autres médecins gardent leur télétravail habituel ({r['autres']} médecins)")
    B.ok(not errs, "aucune erreur JavaScript" + (f" : {errs[:3]}" if errs else ""))
    b.close()
raise SystemExit(0 if B.fin() else 1)
