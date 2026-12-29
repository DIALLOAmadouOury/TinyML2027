# TP03 — Quantification et déploiement sur Arduino

Un bon score sur ordinateur ne garantit pas que le modèle fonctionnera sur une carte embarquée. Ce TP vérifie la quantification INT8, la concordance du calcul avec les références Python, puis la reconnaissance de gestes en direct sur Arduino Nano 33 BLE Sense.

![Scores et accélérations lors des essais embarqués](figures/live-scores.png)

| Vérification | Résultat |
|---|---:|
| Test s05 avant et après quantification | 51/51 classes correctes |
| Rejeu sur la carte | 8/8 témoins conformes |
| Essais en direct | 47/51 décisions correctes (92,16 %) |

Les tapotements restent les plus difficiles à reconnaître en direct. La différence avec le test sur données enregistrées souligne l'intérêt de vérifier le système dans ses conditions d'utilisation réelles.

## Consulter le travail

- [Rapport complet : quantification, étude de sept architectures, déploiement et résultats](RAPPORT_TP03.md)
- [Notebook](notebooks/tp03-quantification-deploiement.ipynb) · [Firmware embarqué](firmware/infer_nano/)
- [Comparaison FP32/INT8](comparison.json) · [Étude de quantification](quant_study.csv)
- [Journal du rejeu](replay-20261204T172033Z.txt) · [Manifeste](release_manifest.json)
- [Figures](figures/)

[Suite : projet final — Vibrations et audio](../TinyML_project/)
