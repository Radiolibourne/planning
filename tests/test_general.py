# -*- coding: utf-8 -*-
"""
Page Général en un seul tableau (src/general.js) : Postes et Général réunis.
- à l'essai : administrateurs seulement ; puis toute l'équipe, ou retour aux anciennes pages (Admin → Accueil → Apparence commune) ;
- tri par poste, par médecin ou par date (un jour en grand), retenu sur l'appareil ; onglet RCP ;
- tout tient sur un écran d'iPhone (application installée), sans défilement ;
- une seule taille et une seule épaisseur de texte, quels que soient la semaine et le tri ; matin et après-midi de couleurs différentes ;
- l'export PDF est exactement celui des anciennes pages.
Horloge de la page fixée au mercredi 6 janvier 2027. Médecins fictifs.
"""
import base64, functools, http.server, os, threading
from playwright.sync_api import sync_playwright
from commun import Bilan, DIST, chromium

B = Bilan("Page Général en un seul tableau")


class HTTP(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(HTTP, directory=DIST))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_port}/"
HORLOGE = """(() => { const D = Date, delta = new D(2027, 0, 6, 9, 0).getTime() - D.now();
  class F extends D { constructor(...a) { a.length ? super(...a) : super(D.now() + delta); } static now() { return D.now() + delta; } } window.Date = F; })();"""
# iPhone, application installée : écran sans la barre d'état (797 px), zone du bas de 34 px.
# Police imposée (largeurs proches de celle de l'iPhone) : les mesures ne dépendent pas de l'ordinateur qui teste.
ZONE_BAS = "body, button, select { font-family: 'Liberation Sans', Arial, sans-serif !important; } @media (max-width: 999px) { nav.tabs { padding-bottom: 38px !important; } html main.wrap.eq-plein { padding-bottom: calc(var(--nav-h) + 49px) !important; } }"

# Compare les cases affichées au planning publié
CONTENU = """(tri) => {
  const pub = S.published, L = mondayOf(todayDay()), J = pub.jours.filter((d) => mondayOf(d) === L), pd = perDoctor(pub), err = [];
  const lignes = [...document.querySelectorAll('#genBody .eq-cadre .eq-l')].filter((l) => l.querySelector('.eq-c'));
  const demi = (c) => { const b = [...c.children]; return b.length === 1 ? [b[0], b[0]] : b; };
  if (tri === 'poste') {
    const codes = postesAffiches(pub).filter((c) => J.some((d) => HALVES.some((h) => caseOuverte(pub, d, h, c))));
    if (lignes.length !== codes.length) err.push(`${lignes.length} lignes pour ${codes.length} postes`);
    codes.forEach((c, i) => [...lignes[i].querySelectorAll('.eq-c')].forEach((cel, j) => demi(cel).forEach((b, k) => {
      const h = HALVES[k], att = !caseOuverte(pub, J[j], h, c) ? '—' : occupants(pub, J[j], h, c).map((o) => eqNom(o.ini) + (o.tt ? '*' : '')).join(' ') || 'fermé';
      const vu = b.children.length ? [...b.children].map((x) => (x.textContent.endsWith('.') ? x.title : x.textContent)).join(' ') : b.textContent;
      if (vu !== att) err.push(`${c} ${j} ${h} : ${vu} ≠ ${att}`);
    })));
  } else {
    const noms = lignes.map((l) => l.querySelector('.n').textContent);
    if (noms.slice().sort().join() !== Object.keys(pd).map(eqNom).sort().join()) err.push('médecins : ' + noms.join());
    lignes.forEach((l, i) => [...l.querySelectorAll('.eq-c')].forEach((cel, j) => demi(cel).forEach((b, k) => {
      const v = pd[noms[i]][`${J[j]}_${HALVES[k]}`];
      const ok = v && v.code ? b.title.includes(pub.postes[v.code].label.replace(/ \\(télétravail\\)$/, '')) && /\\*$/.test(b.textContent) === v.code.endsWith(TT_SUFFIX)
        : b.textContent === (v && v.statut ? { OFF: 'repos', ABS: 'absent', INDISPO: 'indispo' }[v.statut] : 'libre');
      if (!ok) err.push(`${noms[i]} ${j} ${HALVES[k]} : ${b.textContent} / ${JSON.stringify(v)}`);
    })));
  }
  return err;
}"""
# Typographie : tailles et épaisseurs des textes du tableau, couleurs du matin et de l'après-midi
TEXTE = """() => { const v = (q, p) => [...new Set([...document.querySelectorAll('#genBody ' + q)].map((x) => getComputedStyle(x)[p]))];
  const q = '.eq-d, #genBody .eq-d .i, #genBody .eq-v, #genBody .eq-l .n, #genBody .eq-ast > div', c = (x) => { const e = document.querySelector('#genBody ' + x); return e && getComputedStyle(e).backgroundColor; };
  return { taille: v(q, 'fontSize'), gras: v(q, 'fontWeight'), style: v(q, 'fontStyle'), souligne: v('.eq-d .i', 'textDecorationLine'), ma: c('.eq-d.ma:not(.f):not(.v):not(.moi)'), am: c('.eq-d.am:not(.f):not(.v):not(.moi)'), lma: c('.eq-leg i.ma'), lam: c('.eq-leg i.am') }; }"""
