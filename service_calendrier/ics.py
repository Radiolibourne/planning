"""Génération ICS commune : aucune I/O ni donnée réelle."""
import datetime as dt
HALF = {"M": "matin", "AM": "après-midi"}

def jour_date(d):
    return dt.date(1970, 1, 1) + dt.timedelta(days=int(d))


def hhmm(minutes):
    return f"{int(minutes) // 60:02d}{int(minutes) % 60:02d}00"


def esc(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def plier(ligne):
    b = ligne.encode("utf-8")
    if len(b) <= 75:
        return ligne
    morceaux, cur, n = [], "", 0
    for ch in ligne:
        l = len(ch.encode("utf-8"))
        if n + l > (74 if morceaux else 75):
            morceaux.append(cur); cur, n = "", 0
        cur += ch; n += l
    morceaux.append(cur)
    return "\r\n ".join(morceaux)


VTZ = ["BEGIN:VTIMEZONE", "TZID:Europe/Paris", "BEGIN:DAYLIGHT", "TZOFFSETFROM:+0100", "TZOFFSETTO:+0200", "TZNAME:CEST",
       "DTSTART:19700329T020000", "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU", "END:DAYLIGHT", "BEGIN:STANDARD",
       "TZOFFSETFROM:+0200", "TZOFFSETTO:+0100", "TZNAME:CET", "DTSTART:19701025T030000",
       "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU", "END:STANDARD", "END:VTIMEZONE"]


def calendriers(pub):
    """{ini: texte .ics} — mêmes événements et mêmes UID que les fichiers téléchargés depuis la page."""
    par_medecin = {}
    for cle, val in pub.get("cases", {}).items():
        d, h, code = cle.split("_", 2)
        for ini in [x.strip().upper() for x in str(val or "").split("/") if x.strip()]:
            par_medecin.setdefault(ini, {}).setdefault(int(d), {})[h] = code
    postes = pub.get("postes", {})
    titre = pub.get("titre", "Planning radiologie")
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = {}
    for ini in sorted(set(par_medecin) | set(pub.get("medecins", []))):
        L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Service de radiologie//Planning//FR", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", f"X-WR-CALNAME:{esc('Planning radio ' + ini)}", "X-WR-TIMEZONE:Europe/Paris",
             "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H", *VTZ]
        for d in sorted(par_medecin.get(ini, {})):
            hs = par_medecin[ini][d]
            if hs.get("M") and hs.get("M") == hs.get("AM"):
                blocs = [(hs["M"], "M", "AM", "journée")]
            else:
                blocs = [(hs[h], h, h, HALF[h]) for h in ("M", "AM") if hs.get(h)]
            for code, h1, h2, lab in blocs:
                p = postes.get(code) or {"label": code, "site": "", "adresse": "", "M": [510, 780], "AM": [810, 1080]}
                jour = jour_date(d)
                lieu = p.get("site", "") + (f", {p['adresse']}" if p.get("adresse") else "")
                L += ["BEGIN:VEVENT", f"UID:{ini}-{jour:%Y%m%d}-{h1}{h2}-{code}@planning-radiologie", f"DTSTAMP:{stamp}",
                      f"DTSTART;TZID=Europe/Paris:{jour:%Y%m%d}T{hhmm(p[h1][0])}",
                      f"DTEND;TZID=Europe/Paris:{jour:%Y%m%d}T{hhmm(p[h2][1])}",
                      f"SUMMARY:{esc(p.get('label', code) + ' — ' + p.get('site', ''))}", f"LOCATION:{esc(lieu)}",
                      f"DESCRIPTION:{esc(f'{titre}. Vacation du {lab} ({code}).')}", "TRANSP:OPAQUE", "END:VEVENT"]
        L.append("END:VCALENDAR")
        out[ini] = "\r\n".join(plier(l) for l in L) + "\r\n"
    return out

