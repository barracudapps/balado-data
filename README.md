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
| `v1/countries.json` | Pays disponibles : Belgique, France, Luxembourg, Allemagne, Pays-Bas, puis (depuis décembre 2026) Suisse, Autriche, Italie, Espagne (péninsule et Baléares), Portugal (continent), Royaume-Uni et Danemark, puis (1.6.0) Irlande, Canaries (avec l'Espagne), Madère et Açores (avec le Portugal) (version, nombre de fiches, taille, fuseau s'il diffère de Bruxelles, `tz_islands` pour les Canaries et les Açores). |
| `v1/categories.json` | Catégories avec leurs valeurs par défaut : intérieur ou extérieur, intensité, âges, coût, durée, sensibilité à la météo. Paliers de popularité. |
| `v1/<CC>/manifest.json` | Pour chaque pays (`BE`, `FR`, `LU`, `DE`, `NL`, `CH`, `AT`, `IT`, `ES`, `PT`, `GB`, `DK`, `IE`) : version du jeu, zones (bbox, nombre de fiches, octets, sha256), comptes par source et par catégorie, durées des étapes. |
| `v1/<CC>/sources.json` | Licence, attribution et date de mise à jour de chaque source du pays. L'écran « Sources » de l'app affiche ce fichier. |
| `v1/<CC>/places/<zone>.json.gz` | Fiches des lieux d'une zone. Une zone est un carré de 0,25° de côté. |
| `v1/<CC>/events/<zone>.json.gz` | Événements des 120 prochains jours dans la zone. |
| `v1/<CC>/roads.json.gz` | Squelette du réseau routier principal (autoroutes, voies rapides, routes principales) et aires d'autoroute, pour calculer un trajet sur l'appareil. Listé dans `manifest.json` › `extras` avec son sha256. |
| `v1/<CC>/trails.json.gz` | Itinéraires balisés nommés (promenades, vélo, VTT) et réseau cyclable à points-nœuds. Listé dans `extras`. |

Chaque fiche appartient à un seul pays (frontières Natural Earth, `tools/config/borders.json`).

## Publication

Le workflow `daily-data` lance un job par pays (matrice), puis assemble le site (`tools/assemble.py`) et le publie
sur Pages. Un pays dont le job échoue garde sa version en ligne, vérifiée par ses empreintes sha256. Le site doit
rester sous 900 Mo (limite de GitHub Pages : 1 Go).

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
| DATAtourisme (France), exports data.gouv.fr | Licence Ouverte 2.0 (Etalab) | DATAtourisme (ADN Tourisme et offices de tourisme producteurs), avec la date de mise à jour |
| Luxembourg for Tourism (data.public.lu) | CC BY 4.0 | Luxembourg for Tourism GIE |
| RCE – Musea in Nederland (Nationaal Georegister) | Public Domain Mark 1.0 | Rijksdienst voor het Cultureel Erfgoed |

Les données ne contiennent aucun texte de Wikipédia (CC BY-SA). L'app ne garde que le titre de l'article.

Le code du pipeline (`tools/`) n'est pas sous licence libre : © Barracud'Apps, tous droits réservés.
Il est copié depuis le dépôt de l'app par `tools/sync_data_repo.sh`. Ne pas le modifier ici.

## Lancer localement

```bash
brew install osmium-tool          # ou : apt install osmium-tool
python3 -m unittest discover -s tools/tests
python3 tools/build.py --country LU --out site --work /tmp/balado-work --audit /tmp/audit.json
python3 tools/assemble.py --artifacts artifacts --out site   # assemble les sorties site-<CC>/ des jobs
```
