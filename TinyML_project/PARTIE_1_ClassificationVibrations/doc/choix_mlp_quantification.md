# Choix du modèle et préparation de la quantification INT8

## Architecture et justification

Les résultats exploratoires sont détaillés dans [l'analyse d'entraînement P02](analyse_entrainement_p02.md). Le modèle MLP à huit neurones cachés et la régression logistique à trois caractéristiques atteignent le même F1 macro hors pli (1,000). Le choix du MLP n'est donc pas fondé sur une supériorité statistiquement démontrée : il s'inscrit dans la continuité du réseau dense du TP02/TP03 et permet d'étudier le déploiement d'une non-linéarité ReLU dans une chaîne TensorFlow Lite Micro. La régression logistique reste une référence plus simple.

Le modèle de référence utilise trois caractéristiques standardisées et des fenêtres de 470 échantillons, soit environ 4 s à la cadence de référence 117,5 Hz (deux périodes lentes théoriques). Le pas de 235 échantillons permet une décision environ toutes les 2 s après le remplissage initial du tampon, hors temps de calcul. La durée réelle dépendra de la cadence mesurée sur la carte.

![Architecture du réseau](figures/13_architecture_mlp.png)

| Couche | Dimensions | Poids | Biais | Activation |
|---|---|---:|---:|---|
| Dense cachée | 3 → 8 | 24 | 8 | ReLU |
| Dense sortie | 8 → 4 | 32 | 4 | Softmax |
| Total | | 56 | 12 | **68 paramètres** |

## Validation et entraînement final float

Le [script de quantification](../2-Training/quantification_vibrations.py) reproduit l'extraction RMS, coefficient de variation de l'enveloppe (blocs de 9 échantillons) et facteur de crête, ainsi que l'entraînement MLP du notebook. Le MLP et la standardisation sont ajustés séparément pour chaque pli, sur 8 acquisitions (32 fenêtres). La prédiction est évaluée sur 4 acquisitions (16 fenêtres). Les trois plis ont été exécutés en NumPy float32, avec vérification de concordance des probabilités par rapport à scikit-learn.

| Pli | Fenêtres évaluées | Accuracy float32 | F1 macro float32 |
|---|---:|---:|---:|
| 1 | 16 | 1,000 | 1,000 |
| 2 | 16 | 1,000 | 1,000 |
| 3 | 16 | 1,000 | 1,000 |

Les résultats sont disponibles dans [validation_mlp_float.csv](validation_mlp_float.csv) et [predictions_mlp_float.csv](predictions_mlp_float.csv). Les 48 prédictions correctes sont issues du même corpus pilote ; elles ne constituent pas une validation externe. Le modèle final est ensuite réentraîné sur les 48 fenêtres (12 acquisitions) afin de préparer le déploiement. Ses paramètres, son ordre de classes et sa standardisation sont sauvegardés dans [mlp_p02_float_weights.npz](../2-Training/models/mlp_p02_float_weights.npz) et [metadata_float.json](../2-Training/models/metadata_float.json).

## Quantification prévue et métriques

La quantification post-entraînement INT8 convertit les poids et activations en codes entiers. Le codage affine utilise une échelle s et un zéro z : q = clip(round(x/s + z), -128, 127). Les biais restent en INT32. Les paramètres seuls occupent théoriquement 272 octets en FP32 (68 × 4), contre 104 octets si les 56 poids sont INT8 et les 12 biais INT32. Le gain théorique sur le stockage des paramètres est de 61,8 %, hors métadonnées, échelles et autres structures. La taille effective d'un fichier TFLite doit être mesurée : elle ne se déduit pas de ce calcul.

Pour comparer les prédictions float et INT8 sans fuite entre acquisitions, le script prévoit une conversion par pli, avec calibration exclusivement sur les fenêtres d'apprentissage du pli. Les sorties TFLite seront comparées sur les fenêtres d'évaluation : accuracy, F1 macro, changements de classe, erreur des probabilités, saturation de l'entrée et taille effective des fichiers. Le modèle final sera calibré sur les 48 fenêtres disponibles, seulement pour le déploiement ; sa performance sur ces mêmes fenêtres n'est pas un test externe.

## Exécution locale nécessaire

TensorFlow n'était pas disponible dans l'environnement où l'entraînement float a été exécuté. La conversion et l'inférence TFLite réelles doivent être effectuées dans l'environnement Python du TP03, sur le poste de travail :

```bash
cd ~/TinyML2027
uv run python -c "import tensorflow as tf; print(tf.__version__)"
uv run python "$HOME/TinyML2027_Final/TinyML_project/PARTIE_1_ClassificationVibrations/2-Training/quantification_vibrations.py"
```

Le script produira les fichiers TFLite FP32 et INT8, les en-têtes C++ de modèle et configuration, les métadonnées de quantification, les CSV et deux figures supplémentaires. Ces sorties ne sont pas livrées comme des résultats mesurés tant que cette exécution n'a pas réussi.

La compilation du firmware, la mesure de la mémoire, de la latence et la démonstration de classification sur la carte sont des étapes ultérieures. Aucun résultat embarqué n'est revendiqué à ce stade.
