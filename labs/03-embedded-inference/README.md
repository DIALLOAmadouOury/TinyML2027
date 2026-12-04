# TP03 — Quantification et déploiement TinyML

Transformez le réseau entraîné au TP02 en modèle INT8 et établissez à quel point ses décisions et ses calculs concordent avec les références. Comptez environ 4 h de travail pédagogique. Lancez les commandes depuis la racine du dépôt.

Ayez terminé le [TP02](../02-model-training/README.md) et conservé les artefacts de `artifacts/motion/`, la table de caractéristiques et les signaux bruts correspondants. Les [instructions d’installation](../../docs/INSTALLATION.md) couvrent l’environnement Python et les outils Arduino.

## Parcours JupyterLab pas à pas

Ouvrez le [notebook TP03](notebooks/tp03-quantification-deploiement.ipynb), support principal du TP.

```sh
uv run jupyter lab labs/03-embedded-inference/notebooks/tp03-quantification-deploiement.ipynb
```

Sous Windows, ouvrez JupyterLab depuis Git Bash pour les manipulations Arduino. Si l’onglet ne s’ouvre pas, copiez l’adresse affichée par le terminal. Gardez celui-ci ouvert.

| Partie | Manipulation et point de contrôle |
|---|---|
| 0 | Repérer la chaîne et charger les fichiers du TP02 |
| A | Calculer un code, lire la calibration et convertir le modèle |
| B | Calculer un neurone FP32 puis INT8 et comparer la simulation à LiteRT |
| C | Comparer les modèles sur s05, diagnostiquer les bornes et étudier sept réseaux |
| D | Lire un témoin, générer les en-têtes et vérifier le calcul C++ sur ordinateur |
| E | Lire le firmware, compiler et contrôler le rejeu sur la Nano |
| F | Tester les gestes, interpréter les scores et comparer les temps au pas de décision |
| G | Associer les fichiers, journaux et empreintes à un résultat |

**Sans carte.** Laissez `CARTE = False` et exécutez toutes les cellules. Le notebook génère les artefacts et exécute le test C++ hôte. Les cellules série indiquent qu’elles sont ignorées et la partie F relit les journaux disponibles. Les chemins affichés identifient les journaux locaux ou historiques.

**Avec carte.** Branchez la Nano avec un câble USB de données. Fermez le moniteur série. Choisissez `CARTE = True` et la révision `REV`. Exécutez progressivement avec **Shift + Entrée**. Répétez F2 pour chacun des trois gestes après un rejeu accepté. `DATA = None` choisit `data/` si son manifeste existe, sinon le jeu publié. Indiquez explicitement le jeu utilisé au TP02 si ce choix diffère.

Pour vérifier l’exécution intégrale, utilisez **Run → Restart Kernel and Run All Cells**. Cette commande exécute un seul geste si le mode carte est activé. Si la cellule affiche une erreur, corrigez-la et utilisez **Run Selected Cell and All Below**. Enregistrez le notebook pour conserver vos sorties.

| Symptôme | Action |
|---|---|
| `ModuleNotFoundError: tinyml2027` | Relancez JupyterLab avec `uv run` depuis le dépôt |
| Racine du dépôt introuvable | Ouvrez le notebook depuis son chemin dans le dépôt |
| Bash introuvable sous Windows | Relancez depuis Git Bash |
| Aucun port ou plusieurs ports | Vérifiez le câble ou débranchez les autres cartes. En terminal, donnez `--port PORT` |
| Port occupé | Fermez l’autre application série avant de relancer |
| Noyau bloqué | Utilisez **Kernel → Interrupt Kernel**, puis reprenez à la cellule concernée |

## Captures JupyterLab

Ces deux captures montrent le notebook refondu, exécuté depuis un noyau vierge sur macOS 15.6 en parcours sans carte.

![Le parcours refondu et la chaîne de calcul dans JupyterLab](../../docs/screenshots/tp03-refonte-01-parcours.png)

