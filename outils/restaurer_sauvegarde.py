"""Contrôle d'une sauvegarde ZIP et restauration EXCLUSIVEMENT sur émulateur local.
Par défaut : aucune I/O réseau, aucune donnée affichée autre que les nombres."""
import argparse
import base64
import json
import re
import urllib.request
import zipfile

MAX = 64 * 1024 * 1024


def preparer(fichier, espace):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", espace):
        raise ValueError("Identifiant de l'espace de test invalide")
    with zipfile.ZipFile(fichier) as z:
        infos = z.infolist()
        if sum(i.file_size for i in infos) > MAX or len(infos) > 40:
            raise ValueError("Sauvegarde trop volumineuse")
        noms = z.namelist()
        if len(set(noms)) != len(noms) or any("/" in n or "\\" in n or n in (".", "..") for n in noms):
            raise ValueError("Noms de fichiers invalides")
        d = json.loads(z.read("sauvegarde.json"))
        if d.get("version") not in (1, 2):
            raise ValueError("Version de sauvegarde inconnue")
        if not isinstance(d.get("archives"), list) or not isinstance(d.get("absences"), list):
            raise ValueError("Sauvegarde incomplète")
        params = [n for n in noms if n.lower().endswith(".xlsx") and n != "plannings_par_mois.xlsx"]
        if len(params) != 1:
            raise ValueError("Classeur de paramètres absent ou ambigu")
        xlsx = z.read(params[0])
        from openpyxl import load_workbook
        import io
        wb = load_workbook(io.BytesIO(xlsx), read_only=True, data_only=True)
        try:
            if not {"Paramètres","Médecins","Postes","Sites"} <= set(wb.sheetnames):
                raise ValueError("Classeur invalide")
        finally: wb.close()
    b = f"espaces/{espace}"
    docs = {}
    def ajouter(path, data):
        if data is not None:
            if not isinstance(data, dict): raise ValueError("Document invalide")
            if path in docs: raise ValueError("Document dupliqué")
            docs[path] = data
    ajouter(f"{b}/config/parametres", {"nom":params[0],"xlsx":base64.b64encode(xlsx).decode(),"majLe":0})
    for key, path in (("publie","planning/publie"),("precedent","planning/precedent"),("saisie","config/saisie"),
                      ("rcp","planning/rcp"),("conges","config/conges"),("offtrav","config/offtrav"),("rcpCfg","config/rcp")):
        ajouter(f"{b}/{path}", d.get(key))
    ast = d.get("astreintes") or {}
    ajouter(f"{b}/config/astreintes",ast.get("reglages"))
    for source, dest, pattern in ((d["archives"],"archives",r"\d{4}-\d{2}"), (d["absences"],"indispos",r"[A-Za-z0-9_-]{1,128}"),
                                   (ast.get("indisponibilites") or [],"astrIndispo",r"[A-Za-z0-9_-]{1,128}")):
        for obj in source:
            ident = obj.get("id") or obj.get("mois") or obj.get("ini")
            if not isinstance(ident,str) or not re.fullmatch(pattern,ident): raise ValueError("Identifiant invalide")
            ajouter(f"{b}/{dest}/{ident}",{k:v for k,v in obj.items() if k!="id"})
    for ident,motif in (d.get("motifs") or {}).items():
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",ident): raise ValueError("Identifiant motif invalide")
        if f"{b}/indispos/{ident}" in docs: ajouter(f"motifs/{ident}",motif)
    # Jamais de droits d'administration, comptes d'authentification, jetons ni abonnements restaurés.
    return docs


def valeur(v):
    if v is None:return {"nullValue":None}
    if isinstance(v,bool):return {"booleanValue":v}
    if isinstance(v,int):return {"integerValue":str(v)}
    if isinstance(v,float):return {"doubleValue":v}
    if isinstance(v,str):return {"stringValue":v}
    if isinstance(v,list):return {"arrayValue":{"values":[valeur(x) for x in v]}}
    if isinstance(v,dict):return {"mapValue":{"fields":{k:valeur(x) for k,x in v.items()}}}
    raise ValueError("Valeur non prise en charge")


def restaurer_emulateur(docs, projet, port):
    if not re.fullmatch(r"demo-[a-z0-9-]+",projet) or not 1 <= port <= 65535: raise ValueError("Projet demo-* et port local requis")
    if len(docs)>400: raise ValueError("Plus de 400 documents : restauration atomique non possible")
    prefix=f"projects/{projet}/databases/(default)/documents"
    writes=[{"update":{"name":f"{prefix}/{path}","fields":{k:valeur(v) for k,v in d.items()}},"currentDocument":{"exists":False}} for path,d in docs.items()]
    data=json.dumps({"writes":writes},allow_nan=False).encode()
    if len(data)>8*1024*1024: raise ValueError("Lot trop volumineux")
    url=f"http://127.0.0.1:{port}/v1/{prefix}:commit"
    with urllib.request.urlopen(urllib.request.Request(url,data=data,headers={"Content-Type":"application/json","Authorization":"Bearer owner"}),timeout=30) as r:
        if r.status != 200: raise RuntimeError("Échec restauration")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("zip");p.add_argument("--espace",default="TEST")
    p.add_argument("--emulateur",action="store_true");p.add_argument("--projet",default="demo-planning-restauration");p.add_argument("--port",type=int,default=8080)
    a=p.parse_args();docs=preparer(a.zip,a.espace);print(f"Contrôle réussi : {len(docs)} documents candidats ; comptes et droits exclus.")
    if a.emulateur:restaurer_emulateur(docs,a.projet,a.port);print("Restauration dans l'émulateur terminée.")
