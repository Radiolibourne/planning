"""Contrôle d'accès d'un abonnement. Pas de dépendance Firebase dans ce module."""
import hmac
import re
from ics import calendriers

UID = re.compile(r"[A-Za-z0-9_-]{1,128}")
TOKEN = re.compile(r"[a-f0-9]{64}")


def calendrier_prive(uid, token, lire):
    """Renvoie uniquement le calendrier du membre actif, ou None.
    lire(path) est injecté pour les tests ; aucune donnée n'est écrite.
    """
    if not UID.fullmatch(uid or "") or not TOKEN.fullmatch(token or ""):
        return None
    abonnement = lire(f"calendriersPrives/{uid}") or {}
    secret = abonnement.get("token")
    if not isinstance(secret, str) or not hmac.compare_digest(token, secret):
        return None
    membre = lire(f"membres/{uid}") or {}
    equipe, ini = membre.get("espace"), membre.get("ini")
    if not isinstance(equipe, str) or not equipe or "/" in equipe or not isinstance(ini, str) or not ini:
        return None
    # Changement d'initiales ou d'espace : l'ancien jeton cesse de fonctionner.
    if abonnement.get("ini") != ini or abonnement.get("espace") != equipe:
        return None
    pub = lire(f"espaces/{equipe}/planning/publie")
    if not pub:
        return None
    # Ne générer qu'un calendrier (pas celui des autres praticiens).
    ini = ini.upper()
    perso = dict(pub, medecins=[ini], cases={
        k: ini for k, v in pub.get("cases", {}).items()
        if ini.upper() in [x.strip().upper() for x in str(v or "").split("/")]
    })
    return calendriers(perso).get(ini)
