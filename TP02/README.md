# TP02 — Entraînement et évaluation du modèle

## 1. Objectif

Le TP01 a montré que l'immobilité, le glissement périodique et les tapotements présentent des signatures accélérométriques différentes, sans être parfaitement séparables par une seule caractéristique. Reste à déterminer si un modèle peut reconnaître ces gestes de façon fiable à partir des quatre caractéristiques extraites.

Trois approches sont comparées : un modèle majoritaire, une régression logistique et un réseau dense. La régression et le réseau classent correctement les 51 fenêtres du test réservé. Avant de retenir un modèle pour l'embarqué, il faut toutefois examiner la validation croisée, la taille du réseau et les limites de ce résultat.

## 2. Séparer les données sans fuite entre sessions

Les acquisitions du TP01 comprennent 255 fenêtres valides issues de 15 enregistrements répartis sur cinq sessions. Chaque session contient 51 fenêtres, soit 17 par classe. Les fenêtres de 256 échantillons, avec un pas de 128, se recouvrent à 50 %. L'axe utilisé est ax_g et la bande de puissance est 0,5–10 Hz.

| Ensemble | Sessions | Fenêtres |
|---|---|---:|
| Entraînement et validation | s01, s02, s03, s04 | 204 |
| Test réservé | s05 | 51 |

La validation croisée laisse successivement une session d'entraînement entière de côté. Le prétraitement est ajusté sur les trois autres sessions à chaque pli. Le modèle final est ajusté sur les quatre sessions d'entraînement. Cette séparation évite le partage direct des échantillons entre entraînement et test.

Commande initiale :

```bash
uv run python -m tinyml2027.train_motion --test-session s05
```

## 3. Préparer les caractéristiques pour l'apprentissage

Deux caractéristiques sont transformées par logarithme décimal avant standardisation. Les constantes évitent le logarithme de zéro. Les paramètres finaux sont appris exclusivement sur s01 à s04.

| Entrée | Moyenne | Écart-type |
|---|---:|---:|
| log10(rms_g + 1e-6) | -1,947473 | 0,985837 |
| crest_factor | 4,699070 | 2,371356 |
| dominant_hz | 5,155132 | 3,517604 |
| log10(band_power_g2 + 1e-12) | -4,777248 | 2,231598 |

La transformation standardisée est z = (x − moyenne) / écart-type.

![Distribution des caractéristiques standardisées](figures/05_caracteristiques_standardisees.png)

L'immobilité se distingue par une faible RMS et une faible puissance. Le glissement présente une fréquence dominante généralement basse et une puissance élevée. Les tapotements se caractérisent par un facteur de crête plus élevé, mais leurs amplitudes et puissances sont dispersées. La combinaison des entrées est donc utile. La figure montre les 255 fenêtres après application des paramètres appris sur l'entraînement seul.

## 4. Trois approches de classification

Le modèle majoritaire sert de référence. La régression logistique apprend une séparation linéaire des caractéristiques transformées. Le réseau dense comprend quatre entrées, huit neurones ReLU et trois sorties Softmax. L'optimiseur Adam utilise un taux de 0,01, des lots de 16 et 300 époques par entraînement ; la graine est 2027.

![Architecture du réseau](figures/06_architecture_reseau.png)

La première couche contient 4 × 8 + 8 = 40 paramètres et la seconde 8 × 3 + 3 = 27. Le total est de 67 paramètres (56 poids et 11 biais), soit 268 octets de paramètres FP32 hors structure et métadonnées.

## 5. Comparer les modèles sur des données réservées

| Session de validation | Majoritaire | Logistique | Dense |
|---|---:|---:|---:|
| s01 | 0,167 | 0,980 | 0,941 |
| s02 | 0,167 | 1,000 | 0,980 |
| s03 | 0,167 | 0,904 | 0,961 |
| s04 | 0,167 | 1,000 | 1,000 |
| Moyenne macro-F1 | 0,167 | 0,971 | 0,970 |

![Validation croisée](figures/02_validation_croisee.png)

Le pli le plus difficile pour le réseau est s01 ; pour la régression logistique, c'est s03. Le réseau présente une amplitude de variation plus faible (0,059 contre 0,096 environ), mais les moyennes sont très proches. Les distributions globales montrent des recouvrements entre gestes ; elles ne suffisent pas à attribuer précisément les erreurs de chaque pli à une caractéristique particulière.

| Modèle | Accuracy test | Macro-F1 test |
|---|---:|---:|
| Majoritaire | 0,333 | 0,167 |
| Logistique | 1,000 | 1,000 |
| Dense | 1,000 | 1,000 |

![Comparaison des modèles](figures/01_comparaison_modeles.png)

![Matrices de confusion](figures/03_matrices_confusion.png)

Le majoritaire prédit toujours l'immobilité. Les deux autres modèles classent correctement les 51 fenêtres de s05, avec 17 prédictions correctes par classe et aucune confusion. La précision, le rappel et le F1 sont égaux à 1 pour chacune des trois classes sur ce test.

