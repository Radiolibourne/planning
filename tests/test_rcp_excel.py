# -*- coding: utf-8 -*-
"""
RCP : import de la fiche du service en fichier Excel (médecins et noms fictifs). Le classeur imite la vraie fiche :
titre « RCP DECEMBRE 2026 », case « RCP LUNDI » fusionnée au-dessus des services, case « SERVICE », horaires,
dates fusionnées sur deux lignes (date Excel, ou texte à l'américaine « 12/21/2026 »), « Mr NOM Prénom » puis
« Poste 1234 » sur la ligne suivante, initiales, ligne vide en fin de tableau, phrase en bas de page ;
un 2e onglet sans titre (mois pris du nom du fichier), un 3e onglet sans fiche (ignoré).
"""
import base64, datetime as dt, io, os
from openpyxl import Workbook
from playwright.sync_api import sync_playwright
from commun import Bilan, DIST, SORTIE, chromium

B = Bilan("RCP en Excel")

wb = Workbook()
ws = wb.active; ws.title = "RCP LUNDI 3C"
ws["A1"] = "Fait le 26 novembre 2026"
ws["B3"] = "RCP DECEMBRE 2026"; ws.merge_cells("B3:F3")
ws["B6"] = "RCP LUNDI"; ws.merge_cells("B6:F6")
for c, v in zip("ABCDEF", ["SERVICE", "PNEUMO", "ORL", "GYNECO", "URO", "DIGESTIF"]): ws[f"{c}7"] = v
ws["A8"] = "HEURE\nDATE"
for c, v in zip("BCDEF", ["16H - 17H", "13H - 14H", "17H - 20H", "17H - 20H\n1er lundi\n16H - 17H\n3ème lundi", "17H - 20H"]): ws[f"{c}8"] = v
for r, d in [(9, dt.datetime(2026, 12, 7)), (11, dt.datetime(2026, 12, 14)), (13, "12/21/2026"), (15, dt.datetime(2026, 12, 28)), (17, None)]:
    ws.cell(r, 1).value = d; ws.merge_cells(start_row=r, start_column=1, end_row=r + 1, end_column=1)
cases = {"B9": "Mr ALPHA\nPaul", "B10": "Poste 5101", "C9": "Mr BETA Karl", "C10": "Poste 5103", "E9": "Mr ALPHA Paul", "E10": "Poste 5101",
         "B11": "Mr ALPHA Paul", "B12": "Poste 5101", "D11": "Mme DE GAMMA Anne", "D12": "Poste 5104", "F11": "Mr ALPHA Paul", "F12": "Poste 5101",
         "E13": "DA/OA", "B15": "SB", "F15": "Mr EPSILON Jean", "F16": "Psote 5105"}
for k, v in cases.items(): ws[k] = v
ws["B13"] = "Mr DELTA Luc\nPoste 5102"; ws.merge_cells("B13:B14")
ws["A20"] = "Si vous n'arrivez pas à joindre le radiologue merci de bien vouloir appeler au 5100"
w2 = wb.create_sheet("RCP JEUDI")
w2["B5"] = "SERVICE"; w2["C5"] = "SENO"; w2["D5"] = "NEURO-\nVASCULAIRE"
w2["C6"] = "8H30"; w2["D6"] = "13H - 14H"
w2["B7"] = "03/12/2026"; w2["C7"] = "SA/SB"; w2["D7"] = "IA"
w2["B8"] = "10/12/2026"; w2["C8"] = "SAISB"
w2["B9"] = "17/12/2026"; w2["D9"] = "Mr ZETA Paul"
w3 = wb.create_sheet("Notes"); w3["A1"] = "Rien à lire ici"
CHEMIN = os.path.join(SORTIE, "TABLEAU RCP DECEMBRE.xlsx")
wb.save(CHEMIN)
b64 = base64.b64encode(open(CHEMIN, "rb").read()).decode()

