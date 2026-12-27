# Inférence embarquée : protocole de déploiement

## Objectif

Exécuter le traitement du signal et le MLP INT8 (3–8–4) directement sur la carte Arduino Nano 33 BLE Sense originale (IMU LSM9DS1), sans calcul de prédiction sur le PC. Le modèle a été entraîné et calibré sur les acquisitions P02 ; la conversion INT8 a été évaluée hors pli sur ce même corpus pilote ([résultats](choix_mlp_quantification.md)).

## Chaîne embarquée

1. Lire les trois axes de l'accéléromètre en g lorsque de nouveaux échantillons sont disponibles.
2. Conserver les 470 dernières mesures dans un tampon circulaire, avec leurs horodatages. Après remplissage initial, effectuer une inférence toutes les 235 mesures. À 117,5 Hz, cela représente une fenêtre d'environ 4 s et un pas d'environ 2 s.
3. Vérifier la fréquence réelle (±10 % de 119 Hz) et rejeter les fenêtres avec un intervalle supérieur à 1,5 fois la médiane des intervalles. Ce seuil de trous est plus strict que le contrôle de collecte et vise à éviter de classer des fenêtres tronquées ; aucune fenêtre n'a été rejetée lors du dernier essai.
4. Centrer chaque axe, calculer la RMS dynamique vectorielle en mg, le coefficient de variation de l'enveloppe (blocs de 9 échantillons disjoints, dernier bloc incomplet ignoré) et le facteur de crête. Standardiser les trois valeurs avec les paramètres sauvegardés du modèle.
5. Quantifier les entrées en INT8, exécuter les opérateurs FULLY_CONNECTED et SOFTMAX avec TensorFlow Lite Micro, déquantifier les quatre scores, choisir l'argmax. Afficher la classe, les probabilités, une éventuelle saturation et les latences mesurées. Le seuil indicatif de confiance 0,60 n'a pas été calibré et ne constitue pas un détecteur d'anomalies.
6. Relever l'arène utilisée et les temps de calcul.

La fonction C++ d'extraction a été compilée avec g++ sur ordinateur et comparée aux calculs NumPy sur les 48 fenêtres de 470 échantillons, après représentation float32 des mesures. Après optimisation float32, les écarts absolus maximaux sur les 48 fenêtres sont de 3,82e-6 mg (RMS), 1,20e-7 (CV) et 2,39e-6 (crête), sans changement des codes INT8. Ce contrôle ne remplace ni la compilation Arduino ni l'exécution réelle du réseau sur la carte.

## Mode REPLAY

Le [script de préparation](../3-Inference_Arduino/prepare_inference.py) sélectionne la première fenêtre de chaque classe pour les répétitions 1 et 3 (8 fenêtres réelles), utilise le modèle TFLite INT8 final sur PC et génère les vecteurs de référence `golden.h` avec les accélérations brutes, les caractéristiques, les codes INT8 et la classe prédite. Il copie également `model_data.h` et `model_config.h` dans le dossier du sketch et génère `model_identity.h` (empreinte SHA-256 du modèle, affichée par la commande I). Ces fichiers générés sont nécessaires à la compilation et ne sont pas des données synthétiques. La comparaison porte sur la concordance numérique avec le modèle PC, pas sur une performance indépendante de classification.

La commande série R demande à la carte d'exécuter les mêmes huit fenêtres. Le test exige une tolérance relative de 0,1 % (plus 10^-5 en absolu) sur les caractéristiques, un écart maximal d'un LSB sur les codes d'entrée et de sortie et une classe identique. Le firmware indique `REPLAY STATUT OK` ou `ECHEC`. Les valeurs de temps sont mesurées sur la carte uniquement lorsque le sketch est exécuté.

## Préparation et compilation

À effectuer dans l'environnement des TP déjà fonctionnel sur le poste Windows. Aucun nouvel enregistrement n'est requis :

```bash
cd ~/TinyML2027
PROJET="$HOME/TinyML2027_Final/TinyML_project/PARTIE_1_ClassificationVibrations"
uv run python "$PROJET/3-Inference_Arduino/prepare_inference.py"
SKETCH="$(cygpath -m "$PROJET/3-Inference_Arduino/vibration_inference")"
BUILD="$(cygpath -m "$HOME/TinyML2027/build/vibration_inference")"
./scripts/arduino.sh compile --fqbn arduino:mbed_nano:nano33ble --build-path "$BUILD" "$SKETCH"
```

Le sketch utilise la bibliothèque Arduino_TensorFlowLite et l'IMU Arduino_LSM9DS1 déjà utilisées au TP03. L'arène initiale de 8 192 octets est un choix de dimensionnement, et non une mesure de RAM utilisée. La compilation et le téléversement ont été réalisés sur le poste de travail.

