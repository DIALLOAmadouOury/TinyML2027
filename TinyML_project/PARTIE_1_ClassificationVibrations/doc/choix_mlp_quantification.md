# Choix du modèle et préparation de la quantification INT8

> **Mise à jour après le premier essai sur carte :** les résultats INT8 ci-dessous correspondent au modèle initial quantifié par canal. Le REPLAY embarqué a révélé une divergence de sortie (2/8 vecteurs conformes) malgré des entrées INT8 identiques. Une conversion par tenseur pour les couches denses, comme au TP03, est préparée ; les mesures de quantification et de REPLAY doivent être reproduites avant validation finale. Voir [diagnostic REPLAY](diagnostic_replay_p02.md).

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

## Quantification INT8 et validation sur PC

La quantification post-entraînement INT8 convertit les poids et activations en codes entiers. Le codage affine utilise une échelle s et un zéro z : q = clip(round(x/s + z), -128, 127). Les biais restent en INT32. Les paramètres seuls occupent théoriquement 272 octets en FP32 (68 × 4), contre 104 octets si les 56 poids sont INT8 et les 12 biais INT32. Le gain théorique sur le stockage des paramètres est de 61,8 %, hors métadonnées et échelles.

La conversion a été exécutée sur le poste de travail avec TensorFlow 2.21.0. Pour chacun des trois plis, le modèle et la standardisation ont été ajustés sur les 32 fenêtres d'apprentissage et le modèle INT8 a été calibré exclusivement sur ces mêmes fenêtres ; les 16 fenêtres d'évaluation proviennent des quatre acquisitions réservées du pli.

| Pli | Accuracy FP32 | Accuracy INT8 | F1 macro FP32 / INT8 | Changements | Erreur max des probabilités | Erreur moyenne | Saturation entrées |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1,000 | 1,000 | 1,000 / 1,000 | 0 | 0,003778 | 0,000969 | 4,17 % |
| 2 | 1,000 | 1,000 | 1,000 / 1,000 | 0 | 0,003758 | 0,000959 | 0 % |
| 3 | 1,000 | 1,000 | 1,000 / 1,000 | 0 | 0,003820 | 0,000916 | 2,08 % |

Les 48 prédictions hors pli sont correctes dans les deux formats. L'erreur maximale hors pli reste inférieure à un pas de sortie INT8 (1/256). Trois des 144 valeurs d'entrée sont saturées sur l'ensemble des plis (2,08 %), sans changement de classe observé. La saturation correspond à des valeurs hors de la plage de calibration ; elle devra être surveillée lors de l'inférence réelle. Le jeu de données étant le même corpus pilote que celui de l'étude de faisabilité, ces résultats ne constituent pas une mesure de généralisation externe.

![Comparaison des matrices de confusion FP32 et INT8](figures/14_comparaison_quantification.png)

Les [métriques par pli](validation_mlp_int8.csv) et [prédictions individuelles](predictions_mlp_int8.csv) sont conservées.

## Modèle final et taille Flash

Le modèle destiné au déploiement a été réentraîné et calibré sur les 48 fenêtres disponibles. Les paramètres de quantification du modèle final sont :

| Tenseur | Forme | Type | Échelle | Point zéro |
|---|---|---|---:|---:|
| Entrée | 1 × 3 | INT8 | 0,01295821648 | -21 |
| Sortie | 1 × 4 | INT8 | 0,00390625 | -128 |

| Indicateur | FP32 | INT8 |
|---|---:|---:|
| Octets théoriques des paramètres | 272 | 104 |
| Taille du fichier TFLite final | 2 064 | 2 432 |

Le fichier INT8 est donc plus volumineux de 368 octets (+17,8 %), malgré la réduction des paramètres de 61,8 %. Le faible nombre de paramètres rend les surcoûts du format (notamment les annotations et échelles de quantification) significatifs ; la taille du fichier ne correspond pas à la RAM de l'interpréteur ni à l'occupation Flash totale du firmware. La comparaison sur carte doit mesurer l'arène, les ressources compilées et les latences.

![Comparaison des tailles et performances FP32/INT8](figures/15_taille_performance_quantification.png)

Sur les fenêtres utilisées pour l'entraînement final et la calibration, aucun changement de classe ni saturation d'entrée n'est observé et l'erreur maximale de probabilité vaut 0,003842. Ces éléments constituent un contrôle de cohérence du modèle final, pas un test externe.

Le modèle final [FP32](../2-Training/models/model_float32.tflite), le modèle final [INT8](../2-Training/models/model_int8.tflite), les [métadonnées](../2-Training/models/metadata_int8.json) et les en-têtes C++ [modèle](../2-Training/models/model_data.h) et [configuration](../2-Training/models/model_config.h) sont disponibles. Le fichier INT8 contient les opérateurs FULLY_CONNECTED (version 4) et SOFTMAX (version 2).

## Reproduction

```bash
cd ~/TinyML2027
uv run python "$HOME/TinyML2027_Final/TinyML_project/PARTIE_1_ClassificationVibrations/2-Training/quantification_vibrations.py"
```

Le firmware, la concordance sur le microcontrôleur et la validation de la classification en temps réel sont traités dans le [protocole de déploiement](deploiement_vibrations.md). Aucun résultat embarqué n'est encore revendiqué.
