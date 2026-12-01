# Assistant carburants : prix et ruptures en France métropolitaine

Assistant conversationnel qui répond en langage naturel à un automobiliste sur les prix des carburants et les ruptures, avec un dashboard Plotly.

## Jeu de données
- **Source :** Prix des carburants en France, flux instantané v2 (version améliorée), DGCCRF / Ministères économiques et financiers, via data.gouv.fr
- **URL :** https://www.data.gouv.fr/datasets/prix-des-carburants-en-france-flux-instantane-v2-amelioree
- **Date de récupération :** 28 novembre 2026. **Licence :** Licence Ouverte 2.0
- **Taille :** 9 828 stations × 47 colonnes (38 après nettoyage)
- **Colonnes principales :** prix et date de mise à jour de 6 carburants (gazole, SP95, E10, SP98, E85, GPLc), type de rupture, localisation (département, région, latitude/longitude), type de route (route / autoroute)

## Questions auxquelles le projet répond
1. Quelles stations proposent le carburant le moins cher ?
2. Où les ruptures sont-elles les plus présentes ?
3. Quelles zones (régions, départements) sont les plus et les moins chères ?

## Architecture
![Architecture](assets/architecture.png)

## Installation
    pip install -r requirements.txt
    ollama pull llama3.2

## Lancement
    ollama serve            # si Ollama ne tourne pas déjà
    python -m streamlit run app.py

## Exemples de questions testées
1. « Où trouver le gazole le moins cher en Essonne ? » → 
Voici les 5 stations de gazole les moins chères en Essonne :
    1. Réservée aux Membres Costco, 3 avenue de Bréhat à Villebon-sur-Yvette (91140) : 1.909 €/L
    2. 1 AV DE L OCEANIE ZAC COURTABOEU à Les Ulis (91940) : 1.917 €/L
    3. CHEMIN DE BRIIS CD 59 à Villebon-sur-Yvette (91140) : 1.917 €/L
    4. RN 191 / AV COQUERIVE à Étampes (91150) : 1.919 €/L
    5. 94 BLD ST MICHEL à Morigny-Champigny (91150) : 1.919 €/L


2. « Quel carburant a le plus de ruptures en Île-de-France ? » → [copier la réponse]
Le carburant avec le plus de rupture temporaire en Île-de-France est le GPLc, avec un taux de rupture de 36,7 %.

3. « Et pour le Gazole ? » (question de suivi) → 
Le gazole a 2,5% de ruptures en Île-de-France, ce qui signifie que 21 stations sur 831 ont des problèmes de carburant.
## Limites connues
- Photo du 28/11/2026, sans historique ; prix déclarés par les stations.
- Prix de plus de 30 jours exclus ; prix de 7 à 30 jours signalés « à vérifier ».
- Le fichier ne signale pas les stations à accès restreint (ex. Costco).
- Le modèle local peut choisir un mauvais outil ; un garde-fou vérifie les chiffres mais pas le choix de l'outil.
- Pas de calcul d'itinéraire.

Source des données : DGCCRF, Ministères économiques et financiers (data.gouv.fr), Licence Ouverte 2.0.