## Mode LIVE et démonstration

Après téléversement sur COM4, le port série à 115200 bauds accepte I (informations), R (test REPLAY), L (démarrer/arrêter l'inférence). Vérifier que le mode REPLAY passe avant d'activer LIVE. Placer les appareils sur le lit à environ 3 cm comme dans P02. Activer successivement les régimes repos, continu, intermittent lent, intermittent rapide et attendre au moins une fenêtre complète après chaque changement de mode avant d'interpréter le résultat. Des fenêtres de transition peuvent contenir plusieurs régimes.

La version finale utilise un modèle INT8 par tenseur et une extraction float32 optimisée. Le [diagnostic](diagnostic_replay_p02.md) explique les écarts observés avec le premier firmware.

## Validation LIVE guidée

Le [script test_live.py](../3-Inference_Arduino/test_live.py) vérifie l'empreinte du modèle embarqué et le REPLAY, puis guide quatre essais : repos, continu, intermittent lent (1 s ON / 1 s OFF), intermittent rapide (0,2 s ON / 0,2 s OFF). Le téléphone est configuré manuellement avant chaque essai ; après confirmation, le programme affiche un compte à rebours, démarre le mode LIVE pendant 15 s par défaut et l'arrête. Les prédictions sont calculées exclusivement par Arduino ; Python compare les classes reçues aux consignes expérimentales, sans réentraîner de modèle ni collecter les accélérations brutes.

```bash
cd ~/TinyML2027
PROJET="$HOME/TinyML2027_Final/TinyML_project/PARTIE_1_ClassificationVibrations"
uv run python "$PROJET/3-Inference_Arduino/test_live.py" --port COM4
```

Une session crée un sous-dossier horodaté dans `doc/evidence_live/` avec le journal série, un CSV des décisions (y compris les fenêtres rejetées), un résumé JSON et un PNG de confusion/comptage. Les scores représentent le nombre de fenêtres correctement classées parmi les fenêtres valides ; les rejets et décisions incertaines sont comptés séparément. Ces fenêtres sont corrélées et ne constituent pas une estimation indépendante de généralisation. 

## Résultats sur la carte (27/12/2026)

Le REPLAY de la version finale donne 8/8 vecteurs conformes, avec des codes INT8 identiques en entrée et en sortie à la référence PC. La commande I confirme le modèle de 2 192 octets et l'IMU LSM9DS1.

| Mesure embarquée | Valeur |
|---|---:|
| Arène allouée / utilisée | 8 192 / 788 octets |
| Extraction et prétraitement, maximum REPLAY | 1,095 ms |
| Invoke, maximum REPLAY | 0,150 ms |
| Traitement complet, maximum LIVE | 2,418 ms |
| Fréquence moyenne LIVE (selon la classe) | 117,53–117,59 Hz |

Le temps maximal de traitement reste inférieur à l'intervalle moyen entre deux mesures IMU (environ 8,5 ms). L'arène n'inclut pas toute la RAM du firmware ; son occupation totale n'est pas mesurée ici.

### Classification en direct

Le premier essai complet a donné 19/24 décisions correctes, dont 1/6 pour le continu. Une mauvaise manipulation est suspectée, sans modification de la distance de 3 cm. Un essai ciblé du continu a donné 6/6, puis le protocole complet a été répété :

| Régime | Correctes / valides | Incertaines | Saturées | Invalides |
|---|---:|---:|---:|---:|
| Repos | 6/6 | 0 | 0 | 0 |
| Continu | 6/6 | 0 | 0 | 0 |
| Intermittent lent | 6/6 | 1 | 0 | 0 |
| Intermittent rapide | 6/6 | 0 | 0 | 0 |
| **Total** | **24/24** | **1** | **0** | **0** |

![Résultats de la validation LIVE](evidence_live/20261227_020403/validation_live.png)

La carte reconnaît les quatre régimes dans le montage P02. Une décision correcte reste néanmoins sous le seuil indicatif de confiance de 0,60. Les mesures proviennent de fenêtres chevauchantes et d'un seul montage : elles démontrent le fonctionnement réel, pas une généralisation à d'autres supports ou moteurs.

Preuves : [journal série](evidence_live/20261227_020403/journal_serie.txt), [prédictions CSV](evidence_live/20261227_020403/predictions_live.csv), [résumé JSON](evidence_live/20261227_020403/resume_live.json). Les essais [initial](evidence_live/20261227_015141/) et [ciblé](evidence_live/20261227_015744/) sont également conservés (voir la [rectification de la note de montage](evidence_live/20261227_015744/correction_montage.txt)).
