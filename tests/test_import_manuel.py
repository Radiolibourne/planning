# -*- coding: utf-8 -*-
"""
Import du planning Excel « fait à la main » (un onglet par semaine, lignes = postes, colonnes = lundi matin … vendredi après-midi),
avec des médecins fictifs : cellules fusionnées, « * » = télétravail, Blaye à deux noms, absences « (mat) », astreinte, notes,
« interne » affiché « INT », autres noms longs ignorés, jour férié.
"""
import datetime as dt, json, os
from openpyxl import Workbook
from playwright.sync_api import sync_playwright
from commun import Bilan, DIST, SORTIE, chromium

B = Bilan("Import du planning fait à la main")
wb = Workbook(); wb.remove(wb.active)
LIB = {5: "INTERPRETATION RADIO LIBOURNE URGENCES :", 7: "DEPLACEMENT BLAYE", 9: "DEPLACEMENT STE FOY", 10: "SCANNER : LIBOURNE, BLAYE, STE FOY",
       12: "+", 14: "INTERVENTIONNEL SCANNER", 15: "IRM 1 + RADIO URGENCES", 16: "IRM 2 + RADIO EXTERNES", 19: "SALLE  Interventionnel",
       20: "ECHOGRAPHIE 1", 21: "ECHOGRAPHIE 2", 22: "MAMMOGRAPHIE", 23: "NOTE", 26: "Absence : Rayann", 32: "ASTREINTE"}
def semaine(titre, entete, cases, fusions=()):
    ws = wb.create_sheet(titre)
    ws["A1"] = entete
    for r, t in LIB.items(): ws.cell(r, 1, t)
    for (r, c), v in cases.items(): ws.cell(r, c, v)
    for f in fusions: ws.merge_cells(f)
# colonnes : B = lun M, C = lun AM, D = mar M, … , J = ven M, K = ven AM
semaine("DU 2 NOVEMBRE AU 6 NOVEMBRE", "SEMAINE DU 2 NOVEMBRE 2026 AU 6 NOVEMBRE 2026", {
    (5, 2): "SCAN/IRM (V/S)",                       # ligne d'interprétation : ignorée
    (7, 2): "SA / OA",                              # Blaye fusionné sur la journée : 1er mammo, 2e radio-écho
    (10, 2): "DA/OB*/ INTERNE", (10, 3): "DA/SC", (10, 6): "DB/OC",
    (19, 8): "OA",                                  # salle le jeudi matin -> arthrographies
    (15, 2): "SD", (15, 3): "RAYANN",
    (23, 4): "Réunion de service à 13h30", (23, 8): "ZQX Bureau", (24, 8): "Staff IRM à 13h30",
    (31, 8): "IB(mat)/DA/ SB(off à récup : le 19/11)",
    (32, 2): "IA", (32, 8): "OB", (32, 10): "Rayann",
}, fusions=("B7:C7", "D23:E23", "F10:F11", "H31:I31"))
semaine("DU 9 NOVEMBRE AU 13 NOVEMBRE", "SEMAINE DU 9 NOVEMBRE 2026 AU 13 NOVEMBRE 2026", {
    (10, 2): "DA/OB/SC", (10, 6): "FERIE", (22, 6): "FERIE",
})
f = os.path.join(SORTIE, "planning_fait_main.xlsx")
wb.save(f)
jn = lambda m, d: (dt.date(2026, m, d) - dt.date(1970, 1, 1)).days

