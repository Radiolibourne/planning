"""Recette graphique isolée ; uniquement données fictives et démonstration locale."""
import http.server, functools, threading
from playwright.sync_api import sync_playwright
from commun import Bilan, DIST

B = Bilan("Interface Moderne et retour classique")
class HTTP(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(HTTP,directory=DIST))
threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{srv.server_port}/"
try:
    with sync_playwright() as p:
        for navigateur in (p.chromium,p.webkit):
            b=navigateur.launch()
            ctx=b.new_context(viewport={"width":390,"height":844},has_touch=True)
            ctx.add_init_script("window.__GENERAL='ancien'")   # la nouvelle page Général a son propre test (test_general.py)
            ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith((url,"blob:","data:")) else r.abort())
            pg=ctx.new_page(); erreurs=[]
            pg.on("pageerror",lambda e:erreurs.append(str(e)))
            pg.on("dialog",lambda d:d.accept())
            pg.goto(url+"demo.html#admin")
            pg.wait_for_selector("#loginCard:not([hidden])")
            pg.fill("#loginEmail","admin@example.test");pg.fill("#loginPw","fictif")
            pg.click("#loginForm button[type=submit]")
            pg.wait_for_selector("#adminBody:not([hidden])")
            pg.click("#useDefault")
            pg.wait_for_function("document.querySelector('#paramInfo').innerText.includes('médecins')")
            pg.evaluate("""async () => {
              const d=mondayOf(todayDay()), poste={label:'IRM',site:'Site fictif',need:1,M:[510,780],AM:[810,1080]};
              const draft={version:1,titre:'Planning fictif',start:d,end:d+4,jours:[d,d+1,d+2,d+3,d+4],
                semaines:[{lundi:d,type:'A'}],ordre:['IRM','SCAN','ECHO','SI'],postes:{IRM:poste,SCAN:{...poste,label:'Scanner'},ECHO:{...poste,label:'Écho'},SI:{...poste,label:'Salle'}},sites:['Site fictif'],mainSite:'Site fictif',
                medecins:['DA','DB','DC','DD'],cases:{},statuts:{},publieLe:Date.now()};
              for(const j of draft.jours) for(const h of HALVES) draft.cases[caseKey(j,h,'IRM')]='DA';
              await S.store.set(PATHS.planning(),draft);
              await S.store.set(PATHS.rcp(),{items:[{d,service:'URO',horaire:'16h-17h',ini:['DA']}]});
            }""")
            pg.wait_for_function("S.published && S.rcp && S.interfaceLue")
            pg.click("#meBtn"); pg.click("#whoGrid button[data-ini=DA]")
            pg.evaluate("location.hash='#admin'")
            pg.wait_for_selector("#accueilCard")
            pg.click("#interfaceAdmin summary")
            pg.select_option("#interfaceChoix","premium")
            pg.click("#interfaceEnregistrer")
            pg.wait_for_function("interfacePremium()")
            B.ok(True,f"{navigateur.name} : activation admin")
            def tab(t):
                pg.evaluate("(t)=>location.hash='#'+t",t)
                pg.wait_for_function("(t)=>!document.getElementById(TABS[t]).hidden",arg=t)
            tab("mon")
            B.ok(pg.locator(".rcpb .rk").first.inner_text()=="RCP" and "16h" in pg.locator(".rcpb").first.inner_text(),"RCP et horaire explicites")
            tab("general")
            pg.click('#genBody [data-mode=semaine]')
            B.ok(pg.locator(".dj.me").count()>0 and pg.locator(".dj.me").first.evaluate("e=>getComputedStyle(e).color")=="rgb(255, 255, 255)","affectation propre : texte blanc sur cellule foncée")
            pg.click('#genBody [data-mode=poste]')
            pg.wait_for_selector("#genColonnes")
            B.ok(pg.locator("#genColonnes option").count()==3,"toutes les colonnes accessibles par groupes ou tableau complet")
            pg.select_option("#genColonnes","1")
            B.ok("Salle" in pg.locator("#genBody .pv-post-head").inner_text(),"dernière colonne accessible")
            pg.select_option("#genColonnes","all")
            B.ok("IRM" in pg.locator("#genBody table thead").inner_text(),"tableau complet disponible")
            pg.select_option("#genColonnes","0")
            B.ok(pg.locator(".pv-day").count()==5,"les cinq journées sont affichées")
            B.ok(pg.locator(".pv-own").count()>0 and pg.locator(".pv-own").first.evaluate("e=>getComputedStyle(e).color")=="rgb(255, 255, 255)","seules les initiales propres sont contrastées")
            pg.click('#genBody [data-mode=medecin]')
            B.ok(pg.locator(".pv-med-name.pv-my-name").inner_text()=="DA","vue transposée : médecin connecté en premier")
            B.ok(pg.locator(".pv-med-day").count()==20,"les quatre médecins et cinq jours figurent sur la grille")
            B.ok(pg.locator(".pv-med-day .pv-vac").count()==40,"les deux demi-journées sont distinctes")
            B.ok(pg.locator(".pv-vac.pv-irm.pv-own").count()==10,"modalité IRM et affectations propres")
            B.ok(pg.evaluate("""() => {
              const d=dayFromYMD(2026,12,25), p=JSON.parse(JSON.stringify(S.published));
              p.start=d-4;p.end=d;p.jours=[d-4,d-3,d-2,d-1];
              p.cases={};p.statuts={};p.notes={};p.cases[caseKey(d-4,'M','IRM')]='DA';
              p.cases[caseKey(d-4,'AM','IRM')]='';
              const a=premiumPostesTable(p,mondayOf(d),202612,'DA',['IRM']);
              const b=premiumMedecinsTable(p,mondayOf(d),202612,'DA');
              const doc=new DOMParser().parseFromString(a+b,'text/html');
              return doc.querySelectorAll('.pv-holiday').length===1 &&
                doc.querySelectorAll('.pv-med-ferie').length===1 &&
                doc.querySelectorAll('.pv-closed').length===1 &&
                doc.querySelectorAll('.pv-cell.pv-na').length===6 &&
                doc.querySelectorAll('.pv-my-day').length===4;
            }"""),"férié regroupé, fermeture distincte du poste non programmé")
            for width in (320,390,430,1440):
                pg.set_viewport_size({"width":width,"height":844})
                for t in ("mon","qui","general","astreintes","indispos","cal","admin"):
                    tab(t)
                    B.ok(pg.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),f"{navigateur.name} {width}px {t} : pas de débordement de page")
            for pal in ("vert","bleu","bordeaux","violet","ardoise","terracotta"):
                for mode in ("light","dark","auto"):
                    pg.evaluate("([pal,mode])=>appliquerApparence({pal,mode})",[pal,mode])
                    B.ok(pg.evaluate("interfacePremium()"),f"palette {pal}, mode {mode} préservés")
            tab("admin")
            if not pg.locator("#interfaceAdmin").evaluate("e=>e.open"):pg.click("#interfaceAdmin summary")
            pg.select_option("#interfaceChoix","classique");pg.click("#interfaceEnregistrer")
            pg.wait_for_function("!interfacePremium()")
            B.ok(pg.evaluate("S.published.medecins.includes('DA') && S.rcp.items.length===1"),"retour classique sans modification du planning ou des RCP")
            pg.set_viewport_size({"width":390,"height":844})
            tab("general")
            pg.click('#genBody [data-mode=medecin]')
            B.ok(pg.locator("#genBody table.pl").count()==1 and pg.locator(".pv-medecins").count()==0,"interface classique : format de tableau initial restauré")
            pg.evaluate("S.store.signOut()")
            pg.wait_for_function("!S.admin")
            B.ok(pg.locator("#adminBody").is_hidden(),"réglage masqué aux non-admins")
            B.ok(pg.evaluate("async()=>{try{await S.store.set(PATHS.apparence(),{version:1,interface:'premium'});return false}catch(e){return true}}"),"écriture non-admin refusée en démo")
            B.ok(not erreurs,f"aucune erreur JS : {erreurs}")
            b.close()
finally:
    srv.shutdown();srv.server_close()
raise SystemExit(0 if B.fin() else 1)