![Graphique de l’arrondi et de l’écrêtage produit par le notebook](../../docs/screenshots/tp03-refonte-02-quantification.png)

### Captures et mesures archivées

Les [captures originales](../../docs/screenshots) datent du 3 décembre 2026, sur JupyterLab 4.6.6 et macOS 15.6, avec une Nano V1 et le modèle `motion-local`. Elles illustrent l’ancienne numérotation. Les résultats, le contexte et les journaux de chaque essai sont détaillés dans le [dossier de validation TP03](../../evidence/tp03/README.md).

![Ancien notebook TP03 ouvert dans JupyterLab](../../docs/screenshots/tp03-jupyter-01-ouverture.png)

![Rejeu V1 historique dans l’ancien notebook](../../docs/screenshots/tp03-jupyter-10-rejeu.png)

## Commandes de référence

Le notebook appelle les mêmes modules Python et scripts Bash. Les sections suivantes permettent de rejouer une manipulation depuis le terminal.

## 1. Quantifier le modèle

Avec vos données du TP01, lancez la première commande. Si le TP02 utilisait le jeu publié, lancez la seconde pour que les fenêtres témoins proviennent du même jeu.

```sh
uv run python -m tinyml2027.quantize_motion
```

```sh
uv run python -m tinyml2027.quantize_motion --data datasets/motion-nano-v1
```

Sans l’option `--data`, le script lit `data/`. S’il n’y trouve pas la session de test, il s’arrête avec `aucun enregistrement valide de la session s05 … indiquez le dataset utilisé au TP01/TP02` : relancez avec `--data`.

Votre modèle s’annonce `motion-local` sur la carte. Le modèle de référence du dépôt s’appelle `motion-v1`. Les fichiers publiés font 2 040 et 2 176 octets. Les captures historiques contiennent un modèle `motion-local` de 2 192 octets, issu d’un réentraînement dont le fichier FP32 faisait 2 064 octets. Deux entraînements sur deux ordinateurs ne donnent pas exactement les mêmes poids, à cause d’arrondis différents dans TensorFlow. Les empreintes SHA-256 diffèrent donc, même avec des scores identiques. Pour choisir un autre nom, ajoutez `--model-version mon-nom`.

Dans `artifacts/motion/comparison.json`, comparez les tailles, les scores et les classes prédites sur les mêmes fenêtres de test. Vérifiez que la commande annonce huit fenêtres témoins (*golden vectors*) et produit les en-têtes du firmware.

![Quantification de l’entrée INT8](../../docs/figures/tp03-quantification-entree.png)

*Paramètres du modèle de référence. Deux valeurs d’entrée du test atteignent une borne de la plage INT8.*

Sur le test de référence, les versions FP32 et INT8 obtiennent toutes deux une accuracy de 0,961 et prédisent la même classe pour les 51 fenêtres. Le modèle INT8 occupe 2 176 octets contre 2 040 pour le FP32. Pour ce réseau de 67 paramètres, les autres contributions du fichier dépassent l’économie réalisée sur les poids. Le détail par poste n’a pas été mesuré.

## 2. Vérifier la quantification sur plusieurs réseaux

Un seul réseau ne suffit pas pour conclure que la quantification fonctionne. La commande suivante entraîne sept réseaux avec la recette du TP02, de la régression logistique (4-3, 15 paramètres) à deux couches cachées (4-16-16-3, 403 paramètres), puis convertit chacun en FP32 et en INT8. Tous n’utilisent que les opérateurs `FULLY_CONNECTED` et `SOFTMAX` enregistrés dans le firmware.

```sh
uv run python -m tinyml2027.quant_study
```

Chaque réseau passe par une validation croisée sur les sessions d’entraînement : chaque session sert à son tour de validation, et le prétraitement, l’entraînement et la calibration INT8 utilisent les autres. **La session de test est écartée avant la construction des plis.** Cette étude mesure l’effet de la quantification ; elle ne sert pas à choisir le modèle déployé, qui reste le 4-8-3 du TP02. Comptez environ 90 s. Les résultats sont écrits dans `results/tp03/quant_study_summary.csv` (un réseau par ligne), `quant_study.csv` (un pli par ligne) et `results/tp03/figures/quant_study.png`.