with sync_playwright() as p:
    b = chromium(p)
    pg = b.new_context(viewport={"width": 1200, "height": 900}).new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
    # horloge de la page au 30/10/2026 (le planning importé est celui de novembre 2026)
    pg.add_init_script("(() => { const D = Date, delta = new D(2026, 9, 30, 9, 0).getTime() - D.now(); class F extends D { constructor(...a) { a.length ? super(...a) : super(D.now() + delta); } static now() { return D.now() + delta; } } window.Date = F; })();")
    pg.goto("file://" + os.path.join(DIST, "demo.html") + "#admin")
    pg.wait_for_selector("#loginCard:not([hidden])")
    pg.fill("#loginEmail", "a@b.fr"); pg.fill("#loginPw", "x"); pg.click("#loginForm button[type=submit]")
    pg.wait_for_selector("#adminBody:not([hidden])")
    pg.click("#useDefault"); pg.wait_for_function("document.querySelector('#paramInfo').innerText.includes('médecins')")
    pg.set_input_files("#upPlanning", f)
    pg.wait_for_function("document.querySelector('#gMsg').innerText.startsWith('Planning importé')", timeout=10000)
    msg = pg.inner_text("#gMsg")
    B.ok("fait à la main" in msg and "INTERNE" not in msg and "ne sont pas reconnus" in msg, f"import accepté, « interne » repris, noms inconnus signalés ({msg})")
    # noms non reconnus : l'administrateur choisit ceux à garder
    irm = "(() => S.draft.cases[caseKey(%d, 'AM', 'IRM1')] || '')()" % jn(11, 2)
    bt = pg.locator('#impNoms [data-garder="RAYANN"]')
    B.ok(bt.count() == 1 and bt.get_attribute("aria-pressed") == "false" and pg.evaluate(irm) == "", "nom inconnu proposé, pas placé par défaut")
    bt.click()
    B.ok(pg.evaluate(irm) == "RAYANN" and bt.get_attribute("aria-pressed") == "true", f"nom gardé : placé à son poste ({pg.evaluate(irm)})")
    pg.set_input_files("#upPlanning", f); pg.wait_for_function("document.querySelector('#gMsg').innerText.startsWith('Planning importé')", timeout=10000)
    B.ok(pg.evaluate(irm) == "RAYANN" and bt.get_attribute("aria-pressed") == "true", "nom gardé retenu au prochain import")
    pg.screenshot(path=os.path.join(SORTIE, "noms_inconnus.png"))
    bt.click()
    B.ok(pg.evaluate(irm) == "" and pg.evaluate("S.draft.ignores === undefined"), "nom retiré : de nouveau ignoré")
    r = pg.evaluate("""([l, j, me, ve, l2, je2]) => { const d = S.draft, c = (dd, h, k) => d.cases[caseKey(dd, h, k)] || "";
      return { start: d.start, end: d.end, ferie: d.jours.includes(me + 7),
        blm: [c(l, "M", "BL-MAM"), c(l, "AM", "BL-MAM")], blr: [c(l, "M", "BL-RE"), c(l, "AM", "BL-RE")],
        scan: c(l, "M", "SCAN"), tt: c(l, "M", "SCAN-TT"), mer: [c(me, "M", "SCAN"), c(me, "AM", "SCAN")], arth: c(j, "M", "ARTH"), si: c(j, "M", "SI"),
        irm: [c(l, "M", "IRM1"), c(l, "AM", "IRM1")], ib: [(d.statuts.IB || {})[j + "_M"], (d.statuts.IB || {})[j + "_AM"]],
        da: [(d.statuts.DA || {})[j + "_M"], (d.statuts.DA || {})[j + "_AM"]], sb: (d.statuts.SB || {})[j + "_M"],
        notes: d.notes, ordre: notesDuJour(d, j), scan2: c(l2, "M", "SCAN"), ignores: d.ignores }; }""",
        [jn(11, 2), jn(11, 5), jn(11, 4), jn(11, 6), jn(11, 9), jn(11, 12)])
    B.ok(r["start"] == jn(11, 2) and r["end"] == jn(11, 13) and not r["ferie"], "période lue dans les onglets, 11 novembre (férié) exclu")
    B.ok(r["blm"] == ["SA", "SA"] and r["blr"] == ["OA", "OA"], f"Blaye : cellule fusionnée sur la journée, 1er nom en mammo, 2e en radio-écho ({r['blm']} {r['blr']})")
    B.ok(r["scan"] == "DA / INT" and r["tt"] == "OB", f"« * » : télétravail sur le scanner ; « INTERNE » affiché « INT » ({r['scan']} / {r['tt']})")
    # import d'un planning Excel du site : « Interne » / « interne X » → « INT »
    rx = pg.evaluate("""() => { const sh = (cells, mr, mc) => ({ get: (r, c) => (cells[r + "," + c] ?? null), maxRow: mr, maxCol: mc });
      const cf = sh({ "4,1": "SCAN", "4,2": "Scanner", "4,3": "Libourne", "6,1": "Médecin", "7,1": "DA" }, 7, 8);
      const ws = sh({ "6,4": "SCAN", "7,1": 46328, "7,3": "Matin", "7,4": "DA / Interne", "8,1": 46328, "8,3": "Après-midi", "8,4": "interne Paul" }, 8, 4);
      const d = draftFromPlanningXlsx({ "Planning par poste": ws, "Config": cf });
      return [d.cases[caseKey(d.start, "M", "SCAN")], d.cases[caseKey(d.start, "AM", "SCAN")], d.medecins.includes("INT")]; }""")
    r1 = pg.evaluate("""() => { const cells = { "1,1": "SEMAINE DU 1er FEVRIER 2027 AU 5 FEVRIER 2027", "10,1": "SCANNER", "10,2": "DA/ INTERNE" };
      const ws = { get: (r, c) => (cells[r + "," + c] ?? null), maxRow: 10, maxCol: 11 };
      const d = draftFromManuel({ "DU 1er FEVRIER AU 5 FEVRIER": ws }, S.P);
      return [d.start, d.cases[caseKey(d.start, "M", "SCAN")]]; }""")
    B.ok(r1 == [(dt.date(2027, 2, 1) - dt.date(1970, 1, 1)).days, "DA / INT"], f"onglet « DU 1er FEVRIER » reconnu ({r1})")
    B.ok(rx == ["DA / INT", "INT", True], f"import d'un planning Excel du site : « Interne » → « INT » ({rx})")
    B.ok(r["mer"] == ["DB / OC", ""], f"cellule fusionnée sur deux lignes : lue une seule fois ({r['mer']})")
    B.ok(r["arth"] == "OA" and r["si"] == "", "salle du jeudi matin : arthrographies")
    B.ok(r["irm"] == ["SD", ""], "interne ignoré (RAYANN)")
    B.ok(r["ib"] == ["ABS", None] and r["da"] == ["ABS", "ABS"] and r["sb"] == "ABS", f"absences : « (mat) » = le matin seulement, parenthèses ignorées ({r['ib']} {r['da']})")
    n = r["notes"] or {}
    B.ok("Réunion de service à 13h30" in n.get(str(jn(11, 3)), []) and "Astreinte : IA" in n.get(str(jn(11, 2)), []) and "Astreinte : OB" in n.get(str(jn(11, 5)), []) and "Astreinte : Rayann" in n.get(str(jn(11, 6)), [])
         and r["ordre"][:1] == ["Astreinte : OB"] and "Staff IRM à 13h30" in n.get(str(jn(11, 5)), []) and not any("Bureau" in t for t in sum(n.values(), [])),
         "notes et astreintes reprises")
    B.ok(r["scan2"] == "DA / OB / SC" and r["ignores"] is None, "2e semaine lue ; liste des ignorés non enregistrée dans le planning")
    pg.click("#publishBtn"); pg.click("#pubOk"); pg.wait_for_function("document.querySelector('#gMsg').innerText.startsWith('Planning publié')", timeout=10000)
    pg.wait_for_function("S.published && S.published.cases", timeout=10000)
    B.ok(pg.evaluate("S.published.cases[caseKey(%d, 'M', 'SCAN-TT')]" % jn(11, 2)) == "OB", "publication du planning importé")
    # retouche sur ordinateur : glisser DA (scanner) sur SD (IRM 1) = échange ; republication
    pg.click("#editPublished"); pg.wait_for_selector("#draftGrid td[data-k] .dz", timeout=8000)
    src = pg.locator(f'#draftGrid td[data-k="{jn(11, 2)}_M_SCAN"] .dz[data-ini="DA"]')
    dst = pg.locator(f'#draftGrid td[data-k="{jn(11, 2)}_M_IRM1"] .dz[data-ini="SD"]')
    B.ok(src.count() == 1 and dst.count() == 1, "ordinateur : initiales glissables dans la grille")
    src.drag_to(dst)
    g = pg.evaluate("(d) => [S.draft.cases[caseKey(d, 'M', 'SCAN')], S.draft.cases[caseKey(d, 'M', 'IRM1')], S.annuler.length]", jn(11, 2))
    B.ok(g[0] == "SD / INT" and g[1] == "DA" and g[2] == 1, f"glisser un médecin sur un autre : échange ({g})")
    pg.click("#publishBtn"); pg.click("#pubOk"); pg.wait_for_function("S.published && S.published.publication && S.published.publication.modifs.DA", timeout=10000)
    pm = pg.evaluate("[S.published.publication, Object.keys(S.published.modifs || {}).sort()]")
    B.ok(sorted(pm[0]["modifs"]) == ["DA", "SD"] and pm[0]["nouveauxJours"] == 0 and pm[1] == ["DA", "SD"], f"republication : changements par médecin enregistrés ({pm[0]['modifs']})")
    pg.evaluate("S.me = 'DA'; S.monMois = 202611; location.hash = '#mon'"); pg.wait_for_selector("#vMon .tag.modif", timeout=8000)
    B.ok(pg.locator("#vMon .tag.modif").count() == 1, "Mon planning : case modifiée signalée")
    pg.evaluate("location.hash = '#admin'"); pg.wait_for_function("document.querySelector('#jourList').innerText.includes('demi-journée(s) modifiée(s)')", timeout=8000)
    B.ok("Planning publié" in pg.inner_text("#jourList") and "DA, SD" in pg.inner_text("#jourList"), "journal : publication et médecins concernés")
    # 2e publication (semaine suivante) : la première reste en ligne
    wb2 = Workbook(); wb2.remove(wb2.active)
    globals()["wb"] = wb2
    semaine("DU 16 NOVEMBRE AU 20 NOVEMBRE", "SEMAINE DU 16 NOVEMBRE 2026 AU 20 NOVEMBRE 2026", {(10, 2): "OA/OC/SD"})
    f2 = os.path.join(SORTIE, "planning_fait_main_2.xlsx"); wb2.save(f2)
    pg.set_input_files("#upPlanning", f2)
    pg.wait_for_function("document.querySelector('#gMsg').innerText.startsWith('Planning importé')", timeout=10000)
    pg.click("#publishBtn"); pg.click("#pubOk"); pg.wait_for_function("S.published && S.published.jours.includes(%d)" % jn(11, 16), timeout=10000)
    q = pg.evaluate("({ j: S.published.jours, tt: S.published.cases[caseKey(%d, 'M', 'SCAN-TT')], s: S.published.cases[caseKey(%d, 'M', 'SCAN')], t: S.published.titre })" % (jn(11, 2), jn(11, 16)))
    B.ok(jn(11, 2) in q["j"] and jn(11, 16) in q["j"] and q["tt"] == "OB" and q["s"] == "OA / OC / SD" and q["t"].endswith("novembre 2026"),
         f"publier une autre période conserve les semaines déjà publiées ({len(q['j'])} jours, {q['t']})")
    # Mon planning : un mois à la fois
    wb3 = Workbook(); wb3.remove(wb3.active); globals()["wb"] = wb3
    semaine("DU 7 DECEMBRE AU 11 DECEMBRE", "SEMAINE DU 7 DECEMBRE 2026 AU 11 DECEMBRE 2026", {(10, 2): "OA/OC/SD"})
    f3 = os.path.join(SORTIE, "planning_fait_main_3.xlsx"); wb3.save(f3)
    pg.set_input_files("#upPlanning", f3)
    pg.wait_for_function("document.querySelector('#gMsg').innerText.startsWith('Planning importé')", timeout=10000)
    pg.click("#publishBtn"); pg.click("#pubOk"); pg.wait_for_function("S.published && S.published.jours.includes(%d)" % jn(12, 7), timeout=10000)
    pg.evaluate("S.me = 'OA'; location.hash = '#mon'"); pg.wait_for_selector("#monMois", timeout=8000)
    opts = pg.evaluate("[...document.querySelectorAll('#monMois option')].map((o) => o.textContent)")
    mois = pg.evaluate("[...new Set([...document.querySelectorAll('#vMon .day[data-m]')].map((e) => e.dataset.m))]")
    sep = pg.evaluate("[...document.querySelectorAll('#vMon .moissep')].map((e) => e.innerText.toLowerCase())")
    B.ok(opts == ["novembre 2026", "décembre 2026"] and mois == ["202611", "202612"] and sep == ["novembre 2026", "décembre 2026"], f"Mon planning : novembre et décembre à la suite, un intertitre par mois ({opts}, {sep})")
    fe = pg.locator("#vMon .day.ferie")
    B.ok(fe.count() == 1 and "11/11" in fe.inner_text() and "Armistice" in fe.inner_text(), "Mon planning : jour férié affiché (11 novembre)")
    # jour off travaillé : toute la case en jaune
    ot = pg.evaluate("""() => { const me = S.me, d = S.published.jours.find((j) => estMonOff(me, j));
        if (!d) return 'aucun off';
        const code = Object.keys(S.published.postes)[0]; S.published.cases[caseKey(d, 'M', code)] = me; delete (S.published.statuts[me] || {})[d + '_M'];
        renderMon(); const e = document.querySelector('#vMon .day.offtrav');
        return e ? [e.innerText.toLowerCase().includes('jour off travaillé'), getComputedStyle(e).backgroundColor] : 'pas de case jaune'; }""")
    B.ok(isinstance(ot, list) and ot[0] and ot[1] == "rgb(255, 230, 109)", f"Mon planning : jour off travaillé en jaune ({ot})")
    pg.select_option("#monMois", label="décembre 2026"); pg.wait_for_timeout(1500)
    vu = pg.evaluate("""() => { const b = document.querySelector('#vMon .monhead').getBoundingClientRect().bottom;
        const j = [...document.querySelectorAll('#vMon .day[data-m="202612"]')][0].getBoundingClientRect(); return j.top > b - 2 && j.top < innerHeight - 40 ? "202612" : String(j.top); }""")
    B.ok(vu == "202612" and pg.input_value("#monMois") == "202612", f"choisir décembre amène à décembre ({vu})")
    pg.evaluate("window.scrollTo(0, 0)"); pg.wait_for_timeout(1200)
    B.ok(pg.input_value("#monMois") == "202611", f"en remontant, le menu repasse seul à novembre ({pg.input_value('#monMois')})")
    # Général, vue « Semaine » : postes en lignes, jours en colonnes, astreinte en tête
    pg.evaluate("S.genView.mode = 'semaine'; S.genView.week = String(%d); location.hash = '#general'" % jn(11, 2))
    pg.wait_for_selector("#genBody table.sem", timeout=8000)
    sem = pg.evaluate("""() => ({ ths: [...document.querySelectorAll('#genBody table.sem thead th')].map((x) => x.innerText.split('\\n')[0]),
      ast: (document.querySelector('#genBody tr.ast') || {}).innerText || '', tt: document.querySelectorAll('#genBody table.sem i.tt').length })""")
    B.ok(sem["ths"] == ["Poste", "Lun", "Mar", "Mer", "Jeu", "Ven"] and "IA" in sem["ast"] and sem["tt"] > 0, f"Général, vue Semaine ({sem})")
    # archives : un document par mois publié, conservé ; statistiques sur les archives
    pg.wait_for_function("(S.archives || []).length >= 2", timeout=8000)
    arch = pg.evaluate("S.archives.map((a) => a.id).sort()")
    B.ok(arch[:2] == ["2026-11", "2026-12"], f"archives mensuelles créées à la publication ({arch})")
    pg.evaluate("""() => { const a = extraireMois(S.published, '2026-11'); const j = (d) => d - 153;
        const vieux = { ...a, mois: '2026-06', jours: a.jours.map(j), start: j(a.start), end: j(a.end), semaines: a.semaines.map((w) => ({ ...w, lundi: j(w.lundi) })),
          cases: Object.fromEntries(Object.entries(a.cases).map(([k, v]) => { const [d, ...r] = k.split('_'); return [[j(+d), ...r].join('_'), v]; })), statuts: {}, notes: {} };
        return S.store.set(PATHS.archives() + '/2026-06', vieux); }""")
    pg.evaluate("location.hash = '#admin'"); pg.wait_for_function("[...document.querySelectorAll('#statPer option')].some((o) => o.textContent === 'juin 2026')", timeout=8000)
    B.ok(True, "statistiques : un mois ancien (archivé, plus dans le planning publié) reste disponible")
    # sauvegarde complète
    with pg.expect_download() as dl:
        pg.click("#sauvBtn")
    import zipfile, io
    chemin_z = os.path.join(SORTIE, "sauvegarde.zip"); dl.value.save_as(chemin_z)
    z = zipfile.ZipFile(chemin_z); noms = z.namelist()
    from openpyxl import load_workbook as _lw2
    feuilles = _lw2(io.BytesIO(z.read("plannings_par_mois.xlsx"))).sheetnames
    sv = json.loads(z.read("sauvegarde.json"))
    B.ok("sauvegarde.json" in noms and any(n.endswith(".xlsx") and "parametres" in n for n in noms) and feuilles[:3] == ["2026-06", "2026-11", "2026-12"] and len(sv["archives"]) >= 3,
         f"sauvegarde : données, paramètres et plannings par mois ({noms}, {feuilles})")
    B.ok(all(k in sv for k in ("conges", "offtrav", "rcpCfg")), "sauvegarde : réglages de congés, off travaillés et RCP présents")
    pg.wait_for_function("S.sauvegarde && S.sauvegarde.derniere", timeout=8000)
    B.ok("Dernière sauvegarde le" in pg.inner_text("#sauvEtat"), "date de la dernière sauvegarde affichée")
    # off travaillés : détection, compensation dans la semaine, liste modifiable
    ot = pg.evaluate("""() => {
      const p = JSON.parse(JSON.stringify(S.published)), code = p.ordre.find((c) => !c.endsWith('-TT'));
      const ini = Object.keys(S.P.docs).find((i) => p.jours.some((d) => estMonOff(i, d)));
      const d = p.jours.find((j) => estMonOff(ini, j)), sem = p.jours.filter((j) => mondayOf(j) === mondayOf(d));
      const libere = (j) => { for (const k of Object.keys(p.cases)) if (+k.split('_')[0] === j) p.cases[k] = splitInis(p.cases[k]).filter((x) => x !== ini).join('/'); for (const h of ['M', 'AM']) delete (p.statuts[ini] || {})[j + '_' + h]; };
      for (const j of sem) { libere(j); if (j !== d) { p.cases[caseKey(j, 'M', code)] = ini; } }
      p.cases[caseKey(d, 'M', code)] = ini; p.cases[caseKey(d, 'AM', code)] = ini;
      const a = offTravDetectes(p, ini, sem);
      const autre = sem.find((j) => j !== d && !estMonOff(ini, j)); libere(autre);
      const b = offTravDetectes(p, ini, sem);
      return [a.length === 1 && a[0].d === d && a[0].n === 1 && a[0].comp === null, b.length === 1 && b[0].comp === autre, ini]; }""")
    B.ok(ot[0] and ot[1], f"off travaillé détecté ; compensé si une autre journée de la semaine est libérée ({ot})")
    pg.evaluate("location.hash = '#admin'"); pg.wait_for_selector("#statCard:not([hidden]) #otAjout", state="attached", timeout=8000)
    pg.evaluate("document.getElementById('otDetails').open = true")
    n0 = float(pg.inner_text("#otN").replace(",", "."))
    pg.select_option("#otIni", "DA"); pg.fill("#otDate", "2026-11-04"); pg.select_option("#otVal", "0.5"); pg.fill("#otNote", "échange de off"); pg.click("#otAjout")
    pg.wait_for_function("(n) => parseFloat(document.querySelector('#otN').innerText.replace(',', '.')) === n + 0.5", arg=n0, timeout=8000)
    B.ok("échange de off" in pg.inner_text("#otListe") and pg.locator("#statTable td.otc").count() >= 1, "off travaillé ajouté à la main, compté dans le tableau")
    pg.click("#otListe [data-ot-suppr]"); pg.wait_for_function("(n) => parseFloat(document.querySelector('#otN').innerText.replace(',', '.')) === n", arg=n0, timeout=8000)
    B.ok("échange de off" not in pg.inner_text("#otListe") and pg.evaluate("S.offtrav.ajouts.length === 0"), "ajout supprimé")
    # statistiques et export par période
    pg.evaluate("location.hash = '#admin'"); pg.wait_for_selector("#statCard:not([hidden]) #statPer option", state="attached", timeout=8000)
    pg.select_option("#statPer", label="décembre 2026"); pg.wait_for_function("document.querySelector('#statSub').innerText.startsWith('Du 07/12/2026 au 11/12/2026')", timeout=5000)
    tout = pg.evaluate("S.published.jours.length")
    B.ok("(5 jours ouvrés)" in pg.inner_text("#statSub") and pg.input_value("#statDu") == "2026-12-07", f"statistiques : un mois choisi ({pg.inner_text('#statSub')[:60]})")
    pg.fill("#statDu", "2026-11-03"); pg.fill("#statAu", "2026-11-05"); pg.dispatch_event("#statAu", "change")
    pg.wait_for_function("document.querySelector('#statSub').innerText.includes('(3 jours ouvrés)')", timeout=5000)
    B.ok(pg.input_value("#statPer") == "perso", "statistiques : dates choisies")
    with pg.expect_download() as dl:
        pg.click("#statXlsx")
    B.ok(dl.value.suggested_filename == "statistiques_2026-11-03_au_2026-11-05.xlsx", f"export Excel de la période ({dl.value.suggested_filename})")
    from openpyxl import load_workbook as _lw
    chemin = os.path.join(SORTIE, "periode.xlsx"); dl.value.save_as(chemin)
    wbp = _lw(chemin); ws = wbp["Statistiques"]
    B.ok(wbp.sheetnames == ["Statistiques", "Couverture", "Contrôles"] and "Du 03/11/2026 au 05/11/2026" in str(ws["A2"].value) and ws["A4"].value == "Médecin",
         f"Excel des statistiques seules, pour la période ({wbp.sheetnames})")
    noms = [ws.cell(r, 1).value for r in range(5, ws.max_row + 1)]
    B.ok("DA" in noms and noms[-1] == "Total", f"une ligne par médecin et un total ({noms})")
    v = pg.evaluate("""() => { const a = { ...S.published, jours: [100, 101], start: 100, end: 101, cases: { '100_M_SCAN': 'DA' }, statuts: {}, semaines: [{ lundi: mondayOf(100), type: 'A' }] };
        const n = fusionnerPublies(a, S.published, todayDay()); return n.jours.includes(100); }""")
    B.ok(v is False, "jours publiés très anciens retirés")
    B.ok(not errs, "aucune erreur JavaScript" + (f" : {errs[:3]}" if errs else ""))
    b.close()
raise SystemExit(0 if B.fin() else 1)
