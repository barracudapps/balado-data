"""Source « Musea in Nederland » de la Rijksdienst voor het Cultureel Erfgoed (RCE), Pays-Bas.

Jeu du Nationaal Georegister (fiche 251efc75-bdae-4c9b-b1d5-7a0166bc248e) : 629 musées (registre des musées et
musées non enregistrés répondant aux critères RCE/CBS). Licence : Public Domain Mark 1.0 (« Geen beperkingen »),
lue dans les métadonnées. Service WFS public, sans clé.
"""
import datetime

from .common import http_json, r5

WFS = "https://services.rce.geovoorziening.nl/Veiligheid_van_Erfgoed/wfs"


def fetch(log=print):
    data = http_json(WFS, params={"service": "WFS", "version": "2.0.0", "request": "GetFeature",
                                  "typeNames": "Veiligheid_van_Erfgoed:overzichtmusea",
                                  "outputFormat": "application/json", "srsName": "EPSG:4326"})
    out = {}
    for f in data.get("features", []):
        p = f.get("properties") or {}
        g = f.get("geometry") or {}
        if g.get("type") != "Point" or not p.get("Museum"):
            continue
        lon, lat = g["coordinates"][:2]
        sid = "%s-%s%s" % (p.get("Pc6") or "", p.get("Huisnummer") or "", p.get("HnrToev") or "")
        sid = sid.strip("-") or str(len(out))
        if sid in out:
            sid = "%s-%d" % (sid, len(out))
        rec = {"src": "rce", "sid": sid, "n": {"nl": p["Museum"].strip()}, "c": ["museum"],
               "lat": r5(lat), "lon": r5(lon)}
        if p.get("Woonplaats"):
            rec["city"] = p["Woonplaats"]
        out[sid] = rec
    log("  rce : %d musées" % len(out))
    return out, datetime.date.today().isoformat()
