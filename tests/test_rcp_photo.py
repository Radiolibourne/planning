# -*- coding: utf-8 -*-
"""
RCP : import d'une fiche en photo (médecins fictifs). La reconnaissance de texte (Tesseract.js, chargée à la demande
depuis jsDelivr) est remplacée par une doublure : aucun accès réseau. On vérifie :
- la préparation de l'image (seuil local, traits du tableau effacés, inclinaison, sens de la photo, taille des lettres) ;
- la conversion des mots reconnus vers le repère des fiches PDF (photo penchée de 2°), puis la lecture du tableau ;
- l'enchaînement dans la page : module chargé à la première photo, photo couchée remise droite, aperçu, enregistrement ;
- le message si le module ne peut pas être téléchargé.
"""
import base64, math, os
from playwright.sync_api import sync_playwright
from commun import Bilan, DIST, SORTIE, chromium

B = Bilan("RCP en photo")
LIB = "https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js"

# Fiche de novembre 2026 (mêmes mots que la fiche PDF de test_rcp.py, en clair) : x, y (repère PDF, points), taille, texte
MOTS = [(54, 777, 9.5, "Fait le 18 octobre 2026"), (221, 738, 14.5, "RCP"), (256, 738, 15.5, "NOVEMBRE"), (339, 737, 17.5, "2026"),
        (62, 621, 8, "SERVICE"), (150, 620, 10, "PNEUMO"), (280, 619, 9.5, "sENO"), (420, 618, 9.5, "URO"),
        (148, 563, 10, "16H-17H"), (262, 562, 10, "LUNDI 13H-14H"),
        (400, 576, 11, "17H-20H"), (395, 561, 10.5, "1er lundi 16H-17H"), (396, 545, 10, "3ème lundi"),
        (52, 540, 8.5, "DATE"),
        (55, 500, 10, "02/11/2026"), (140, 515, 10, "Mme ALPHA"), (150, 503, 10, "Anne"), (145, 488, 10, "Poste 1234"), (275, 500, 10, "DAJOA"),
        (412, 515, 10, "Mr BETA Paul"), (418, 488, 10, "Poste 5101"),
        (55, 440, 10, "16/11/2026"), (412, 455, 10, "Mr BETA Paul"), (418, 430, 10, "Poste 5101"),
        (55, 380, 10, "23/11/2026"), (275, 380, 10, "SB/OB"),
        (120, 300, 11, "Si vous n'arrivez pas à joindre le radiologue merci de bien vouloir appeler au 5100")]


def ocr_simule(angle_deg=2.0, echelle=3.2):
    """Résultat de Tesseract.js (data.blocks) pour la fiche photographiée penchée : pixels, y vers le bas."""
    a = math.radians(angle_deg)
    def pt(x, y):   # repère PDF → image, puis rotation
        X, Y = x * echelle, (842 - y) * echelle
        return X * math.cos(a) - Y * math.sin(a) + 200, X * math.sin(a) + Y * math.cos(a) + 150
    lignes = []
    for x, y, s, t in MOTS:
        mots, cx = [], x
        for m in t.split(" "):
            larg = 0.55 * s * len(m)
            (x0, yb0), (x1, yb1) = pt(cx, y), pt(cx + larg, y)
            haut = 0.72 * s * echelle
            mots.append({"text": m, "confidence": 91, "baseline": {"x0": x0, "y0": yb0, "x1": x1, "y1": yb1, "has_baseline": True},
                         "bbox": {"x0": min(x0, x1), "y0": min(yb0, yb1) - haut, "x1": max(x0, x1), "y1": max(yb0, yb1)}})
            cx += larg + 0.3 * s
        lignes.append({"baseline": {"x0": mots[0]["baseline"]["x0"], "y0": mots[0]["baseline"]["y0"], "x1": mots[-1]["baseline"]["x1"], "y1": mots[-1]["baseline"]["y1"]}, "words": mots})
    # restes de traits et taches : ignorés
    lignes.append({"baseline": None, "words": [{"text": "|", "confidence": 90, "bbox": {"x0": 600, "y0": 900, "x1": 606, "y1": 1300}},
                                               {"text": "ee", "confidence": 4, "bbox": {"x0": 900, "y0": 2500, "x1": 960, "y1": 2506}}]})
    return {"blocks": [{"paragraphs": [{"lines": lignes}]}]}


