"""Catégories Balado (identifiants stables) et valeurs par défaut utilisées par le moteur de recommandation.

Chaque catégorie porte des valeurs par défaut ; une fiche ne les surcharge que si une source donne le fait
(ex. OSM fee=no, wheelchair=yes). Le fichier categories.json publié en est la copie exacte.

Champs :
  g   groupe (culture, nature, family, sport, leisure, food, event)
  io  i = intérieur, o = extérieur, m = mixte
  int intensité physique 1 (calme) .. 3 (sportif)
  age [âge minimal conseillé, âge maximal pertinent] (99 = sans limite)
  cost 0 gratuit, 1 <= 10 EUR, 2 <= 25 EUR, 3 > 25 EUR (par personne, estimation)
  dur durée typique en minutes
  wx  sensibilité météo 0 indifférente, 1 sensible, 2 très sensible (pluie, vent, froid)
"""

CATEGORIES = {
    # Culture
    "museum": {"g": "culture", "io": "i", "int": 1, "age": [6, 99], "cost": 2, "dur": 120, "wx": 0,
               "l": {"fr": "Musée", "nl": "Museum", "en": "Museum", "de": "Museum"}},
    "gallery": {"g": "culture", "io": "i", "int": 1, "age": [8, 99], "cost": 1, "dur": 60, "wx": 0,
                "l": {"fr": "Galerie d'art", "nl": "Kunstgalerie", "en": "Art gallery", "de": "Kunstgalerie"}},
    "science": {"g": "culture", "io": "i", "int": 1, "age": [4, 99], "cost": 2, "dur": 150, "wx": 0,
                "l": {"fr": "Science et découverte", "nl": "Wetenschap", "en": "Science centre", "de": "Wissenschaft"}},
    "castle": {"g": "culture", "io": "m", "int": 1, "age": [0, 99], "cost": 2, "dur": 120, "wx": 1,
               "l": {"fr": "Château", "nl": "Kasteel", "en": "Castle", "de": "Schloss"}},
    "heritage": {"g": "culture", "io": "o", "int": 1, "age": [0, 99], "cost": 0, "dur": 30, "wx": 1,
                 "l": {"fr": "Patrimoine", "nl": "Erfgoed", "en": "Heritage", "de": "Kulturerbe"}},
    "religious": {"g": "culture", "io": "i", "int": 1, "age": [0, 99], "cost": 0, "dur": 30, "wx": 0,
                  "l": {"fr": "Édifice religieux", "nl": "Religieus erfgoed", "en": "Religious site",
                        "de": "Sakralbau"}},
    "ruins": {"g": "culture", "io": "o", "int": 2, "age": [0, 99], "cost": 0, "dur": 45, "wx": 1,
              "l": {"fr": "Ruines", "nl": "Ruïne", "en": "Ruins", "de": "Ruine"}},
    "memorial": {"g": "culture", "io": "o", "int": 1, "age": [10, 99], "cost": 0, "dur": 30, "wx": 1,
                 "l": {"fr": "Mémorial", "nl": "Gedenkplaats", "en": "Memorial", "de": "Gedenkstätte"}},
    "mill": {"g": "culture", "io": "o", "int": 1, "age": [0, 99], "cost": 0, "dur": 30, "wx": 1,
             "l": {"fr": "Moulin", "nl": "Molen", "en": "Mill", "de": "Mühle"}},
    "tower": {"g": "culture", "io": "o", "int": 2, "age": [4, 99], "cost": 1, "dur": 45, "wx": 2,
              "l": {"fr": "Tour et belvédère", "nl": "Toren", "en": "Tower", "de": "Turm"}},
    "artwork": {"g": "culture", "io": "o", "int": 1, "age": [0, 99], "cost": 0, "dur": 10, "wx": 1,
                "l": {"fr": "Art public", "nl": "Publieke kunst", "en": "Public art", "de": "Kunst im Freien"}},
    "theatre": {"g": "culture", "io": "i", "int": 1, "age": [6, 99], "cost": 2, "dur": 150, "wx": 0,
                "l": {"fr": "Théâtre", "nl": "Theater", "en": "Theatre", "de": "Theater"}},
    "cinema": {"g": "leisure", "io": "i", "int": 1, "age": [3, 99], "cost": 2, "dur": 130, "wx": 0,
               "l": {"fr": "Cinéma", "nl": "Bioscoop", "en": "Cinema", "de": "Kino"}},
    "arts_centre": {"g": "culture", "io": "i", "int": 1, "age": [0, 99], "cost": 1, "dur": 90, "wx": 0,
                    "l": {"fr": "Centre culturel", "nl": "Cultureel centrum", "en": "Arts centre",
                          "de": "Kulturzentrum"}},
    "planetarium": {"g": "culture", "io": "i", "int": 1, "age": [5, 99], "cost": 2, "dur": 90, "wx": 0,
                    "l": {"fr": "Planétarium", "nl": "Planetarium", "en": "Planetarium", "de": "Planetarium"}},
    # Nature
    "viewpoint": {"g": "nature", "io": "o", "int": 1, "age": [0, 99], "cost": 0, "dur": 20, "wx": 2,
                  "l": {"fr": "Point de vue", "nl": "Uitzichtpunt", "en": "Viewpoint", "de": "Aussichtspunkt"}},
    "park": {"g": "nature", "io": "o", "int": 1, "age": [0, 99], "cost": 0, "dur": 60, "wx": 2,
             "l": {"fr": "Parc", "nl": "Park", "en": "Park", "de": "Park"}},
    "garden": {"g": "nature", "io": "o", "int": 1, "age": [0, 99], "cost": 1, "dur": 60, "wx": 2,
               "l": {"fr": "Jardin", "nl": "Tuin", "en": "Garden", "de": "Garten"}},
    "nature": {"g": "nature", "io": "o", "int": 2, "age": [0, 99], "cost": 0, "dur": 120, "wx": 2,
               "l": {"fr": "Réserve naturelle", "nl": "Natuurgebied", "en": "Nature reserve",
                     "de": "Naturschutzgebiet"}},
    "waterfall": {"g": "nature", "io": "o", "int": 2, "age": [0, 99], "cost": 0, "dur": 45, "wx": 2,
                  "l": {"fr": "Cascade", "nl": "Waterval", "en": "Waterfall", "de": "Wasserfall"}},
    "cave": {"g": "nature", "io": "m", "int": 2, "age": [4, 99], "cost": 2, "dur": 90, "wx": 0,
             "l": {"fr": "Grotte", "nl": "Grot", "en": "Cave", "de": "Höhle"}},
    "beach": {"g": "nature", "io": "o", "int": 1, "age": [0, 99], "cost": 0, "dur": 180, "wx": 2,
              "l": {"fr": "Plage", "nl": "Strand", "en": "Beach", "de": "Strand"}},
    "picnic": {"g": "nature", "io": "o", "int": 1, "age": [0, 99], "cost": 0, "dur": 60, "wx": 2,
               "l": {"fr": "Aire de pique-nique", "nl": "Picknickplaats", "en": "Picnic site",
                     "de": "Picknickplatz"}},
    # Famille
    "zoo": {"g": "family", "io": "o", "int": 2, "age": [0, 99], "cost": 3, "dur": 240, "wx": 1,
            "l": {"fr": "Zoo et parc animalier", "nl": "Dierentuin", "en": "Zoo", "de": "Zoo"}},
    "aquarium": {"g": "family", "io": "i", "int": 1, "age": [0, 99], "cost": 3, "dur": 120, "wx": 0,
                 "l": {"fr": "Aquarium", "nl": "Aquarium", "en": "Aquarium", "de": "Aquarium"}},
    "theme_park": {"g": "family", "io": "o", "int": 2, "age": [3, 99], "cost": 3, "dur": 360, "wx": 2,
                   "l": {"fr": "Parc d'attractions", "nl": "Pretpark", "en": "Theme park", "de": "Freizeitpark"}},
    "playground": {"g": "family", "io": "o", "int": 2, "age": [1, 12], "cost": 0, "dur": 60, "wx": 2,
                   "l": {"fr": "Plaine de jeux", "nl": "Speeltuin", "en": "Playground", "de": "Spielplatz"}},
    "farm": {"g": "family", "io": "o", "int": 1, "age": [0, 99], "cost": 1, "dur": 90, "wx": 1,
             "l": {"fr": "Ferme pédagogique", "nl": "Kinderboerderij", "en": "Petting farm",
                   "de": "Streichelzoo"}},
    "water_park": {"g": "family", "io": "m", "int": 2, "age": [3, 99], "cost": 3, "dur": 240, "wx": 1,
                   "l": {"fr": "Parc aquatique", "nl": "Waterpark", "en": "Water park", "de": "Wasserpark"}},
    "attraction": {"g": "leisure", "io": "m", "int": 1, "age": [0, 99], "cost": 1, "dur": 60, "wx": 1,
                   "l": {"fr": "Attraction", "nl": "Attractie", "en": "Attraction", "de": "Attraktion"}},
    # Sport et loisirs
    "swimming": {"g": "sport", "io": "i", "int": 2, "age": [0, 99], "cost": 1, "dur": 120, "wx": 0,
                 "l": {"fr": "Piscine", "nl": "Zwembad", "en": "Swimming pool", "de": "Schwimmbad"}},
    "swim_outdoor": {"g": "sport", "io": "o", "int": 2, "age": [3, 99], "cost": 1, "dur": 180, "wx": 2,
                     "l": {"fr": "Baignade", "nl": "Zwemvijver", "en": "Outdoor swimming", "de": "Badestelle"}},
    "climbing": {"g": "sport", "io": "i", "int": 3, "age": [6, 99], "cost": 2, "dur": 120, "wx": 0,
                 "l": {"fr": "Escalade", "nl": "Klimmen", "en": "Climbing", "de": "Klettern"}},
    "trampoline": {"g": "sport", "io": "i", "int": 3, "age": [4, 99], "cost": 2, "dur": 90, "wx": 0,
                   "l": {"fr": "Trampoline park", "nl": "Trampolinepark", "en": "Trampoline park",
                         "de": "Trampolinpark"}},
    "ice_rink": {"g": "sport", "io": "i", "int": 2, "age": [4, 99], "cost": 2, "dur": 90, "wx": 0,
                 "l": {"fr": "Patinoire", "nl": "Schaatsbaan", "en": "Ice rink", "de": "Eisbahn"}},
    "minigolf": {"g": "leisure", "io": "o", "int": 1, "age": [5, 99], "cost": 1, "dur": 60, "wx": 2,
                 "l": {"fr": "Minigolf", "nl": "Minigolf", "en": "Mini golf", "de": "Minigolf"}},
    "escape_game": {"g": "leisure", "io": "i", "int": 1, "age": [10, 99], "cost": 3, "dur": 75, "wx": 0,
                    "l": {"fr": "Escape game", "nl": "Escape room", "en": "Escape room", "de": "Escape Room"}},
    "bowling": {"g": "leisure", "io": "i", "int": 1, "age": [5, 99], "cost": 2, "dur": 90, "wx": 0,
                "l": {"fr": "Bowling", "nl": "Bowling", "en": "Bowling", "de": "Bowling"}},
    "riding": {"g": "sport", "io": "o", "int": 3, "age": [8, 99], "cost": 3, "dur": 90, "wx": 2,
               "l": {"fr": "Équitation", "nl": "Paardrijden", "en": "Horse riding", "de": "Reiten"}},
    # Gourmandise et marchés
    "brewery": {"g": "food", "io": "i", "int": 1, "age": [18, 99], "cost": 2, "dur": 90, "wx": 0,
                "l": {"fr": "Brasserie artisanale", "nl": "Brouwerij", "en": "Brewery", "de": "Brauerei"}},
    "market": {"g": "food", "io": "o", "int": 1, "age": [0, 99], "cost": 0, "dur": 60, "wx": 2,
               "l": {"fr": "Marché", "nl": "Markt", "en": "Market", "de": "Markt"}},
    # Événements (agenda)
    "ev_walk": {"g": "event", "io": "o", "int": 2, "age": [0, 99], "cost": 0, "dur": 180, "wx": 2,
                "l": {"fr": "Marche balisée", "nl": "Wandeling", "en": "Guided walk", "de": "Wanderung"}},
    "ev_festival": {"g": "event", "io": "o", "int": 1, "age": [0, 99], "cost": 2, "dur": 240, "wx": 2,
                    "l": {"fr": "Festival et fête", "nl": "Festival", "en": "Festival", "de": "Festival"}},
    "ev_concert": {"g": "event", "io": "m", "int": 1, "age": [0, 99], "cost": 2, "dur": 150, "wx": 1,
                   "l": {"fr": "Concert", "nl": "Concert", "en": "Concert", "de": "Konzert"}},
    "ev_show": {"g": "event", "io": "i", "int": 1, "age": [0, 99], "cost": 2, "dur": 120, "wx": 0,
                "l": {"fr": "Spectacle", "nl": "Voorstelling", "en": "Show", "de": "Aufführung"}},
    "ev_expo": {"g": "event", "io": "i", "int": 1, "age": [0, 99], "cost": 1, "dur": 90, "wx": 0,
                "l": {"fr": "Exposition", "nl": "Tentoonstelling", "en": "Exhibition", "de": "Ausstellung"}},
    "ev_market": {"g": "event", "io": "o", "int": 1, "age": [0, 99], "cost": 0, "dur": 90, "wx": 2,
                  "l": {"fr": "Marché et brocante", "nl": "Markt en rommelmarkt", "en": "Market and flea market",
                        "de": "Markt und Flohmarkt"}},
    "ev_kids": {"g": "event", "io": "m", "int": 1, "age": [2, 12], "cost": 1, "dur": 120, "wx": 1,
                "l": {"fr": "Activité enfants", "nl": "Kinderactiviteit", "en": "Kids activity",
                      "de": "Kinderaktivität"}},
    "ev_sport": {"g": "event", "io": "o", "int": 3, "age": [6, 99], "cost": 1, "dur": 180, "wx": 2,
                 "l": {"fr": "Événement sportif", "nl": "Sportevenement", "en": "Sports event",
                       "de": "Sportveranstaltung"}},
    "ev_other": {"g": "event", "io": "m", "int": 1, "age": [0, 99], "cost": 1, "dur": 120, "wx": 1,
                 "l": {"fr": "Événement", "nl": "Evenement", "en": "Event", "de": "Veranstaltung"}},
}

