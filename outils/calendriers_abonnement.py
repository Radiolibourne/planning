# -*- coding: utf-8 -*-
"""
Calendriers d'abonnement (webcal) : un fichier .ics par médecin, régénéré par GitHub toutes les heures
à partir du planning publié dans Firestore. L'iPhone (ou Android, Outlook…) abonné se met à jour tout seul.

- Lecture : API REST Firestore avec la clé de service (secret FIREBASE_CLE) : le planning publié n'est lisible
  que par les comptes validés et par GitHub, plus avec le seul code d'équipe.
- Le code d'équipe vient du secret GitHub CODE_EQUIPE (jamais dans le dépôt).
- Adresse de chaque calendrier : dist/cal/<jeton>.ics, jeton = HMAC-SHA256(code d'équipe, "cal:" + initiales),
  24 premiers caractères hexadécimaux. La page calcule le même jeton (calToken dans src/online_core.js).
- Sans secret, sans configuration Firebase ou sans planning publié : rien n'est produit (le site reste construit).

Usage : CODE_EQUIPE=... FIREBASE_CLE=... python outils/calendriers_abonnement.py
Test  : FIRESTORE_JSON=fichier.json (réponse REST enregistrée) remplace l'appel réseau.
"""
import datetime as dt
import hashlib
import hmac
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(RACINE, "dist")
CONFIG = os.path.join(RACINE, "config", "firebase.json")
sys.path.insert(0, os.path.join(RACINE, "service_calendrier"))
from ics import calendriers


def jeton(code, ini):
    return hmac.new(code.encode(), ("cal:" + ini).encode(), hashlib.sha256).hexdigest()[:24]


def decode(v):
    """Valeur typée de l'API REST Firestore → valeur Python."""
    if "stringValue" in v: return v["stringValue"]
    if "integerValue" in v: return int(v["integerValue"])
    if "doubleValue" in v: return float(v["doubleValue"])
    if "booleanValue" in v: return v["booleanValue"]
    if "nullValue" in v: return None
    if "timestampValue" in v: return v["timestampValue"]
    if "mapValue" in v: return {k: decode(x) for k, x in v["mapValue"].get("fields", {}).items()}
    if "arrayValue" in v: return [decode(x) for x in v["arrayValue"].get("values", [])]
    return None


def lire_planning(cfg, code):
    if os.environ.get("FIRESTORE_JSON"):
        with open(os.environ["FIRESTORE_JSON"], encoding="utf-8") as f:
            brut = json.load(f)
    elif os.environ.get("FIREBASE_CLE", "").strip():
        try:
            from google.oauth2 import service_account
            from google.auth.transport.requests import AuthorizedSession
            cred = service_account.Credentials.from_service_account_info(
                json.loads(os.environ["FIREBASE_CLE"]), scopes=["https://www.googleapis.com/auth/datastore"])
            r = AuthorizedSession(cred).get(f"https://firestore.googleapis.com/v1/projects/{cfg['projectId']}/databases/(default)/documents/"
                                            f"espaces/{urllib.parse.quote(code)}/planning/publie", timeout=30)
        except Exception as e:  # clé illisible, réseau indisponible…
            print(f"::warning::Lecture du planning impossible ({type(e).__name__}) : calendriers d'abonnement non mis à jour.")
            return None
        if r.status_code == 404:
            print("::notice::Aucun planning publié : pas de calendrier à produire.")
            return None
        if r.status_code != 200:
            print(f"::warning::Firestore a répondu {r.status_code} : calendriers d'abonnement non mis à jour.")
            return None
        brut = r.json()
    else:
        chemin = f"espaces/{urllib.parse.quote(code)}/planning/publie"
        url = (f"https://firestore.googleapis.com/v1/projects/{cfg['projectId']}/databases/(default)/documents/"
               f"{chemin}?key={urllib.parse.quote(cfg['apiKey'])}")
        # Aucune erreur ici ne doit bloquer la publication du site : on avertit et on continue.
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                brut = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                print("::notice::Aucun planning publié : pas de calendrier à produire.")
            elif e.code == 403:
                print("::warning::Accès refusé par Firestore : le secret CODE_EQUIPE ne correspond pas au code "
                      "des règles de sécurité. Calendriers d'abonnement non mis à jour.")
            else:
                print(f"::warning::Firestore a répondu {e.code} : calendriers d'abonnement non mis à jour.")
            return None
        except Exception as e:  # réseau indisponible, etc.
            print(f"::warning::Firestore injoignable ({e}) : calendriers d'abonnement non mis à jour.")
            return None
    return {k: decode(v) for k, v in brut.get("fields", {}).items()}



def main():
    code = os.environ.get("CODE_EQUIPE", "").strip()
    if not code:
        print("::notice::Secret CODE_EQUIPE absent : calendriers d'abonnement non produits.")
        return
    if not os.path.exists(CONFIG):
        print("::notice::config/firebase.json absent : calendriers d'abonnement non produits.")
        return
    with open(CONFIG, encoding="utf-8") as f:
        cfg = json.load(f)
    pub = lire_planning(cfg, code)
    if not pub:
        return
    dossier = os.path.join(DIST, "cal")
    os.makedirs(dossier, exist_ok=True)
    cals = calendriers(pub)
    for ini, txt in cals.items():
        with open(os.path.join(dossier, jeton(code, ini) + ".ics"), "w", encoding="utf-8", newline="") as f:
            f.write(txt)
    # page vide : empêche de lister le dossier
    with open(os.path.join(dossier, "index.html"), "w", encoding="utf-8") as f:
        f.write("<!doctype html><title>Planning radio</title>")
    print(f"::notice::{len(cals)} calendriers d'abonnement produits ({pub.get('titre', '')}).")


if __name__ == "__main__":
    main()
