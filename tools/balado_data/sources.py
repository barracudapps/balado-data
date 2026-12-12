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
    },
    "vbx": {
        "name": "visit.brussels – Ville de Bruxelles",
        "licence": "CC-BY-4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Visit.Brussels – Ville de Bruxelles / Stad Brussel (opendata.brussels.be)",
        "url": "https://opendata.brussels.be/explore/dataset/lieux_culturels_touristiques_evenementiels_visitbrussels_vbx/",
        "share_alike": False,
    },
    "adeps": {
        "name": "Points Verts de l'ADEPS – Fédération Wallonie-Bruxelles",
        "licence": "CC-BY-4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": "Fédération Wallonie-Bruxelles – ADEPS, Points Verts (www.odwb.be)",
        "url": "https://www.odwb.be/explore/dataset/points-verts-de-ladeps/",
        "share_alike": False,
    },
}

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


def sources_document(used_counts):
    """sources.json : licences, attributions et nombre de fiches par source pour l'écran « Sources »."""
    data = {}
    for key, meta in SOURCES.items():
        d = dict(meta)
        d["records"] = used_counts.get(key, 0)
        data[key] = d
    return {
        "v": 1,
        "database_licence": "ODbL-1.0",
        "database_notice": "Base Balado : dérivée d'OpenStreetMap, publiée sous ODbL 1.0. Chaque fiche garde la "
                           "licence de ses sources (champ s).",
        "data": data,
        "runtime": RUNTIME_SOURCES,
    }
