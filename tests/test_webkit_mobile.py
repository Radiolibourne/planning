"""Recette WebKit locale, identité et planning fictifs ; aucun réseau externe."""
import http.server, functools, threading
from playwright.sync_api import sync_playwright
from commun import Bilan, DIST

B = Bilan("WebKit : mobile et ordinateur")
class HTTP(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(HTTP,directory=DIST))
threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{srv.server_port}/"
try:
    with sync_playwright() as p:
        b=p.webkit.launch()
        ctx=b.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        ctx.add_init_script("window.__PLIS_TOUT = true; window.__INDMODE = 'dates';")
        ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith((url,"blob:","data:")) else r.abort())
        pg=ctx.new_page(); erreurs=[]
        pg.on("pageerror",lambda e:erreurs.append(str(e)))
        pg.goto(url+"demo.html#admin")
        pg.wait_for_selector("#loginCard:not([hidden])")
        pg.fill("#loginEmail","admin@example.test");pg.fill("#loginPw","fictif")
        pg.click("#loginForm button[type=submit]")
        pg.wait_for_selector("#adminBody:not([hidden])")
        pg.click("#useDefault")
        pg.wait_for_function("document.querySelector('#paramInfo').innerText.includes('médecins')")
        B.ok(True,"classeur exemple chargé avec WebKit")
        # Ecrire un planning minimal fictif dans le stockage de démonstration.
        pg.evaluate("""async () => {
          const d=mondayOf(todayDay()), poste={label:'IRM',site:'Site fictif',need:1,M:[510,780],AM:[810,1080]};
          const draft={version:1,titre:'Planning fictif',start:d,end:d+4,jours:[d,d+1,d+2,d+3,d+4],
            semaines:[{lundi:d,type:'A'}],ordre:['IRM'],postes:{IRM:poste},sites:['Site fictif'],mainSite:'Site fictif',
            medecins:['DA','DB'],cases:{},statuts:{},publieLe:Date.now()};
          for(const j of draft.jours) for(const h of HALVES) draft.cases[caseKey(j,h,'IRM')]='DA';
          await S.store.set(PATHS.planning(),draft);
        }""")
        pg.wait_for_function("!!S.published")
        pg.click("#meBtn"); pg.click("#whoGrid button[data-ini=DA]")
        for width in (320,375,390,430,1440):
            pg.set_viewport_size({"width":width,"height":844})
            for tab in ("mon","qui","general","astreintes","indispos","cal"):
                pg.evaluate("(tab)=>location.hash='#'+tab",tab)
                pg.wait_for_function("(tab)=>!document.getElementById(TABS[tab]).hidden",arg=tab)
                pg.wait_for_timeout(80)
                B.ok(pg.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),
                     f"{width}px : {tab}, pas de défilement horizontal global")
        B.ok(not erreurs,f"aucune erreur JS : {erreurs}")
        b.close()
finally:
    srv.shutdown();srv.server_close()
raise SystemExit(0 if B.fin() else 1)
