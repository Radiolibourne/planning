"""Tests autonomes : accès calendrier, restauration et reprise des push. Données fictives."""
from pathlib import Path
import tempfile, zipfile, json, sys, datetime as dt
R=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(R/"service_calendrier"),str(R/"outils")]
from access import calendrier_prive
from restaurer_sauvegarde import preparer
from notifications import envoyer_file
from commun import Bilan
B=Bilan("Sécurité et continuité")
t="a"*64
db={"calendriersPrives/fictif":{"token":t,"ini":"DA","espace":"TEST"},
    "membres/fictif":{"ini":"DA","espace":"TEST"},
    "espaces/TEST/planning/publie":{"medecins":["DA","DB"],"cases":{"21000_M_IRM":"DA","21000_AM_SCAN":"DB"}}}
ics=calendrier_prive("fictif",t,db.get)
B.ok(ics and "DA-" in ics and "DB-" not in ics and "SCAN" not in ics,"calendrier : uniquement les vacations du compte")
B.ok(calendrier_prive("fictif","b"*64,db.get) is None and calendrier_prive("../fictif",t,db.get) is None,"jeton invalide et chemin rejetés")
db["membres/fictif"]["ini"]="DB"
B.ok(calendrier_prive("fictif",t,db.get) is None,"changement d'identité révoque le lien")
db.pop("membres/fictif")
B.ok(calendrier_prive("fictif",t,db.get) is None,"retrait du compte révoque le lien")
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"fictif.zip"
    with zipfile.ZipFile(p,"w") as z:
        z.writestr("sauvegarde.json",json.dumps({"version":2,"archives":[],"absences":[],"publie":{"jours":[21000]},"admins":[{"id":"fictif"}]}))
        z.write(R/"exemple/parametres_exemple.xlsx","parametres.xlsx")
    docs=preparer(p,"TEST")
    B.ok(len(docs)==2 and not any(k.startswith("admins/") for k in docs),"restauration en lecture seule : documents utiles, droits exclus")
    with zipfile.ZipFile(p,"a") as z:z.writestr("../invalide","test")
    try:preparer(p,"TEST");rejet=False
    except ValueError:rejet=True
    B.ok(rejet,"sauvegarde ambiguë ou chemin dangereux refusés")
a=[{"_id":"a"},{"_id":"b"}];charge={"tag":"publication","body":"fictif"}
now=int(dt.datetime(2027,1,1,11,tzinfo=dt.timezone.utc).timestamp()*1000)
q,ok,ex,err=envoyer_file([(a[0],charge),(a[1],charge)],{},a,now,lambda x,c:201 if x["_id"]=="a" else 503)
B.ok(ok==1 and err==1 and [x["id"] for x in q]==["b"],"seuls les échecs transitoires sont remis en file")
q,ok,ex,err=envoyer_file([],{"aReessayer":q},a,now+3600000,lambda x,c:201)
B.ok(ok==1 and not q,"réessai réussi sans double envoi du succès précédent")
raise SystemExit(0 if B.fin() else 1)
