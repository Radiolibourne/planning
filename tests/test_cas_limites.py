# -*- coding: utf-8 -*-
"""Régressions des fonctions pures : données exclusivement fictives."""
from playwright.sync_api import sync_playwright
from commun import Bilan, DIST, chromium
import os

B = Bilan("Cas limites")
with sync_playwright() as p:
    b = chromium(p)
    pg = b.new_page()
    pg.goto("file://" + os.path.join(DIST, "demo.html"))
    # Fonctions du site, sans connexion ni utilisation de données réelles.
    r = pg.evaluate("""async () => {
      const d = dayFromYMD(2027, 1, 4), doc = {offA: new Set([4]), offB: new Set([4])};
      const J = (type, periode) => ({d1:d,d2:d,type,periode});
      const c = (a) => decompteConges(a,doc,2027,new Map(),d);
      const doublon = c([J('CA','Matin'), J('CA','Matin')]);
      const mixte = c([J('CA','Matin'), J('FORM','Après-midi')]);
      const conflit = c([J('CA','Matin'), J('FORM','Matin')]);
      const rcps = [
        {id:'a',service:'A',horaire:'13h-14h',jour:0,semaines:[],mode:'nb',nb:1,medecins:['DA','DB']},
        {id:'b',service:'B',horaire:'13h30-14h30',jour:0,semaines:[],mode:'tous',nb:1,medecins:['DA']},
        {id:'c',service:'C',horaire:'14h30-15h',jour:0,semaines:[],mode:'nb',nb:1,medecins:['DA']}
      ];
      const g = genererRcp({rcps,du:d,au:d,dispo:()=>''});
      const retouche = g.occ.map(o=>o.id==='a'?{...o,ini:['DA']}:o);
      const impossible = genererRcp({rcps:rcps.map(r=>({...r,medecins:['DA']})),du:d,au:d,dispo:()=>''});
      const ast = genererAstreintes({du:d,au:d,participants:[{id:'DA'},{id:'DB'}],ecart:0,voisines:[{d:d-2,ini:'DA'}],iterations:100});
      const astrErreur = controlerAstreintes({...ast,unites:ast.unites.map(u=>({...u,qui:'DA'}))},{},0);
      return {doublon: doublon.CA, mixte:[mixte.CA,mixte.FORM], conflits:conflit.conflits.length,
        rcp:g.occ.map(o=>o.ini), pb:controlerRcpGen(g.occ,rcps,g.indispo).length,
        retouche:controlerRcpGen(retouche,rcps,g.indispo).some(x=>x.texte.includes('conflit')),
        manque:impossible.occ.find(o=>o.id==='a').manque,
        ast:ast.unites[0].qui, astrErreur:astrErreur.length,
        alternance:intervalleRcp('17h-20h 1er lundi 16h-17h 3ème lundi',d+14).debut,
        inconnu:intervalleRcp('12h30',d).fin};
    }""")
    B.ok(r["doublon"] == .5 and r["mixte"] == [.5,.5] and r["conflits"] == 1, "congés : demi-journées distinctes, doublon ignoré, conflit signalé")
    B.ok(r["rcp"] == [["DB"],["DA"],["DA"]] and r["pb"] == 0 and r["retouche"] and r["manque"] == 1, "RCP : chevauchement évité, mode tous conservé, retouche signalée, manque explicite")
    B.ok(r["alternance"] == 960 and r["inconnu"] is None, "RCP : horaire alterné et durée inconnue")
    B.ok(r["ast"] == "DB" and r["astrErreur"] > 0, "astreinte : lundi après week-end précédent évité et signalé")
    r2 = pg.evaluate("""async () => {
      const P = {docs:{DA:{quotite:1,offA:new Set([1]),offB:new Set([2]),nom:'SECRET',comp:{X:1}},DB:{}},refA:20000,feries:new Map([[20001,'test']]),astreintes:[],binome:[]};
      const proj=projectionParametres(P,1), perso=projectionMedecin(P.docs.DA);
      const conges=projectionConges({visibleMedecins:true,annees:{2027:{DA:{CA:3},DB:{CA:9}}}},'DA');
      const s=demoStore(); await s.signIn('test@example.test','fictif');
      const path='test/atomic';
      await s.set(path,{publieLe:1});
      let conflit=false;try{await s.atomic([{path,data:{publieLe:2}}],[{path,field:'publieLe',value:0}]);}catch(e){conflit=e.code==='conflict'}
      const old=await s.get(path);
      await s.atomic([{path,data:{publieLe:2}},{path:'test/archive',data:{publieLe:2}}],[{path,field:'publieLe',value:1}]);
      return {prive:!JSON.stringify([proj,perso,conges]).includes('SECRET')&&!conges.annees[2027].DB,
        conflit, old:old.publieLe, archive:(await s.get('test/archive')).publieLe};
    }""")
    B.ok(r2["prive"] and r2["conflit"] and r2["old"] == 1 and r2["archive"] == 2, "projections minimales et transaction avec contrôle de version")
    # Export équipe sans consulter le classeur complet ni exposer de note privée.
    from io import BytesIO
    from openpyxl import load_workbook
    raw = pg.evaluate("""async () => {
      const d=dayFromYMD(2027,1,4), p={site:'A',label:'IRM',need:1};
      const draft={start:d,end:d,jours:[d],ordre:['IRM','IRM-TT'],sites:['A','Télétravail'],mainSite:'A',
        medecins:['DA','DB'],postes:{IRM:p,'IRM-TT':{...p,site:'Télétravail'}},semaines:[{lundi:d,type:'A'}],
        cases:{[d+'_M_IRM']:'DA',[d+'_AM_IRM-TT']:'DB'},statuts:{DA:{[d+'_AM']:'ABS'}},
        notes:{[d]:['bureau SECRET','Astreinte : DA']}};
      return Array.from(await exportPlanningSnapshot(draft));
    }""")
    wb=load_workbook(BytesIO(bytes(raw)))
    cellules=" ".join(str(c.value) for ws in wb for row in ws for c in row)
    B.ok(wb.sheetnames==["Planning par poste","Statuts","Planning par médecin"] and
         "DA" in cellules and "DB*" in cellules and "ABS" in cellules and "SECRET" not in cellules,
         "Excel équipe : données publiées, télétravail et absence préservés, pas de notes privées")
    b.close()
raise SystemExit(0 if B.fin() else 1)