ECRAN = """() => { const e = document.querySelector('#genBody .eq'), n = document.querySelector('nav.tabs').getBoundingClientRect(), r = e.getBoundingClientRect();
  const bas = n.top > innerHeight / 2 ? n.top : innerHeight;
  const coupe = [...e.querySelectorAll('.eq-v, .eq-tri b, .eq-l .n span, .eq-g .n span, .eq-b1 button, .eq-per span')].filter((x) => getComputedStyle(x).display !== 'inline' && x.scrollWidth > x.clientWidth + 1).map((x) => x.innerText);
  const deborde = [...e.querySelectorAll('.eq-d, .eq-g .p')].filter((x) => [...x.children].some((y) => y.getBoundingClientRect().right > x.getBoundingClientRect().right + 1.5)).map((x) => x.innerText);
  return { reste: Math.round(bas - r.bottom), defile: document.documentElement.scrollHeight - innerHeight, large: document.documentElement.scrollWidth - innerWidth, coupe, deborde }; }"""


def jouer(p, navigateur, nom):
    b = navigateur
    ctx = b.new_context(viewport={"width": 390, "height": 797}, is_mobile=True, has_touch=True, accept_downloads=True)
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith((url, "blob:", "data:")) else r.abort())
    ctx.add_init_script(HORLOGE)
    pg = ctx.new_page(); erreurs = []
    # WebKit signale au rechargement les fichiers déjà téléchargés (adresses blob:) : ce n'est pas une erreur de la page
    pg.on("pageerror", lambda e: None if "access control checks" in str(e) else erreurs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    ok = lambda c, t: B.ok(c, f"{nom} : {t}")
    onglets = lambda: pg.evaluate("[...document.querySelectorAll('#tabs a')].filter((a) => a.offsetParent).map((a) => a.dataset.tab)")
    ouvrir = lambda t: (pg.evaluate("(t) => { location.hash = '#' + t; }", t), pg.wait_for_function("(t) => !document.getElementById(TABS[t]).hidden", arg=t))
    trier = lambda t: (pg.select_option("[data-eqtri]", t), pg.wait_for_selector(f'#genBody .eq[data-tri={t}]'))

    pg.goto(url + "demo.html#admin")
    pg.wait_for_selector("#loginCard:not([hidden])")
    ok("qui" in onglets(), "avant connexion administrateur : onglets habituels")
    pg.fill("#loginEmail", "a@b.fr"); pg.fill("#loginPw", "x"); pg.click("#loginForm button[type=submit]")
    pg.wait_for_selector("#adminBody:not([hidden])")
    pg.evaluate("document.querySelector('#useDefault').click()")
    pg.wait_for_function("document.querySelector('#paramInfo').innerText.includes('médecins')")
    pg.evaluate("""async () => {
      const start = dayFromYMD(2027, 1, 4), end = dayFromYMD(2027, 1, 29);
      const pr = problemFor(start, end), d = draftFromResult(pr, await solve(pr, 3)); d.publieLe = Date.now();
      const inis = Object.keys(perDoctor(d)); d.notes = {};
      d.jours.forEach((j, i) => { d.notes[String(j)] = ['Astreinte : ' + inis[(i * 4 + 2) % inis.length]]; });
      d.notes[String(start + 1)].push('Réunion de service à 13h30');
      await S.store.set(PATHS.planning(), d);
      const fev = dayFromYMD(2027, 2, 2);
      await S.store.set(PATHS.rcp(), { items: [{ d: start + 2, service: 'ORL', horaire: '13h-14h', ini: ['SC'] }, { d: start, service: 'URO', horaire: '17h-20h', ini: ['DB'] }, { d: fev, service: 'SENO', horaire: '13h-14h', ini: ['SA'] }] });
      await S.store.set(PATHS.apparence(), { version: 1, interface: 'premium' });
    }""")
    pg.wait_for_function("S.published && S.rcp && interfacePremium()")
    pg.add_style_tag(content=ZONE_BAS)

    # --- à l'essai : l'administrateur voit la nouvelle page
    ok("qui" not in onglets() and "general" in onglets(), "administrateur : l'onglet Postes disparaît, Général reste")
    pg.evaluate("location.hash = '#qui'"); pg.wait_for_selector("#genBody .eq-cadre")
    ok(pg.is_visible("#vGeneral") and not pg.is_visible("#vQui"), "l'ancienne adresse de Postes ouvre Général")
    pg.click("#meBtn"); pg.click("#whoGrid button[data-ini=DA]"); pg.wait_for_timeout(150)

    # --- tri par poste
    ok(pg.evaluate(CONTENU, "poste") == [], f"par poste : toutes les cases correspondent au planning publié {pg.evaluate(CONTENU, 'poste')[:3]}")
    e = pg.evaluate(ECRAN)
    ok(e["reste"] >= 0 and e["defile"] <= 0 and e["large"] <= 0, f"par poste : la semaine tient sur un écran d'iPhone, sans défilement ({e})")
    ok(not e["coupe"] and not e["deborde"], f"aucun texte coupé ({e['coupe']} {e['deborde']})")
    ok(pg.locator("#genBody .eq-ast").inner_text().startswith("Astreinte") and "Réunion de service" in pg.inner_text("#genBody .eq-note"), "astreintes et réunions en tête du tableau")
    ok(pg.is_visible("#genPdf") and pg.is_visible("#genXlsx"), "PDF et Excel toujours visibles")
    ok(pg.evaluate("[...document.querySelectorAll('#genBody select')].every((s) => parseFloat(getComputedStyle(s).fontSize) >= 16)"), "menus : l'iPhone ne zoome pas")
    # --- même texte partout ; matin et après-midi bien distincts
    tx = pg.evaluate(TEXTE)
    ok(len(tx["taille"]) == 1 and tx["gras"] == ["600"] and tx["style"] == ["normal"] and tx["souligne"] in ([], ["none"]), f"une seule taille et une seule épaisseur de texte ({tx['taille']} {tx['gras']} {tx['style']} {tx['souligne']})")
    ok(tx["ma"] and tx["am"] and tx["ma"] != tx["am"] and tx["ma"] == tx["lma"] and tx["am"] == tx["lam"], f"matin et après-midi de couleurs différentes, reprises dans la légende ({tx['ma']} / {tx['am']})")
    ok((tx["ma"], tx["am"]) == ("rgb(194, 241, 217)", "rgb(185, 221, 255)"), "matin vert menthe et après-midi bleu ciel")
    ok(pg.evaluate("""() => [...document.querySelectorAll('#genBody .eq-d, #genBody .eq-leg i')].every(el => {
      const style = getComputedStyle(el);
      if (el.matches('.f, .v, .moi, :not(.ma, .am)')) return style.borderLeftWidth === '0px';
      return style.borderLeftWidth === '3px' && style.borderLeftColor === (el.matches('.ma') ? 'rgb(9, 151, 104)' : 'rgb(34, 118, 207)');
    })"""), "liserés assortis aux demi-journées et à la légende, hors journées entières, cases personnelles, fermées ou vides")
    taille = tx["taille"]
    # --- tri par médecin
    trier("medecin")
    ok(pg.evaluate(CONTENU, "medecin") == [], f"par médecin : vacations, repos et télétravail exacts {pg.evaluate(CONTENU, 'medecin')[:3]}")
    ok(pg.inner_text("#genBody .eq-m .n >> nth=0") == "DA", "son planning en première ligne")
    e = pg.evaluate(ECRAN)
    ok(e["reste"] >= 0 and e["defile"] <= 0 and not e["coupe"], f"par médecin : tout tient sur un écran ({e})")
    ok(pg.evaluate(TEXTE)["taille"] == taille and pg.evaluate(TEXTE)["gras"] == ["600"], "par médecin : même taille et même épaisseur que par poste")
    ok(pg.evaluate("localStorage.getItem('planning-radio-tri')") == "medecin", "tri retenu sur l'appareil")
    # --- un jour en grand, en touchant son en-tête ; retour à la semaine
    pg.click("[data-eqjour] >> nth=2"); pg.wait_for_selector("#genBody .eq[data-tri=date]")
    t = pg.inner_text("#genBody .eq-cadre")
    ok("Mercredi 6 janvier" in t and "Astreinte" in t and "ORL 13h SC" in t and "Repos" in t, "toucher un jour : la journée en grand, avec astreinte, RCP et repos")
    ok(pg.evaluate("""() => { const d = todayDay(), pub = S.published, codes = postesAffiches(pub).filter((c) => HALVES.some((h) => caseOuverte(pub, d, h, c)));
      const l = [...document.querySelectorAll('#genBody .eq-g:not(.tete)')]; return l.length === codes.length && codes.every((c, i) => new Set(HALVES.flatMap((h) => occupants(pub, d, h, c).map((o) => o.ini))).size === new Set([...l[i].querySelectorAll('.eq-p')].map((x) => x.textContent.replace('*', ''))).size); }"""),
       "la journée montre tous les postes ouverts et leurs médecins")
    e = pg.evaluate(ECRAN)
    ok(e["reste"] >= 0 and e["defile"] <= 0 and not e["deborde"], f"la journée tient sur un écran ({e})")
    pg.click("[data-eqjour] >> nth=0"); ok("Lundi 4 janvier" in pg.inner_text("#genBody .eq-jt"), "autre jour en un toucher")
    ok(pg.is_visible("#eqAuj"), "bouton de retour à aujourd'hui"); pg.click("#eqAuj")
    ok("Mercredi 6 janvier" in pg.inner_text("#genBody .eq-jt"), "retour à aujourd'hui")
    pg.click("[data-eqfermer]"); ok(pg.get_attribute("#genBody .eq", "data-tri") == "medecin", "✕ : retour à la semaine, avec le tri d'avant")
    ok(pg.evaluate("localStorage.getItem('planning-radio-tri')") == "medecin", "ouvrir un jour ne change pas le tri retenu")
    # --- semaines et mois
    ok(pg.is_disabled("#eqPrec"), "pas de semaine avant la première"); pg.click("#eqSuiv")
    ok("11 – 15 janvier" in pg.inner_text(".eq-per"), "semaine suivante")
    ok(pg.evaluate(TEXTE)["taille"] == taille, "la taille du texte ne change pas d'une semaine à l'autre"); pg.click("#eqAuj"); ok("4 – 8 janvier" in pg.inner_text(".eq-per"), "« Cette semaine »")
    trier("poste"); pg.select_option("#eqSem", "m202701")
    ok(pg.locator("#genBody .eq-cadre").count() == 4 and "anvier 2027" in pg.inner_text(".eq-per"), "tout le mois : les quatre semaines à la suite")
    pg.select_option("#eqSem", str(pg.evaluate("dayFromYMD(2027, 1, 18)"))); ok("18 – 22 janvier" in pg.inner_text(".eq-per"), "choix d'une semaine dans la liste")
    # --- export PDF : le même que celui des anciennes pages
    lire = lambda: base64.b64encode(open(telecharger(), "rb").read()).decode()
    def telecharger():
        with pg.expect_download() as d: pg.click("#genPdf")
        noms.append(d.value.suggested_filename); return d.value.path()
    noms = []; nouveau = lire()
    pg.evaluate("() => { window.__GENERAL = 'ancien'; majGeneral(); S.genView.mode = 'semaine'; S.genView.week = dayFromYMD(2027, 1, 18); renderGeneral(); }")
    ok(pg.locator("#genBody table.sem").count() == 1 and "qui" in onglets(), "retour aux anciennes pages")
    ancien = lire(); pg.evaluate("() => { delete window.__GENERAL; majGeneral(); renderGeneral(); }")
    ok(nouveau == ancien and len(nouveau) > 4000 and noms[0] == noms[1], f"PDF identique à celui d'avant ({noms})")
    with pg.expect_download() as d: pg.click("#genXlsx")
    ok(d.value.suggested_filename.endswith(".xlsx"), "Excel téléchargé")
    # --- onglet RCP
    ok(pg.inner_text("[data-eqvue=rcp]") == "RCP" and pg.is_visible("[data-eqvue=rcp]"), "onglet RCP visible en haut de Général")
    pg.click("[data-eqvue=rcp]"); pg.wait_for_selector("#genBody .rcpc")
    ok("ORL" in pg.inner_text(".rcpc") and "Séno" not in pg.inner_text(".rcpc") and pg.is_visible("#rcpModifGen"), "RCP du mois, avec « Modifier » pour l'administrateur")
    # Le même code couleur en interface Moderne, clair et sombre, sur les deux moteurs.
    pg.emulate_media(color_scheme="light")
    orl = pg.locator("#genBody .rcpc .rp").filter(has_text="ORL")
    ok(orl.evaluate("(e) => getComputedStyle(e).backgroundColor") == "rgb(217, 243, 248)"
       and "rgb(7, 108, 131)" in orl.evaluate("(e) => getComputedStyle(e).boxShadow"), "RCP ORL pastel avec liseré")
    pg.evaluate("S.me='SC'; renderGeneral()")
    ok(orl.evaluate("(e) => getComputedStyle(e).backgroundColor") == "rgb(7, 108, 131)"
       and orl.evaluate("(e) => getComputedStyle(e).color") == "rgb(255, 255, 255)", "ma RCP en fond soutenu et texte blanc")
    ouvrir("mon")
    bandeau = pg.locator("#vMon .rcpb").filter(has_text="ORL")
    ok(bandeau.evaluate("(e) => getComputedStyle(e).backgroundColor") == "rgb(217, 243, 248)"
       and bandeau.locator(".rk").evaluate("(e) => getComputedStyle(e).backgroundColor") == "rgb(7, 108, 131)", "accueil Moderne : même code couleur ORL")
    pg.emulate_media(color_scheme="dark")
    ok(bandeau.evaluate("(e) => getComputedStyle(e).backgroundColor") != "rgb(217, 243, 248)"
       and bandeau.locator(".rk").evaluate("(e) => getComputedStyle(e).backgroundColor") == "rgb(7, 108, 131)", "accueil : fond de RCP adapté au mode sombre automatique")
    pg.emulate_media(color_scheme="light")
    pg.evaluate("S.me='DA'; renderMon()"); ouvrir("general")
    pg.click("#eqSuiv"); ok("Séno" in pg.inner_text(".rcpc") and "évrier 2027" in pg.inner_text(".eq-per"), "RCP du mois suivant")
    pg.click("[data-eqvue=planning]"); ok(pg.is_visible("#genBody .eq-cadre"), "retour au tableau")

    # --- jour férié, noms hors classeur, effectif sous le minimum, médecin placé deux fois
    pg.evaluate("""async () => { const d = JSON.parse(JSON.stringify(S.published)), L = dayFromYMD(2026, 12, 28), de = dayFromYMD(2027, 1, 4);
      for (let k = 0; k < 4; k++) { d.jours.push(L + k); d.notes[String(L + k)] = ['Astreinte : DA'];
        for (const [c, v] of Object.entries({ ...d.cases })) if (c.startsWith(de + k + '_')) d.cases[c.replace(String(de + k), String(L + k))] = v; }
      d.jours.sort((a, b) => a - b); d.start = L; d.semaines.unshift({ lundi: L, type: 'B' });
      d.cases[`${L}_M_SCAN`] = 'RAYANN'; d.cases[`${L}_M_SCAN-TT`] = ''; d.cases[`${L + 1}_M_IRM1`] = 'OA'; d.cases[`${L + 1}_M_ECH1`] = 'OA'; d.medecins.push('RAYANN');
      await S.store.set(PATHS.planning(), d); }""")
    pg.wait_for_function("S.published.start === dayFromYMD(2026, 12, 28)")
    pg.select_option("#eqSem", str(pg.evaluate("dayFromYMD(2026, 12, 28)"))); trier("poste")
    f = pg.evaluate("({ fe: document.querySelectorAll('#genBody .eq-c.fe').length, note: document.querySelector('#genBody .eq-note').innerText, part: [...document.querySelectorAll('#genBody .eq-d.part')].map((x) => x.innerText), moi: !!document.querySelector('#genBody .eq-ast .moi'), per: document.querySelector('.eq-per span').innerText })")
    ok(f["fe"] > 5 and "Jour de l'an (férié)" in f["note"] and "28 – 31 décembre" in f["per"], f"semaine avec un jour férié : colonne à part ({f['note']})")
    ok("Rayann" in f["part"] and f["moi"], "effectif sous le minimum souligné ; ses astreintes en évidence")
    e = pg.evaluate(ECRAN); ok(not e["deborde"] and e["large"] <= 0 and pg.evaluate(TEXTE)["taille"] == taille, f"prénom entier dans sa case, à la même taille que les initiales ({e['deborde']})")
    ok(pg.evaluate("[eqNom('ALBERT'), eqNom('INT'), eqNom('LEA'), eqNom('DA'), eqNom('JEAN-LUC')].join()") == "Albert,INT,Lea,DA,Jean-Luc", "prénoms en minuscules, initiales inchangées")
    trier("medecin"); m = pg.evaluate("[...document.querySelectorAll('#genBody .eq-m')].map((l) => l.innerText.replace(/\\s+/g, ' '))")
    ok(m[-1].startswith("Rayann") and "libre" not in m[-1] and any("Doublon" in x for x in m if x.startswith("OA")), "interne en fin de liste, doublon signalé")
    pg.click("#eqAuj"); ok("Rayann" not in pg.inner_text("#genBody .eq-cadre"), "interne absent des semaines où il ne travaille pas")

    # --- pas de débordement, quelle que soit la largeur
    for l, h in ((320, 568), (375, 762), (430, 873), (820, 1100), (1000, 700), (1366, 690), (1920, 960)):
        pg.set_viewport_size({"width": l, "height": h})
        for t in ("poste", "medecin", "date"):
            trier(t); pg.evaluate("ajusterGeneral()"); e = pg.evaluate(ECRAN)
            un = l in (375, 430) or l >= 1366
            ok(e["large"] <= 0 and not e["deborde"] and (not un or (e["reste"] >= 0 and e["defile"] <= 0)), f"{l} px, {t} : pas de débordement{', un seul écran' if un else ''} ({e})")
    pg.set_viewport_size({"width": 390, "height": 797}); trier("poste")

    # --- réglage : à l'essai → toute l'équipe → ancienne page
    def regler(v):
        ouvrir("admin")
        if not pg.locator("#interfaceAdmin").evaluate("e => e.open"): pg.click("#interfaceAdmin summary")
        pg.select_option("#generalChoix", v); pg.click("#interfaceEnregistrer")
        pg.wait_for_function("(v) => !S.interfaceBusy && reglageGeneral(S.interfaceConfig) === v", arg=v)
    pg.evaluate("S.store.signOut()"); pg.wait_for_function("!S.admin"); ouvrir("general")
    ok("qui" in onglets() and pg.locator("#genBody .eq").count() == 0, "à l'essai : un médecin garde les anciennes pages")
    ouvrir("admin"); pg.fill("#loginEmail", "a@b.fr"); pg.fill("#loginPw", "x"); pg.click("#loginForm button[type=submit]"); pg.wait_for_selector("#adminBody:not([hidden])")
    regler("unique")
    ok(pg.evaluate("S.interfaceConfig.interface === 'premium' && S.interfaceConfig.version === 1"), "activation pour l'équipe : le reste du réglage est conservé")
    pg.select_option("#interfaceChoix", "classique"); pg.click("#interfaceEnregistrer"); pg.wait_for_function("!interfacePremium()")
    ok(pg.evaluate("S.interfaceConfig.general") == "unique", "changer l'interface ne change pas la page Général")
    pg.evaluate("S.store.signOut()"); pg.wait_for_function("!S.admin"); ouvrir("general"); pg.wait_for_selector("#genBody .eq-cadre")
    ok("qui" not in onglets() and not pg.is_visible("#rcpModifGen"), "toute l'équipe voit la nouvelle page")
    e = pg.evaluate(ECRAN); ok(e["large"] <= 0 and not e["coupe"] and not e["deborde"], f"interface Classique : même tableau, rien de coupé ({e})")
    pg.reload(); pg.wait_for_selector("#genBody .eq-cadre")
    ok("qui" not in onglets() and pg.get_attribute("#genBody .eq", "data-tri") == "poste", "après rechargement : même page, même tri")
    # barre d'état du téléphone de la même couleur que le bandeau, dès l'ouverture
    BANDEAU = "(() => { const x = document.createElement('i'); x.style.color = document.querySelector('meta[name=theme-color]').content; document.body.append(x); const c = getComputedStyle(x).color; x.remove(); return c === getComputedStyle(document.querySelector('header.top')).backgroundColor; })()"
    ok(pg.evaluate(BANDEAU), "Classique : barre d'état de la couleur du bandeau")
    ouvrir("admin"); pg.fill("#loginEmail", "a@b.fr"); pg.fill("#loginPw", "x"); pg.click("#loginForm button[type=submit]"); pg.wait_for_selector("#adminBody:not([hidden])")
    pg.click("#interfaceAdmin summary"); pg.select_option("#interfaceChoix", "premium"); pg.click("#interfaceEnregistrer"); pg.wait_for_function("interfacePremium()")
    ok(pg.evaluate(BANDEAU), "Moderne : barre d'état de la couleur du bandeau"); ouvrir("general")
    pg.add_init_script("document.addEventListener('DOMContentLoaded', () => { window.__debut = [document.documentElement.dataset.interface, document.querySelector('meta[name=theme-color]').content]; })")
    avant = pg.evaluate("document.querySelector('meta[name=theme-color]').content"); pg.reload(); pg.wait_for_selector("#genBody .eq-cadre")
    ok(pg.evaluate("window.__debut") == ["premium", avant] and pg.evaluate("interfacePremium()"), "à l'ouverture suivante : interface et couleur connues tout de suite")
    ouvrir("admin"); pg.fill("#loginEmail", "a@b.fr"); pg.fill("#loginPw", "x"); pg.click("#loginForm button[type=submit]"); pg.wait_for_selector("#adminBody:not([hidden])")
    regler("ancien"); ouvrir("general")
    ok("qui" in onglets() and pg.locator("#genBody .eq").count() == 0 and pg.locator("#genBody [data-mode=rcp]").count() == 1, "ancienne version : Postes et Général d'avant pour tous")
    regler("essai"); ok(pg.evaluate("!('general' in S.interfaceConfig)") and "qui" not in onglets(), "retour à l'essai")
    ok(not erreurs, f"aucune erreur JavaScript ({erreurs[:3]})")
    b.close()


try:
    with sync_playwright() as p:
        jouer(p, chromium(p, plis=True), "Chromium")
        # moteur de l'iPhone, s'il est installé (toujours le cas sur GitHub)
        if os.path.exists(p.webkit.executable_path):
            jouer(p, p.webkit.launch(), "WebKit")
        else:
            print("  (WebKit absent : test limité à Chromium)")
finally:
    srv.shutdown(); srv.server_close()
raise SystemExit(0 if B.fin() else 1)
