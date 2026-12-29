# TP01 — Du capteur au jeu de données

**Amadou Oury Diallo — 1er et 2 décembre 2026**

Avant d'entraîner un modèle, il faut disposer de signaux exploitables. Ce TP part de trois gestes simples (immobilité, glissement et tapotements) pour étudier les accélérations mesurées par l'Arduino et sélectionner les caractéristiques utiles à la classification.

![Accélérations des trois gestes acquis sur la carte](figures/01_signaux.png)

Cinq sessions ont produit 15 acquisitions retenues et **255 fenêtres valides**, équilibrées entre les trois gestes. L'analyse met en évidence des différences d'amplitude, de fréquence et de facteur de crête, mais aussi des zones où les classes se recouvrent.

## Consulter le travail

- [Rapport complet : protocole, mesures, analyse et réponses aux questions](RAPPORT_TP01.md)
- [Caractéristiques extraites](features.csv) · [Contrôle qualité](quality_report.md)
- [Firmware d'acquisition](firmware/imu_capture/) · [Script de visualisation](scripts/visualize_tp01.py)
- [Figures expérimentales](figures/)

La session s05 est réservée au test du modèle, afin de ne pas évaluer celui-ci sur des fenêtres issues des mêmes enregistrements que l'entraînement.

[Suite : TP02 — Entraînement et évaluation](../TP02/)
