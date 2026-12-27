# -*- coding: utf-8 -*-
"""Deux administrateurs en même temps, écritures d'un seul tenant, reprise des notifications. Données fictives."""
import datetime as dt
import os
import sys

from playwright.sync_api import sync_playwright

from commun import Bilan, DIST, RACINE, chromium

sys.path.insert(0, os.path.join(RACINE, "outils"))
from notifications import envoyer_file

B = Bilan("Sécurité et continuité")

# ---- notifications : seuls les échecs passagers sont repris, trois essais au plus, rien la nuit
A = [{"_id": "a", "ini": "DA"}, {"_id": "b", "ini": "DB"}, {"_id": "c", "ini": "SA"}]
pub = {"tag": "publication", "body": "fictif"}
midi = int(dt.datetime(2027, 1, 4, 11, tzinfo=dt.timezone.utc).timestamp() * 1000)
codes = {"a": 201, "b": 503, "c": 410}
file, ok, retires, echecs = envoyer_file([(x, pub) for x in A], [], A, midi, lambda x, c: codes[x["_id"]])
B.ok(ok == 1 and echecs == 1 and retires == ["c"] and [q["id"] for q in file] == ["b"], "notifications : seul l'échec passager est gardé, téléphone expiré retiré")
recus = []
suite = envoyer_file([], file, A, midi + 3600000, lambda x, c: recus.append(x["_id"]) or 201)
B.ok(recus == ["b"] and suite[0] == [], "notifications : reprise réussie, sans renvoi à ceux qui l'ont reçue")
nuit = midi + 11 * 3600000
B.ok(envoyer_file([], file, A, nuit, lambda x, c: 1 / 0)[0] == file, "notifications : la file attend le matin")
f, n = file, 1
while f and n < 10:
    f, n = envoyer_file([], f, A, midi, lambda x, c: 500)[0], n + 1
B.ok(n == 3, "notifications : trois essais au plus")
B.ok(envoyer_file([], file, A, midi + 25 * 3600000, lambda x, c: 1 / 0)[1] == 0, "notifications : abandon après 24 heures")
B.ok(envoyer_file([(A[0], pub)], [], A, midi, lambda x, c: 400)[0] == [], "notifications : refus définitif non repris")

with sync_playwright() as p:
    b = chromium(p)
    pg = b.new_page()
    pg.goto("file://" + os.path.join(DIST, "demo.html"))
    # ---- stockage : tout ou rien, version vérifiée
    r = pg.evaluate("""async () => {
      const s = demoStore(); await s.signIn('test@example.test', 'fictif');
      await s.set('t/planning', {publieLe: 5});
      let code = '';
      try { await s.atomic([{path: 't/planning', data: {publieLe: 6}}, {path: 't/archive', data: {x: 1}}], [{path: 't/planning', field: 'publieLe', value: 4}]); }
      catch (e) { code = e.code; }
      const apres = [(await s.get('t/planning')).publieLe, await s.get('t/archive')];
      await s.atomic([{path: 't/planning', data: {publieLe: 6}}, {path: 't/archive', data: {x: 1}}], [{path: 't/planning', field: 'publieLe', value: 5}]);
      const fin = [(await s.get('t/planning')).publieLe, (await s.get('t/archive')).x];
      s.reset(); return {code, apres, fin};
    }""")
    B.ok(r["code"] == "conflict" and r["apres"] == [5, None], "écriture sur une version dépassée : refusée, rien d'écrit")
    B.ok(r["fin"] == [6, 1], "écriture sur la bonne version : planning et archive ensemble")
    # ---- publication : récapitulatif ouvert, un autre administrateur publie avant la confirmation
    r = pg.evaluate("""async () => {
      const d = dayFromYMD(2027, 1, 4), k = d + '_M_IRM';
      const doc = (ini, le) => ({version: 1, titre: 'x', start: d, end: d, jours: [d], semaines: [{lundi: d, type: 'A'}], ordre: ['IRM'], sites: ['A'], mainSite: 'A',
        postes: {IRM: {label: 'IRM', site: 'A', need: 1, M: [510, 780], AM: [810, 1080]}}, medecins: ['DA', 'DB'], cases: {[k]: ini}, statuts: {}, publieLe: le});
      const s = demoStore(); await s.signIn('test@example.test', 'fictif');
      const garde = [S.store, S.published, S.code]; S.store = s; S.code = 'demo';
      await s.set(PATHS.planning(), doc('DA', 10)); S.published = doc('DA', 10);
      const base = versionPubliee();
      await s.set(PATHS.planning(), doc('DB', 11));                    // l'autre administrateur
      let code1 = '', code2 = '';
      try { await ecrirePublication(doc('DA'), {}, 0, 'Test', {}, base); } catch (e) { code1 = e.code; }     // page pas encore à jour
      S.published = doc('DB', 11);
      try { await ecrirePublication(doc('DA'), {}, 0, 'Test', {}, base); } catch (e) { code2 = e.code; }     // page à jour, récapitulatif dépassé
      const garde2 = (await s.get(PATHS.planning())).cases[k], prec = await s.get(PATHS.precedent());
      await ecrirePublication(doc('DA'), {}, 0, 'Test', {}, versionPubliee());
      const fin = [(await s.get(PATHS.planning())).cases[k], (await s.get(PATHS.precedent())).cases[k], !!(await s.get(PATHS.archives() + '/' + cleMois(d)))];
      s.reset(); [S.store, S.published, S.code] = garde;
      return {code1, code2, garde2, prec, fin};
    }""")
    B.ok(r["code1"] == "conflict" and r["code2"] == "conflict" and r["garde2"] == "DB" and r["prec"] is None,
         "publication concurrente : la seconde est refusée, le planning en ligne est intact")
    B.ok(r["fin"] == ["DA", "DB", True], "publication normale : planning, version précédente et archive écrits ensemble")
    b.close()
raise SystemExit(0 if B.fin() else 1)
