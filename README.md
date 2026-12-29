# TinyML — Du signal à l'intelligence embarquée

**Amadou Oury Diallo · Instrumentation 3**

Un modèle de classification peut-il fonctionner directement sur un microcontrôleur, sans envoyer les données du capteur à un ordinateur ? C'est le fil conducteur de ce travail sur Arduino Nano 33 BLE Sense : acquisition de signaux réels, traitement numérique, apprentissage et validation sur la carte.

## Projet final

Deux applications mettent en pratique la même démarche, avec des capteurs et des contraintes différents.

| [Reconnaissance de vibrations](TinyML_project/PARTIE_1_ClassificationVibrations/) | [Reconnaissance audio](TinyML_project/PARTIE_2_ClassificationAudio/) |
| :---: | :---: |
| ![Montage expérimental des vibrations](TinyML_project/PARTIE_1_ClassificationVibrations/doc/figures/00_montage_experimental_p02.png) | ![Interface de supervision audio pendant un essai](TinyML_project/PARTIE_2_ClassificationAudio/doc/figures/11_dashboard.png) |
| Quatre régimes vibratoires mesurés par l'accéléromètre ; modèle INT8 exécuté sur la carte. | Quatre noms de composants électroniques reconnus en continu ; acquisition guidée sous Edge Impulse et supervision Node-RED. |
| **24/24 décisions correctes** lors du dernier essai LIVE sur le montage étudié. | **87,5 % en validation ; 66,67 % sur le jeu de test indépendant.** |

[Présentation du projet final et résultats](TinyML_project/)

## Travaux pratiques

Les trois TP suivent la construction progressive d'un système de classification de mouvements, depuis la mesure d'accélération jusqu'au déploiement d'un modèle quantifié.

| Étape | Travail réalisé | Résultat principal |
|---|---|---|
| [TP01 — Acquisition et analyse des signaux](TP01/) | Trois gestes, contrôle des données, extraction de caractéristiques | 255 fenêtres valides |
| [TP02 — Entraînement et évaluation](TP02/) | Comparaison des modèles et validation par session | 51/51 fenêtres classées correctement sur s05 par les deux modèles entraînés |
| [TP03 — Quantification et déploiement](TP03/) | Conversion INT8, rejeu de témoins et essais sur Arduino | 8/8 témoins conformes ; 47/51 décisions LIVE correctes |

Les résultats de validation, de test réservé et d'essai en direct répondent à des objectifs différents. Les protocoles, figures et limites de chaque mesure sont détaillés dans les rapports associés.

## Environnement et ressources

Arduino Nano 33 BLE Sense originale (LSM9DS1 et microphone PDM), Windows, Arduino CLI, Python/JupyterLab, TensorFlow Lite, Edge Impulse et Node-RED.

Le dépôt rassemble les livrables, les données disponibles, les programmes et les preuves expérimentales. Les fichiers et outils d'origine restent accessibles dans le [projet avant réorganisation](https://github.com/DIALLOAmadouOury/TinyML2027/tree/f6caa58e2df1d69cad19a269f9445a8f4af56b6b).

Cours d'origine : [wld-code/TinyML2027](https://github.com/wld-code/TinyML2027). Licences et historique conservés.