with sync_playwright() as p:
    b = chromium(p)
    pg = b.new_context(viewport={"width": 390, "height": 844}).new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
    pg.add_init_script("(() => { const D = Date, delta = new D(2026, 10, 30, 9, 0).getTime() - D.now(); class F extends D { constructor(...a) { a.length ? super(...a) : super(D.now() + delta); } static now() { return D.now() + delta; } } window.Date = F; })();")
    pg.goto("file://" + os.path.join(DIST, "demo.html") + "#admin")
    pg.wait_for_function("typeof lireRcpClasseur === 'function'")

    # --- lecture du classeur, case par case
    r = pg.evaluate("""async (b64) => {
      const sheets = await readXlsx(Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)).buffer);
      const lots = lireRcpClasseur(sheets, { DA: "", OA: "", SA: "", SB: "", IA: "", OB: "Anne de Gamma" }, { ALPHA: "DA" }, "TABLEAU RCP DECEMBRE.xlsx");
      return lots.map((l) => ({ onglet: l.onglet, mois: l.mois, an: l.an, cols: l.colonnes.map((c) => c.service + " | " + c.horaire),
        items: l.items.map((i) => [i.jour, l.colonnes[i.col].service, i.ini.join("/"), i.inconnus.join(",")]), inconnus: l.inconnus, avert: l.avert }));
    }""", b64)
    B.ok([l["onglet"] for l in r] == ["RCP LUNDI 3C", "RCP JEUDI"], f"onglets lus : les deux fiches, l'onglet sans fiche ignoré ({[l['onglet'] for l in r]})")
    L, J = r[0], r[1]
    B.ok((L["mois"], L["an"], J["mois"], J["an"]) == (12, 2026, 12, 2026), "mois : titre de la fiche ; onglet sans titre : nom du fichier et année des dates")
    B.ok(L["cols"] == ["PNEUMO | 16h-17h", "ORL | 13h-14h", "GYNECO | 17h-20h", "URO | 17h-20h 1er lundi 16h-17h 3ème lundi", "DIGESTIF | 17h-20h"],
         f"colonnes et horaires (case « RCP LUNDI » fusionnée au-dessus ignorée) ({L['cols']})")
    att = [[7, "PNEUMO", "DA", ""], [7, "ORL", "", "BETA"], [7, "URO", "DA", ""],
           [14, "PNEUMO", "DA", ""], [14, "GYNECO", "OB", ""], [14, "DIGESTIF", "DA", ""],
           [21, "PNEUMO", "", "DELTA"], [21, "URO", "DA/OA", ""],
           [28, "PNEUMO", "SB", ""], [28, "DIGESTIF", "", "EPSILON"]]
    B.ok(sorted(L["items"]) == sorted(att), f"cases : dates fusionnées, date en texte « 12/21/2026 » (21 décembre), « Poste » sur la ligne suivante, initiales ({L['items']})")
    B.ok(sorted(L["inconnus"]) == ["BETA", "DELTA", "EPSILON"] and not L["avert"], f"noms à associer ; « Mme DE GAMMA » reconnue par la fiche médecin ({L['inconnus']}, {L['avert']})")
    B.ok(J["cols"] == ["SENO | 8h30", "NEURO-VASCULAIRE | 13h-14h"] and sorted(J["items"]) == sorted([[3, "SENO", "SA/SB", ""], [3, "NEURO-VASCULAIRE", "IA", ""], [10, "SENO", "SA/SB", ""], [17, "NEURO-VASCULAIRE", "", "ZETA"]]),
         f"2e onglet : dates jour/mois, en-tête sur deux lignes, initiales collées « SAISB » ({J['cols']} {J['items']})")

    # --- jour/mois ou mois/jour d'après le mois de la fiche ; photo : numéros de ligne d'Excel à gauche des dates
    jd = pg.evaluate("""() => [jourDate("12/7/2026", 12), jourDate("07/12/2026", 12), jourDate("12/12/2026", 12), jourDate("1/12/2027", 1),
                              jourDate("02/11/2026", 11), jourDate("0t/70/2026", 11), jourDate("16/11/2026", 11)]""")
    B.ok(jd == [7, 7, 12, 12, 2, 1, 16], f"dates jour/mois et mois/jour départagées par le mois de la fiche ({jd})")
    ph = pg.evaluate("""() => {
      const m = (x, y, t) => ({ x, y, s: 10, t });
      const mots = [m(170, 780, "RCP"), m(205, 780, "DECEMBRE"), m(290, 780, "2026"), m(40, 700, "SERVICE"), m(110, 700, "PNEUMO"), m(220, 700, "URO"),
        m(110, 670, "16H-17H"), m(220, 670, "17H-20H"), m(40, 650, "DATE"),
        m(18, 620, "9"), m(36, 620, "12/7/2026"), m(105, 630, "Mr"), m(120, 630, "ALPHA"), m(115, 615, "Paul"), m(220, 620, "DA/OA"),
        m(18, 560, "11"), m(36, 560, "12/14/2026"), m(220, 560, "SB"),
        m(18, 500, "13"), m(36, 500, "12/21/2026"), m(105, 505, "DA")];
      const r = lireRcp(mots, { DA: "", OA: "", SB: "" }, { ALPHA: "DA" });
      return r.items.map((i) => [i.jour, r.colonnes[i.col].service, i.ini.join("/")]); }""")
    B.ok(sorted(ph) == sorted([[7, "PNEUMO", "DA"], [7, "URO", "DA/OA"], [14, "URO", "SB"], [21, "PNEUMO", "DA"]]),
         f"photo ou capture d'écran d'Excel : dates « 12/7/2026 » et numéros de ligne à gauche ({ph})")

    # --- dans la page : import du fichier, aperçu, association d'un nom, enregistrement
    pg.wait_for_selector("#loginCard:not([hidden])")
    pg.fill("#loginEmail", "a@b.fr"); pg.fill("#loginPw", "x"); pg.click("#loginForm button[type=submit]")
    pg.wait_for_selector("#adminBody:not([hidden])")
    pg.click("#useDefault"); pg.wait_for_function("document.querySelector('#paramInfo').innerText.includes('médecins')")
    B.ok(".xlsx" in pg.get_attribute("#upRcp", "accept") and "Excel" in pg.inner_text("#rcpImport"), "import : PDF, Excel ou photos")
    pg.set_input_files("#upRcp", CHEMIN)
    pg.wait_for_selector("#rcpSave", timeout=10000)
    t = pg.inner_text("#rcpApercu")
    B.ok("14 RCP lues" in t and "Lu depuis une photo" not in t and "ALPHA ?" in t, f"aperçu : 14 RCP des deux onglets, noms à associer ({t[:120]!r})")
    B.ok(pg.evaluate("RCP_ATTENTE.lots.map((l) => l.nom)") == ["TABLEAU RCP DECEMBRE.xlsx (RCP LUNDI 3C)", "TABLEAU RCP DECEMBRE.xlsx (RCP JEUDI)"], "chaque fiche nommée d'après son onglet")
    for nom, ini in [("ALPHA", "DA"), ("BETA", "OC"), ("DELTA", "IB"), ("EPSILON", "OA"), ("ZETA", "IA")]:
        pg.select_option(f'[data-rcp-alias="{nom}"]', ini)
    pg.click("#rcpSave"); pg.wait_for_function("S.rcp && S.rcp.items && S.rcp.items.length === 14", timeout=8000)
    rc = pg.evaluate("S.rcp.items.map((x) => [ymd(x.d).d, x.service, x.ini.join('/')])")
    B.ok([7, "ORL", "OC"] in rc and [21, "URO", "DA/OA"] in rc and [3, "NEURO-VASCULAIRE", "IA"] in rc and [28, "DIGESTIF", "OA"] in rc,
         f"RCP enregistrées depuis le fichier Excel ({rc[:6]}…)")
    B.ok(pg.evaluate("S.rcp.alias.ALPHA === 'DA' && S.rcp.alias.ZETA === 'IA'"), "noms associés retenus pour les prochains imports")
    B.ok(not errs, "aucune erreur JavaScript" + (f" : {errs[:3]}" if errs else ""))
    b.close()
raise SystemExit(0 if B.fin() else 1)