DOUBLURE = """
window.__OCR_APPELS = window.__OCR_APPELS || [];
window.Tesseract = { createWorker: async (lang, oem, opt) => {
  window.__OCR_APPELS.push(["createWorker", lang, opt.workerPath, opt.corePath, opt.langPath]);
  return {
    setParameters: async (p) => { window.__OCR_APPELS.push(["param", p.tessedit_pageseg_mode]); },
    recognize: async (img) => {
      window.__OCR_APPELS.push(["recognize", img.width, img.height]);
      if (opt.logger) opt.logger({ status: "recognizing text", progress: 0.5 });
      // la fiche n'est « lisible » que debout (plus haute que large), comme une vraie reconnaissance
      return { data: img.height > img.width ? window.__OCR_DONNEES : { blocks: [] } };
    },
    terminate: async () => { window.__OCR_APPELS.push(["terminate"]); },
  };
} };
"""

with sync_playwright() as p:
    b = chromium(p)
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    demandes, lib_ok = [], {"v": True}
    def reseau(route):
        demandes.append(route.request.url)
        if route.request.url == LIB and lib_ok["v"]:
            return route.fulfill(body=DOUBLURE, headers={"Content-Type": "application/javascript", "Access-Control-Allow-Origin": "*"})
        return route.abort()
    ctx.route("https://cdn.jsdelivr.net/**", reseau)
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())

    # --- photo de la fiche : rendue par le navigateur (texte, tableau), puis photographiée couchée
    pg.set_content("""<html><body style="margin:40px;font-family:Arial;background:#fff"><p style="font-size:14px">Fait le 18 octobre 2026</p>
      <h1 style="text-align:center;font-size:24px">RCP NOVEMBRE 2026</h1>
      <table style="border-collapse:collapse;width:100%;font-size:16px">""" + "".join(
        "<tr>" + "".join(f'<td style="border:2px solid #000;padding:14px;text-align:center">{c}</td>' for c in r) + "</tr>"
        for r in [["SERVICE", "PNEUMO", "SENO", "URO"], ["", "16H-17H", "LUNDI 13H-14H", "17H-20H"], ["DATE", "", "", ""],
                  ["02/11/2026", "Mme ALPHA Anne", "DA/OA", "Mr BETA Paul"], ["16/11/2026", "", "", "Mr BETA Paul"], ["23/11/2026", "", "SB/OB", ""]]) +
      """</table><p style="font-size:15px;margin-top:30px">Si vous n'arrivez pas à joindre le radiologue merci de bien vouloir appeler au 5100</p></body></html>""")
    pg.set_viewport_size({"width": 800, "height": 1130})
    png = base64.b64encode(pg.screenshot()).decode()
    DEBOUT, COUCHEE = os.path.join(SORTIE, "rcp_photo.jpg"), os.path.join(SORTIE, "rcp_photo_couchee.jpg")
    # photo debout et photo couchée (quart de tour), en JPEG, dessinées par le navigateur
    for chemin, quart in ((DEBOUT, 0), (COUCHEE, 1)):
        url = pg.evaluate("""async ([png, quart]) => {
          const img = new Image(); img.src = "data:image/png;base64," + png; await img.decode();
          const c = document.createElement("canvas"); c.width = quart ? img.height : img.width; c.height = quart ? img.width : img.height;
          const g = c.getContext("2d"); g.translate(c.width / 2, c.height / 2); g.rotate(-quart * Math.PI / 2); g.drawImage(img, -img.width / 2, -img.height / 2);
          return c.toDataURL("image/jpeg", 0.85); }""", [png, quart])
        with open(chemin, "wb") as fh:
            fh.write(base64.b64decode(url.split(",", 1)[1]))
    pg.set_viewport_size({"width": 390, "height": 844})

    pg.add_init_script("(() => { const D = Date, delta = new D(2026, 9, 30, 9, 0).getTime() - D.now(); class F extends D { constructor(...a) { a.length ? super(...a) : super(D.now() + delta); } static now() { return D.now() + delta; } } window.Date = F; })();")
    pg.goto("file://" + os.path.join(DIST, "demo.html") + "#admin")
    pg.wait_for_selector("#loginCard:not([hidden])")
    pg.fill("#loginEmail", "a@b.fr"); pg.fill("#loginPw", "x"); pg.click("#loginForm button[type=submit]")
    pg.wait_for_selector("#adminBody:not([hidden])")
    pg.click("#useDefault"); pg.wait_for_function("document.querySelector('#paramInfo').innerText.includes('médecins')")
    B.ok(not any(u == LIB for u in demandes) and not pg.evaluate("!!window.Tesseract"), "module de lecture des photos non chargé tant qu'aucune photo n'est importée")
    B.ok("image/*" in pg.get_attribute("#upRcp", "accept") and "photos" in pg.inner_text("#rcpImport"), "import : PDF ou photos")

    # --- fonctions de préparation de l'image
    u = pg.evaluate("""() => {
      const w = 400, h = 300, b = new Uint8Array(w * h);
      for (let x = 10; x < 390; x++) { b[100 * w + x] = 1; b[101 * w + x] = 1; }          // trait horizontal du tableau
      for (let y = 20; y < 280; y++) b[y * w + 200] = 1;                                   // trait vertical
      for (let y = 150; y < 162; y++) for (let x = 50; x < 58; x++) b[y * w + x] = 1;      // une lettre
      const e = effacerTraits(b, w, h);
      // lignes de texte penchées de 3° : taches de 10 pixels de haut
      const t = new Uint8Array(w * h), a = 3 * Math.PI / 180;
      for (let l = 0; l < 6; l++) for (let k = 0; k < 30; k++) {
        const x0 = 30 + k * 11, y0 = 40 + l * 40 + Math.round(x0 * Math.tan(a));
        for (let y = y0; y < y0 + 10; y++) for (let x = x0; x < x0 + 6; x++) if (y < h) t[y * w + x] = 1;
      }
      const inc = inclinaison(t, w, h);
      const tr = new Uint8Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (x < h && y < w) tr[y * w + x] = t[x * w + y];
      // éclairage inégal : fond de 230 à 90, texte 40 points plus sombre
      const g = new Uint8Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) g[y * w + x] = 230 - Math.round(140 * x / w) - (t[y * w + x] ? 40 : 0);
      const s = seuilLocal(g, w, h, 41);
      let vrai = 0, faux = 0; for (let i = 0; i < w * h; i++) { if (s[i] && t[i]) vrai++; if (s[i] && !t[i]) faux++; }
      let encre = 0; for (const v of t) encre += v;
      return { trait: e[100 * w + 300] + e[101 * w + 300] + e[150 * w + 200], lettre: e[155 * w + 53], angle: inc.angle * 180 / Math.PI, debout: inc.debout,
               couche: inclinaison(tr, w, h).debout, haut: hauteurLettres(t, w, h), vrai: vrai / encre, faux: faux / (w * h - encre),
               ocr: motsDepuisOcr([]).length, gris: Array.from(grisDe(new Uint8ClampedArray([255, 0, 0, 255, 255, 255, 255, 255]), 2)) };
    }""")
    B.ok(u["trait"] == 0 and u["lettre"] == 1, f"traits du tableau effacés, lettres gardées ({u['trait']}, {u['lettre']})")
    B.ok(abs(u["angle"] - 3) < 0.6 and u["debout"] and not u["couche"], f"inclinaison des lignes de texte (3° → {u['angle']:.2f}°) et fiche couchée reconnue")
    B.ok(u["haut"] == 10, f"hauteur des lettres ({u['haut']} pixels)")
    B.ok(u["vrai"] > 0.95 and u["faux"] < 0.01, f"seuil local malgré un éclairage inégal ({u['vrai']:.2f} de l'encre, {u['faux']:.3f} de fond pris pour de l'encre)")
    B.ok(u["ocr"] == 0 and u["gris"] == [76, 255], "cas limites : aucun mot, niveaux de gris")

    # --- mots reconnus (photo penchée de 2°) ramenés au repère des fiches, puis lus comme un PDF
    pg.evaluate("(d) => { window.__OCR_DONNEES = d; }", ocr_simule())
    lu = pg.evaluate("""() => {
      const mots = motsDepuisOcr(ocrLignes(window.__OCR_DONNEES));
      const r = lireRcp(mots, { DA: '', DB: '', IA: '', IB: '', OA: '', OB: '', SB: '' }, {});
      const y = (t) => mots.find((m) => m.t === t).y;
      return { n: mots.length, aligne: Math.abs(y('PNEUMO') - y('URO')), seno: mots.some((m) => m.t === 'SENO'), cols: r.colonnes.map((c) => c.service + ' ' + c.horaire),
               items: r.items.map((i) => [i.jour, r.colonnes[i.col].service, i.ini.join('/') || i.inconnus.join(',')]) };
    }""")
    B.ok(lu["aligne"] < 3 and lu["seno"], f"photo redressée : les mots d'une même ligne sont à la même hauteur ({lu['aligne']:.1f} points) ; « sENO » → SENO")
    it = {(i[0], i[1]): i[2] for i in lu["items"]}
    B.ok(lu["cols"][:2] == ["PNEUMO 16h-17h", "SENO LUNDI 13h-14h"] and it == {(2, "PNEUMO"): "ALPHA", (2, "SENO"): "DA/OA", (2, "URO"): "BETA", (16, "URO"): "BETA", (23, "SENO"): "SB/OB"},
         f"fiche lue depuis la photo : colonnes, dates, initiales (« DAJOA » → DA/OA), noms ({lu['items']})")
    sans = pg.evaluate("""() => { const mots = motsDepuisOcr(ocrLignes(window.__OCR_DONNEES)).filter((m) => m.t !== 'SERVICE');
      const r = lireRcp(mots, { DA: '', OA: '', SB: '' }, {}); return r.items.map((i) => [i.jour, r.colonnes[i.col].service, i.ini.join('/') || i.inconnus.join(',')]); }""")
    B.ok(sorted(map(tuple, sans)) == sorted({(2, "PNEUMO", "ALPHA"), (2, "SENO", "DA/OA"), (2, "URO", "BETA"), (16, "URO", "BETA"), (23, "SENO", "SB/OB")}),
         f"case « SERVICE » non lue sur la photo : tableau retrouvé par la colonne des dates ({sans})")

    # --- dans la page : photo couchée, remise droite, module chargé à la demande
    pg.set_input_files("#upRcp", COUCHEE)
    pg.wait_for_selector("#rcpSave", timeout=20000)
    ap = pg.evaluate("""() => ({ lots: RCP_ATTENTE.lots.map((l) => ({ photo: l.photo, nom: l.nom, n: l.items.length, mois: l.mois, an: l.an })), appels: window.__OCR_APPELS })""")
    rec = [a for a in ap["appels"] if a[0] == "recognize"]
    cw = next(a for a in ap["appels"] if a[0] == "createWorker")
    B.ok(ap["lots"] == [{"photo": True, "nom": "rcp_photo_couchee.jpg", "n": 5, "mois": 11, "an": 2026}], f"photo importée : 5 RCP de novembre 2026 ({ap['lots']})")
    B.ok(len(rec) == 1 and rec[0][2] > rec[0][1], f"photo couchée remise droite avant la lecture, en un seul essai ({rec})")
    B.ok(cw[1] == "fra" and all(x.startswith("https://cdn.jsdelivr.net/npm/") and "@" in x for x in cw[2:]) and ["param", "11"] in ap["appels"] and ap["appels"][-1] == ["terminate"],
         f"module de lecture : versions fixées sur jsDelivr, texte épars, arrêté après l'import ({cw})")
    B.ok(sum(1 for d in demandes if d == LIB) == 1, "module téléchargé une seule fois")
    t = pg.inner_text("#rcpApercu")
    B.ok("5 RCP lues" in t and "Lu depuis une photo" in t and "ALPHA ?" in t, "aperçu : RCP lues, rappel de vérifier la photo, noms à associer")
    pg.select_option('[data-rcp-alias="ALPHA"]', "IA"); pg.select_option('[data-rcp-alias="BETA"]', "OB")
    pg.click("#rcpSave"); pg.wait_for_function("S.rcp && S.rcp.items && S.rcp.items.length === 5", timeout=8000)
    rc = pg.evaluate("S.rcp.items.map((x) => [ymd(x.d).d, x.service, x.ini.join('/')])")
    B.ok([2, "SENO", "DA/OA"] in rc and [16, "URO", "OB"] in rc and [23, "SENO", "SB/OB"] in rc, f"RCP de la photo enregistrées ({rc})")

    # --- photo debout : lue directement ; photo sans tableau reconnaissable : message clair
    pg.evaluate("window.__OCR_APPELS = []")
    pg.set_input_files("#upRcp", DEBOUT); pg.wait_for_selector("#rcpSave", timeout=20000)
    rec = [a for a in pg.evaluate("window.__OCR_APPELS") if a[0] == "recognize"]
    B.ok(len(rec) == 1 and rec[0][2] > rec[0][1], f"photo debout : lue telle quelle ({rec})")
    pg.click("#rcpAnnul")
    pg.evaluate("window.__OCR_DONNEES = { blocks: [] }; window.__OCR_APPELS = []")
    pg.set_input_files("#upRcp", DEBOUT)
    pg.wait_for_function("/Non lu/.test(document.querySelector('#rcpMsg').innerText)", timeout=20000)
    m = pg.inner_text("#rcpMsg")
    B.ok("rcp_photo.jpg" in m and "Mois introuvable" in m and "photo nette" in m and len([a for a in pg.evaluate("window.__OCR_APPELS") if a[0] == "recognize"]) == 3,
         f"photo illisible : trois sens essayés, message clair ({m})")

    # --- module impossible à télécharger (hors connexion, réseau filtré)
    lib_ok["v"] = False
    ctx2 = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    ctx2.route("https://cdn.jsdelivr.net/**", reseau)
    pg2 = ctx2.new_page(); pg2.on("dialog", lambda d: d.accept()); pg2.on("pageerror", lambda e: errs.append(str(e)))
    pg2.goto("file://" + os.path.join(DIST, "demo.html") + "#admin")
    pg2.wait_for_selector("#loginCard:not([hidden])")
    pg2.fill("#loginEmail", "a@b.fr"); pg2.fill("#loginPw", "x"); pg2.click("#loginForm button[type=submit]")
    pg2.wait_for_selector("#adminBody:not([hidden])")
    pg2.click("#useDefault"); pg2.wait_for_function("document.querySelector('#paramInfo').innerText.includes('médecins')")
    pg2.set_input_files("#upRcp", DEBOUT)
    pg2.wait_for_function("/Non lu/.test(document.querySelector('#rcpMsg').innerText)", timeout=20000)
    B.ok("n'a pas pu être téléchargé" in pg2.inner_text("#rcpMsg"), f"module non téléchargé : message clair ({pg2.inner_text('#rcpMsg')})")
    B.ok(all(d.startswith("https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/") for d in demandes), "aucun autre accès réseau")
    B.ok(not errs, "aucune erreur JavaScript" + (f" : {errs[:3]}" if errs else ""))
    b.close()
raise SystemExit(0 if B.fin() else 1)