GROUP_LABELS = {
    "culture": {"fr": "Culture", "nl": "Cultuur", "en": "Culture", "de": "Kultur"},
    "nature": {"fr": "Nature", "nl": "Natuur", "en": "Nature", "de": "Natur"},
    "family": {"fr": "En famille", "nl": "Met het gezin", "en": "Family", "de": "Familie"},
    "sport": {"fr": "Sport", "nl": "Sport", "en": "Sport", "de": "Sport"},
    "leisure": {"fr": "Loisirs", "nl": "Vrije tijd", "en": "Leisure", "de": "Freizeit"},
    "food": {"fr": "Saveurs", "nl": "Smaken", "en": "Food & drink", "de": "Genuss"},
    "event": {"fr": "Agenda", "nl": "Agenda", "en": "Events", "de": "Veranstaltungen"},
}

# Paliers de popularité, de « incontournable » à « pépite cachée ».
TIERS = {
    "must": {"fr": "Incontournable", "nl": "Must-see", "en": "Must-see", "de": "Muss man sehen"},
    "popular": {"fr": "Populaire", "nl": "Populair", "en": "Popular", "de": "Beliebt"},
    "local": {"fr": "Coin sympa", "nl": "Lokale tip", "en": "Local favourite", "de": "Lokaler Tipp"},
    "gem": {"fr": "Pépite cachée", "nl": "Verborgen parel", "en": "Hidden gem", "de": "Geheimtipp"},
}


