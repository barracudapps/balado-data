"""Registre des sources : licence, attribution exigée, liens. Publié tel quel dans sources.json et affiché par
l'écran « Sources » de l'app. Toute nouvelle source DOIT être ajoutée ici avant d'être ingérée."""

SOURCES = {
    "osm": {
        "name": "OpenStreetMap",
        "licence": "ODbL-1.0",
        "licence_url": "https://opendatacommons.org/licenses/odbl/1-0/",
        "attribution": "© OpenStreetMap contributors",
        "url": "https://www.openstreetmap.org/copyright",
        "via": "Geofabrik (download.geofabrik.de)",
        "share_alike": True,
    },
    "wd": {
        "name": "Wikidata",
        "licence": "CC0-1.0",
        "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "attribution": "Wikidata",
        "url": "https://www.wikidata.org/",
        "share_alike": False,
    },
    "tvl": {
        "name": "Toerisme Vlaanderen",
        "licence": "Modellicentie voor gratis hergebruik v1.0",
        "licence_url": "https://www.vlaanderen.be/digitaal-vlaanderen/onze-diensten-en-platformen/open-data/"
                       "voorwaarden-voor-het-hergebruik-van-overheidsinformatie/modellicentie-gratis-hergebruik",
        "attribution": "Bron: Toerisme Vlaanderen",
        "url": "https://linked.toerismevlaanderen.be/",
        "share_alike": False,
        "official": True,
    },
    "vbx": {
        "name": "visit.brussels – Ville de Bruxelles",
        "licence": "CC-BY-4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Visit.Brussels – Ville de Bruxelles / Stad Brussel (opendata.brussels.be)",
        "url": "https://opendata.brussels.be/explore/dataset/lieux_culturels_touristiques_evenementiels_visitbrussels_vbx/",
        "share_alike": False,
        "official": True,
    },
    "adeps": {
        "name": "Points Verts de l'ADEPS – Fédération Wallonie-Bruxelles",
        "licence": "CC-BY-4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Fédération Wallonie-Bruxelles – ADEPS, Points Verts (www.odwb.be)",
        "url": "https://www.odwb.be/explore/dataset/points-verts-de-ladeps/",
        "share_alike": False,
    },
    "dt": {
        "name": "DATAtourisme – ADN Tourisme",
        "licence": "Licence Ouverte / Open Licence 2.0 (Etalab)",
        "licence_url": "https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf",
        # La Licence Ouverte demande la source et la date de dernière mise à jour (complétée à la publication).
        "attribution": "DATAtourisme (ADN Tourisme et offices de tourisme producteurs), données téléchargées sur "
                       "data.gouv.fr",
        "url": "https://www.data.gouv.fr/datasets/5b598be088ee387c0c353714/",
        "share_alike": False,
        "official": True,
    },
    "lft": {
        "name": "Luxembourg for Tourism (LFT)",
        "licence": "CC-BY-4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Luxembourg for Tourism GIE – Base de données nationale des attractions touristiques "
                       "(data.public.lu)",
        "url": "https://data.public.lu/datasets/67d056bf170ef1d77ac71f90/",
        "share_alike": False,
        "official": True,
    },
    "rce": {
        "name": "Rijksdienst voor het Cultureel Erfgoed – Musea in Nederland",
        "licence": "Public Domain Mark 1.0",
        "licence_url": "https://creativecommons.org/publicdomain/mark/1.0/",
        "attribution": "Bron: Rijksdienst voor het Cultureel Erfgoed (Nationaal Georegister)",
        "url": "https://www.nationaalgeoregister.nl/geonetwork/srv/api/records/251efc75-bdae-4c9b-b1d5-7a0166bc248e",
        "share_alike": False,
        "official": True,
    },
}

# Sources officielles : signal « base touristique officielle » dans la popularité (dedup.popularity).
OFFICIAL = set(k for k, v in SOURCES.items() if v.get("official"))

# Sources utilisées par l'app mais pas par le pipeline (affichées aussi dans l'écran « Sources »).
RUNTIME_SOURCES = {
    "metno": {
        "name": "MET Norway (Locationforecast 2.0)",
        "licence": "CC-BY-4.0 / NLOD-2.0",
        "licence_url": "https://api.met.no/doc/License",
        "attribution": "Données météo : MET Norway",
        "url": "https://api.met.no/",
    },
    "irm": {
        "name": "IRM-KMI (avertissements météo)",
        "licence": "CC-BY-4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Avertissements : Institut royal météorologique de Belgique",
        "url": "https://opendata.meteo.be/",
        "countries": ["BE"],
    },
    "dwd": {
        "name": "Deutscher Wetterdienst (Unwetterwarnungen)",
        "licence": "CC-BY-4.0",
        "licence_url": "https://www.dwd.de/EN/service/legal_notice/legal_notice_node.html",
        "attribution": "Warnungen: Quelle Deutscher Wetterdienst; Gemeindegrenzen © GeoBasis-DE / BKG",
        "url": "https://www.dwd.de/warnungen",
        "countries": ["DE"],
    },
    "meteolux": {
        "name": "MeteoLux (avertissements météo)",
        "licence": "CC0-1.0",
        "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "attribution": "Avertissements : MeteoLux, Administration de la navigation aérienne",
        "url": "https://www.meteolux.lu/",
        "countries": ["LU"],
    },
    "wikipedia": {
        "name": "Wikipédia (résumés à la demande)",
        "licence": "CC-BY-SA-4.0",
        "licence_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "attribution": "Texte : Wikipédia, auteurs de l'article (lien vers l'article)",
        "url": "https://www.wikipedia.org/",
    },
    "commons": {
        "name": "Wikimedia Commons (images)",
        "licence": "Licence propre à chaque image (affichée avec l'image)",
        "licence_url": "https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia",
        "attribution": "Auteur et licence affichés sous chaque image",
        "url": "https://commons.wikimedia.org/",
    },
    "openfreemap": {
        "name": "OpenFreeMap (fond de carte)",
        "licence": "Données ODbL (OpenStreetMap), service gratuit sans clé",
        "licence_url": "https://openfreemap.org/tos/",
        "attribution": "OpenFreeMap © OpenMapTiles Data from OpenStreetMap",
        "url": "https://openfreemap.org/",
    },
}


def sources_document(used_counts, cfg=None, updated=None):
    """sources.json d'un pays : licences, attributions et nombre de fiches par source pour l'écran « Sources ».
    `updated` : date de mise à jour de chaque source (la Licence Ouverte l'exige dans l'attribution)."""
    cc = (cfg or {}).get("country")
    keys = (cfg or {}).get("sources") or list(SOURCES)
    data = {}
    for key in keys:
        d = {k: v for k, v in SOURCES[key].items() if k != "official"}
        d["records"] = used_counts.get(key, 0)
        if updated and updated.get(key):
            d["updated"] = updated[key]
        data[key] = d
    runtime = {k: v for k, v in RUNTIME_SOURCES.items() if not cc or cc in v.get("countries", [cc])}
    return {
        "v": 1,
        "country": cc,
        "database_licence": "ODbL-1.0",
        "database_notice": "Base Balado : dérivée d'OpenStreetMap, publiée sous ODbL 1.0. Chaque fiche garde la "
                           "licence de ses sources (champ s).",
        "data": data,
        "runtime": runtime,
    }