À titre de comparaison, le cours rapporte 0,864 de macro-F1 moyen en validation croisée pour le réseau, puis 0,961 d'accuracy sur s05 pour le réseau et 0,980 pour la régression. Les captures étant différentes, ces scores ne permettent pas de conclure à une supériorité générale du modèle entraîné dans ce TP.

## 6. Derrière le score de test : les probabilités

![Probabilités sur s05](figures/04_probabilites_prediction.png)

Les fenêtres de glissement ont des scores proches de 1. Certaines fenêtres immobiles (indices 10 et 14) présentent des scores proches de 0,79 et 0,80, avec une concurrence des tapotements. La fenêtre 36 de tapotements présente un score proche de 0,88, avec une concurrence du glissement. Ces valeurs sont des lectures approximatives du graphique. Les prédictions restent correctes. Les séparations entre classes correspondent à des enregistrements distincts, pas à une mesure de transition en direct. Les scores Softmax ne garantissent pas la reconnaissance de mouvements inconnus.

## 7. Export et vérification FP32

Le premier entraînement a été interrompu. Lors de la relance, les scores ont été affichés et le fichier model.keras sauvegardé, mais les autres exports n'ont pas été produits. La cause exacte de cet arrêt n'a pas été établie. Une conversion indépendante à partir du modèle sauvegardé a ensuite réussi. Le script de récupération a reconstruit le prétraitement et les fichiers manquants sans réentraîner le réseau final.

Les scores de validation croisée du réseau ont été conservés depuis la console initiale, arrondis à trois décimales ; les accuracy par pli du réseau ne sont pas disponibles. Les métriques des modèles simples et les prédictions finales ont été recalculées.

| Contrôle | Résultat |
|---|---:|
| Taille TFLite FP32 | 2 040 octets |
| Accuracy Keras | 1,000 |
| Accuracy TFLite | 1,000 |
| Concordance des classes | 51/51 |
| Écart maximal absolu des probabilités | 2,98 × 10⁻⁷ |

Les huit fichiers sont conservés dans artifacts/motion/ : model.keras, model_fp32.tflite, calibration_train.npy, labels.json, preprocessing.json, metrics.json, test_predictions.csv et training_config.json. La concordance est vérifiée sur s05, pas sur tous les signaux possibles.

## 8. Réponses aux questions

**1. Fuite de données.** Deux fenêtres voisines partagent 128 mesures. Une répartition aléatoire peut placer des mesures communes dans l'entraînement et le test. Des fenêtres éloignées d'une même session partagent aussi les conditions de collecte. La séparation par session limite ces deux effets.

**2. Choix du réseau.** Les deux modèles atteignent 100 % sur la session de test s05, tandis que la régression obtient un macro-F1 moyen légèrement supérieur en validation croisée. Le réseau est retenu pour étudier la quantification INT8 et l'inférence TensorFlow Lite Micro. Un choix de déploiement devrait comparer les erreurs par classe sur plusieurs sessions indépendantes, la RAM, la Flash et la latence.

**3. Généralisation.** Les 51 fenêtres proviennent d'une seule session et se recouvrent. Elles ne représentent pas 51 expériences indépendantes. Les résultats ne prouvent pas la robustesse avec une autre personne, une autre table ou une carte Rev2. Des collectes indépendantes supplémentaires sont nécessaires.

**4. Standardisation.** Pour la première fenêtre s05_stationary_t01 (start = 0), le facteur de crête vaut 3,53357. La moyenne apprise vaut 4,69906977 et l'écart-type 2,37135594.

- Avec centrage : (3,53357 − 4,69906977) / 2,37135594 ≈ −0,492.
- Avec une moyenne supposée nulle : 3,53357 / 2,37135594 ≈ 1,490.
- Décalage : 4,69906977 / 2,37135594 ≈ 1,982.

Ce décalage systématique peut modifier les activations et les décisions du réseau. Le prétraitement embarqué doit reproduire celui de Python.

## 9. Conclusion

La régression et le réseau dense donnent des résultats proches en validation croisée et classent les trois gestes sans erreur sur s05. Le score parfait sur cette seule session n'établit pas pour autant une généralisation à toutes les conditions de mesure. Le réseau compact conserve ses décisions après conversion FP32 : il est donc prêt à servir de référence pour la quantification INT8 et les essais sur Arduino au TP03.

## Livrables

- [Métriques](metrics.json)
- [Prédictions de test](test_predictions.csv)
- [Script de récupération](scripts/recover_tp02.py)
- [Script de visualisation](scripts/visualize_tp02.py)
- [Consignes du TP02](https://github.com/DIALLOAmadouOury/TinyML2027/blob/f6caa58e2df1d69cad19a269f9445a8f4af56b6b/labs/02-model-training/README.md)

Les modèles et les paramètres nécessaires au TP03 restent disponibles localement dans artifacts/motion/.