# 1.5.0 : libellés italiens et espagnols (langues d'interface ajoutées), fusionnés dans les dictionnaires ci-dessus.
_IT_ES = {
    "museum": ("Museo", "Museo"), "gallery": ("Galleria d'arte", "Galería de arte"),
    "science": ("Scienza e scoperta", "Ciencia y descubrimiento"), "castle": ("Castello", "Castillo"),
    "heritage": ("Patrimonio", "Patrimonio"), "religious": ("Edificio religioso", "Edificio religioso"),
    "ruins": ("Rovine", "Ruinas"), "memorial": ("Memoriale", "Memorial"), "mill": ("Mulino", "Molino"),
    "tower": ("Torre e belvedere", "Torre y mirador"), "artwork": ("Arte pubblica", "Arte público"),
    "theatre": ("Teatro", "Teatro"), "cinema": ("Cinema", "Cine"), "arts_centre": ("Centro culturale", "Centro cultural"),
    "planetarium": ("Planetario", "Planetario"), "viewpoint": ("Punto panoramico", "Mirador"), "park": ("Parco", "Parque"),
    "garden": ("Giardino", "Jardín"), "nature": ("Riserva naturale", "Reserva natural"), "waterfall": ("Cascata", "Cascada"),
    "cave": ("Grotta", "Cueva"), "beach": ("Spiaggia", "Playa"), "picnic": ("Area picnic", "Zona de pícnic"),
    "zoo": ("Zoo e parco faunistico", "Zoo y parque de animales"), "aquarium": ("Acquario", "Acuario"),
    "theme_park": ("Parco divertimenti", "Parque de atracciones"), "playground": ("Parco giochi", "Parque infantil"),
    "farm": ("Fattoria didattica", "Granja escuela"), "water_park": ("Parco acquatico", "Parque acuático"),
    "attraction": ("Attrazione", "Atracción"), "swimming": ("Piscina", "Piscina"),
    "swim_outdoor": ("Balneazione", "Baño al aire libre"), "climbing": ("Arrampicata", "Escalada"),
    "trampoline": ("Trampoline park", "Parque de camas elásticas"), "ice_rink": ("Pista di pattinaggio", "Pista de hielo"),
    "minigolf": ("Minigolf", "Minigolf"), "escape_game": ("Escape room", "Escape room"), "bowling": ("Bowling", "Bolera"),
    "riding": ("Equitazione", "Equitación"), "brewery": ("Birrificio artigianale", "Cervecería artesanal"),
    "market": ("Mercato", "Mercado"), "ev_walk": ("Camminata guidata", "Marcha guiada"),
    "ev_festival": ("Festival e feste", "Festival y fiesta"), "ev_concert": ("Concerto", "Concierto"),
    "ev_show": ("Spettacolo", "Espectáculo"), "ev_expo": ("Mostra", "Exposición"),
    "ev_market": ("Mercato e mercatino", "Mercado y rastro"), "ev_kids": ("Attività per bambini", "Actividad infantil"),
    "ev_sport": ("Evento sportivo", "Evento deportivo"), "ev_other": ("Evento", "Evento"),
    # groupes
    "g:culture": ("Cultura", "Cultura"), "g:nature": ("Natura", "Naturaleza"), "g:family": ("In famiglia", "En familia"),
    "g:sport": ("Sport", "Deporte"), "g:leisure": ("Tempo libero", "Ocio"), "g:food": ("Sapori", "Sabores"),
    "g:event": ("Eventi", "Agenda"),
    # paliers
    "t:must": ("Imperdibile", "Imprescindible"), "t:popular": ("Popolare", "Popular"),
    "t:local": ("Angolo del posto", "Rincón local"), "t:gem": ("Gemma nascosta", "Joya escondida"),
}
for _k, (_it, _es) in _IT_ES.items():
    _d = GROUP_LABELS[_k[2:]] if _k.startswith("g:") else TIERS[_k[2:]] if _k.startswith("t:") else CATEGORIES[_k]["l"]
    _d["it"], _d["es"] = _it, _es

