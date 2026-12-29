# TP02 — Entraînement et évaluation du modèle

Les signaux du TP01 présentent-ils suffisamment de différences pour reconnaître automatiquement les trois gestes ? Ce TP compare une référence majoritaire, une régression logistique et un petit réseau de neurones, en séparant les données par session.

![Comparaison des modèles de classification](figures/01_comparaison_modeles.png)

Sur les 51 fenêtres de la session de test s05, la régression et le réseau dense obtiennent tous deux 100 % de bonnes prédictions. Ce résultat reste limité à cette session. Le réseau de **67 paramètres** est retenu pour étudier la quantification et le déploiement sur microcontrôleur.

## Consulter le travail

- [Rapport complet : préparation des données, choix du modèle, validation et export](RAPPORT_TP02.md)
- [Notebook d'entraînement](notebooks/tp02-entrainement.ipynb)
- [Métriques](metrics.json) · [Prédictions de test](test_predictions.csv)
- [Scripts](scripts/) · [Figures expérimentales](figures/)

L'export TensorFlow Lite FP32 conserve les 51 classes prédites par Keras. Il constitue le point de départ du TP03.

[Suite : TP03 — Quantification et déploiement](../TP03/)
