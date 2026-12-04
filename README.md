# TinyML — TP01, TP02 et TP03

Mes comptes rendus et résultats des trois travaux pratiques réalisés avec une Arduino Nano 33 BLE Sense originale (LSM9DS1), sous Windows.

| TP | Compte rendu | Résultats |
|---|---|---|
| TP01 — Acquisition et caractéristiques | [Rapport](results/tp01/RAPPORT_TP01.md) | [Fichiers et figures](results/tp01/) |
| TP02 — Entraînement et évaluation | [Rapport](results/tp02/RAPPORT_TP02.md) | [Fichiers et figures](results/tp02/) |
| TP03 — Quantification et déploiement | [Rapport](results/tp03/RAPPORT_TP03.md) | [Fichiers et figures](results/tp03/) |

## Résultats principaux

- TP01 : 15 acquisitions personnelles, 255 fenêtres valides.
- TP02 : réseau 4-8-3, 51/51 prédictions correctes sur s05.
- TP03 : 51/51 sur s05 en INT8, rejeu 8/8 sur la carte, 47/51 en direct.

## Organisation

- `labs/` : consignes, notebooks et firmwares des trois TP.
- `results/` : rapports, tableaux, figures et journaux personnels.
- `src/`, `scripts/`, `tests/`, `config/` : code et outils nécessaires.
- `datasets/`, `docs/`, `evidence/` : données et références du cours.
- Le support Arduino est conservé pour l'installation et l'identification de la carte.

Les données brutes personnelles et les artefacts locaux ne sont pas publiés par défaut. Les données de référence du cours restent disponibles pour reproduire le parcours sans carte.

Ce dépôt est un fork du [cours TinyML2027](https://github.com/wld-code/TinyML2027). Les ressources complémentaires du cours sont accessibles dans le dépôt original et dans la branche [sauvegarde-projet-complet](../../tree/sauvegarde-projet-complet). Les licences et l'historique Git sont conservés.