![Sept réseaux en FP32 et en INT8 : taille et accuracy en validation croisée](../../docs/figures/tp03-plusieurs-reseaux.png)

*MESURE — macOS 15.6, TensorFlow 2.21.0, captures de l’enseignant, identiques octet pour octet au jeu publié `datasets/motion-nano-v1` (sessions s01 à s04, 204 fenêtres de validation par réseau), 3 décembre 2026.*

| Réseau | Paramètres | FP32 (octets) | INT8 (octets) | INT8 / FP32 | Accuracy FP32 | Accuracy INT8 | Accord des classes |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| 4-3 (logistique) | 15 | 1 360 | 1 520 | +11,8 % | 0,902 | 0,897 | 0,995 |
| 4-4-3 | 35 | 1 904 | 2 120 | +11,3 % | 0,902 | 0,902 | 1,000 |
| **4-8-3 (TP02)** | 67 | 2 040 | 2 176 | +6,7 % | 0,892 | 0,892 | 1,000 |
| 4-16-3 | 131 | 2 316 | 2 272 | −1,9 % | 0,902 | 0,902 | 1,000 |
| 4-32-3 | 259 | 2 832 | 2 456 | −13,3 % | 0,902 | 0,902 | 1,000 |
| 4-64-3 | 515 | 3 856 | 2 808 | −27,2 % | 0,897 | 0,897 | 1,000 |
| 4-16-16-3 | 403 | 3 868 | 3 160 | −18,3 % | 0,897 | 0,897 | 1,000 |

Le tableau donne les tailles mesurées sur le premier pli et les moyennes d’accuracy et d’accord sur les quatre plis. Le CSV détaillé conserve les tailles de chaque pli.

Sur les 28 couples FP32 / INT8 (7 réseaux × 4 plis), une seule fenêtre sur 1 428 change de classe, avec la régression logistique. La simulation NumPy (B3 du notebook) donne exactement les codes de sortie de l’interpréteur LiteRT pour tous les réseaux : 0 LSB d’écart. Le fichier INT8 devient plus petit que le FP32 entre 8 et 16 neurones cachés : pour les tailles inférieures étudiées, l’économie sur les poids ne compense pas les autres contributions du fichier.

Vos valeurs peuvent différer légèrement selon l’ordinateur. Contrôlez surtout la colonne d’accord et l’écart `lsb_main_vs_litert`. Analysez tout écart par rapport à la référence.

## 3. Vérifier les caractéristiques en C++ sur l’ordinateur

Le firmware utilise la FFT kissfft fournie avec Arduino_TensorFlowLite. Lancez le test qui compile le calcul C++ sur l’ordinateur et le compare aux résultats Python. Attendez `1 passed`. Si le test est ignoré, lisez la raison affichée. Sans `golden_vectors.npz`, refaites l’étape 1. Avec `pas de compilateur C++`, installez le compilateur, puis relancez le test. Un test ignoré n’a rien vérifié : ne passez pas à la carte sur la foi de ce résultat.

