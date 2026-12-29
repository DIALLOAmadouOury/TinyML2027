# Partie 2 — Classification audio

## Objectif

Reconnaître quatre noms de composants électroniques avec le microphone PDM de l'Arduino Nano 33 BLE Sense : capacité, microcontrôleur, relais et résistance. Deux classes de rejet complètent le vocabulaire : bruit ambiant (`noise`) et mot inconnu (`unknown`).

Le modèle est entraîné sur Edge Impulse et exécuté directement sur l'Arduino. Les prédictions sont transmises à Node-RED en JSON, par liaison série USB, pour la supervision en continu. L'inférence ne dépend pas d'une connexion Internet.

## Chaîne de traitement

Microphone PDM (16 kHz) → MFCC → réseau neuronal int8 → USB série (115200 bauds) → Node-RED Dashboard 2.0.

## Résultats

Trois configurations du classificateur ont été évaluées pendant le développement.

| Version | Exactitude en validation | Perte | F1 pondéré |
|---|---:|---:|---:|
| V1 | 50,0 % | 0,85 | 0,43 |
| V2 | 75,0 % | 0,67 | 0,70 |
| **V3 (retenue)** | **87,5 %** | **0,38** | **0,85** |

Le test indépendant de V3 atteint **66,67 %** (F1 pondéré : 0,67). La différence entre validation et test montre que la généralisation reste perfectible. En direct, des confusions persistent notamment avec la classe capacité.

## Configuration retenue

| Paramètre | Valeur |
|---|---|
| Échantillonnage | 16 kHz |
| Fenêtre audio | 1,5 s |
| Caractéristiques | MFCC : 13 coefficients, 975 valeurs |
| Modèle | V3 quantifié int8 |
| Inférence | Continue, 3 subdivisions de 500 ms |
| Transmission | JSON sur USB série |
| Supervision | Node-RED Dashboard 2.0 |

![Dashboard de supervision audio pendant un essai à 2 prédictions par seconde](doc/figures/11_dashboard.png)

La capture montre des mesures réellement affichées pendant un essai : extraction MFCC de 137 ms, inférence de 9 ms et 146 ms de traitement total. Le seuil affiché correspond aux réglages de cet essai.

## Ressources

- [Lien du projet Edge Impulse](1-EdgeImpulse/link_to_edge_impulse.md)
- [Protocole d'acquisition et réglages d'entraînement](1-EdgeImpulse/instructions.md)
- [Documentation technique, résultats et captures](doc/documentation.md)
- [Configuration et utilisation de Node-RED](3-NodeRED/README.md)
- [Instructions de déploiement Arduino](2-ArduinoMicrophone/README.md)

Les fichiers définitifs du sketch Arduino et du flow Node-RED ont été sauvegardés dans le projet local ; leur version exacte reste à synchroniser avec ce dépôt.
