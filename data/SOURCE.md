# Source des données

## Jeu de données

- **Nom :** Prix des carburants en France, flux instantané v2 (version améliorée)
- **URL :** https://www.data.gouv.fr/datasets/prix-des-carburants-en-france-flux-instantane-v2-amelioree
- **Date de récupération :** 28 novembre 2026
- **Dernière mise à jour de la source (à la date de récupération) :** 28 novembre 2026
- **Éditeur :** DGCCRF
- **Diffuseur :** Ministères économiques et financiers
- **Administrateur de la plateforme :** data.economie.gouv.fr
- **Licence :** Licence Ouverte 2.0
- **Fichier utilisé :** `carburants_brut_2026-11-28.csv` (CSV)
- **Lien direct de téléchargement :** https://www.data.gouv.fr/api/1/datasets/r/edd67f5b-46d0-4663-9de9-e5db1c880160
- **Taille du fichier :** 18.7 Mo

## Description

Une ligne par station-service ouverte référencée sur prix-carburants.gouv.fr :
localisation, carburants proposés, derniers prix déclarés avec leur date de
mise à jour, ruptures éventuelles et services. Les noms et marques des
stations ne figurent pas dans les données publiques.

## Dimensions (vérifiées)

9 828 lignes × 47 colonnes. Identifiant `id` unique.
Aucune station d'outre-mer (latitudes 41,4° à 51,1°, longitudes -4,7° à 9,5°).

## Description des colonnes

| Colonne(s) | Rôle | Remarques |
|---|---|---|
| `id` | Identifiant de la station | Unique (vérifié) |
| `latitude`, `longitude` | Position | Encodés en degrés × 100 000 vérifié sur les 9 828 lignes |
| `geom` | Position au format texte « lat, lon » | En degrés |
| `Code postal`, `Adresse`, `Ville` | Localisation administrative | `Adresse` conservée pour permettre à l'utilisateur de repérer une station (aucun nom ni marque dans les données) |
| `Département`, `code_departement`, `Région`, `code_region` | Rattachement territorial | 4 lignes sans ville ni région |
| `pop` | Type de point de vente | Valeurs R (9 392) et A (436). Route / autoroute : **à confirmer** |
| `Prix <carburant>` et `Prix <carburant> mis à jour le` | Dernier prix déclaré (€/L) et sa date | 6 carburants : Gazole, SP95, E10, SP98, E85, GPLc |
| `Type rupture <carburant>`, `Début rupture <carburant> (si temporaire)` | Rupture par carburant | Valeurs « temporaire » et « definitive ». Sens de « definitive » : **à confirmer** |
| `Carburants disponibles`, `indisponibles`, `en rupture temporaire`, `en rupture definitive` | Listes agrégées par station | Texte |
| `Automate 24-24 (oui/non)` | Présence d'un automate 24 h/24 | Oui / Non |
| `horaires`, `horaires détaillés`, `services`, `Services proposés`, `prix`, `rupture` | Colonnes de texte sérialisé | Semblent dupliquer d'autres colonnes : **à confirmer** |

## Limites et biais de collecte

- Prix déclarés par les stations : fraîcheur très variable (certaines dates
  de mise à jour remontent à mars 2026).
- Photo à un instant donné : aucune dimension temporelle, pas d'historique.
- Couverture très inégale selon le carburant (le gazole est présent dans
  environ 97 % des stations, le GPLc dans environ 15 %).
- 182 stations n'ont aucun prix.
- Présence de valeurs extrêmes à examiner (par exemple prix E10 maximal de
  2,979 €/L pour une médiane de 1,899 €/L).

## Attribution

Source : DGCCRF, Ministères économiques et financiers, via data.gouv.fr.
Données du 28 novembre 2026, réutilisées sous Licence Ouverte 2.0.