macOS utilise le `clang++` des Command Line Tools (`xcode-select --install`) et Linux le `g++` du système (`sudo apt install g++`). Sous Windows, `./scripts/setup.sh` installe [w64devkit](https://github.com/skeeto/w64devkit) 2.11.0 (GCC 16.2.0) dans `.tools/` après avoir vérifié son empreinte SHA-256. Le test le trouve sans modifier le `PATH`.

```sh
uv run pytest tests/test_features_cpp.py -v
```

## 4. Compiler et téléverser

```sh
./scripts/compile.sh labs/03-embedded-inference/firmware/infer_nano
./scripts/upload.sh  labs/03-embedded-inference/firmware/infer_nano
```

Pour la Rev2, lancez les variantes suivantes :

```sh
REV=rev2 ./scripts/compile.sh labs/03-embedded-inference/firmware/infer_nano
REV=rev2 ./scripts/upload.sh labs/03-embedded-inference/firmware/infer_nano
```
Dans [Arduino IDE](../../tutorials/02-arduino-nano/README.md#arduino-ide-pas-à-pas), décommentez `#define NANO_REV2` en tête d’`infer_nano.ino`. La carte originale utilise `Arduino_LSM9DS1` et la Rev2 `Arduino_BMI270_BMM150`.

Relevez la Flash et la RAM statique annoncées à la compilation. La Flash stocke le programme. La RAM statique inclut l’*arena*, le tampon de 4 096 octets réservé à l’interpréteur TensorFlow Lite Micro. Après le téléversement, toute ligne `ERREUR` à l’initialisation doit être résolue avant de poursuivre.

## 5. Rejouer les fenêtres témoins sur la carte

Fermez tout moniteur série, puis lancez :

```sh
uv run python -m tinyml2027.board replay
```

La commande trouve la carte si une seule Nano est connectée (sinon ajoutez `--port PORT`), attend la fin de son démarrage, envoie `R` et enregistre toutes les lignes reçues dans `results/tp03/replay-<date>.txt`. Le mode `REPLAY` exécute la chaîne embarquée sur six fenêtres prises dans le test et deux cas synthétiques (une fenêtre constante et un sinus à 2 Hz). Pour chaque fenêtre, lisez le statut et les écarts en crans de quantification (`lsb`). Les tolérances du [contrat de données](../../docs/DATA_CONTRACT.md#8-tolérances-carte--python) s’appliquent aux quatre caractéristiques, aux codes INT8 d’entrée et de sortie, et à la classe.

```text
carte : infer_nano 0.1.0 original LSM9DS1, modèle motion-local 2192 octets, arena 788/4096 octets
                    nom features   xq   yq     classe    attendu  feat_us  invoke_us statut
   s05_stationary_t01@0       OK 0lsb 0lsb stationary stationary      666        109     OK
…
  synthetique_sinus_2hz       OK 0lsb 0lsb   periodic   periodic      639        109     OK
rejeu : 8/8 OK, statut OK
SHA-256 du modèle sur la carte 742109a1f32c2c42…, quantize_motion 742109a1f32c2c42… : même modèle
```

Attendez `rejeu : 8/8 OK, statut OK` et `même modèle`. Le notebook exige explicitement huit témoins validés et une empreinte concordante pour lancer le direct. `MODÈLE DIFFÉRENT` signifie que la carte exécute un autre modèle que celui de l’étape 1 : recompilez et téléversez. En cas d’échec du rejeu, vérifiez que le firmware a été compilé après la génération de `model_data.h`, `model_params.h` et `golden.h`. Si seuls les codes de sortie diffèrent, cherchez du côté du modèle ou de la bibliothèque TensorFlow Lite Micro ; si les codes d’entrée diffèrent, du côté des caractéristiques et du prétraitement. Corrigez l’écart avant de passer au direct.

Sans le script, ouvrez le moniteur série (`./scripts/arduino.sh monitor -p PORT -c baudrate=115200`), envoyez `R` et attendez `REPLAY RESUME n=8 ok=8` puis `REPLAY STATUT OK`.

## 6. Classer les gestes en direct

Pour enchaîner les gestes librement, fermez le moniteur série puis lancez :

```sh
uv run python -m tinyml2027.board live --continuous
```

Le terminal affiche le geste prédit et les scores des trois classes dès leur réception. Sur la Nano originale, la première prédiction arrive après environ 2,2 s, puis une nouvelle prédiction arrive toutes les 1,1 s environ. Appuyez sur **Ctrl+C** pour arrêter le direct, enregistrer le journal et afficher le bilan.

Pour mesurer les résultats par geste, lancez une commande par geste et commencez après le message `LIVE debut`. Chaque essai dure 20 s et donne environ 17 décisions.

```sh
uv run python -m tinyml2027.board live --gesture stationary --seconds 20
uv run python -m tinyml2027.board live --gesture periodic   --seconds 20
uv run python -m tinyml2027.board live --gesture impact     --seconds 20
```

Reprenez les [gestes du TP01](../01-sensor-data/README.md#2-enregistrer-les-trois-gestes) dans les conditions de capture : carte posée sans la toucher ; glissement le long de l’axe du câble ; tapotements à la position et avec la force utilisées à la capture. **Ne frappez jamais la carte.** L’option `--gesture` sert seulement à étiqueter le journal et à compter les bonnes réponses : la carte ne la connaît pas. Chaque essai est enregistré dans `results/tp03/`. Relisez les journaux à tout moment, sans la carte :

```sh
uv run python -m tinyml2027.board summary results/tp03/live-*.txt
```

Avec le moniteur série, envoyez `L` pour démarrer et arrêter le direct. La carte affiche la classe, les scores, les caractéristiques et les temps de calcul.

Attendez environ une fenêtre complète après chaque changement de geste avant d’interpréter les prédictions. Les tapotements excitent surtout l’axe z alors que le modèle exploite l’axe x. Si les tapotements sont classés `stationary`, comparez leur RMS à celle mesurée au repos et reprenez le geste de capture.

![Scores de classification en direct sur la carte originale](../../docs/figures/tp03-live-scores.png)

*Essai de référence. La dernière fenêtre de tapotement, probablement proche de l’arrêt du geste, a été classée `stationary`.*

Un meilleur score sous 0,6 déclenche l’indication `(incertain)`. Un score élevé peut aussi accompagner une erreur, notamment pour un geste absent de l’entraînement.

![Scores du modèle motion-local sur la V1](../../docs/figures/tp03-live-scores-motion-local.png)

*Essais archivés de décembre 2026. Retrouvez chaque journal dans le dossier TP03.*

## 7. Mesurer les ressources et vérifier la version

Comparez `feat_us` (préparation des entrées) et `invoke_us` (exécution du modèle) à l’intervalle entre deux décisions. Cet intervalle vaut environ 1,1 s à 116 Hz. Dans l’essai de référence V1, le calcul des caractéristiques avec prétraitement et quantification prend 0,62 à 0,67 ms et l’inférence 0,09 à 0,13 ms. Relevez vos mesures ainsi que la mémoire utilisée par le modèle dans l’*arena* (champ `arena_used` dans l’en-tête du rejeu).

En cas d’échec du téléversement, fermez le moniteur et appuyez deux fois rapidement sur RESET. La LED orange pulse quand la carte attend un programme. Relancez `./scripts/upload.sh labs/03-embedded-inference/firmware/infer_nano` avec `REV=rev2` devant la commande si nécessaire. Relancez ensuite `uv run python -m tinyml2027.board replay` : la commande compare l’empreinte `# model_sha256` annoncée par la carte à `model_int8_sha256` dans `artifacts/motion/release_manifest.json`. Le nom `# model_version` ne suffit pas : deux modèles différents peuvent porter le même nom. L’[extension MLOps](../../advanced/edge-mlops/README.md) reprend cette vérification pour gérer plusieurs versions.

Le rejeu et le direct ont été vérifiés sur la Nano originale. La validation de la Rev2 se limite à la compilation. Les [mesures sur carte](../../evidence/tp03/README.md), les [tailles compilées](../../evidence/compilation/README.md) et la [synthèse des essais](../../docs/VALIDATION.md) donnent les résultats de référence.

## Questions et livrables

Répondez aux exercices du notebook. Le [corrigé](CORRIGE.md) regroupe les réponses et conserve les six questions de synthèse du parcours historique.

Remettez `comparison.json`, `results/tp03/quant_study_summary.csv`, les réponses aux exercices et le résultat du test C++ hôte. Avec la carte, ajoutez le journal du rejeu, les prédictions, les mesures de ressources et le manifeste correspondant. Indiquez révision de carte, versions et empreinte du modèle.

La [correspondance des étapes et le rapport de validation](RAPPORT-REFONTE.md) décrivent les changements du support.
