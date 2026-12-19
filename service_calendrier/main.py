"""Cloud Function à déployer séparément, exclusivement après validation du projet test."""
from firebase_functions import https_fn, options
from firebase_admin import initialize_app, firestore
from access import calendrier_prive

initialize_app()

HEADERS = {"Cache-Control": "private, no-store, max-age=0", "Pragma": "no-cache",
           "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff"}


@https_fn.on_request(region="europe-west1", max_instances=3, memory=options.MemoryOption.MB_256)
def calendrier(req: https_fn.Request) -> https_fn.Response:
    if req.method not in ("GET", "HEAD"):
        return https_fn.Response(status=405, headers={**HEADERS, "Allow": "GET, HEAD"})
    def lire(path):
        s = firestore.client().document(path).get()
        return s.to_dict() if s.exists else None
    try:
        # Pas de trace applicative de l'adresse secrète, des initiales ou du calendrier.
        contenu = calendrier_prive(req.args.get("uid", ""), req.args.get("t", ""), lire)
    except Exception:
        return https_fn.Response(status=503, headers=HEADERS)
    if contenu is None:
        return https_fn.Response(status=404, headers=HEADERS)
    return https_fn.Response(contenu if req.method == "GET" else "", status=200,
                             headers={**HEADERS, "Content-Type": "text/calendar; charset=utf-8"})
