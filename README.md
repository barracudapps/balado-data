# balado-data

Données ouvertes de l'app **Balado** (Barracud'Apps) : lieux touristiques et événements, reconstruits chaque jour
par GitHub Actions à partir de sources ouvertes, puis publiés en JSON statiques compressés sur GitHub Pages :
<https://barracudapps.github.io/balado-data/>.

Ce dépôt est public pour deux raisons :

- GitHub Pages est gratuit pour les dépôts publics.
- La licence ODbL d'OpenStreetMap demande de rendre disponible la base dérivée.

Le dépôt de l'app reste privé.

## Contenu publié

| Chemin | Contenu |
|---|---|
| `v1/countries.json` | Pays disponibles. Aujourd'hui, la Belgique seulement. |
| `v1/categories.json` | Catégories avec leurs valeurs par défaut : intérieur ou extérieur, intensité, âges, coût, durée, sensibilité à la météo. Paliers de popularité. |
| `v1/BE/manifest.json` | Version du jeu, zones (bbox, nombre de fiches, octets, sha256) et comptes par source et par catégorie. |
| `v1/BE/sources.json` | Licence et attribution de chaque source. L'écran « Sources » de l'app affiche ce fichier. |
| `v1/BE/places/<zone>.json.gz` | Fiches des lieux d'une zone. Une zone est un carré de 0,25° de côté. |
| `v1/BE/events/<zone>.json.gz` | Événements des 120 prochains jours dans la zone. |

## Licences

La base est **dérivée d'OpenStreetMap** et publiée sous [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Chaque fiche liste ses sources dans le champ `s`, et chaque source garde sa licence.

| Source | Licence | Attribution |
|---|---|---|
| OpenStreetMap, via Geofabrik | ODbL 1.0 | © OpenStreetMap contributors |
| Wikidata | CC0 1.0 | Wikidata |
| Toerisme Vlaanderen | Modellicentie voor gratis hergebruik v1.0 | Bron: Toerisme Vlaanderen |
| Visit.Brussels – Ville de Bruxelles | CC BY 4.0 | Visit.Brussels – Ville de Bruxelles / Stad Brussel |
| Points Verts ADEPS (FWB) | CC BY 4.0 | Fédération Wallonie-Bruxelles – ADEPS |

Les données ne contiennent aucun texte de Wikipédia (CC BY-SA). L'app ne garde que le titre de l'article.

Le code du pipeline (`tools/`) n'est pas sous licence libre : © Barracud'Apps, tous droits réservés.
Il est copié depuis le dépôt de l'app par `tools/sync_data_repo.sh`. Ne pas le modifier ici.

## Lancer localement

```bash
brew install osmium-tool          # ou : apt install osmium-tool
python3 -m unittest discover -s tools/tests
python3 tools/build.py --country BE --out site --work /tmp/balado-work --audit /tmp/audit.json
```