# « Pépite cachée » : peu connue (pop < 0,40) mais digne d'un détour.
# - NATURE_GEMS : coins naturels ou insolites, pépites même sans notoriété mesurable ;
# - GEM_CATEGORIES : pépites seulement avec un minimum de notoriété (pop >= 0,10 : fiche Wikidata, base officielle…).
NATURE_GEMS = {"viewpoint", "waterfall", "cave", "ruins", "mill", "tower", "nature", "swim_outdoor"}
GEM_CATEGORIES = NATURE_GEMS | {"garden", "artwork", "museum", "farm", "heritage", "brewery", "religious", "castle",
                                "gallery", "memorial"}

MUST_MIN = 0.70
POPULAR_MIN = 0.40
GEM_MIN = 0.10


def tier_for(pop, cats):
    """Palier à partir du score de popularité 0..1 (voir docs/SPEC.md, « Popularité »)."""
    if pop >= MUST_MIN:
        return "must"
    if pop >= POPULAR_MIN:
        return "popular"
    main = cats[0] if cats else None
    if main in NATURE_GEMS:
        return "gem"
    if main in GEM_CATEGORIES and pop >= GEM_MIN:
        return "gem"
    return "local"


def categories_document():
    """Contenu de categories.json publié (lu tel quel par l'app)."""
    return {"v": 1, "categories": CATEGORIES, "groups": GROUP_LABELS, "tiers": TIERS}
