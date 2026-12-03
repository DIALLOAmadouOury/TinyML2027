# TP03 — Quantification et inférence sur la Nano

**Objectif.** Quantifier le réseau en INT8, montrer sur plusieurs réseaux que la quantification conserve les décisions, vérifier les calculs sur la Nano et classer les gestes mesurés par son accéléromètre.

**Durée.** Environ 4 h.

**Matériel.** La Nano 33 BLE Sense utilisée pour les acquisitions, son câble USB de données et un ordinateur.

**Prérequis.** Ayez terminé le [TP02](../02-model-training/README.md) et conservé `artifacts/motion/`, la table de caractéristiques et les enregistrements bruts utilisés. Lancez les commandes depuis la racine du dépôt.

![Chaîne d’inférence embarquée](../../docs/figures/tp03-chaine-embarquee.png)

Toutes les 128 mesures, la carte reprend les 256 dernières, calcule les quatre caractéristiques, applique le prétraitement du TP02 et classe la fenêtre. Nous vérifions cette chaîne sur des fenêtres connues avant d’utiliser le capteur en direct. Sans carte, réalisez les étapes 1 à 3.

### Deux façons de suivre le TP

- **Commandes** : les étapes 1 à 7 ci-dessous, dans un terminal.
- **Notebook JupyterLab** : [`notebooks/tp03-quantification-deploiement.ipynb`](notebooks/tp03-quantification-deploiement.ipynb) exécute les mêmes scripts cellule par cellule et montre ce qu’ils calculent. Suivez le [parcours JupyterLab pas à pas](#parcours-jupyterlab-pas-à-pas) en fin de page.

Les deux parcours produisent les mêmes fichiers. Le notebook est recommandé pour une première fois ; les commandes servent ensuite à refaire une étape seule.

## 1. Quantifier le modèle

La quantification représente les valeurs réelles par des entiers. Avec une échelle `scale` et un décalage entier `zero_point`, une valeur `x` devient `round(x / scale) + zero_point`, ramenée dans l’intervalle [−128, 127]. On retrouve une approximation de `x` par `(q − zero_point) · scale`. Lorsqu’une valeur dépasse la plage représentable, elle est saturée à la borne correspondante.

La calibration utilise `calibration_train.npy`, issu de l’entraînement, pour régler la représentation des activations. Le script désactive la quantification des poids par canal pour utiliser une seule échelle par tenseur de poids, compatible avec la bibliothèque Arduino. Il contrôle les types entiers (INT8 et INT32) et les opérateurs du modèle.

Avec vos données du TP01, lancez la première commande. Si le TP02 utilisait le jeu publié, lancez la seconde pour que les fenêtres témoins proviennent du même jeu.

```sh
uv run python -m tinyml2027.quantize_motion
```

```sh
uv run python -m tinyml2027.quantize_motion --data datasets/motion-nano-v1
```

Sans l’option `--data`, le script lit `data/`. S’il n’y trouve pas la session de test, il s’arrête avec `aucun enregistrement valide de la session s05 … indiquez le dataset utilisé au TP01/TP02` : relancez avec `--data`.

Votre modèle s’annonce `motion-local` sur la carte. Le modèle de référence du dépôt s’appelle `motion-v1`. Deux entraînements sur deux ordinateurs ne donnent pas exactement les mêmes poids, à cause d’arrondis différents dans TensorFlow. Les empreintes SHA-256 diffèrent donc, même avec des scores identiques. Pour choisir un autre nom, ajoutez `--model-version mon-nom`.

Dans `artifacts/motion/comparison.json`, comparez les tailles, les scores et les classes prédites sur les mêmes fenêtres de test. Vérifiez que la commande annonce huit fenêtres témoins (*golden vectors*) et produit les en-têtes du firmware.

![Quantification de l’entrée INT8](../../docs/figures/tp03-quantification-entree.png)

*Paramètres du modèle de référence. Deux valeurs d’entrée du test atteignent une borne de la plage INT8.*

Sur le test de référence, les versions FP32 et INT8 obtiennent toutes deux une accuracy de 0,961 et prédisent la même classe pour les 51 fenêtres. Le modèle INT8 occupe 2 176 octets contre 2 040 pour le FP32. Pour ce réseau de 67 paramètres, les métadonnées de quantification occupent plus d’espace que l’économie réalisée sur les poids.

## 2. Vérifier la quantification sur plusieurs réseaux

Un seul réseau ne suffit pas pour conclure que la quantification fonctionne. La commande suivante entraîne sept réseaux avec la recette du TP02, de la régression logistique (4-3, 15 paramètres) à deux couches cachées (4-16-16-3, 403 paramètres), puis convertit chacun en FP32 et en INT8. Tous n’utilisent que les opérateurs `FULLY_CONNECTED` et `SOFTMAX` enregistrés dans le firmware.

```sh
uv run python -m tinyml2027.quant_study
```

Chaque réseau passe par une validation croisée sur les sessions d’entraînement : chaque session sert à son tour de validation, et le prétraitement, l’entraînement et la calibration INT8 utilisent les autres. **La session de test n’est jamais lue.** Cette étude mesure l’effet de la quantification ; elle ne sert pas à choisir le modèle déployé, qui reste le 4-8-3 du TP02. Comptez environ 90 s. Les résultats sont écrits dans `results/tp03/quant_study_summary.csv` (un réseau par ligne), `quant_study.csv` (un pli par ligne) et `results/tp03/figures/quant_study.png`.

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

Sur les 28 couples FP32 / INT8 (7 réseaux × 4 plis), une seule fenêtre sur 1 428 change de classe, avec la régression logistique. L’inférence entière recalculée à la main (section 6 du notebook) donne exactement les codes de sortie de l’interpréteur LiteRT pour tous les réseaux : 0 LSB d’écart. Le fichier INT8 devient plus petit que le FP32 entre 8 et 16 neurones cachés : en dessous, les paramètres de quantification de chaque tenseur coûtent plus que l’économie sur les poids.

Vos valeurs peuvent différer légèrement selon l’ordinateur. Contrôlez surtout la colonne d’accord et l’écart `lsb_main_vs_litert`, qui doit rester à 0 ou 1.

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

Pour la Rev2, ajoutez `REV=rev2` devant les deux commandes. Dans [Arduino IDE](../../tutorials/02-arduino-nano/README.md#arduino-ide-pas-à-pas), décommentez `#define NANO_REV2` en tête d’`infer_nano.ino`. La carte originale utilise `Arduino_LSM9DS1` et la Rev2 `Arduino_BMI270_BMM150`.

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

Attendez `rejeu : 8/8 OK, statut OK` et `même modèle`. La commande ne renvoie le code 0 que dans ce cas. `MODÈLE DIFFÉRENT` signifie que la carte exécute un autre modèle que celui de l’étape 1 : recompilez et téléversez. En cas d’échec du rejeu, vérifiez que le firmware a été compilé après la génération de `model_data.h`, `model_params.h` et `golden.h`. Si seuls les codes de sortie diffèrent, cherchez du côté du modèle ou de la bibliothèque TensorFlow Lite Micro ; si les codes d’entrée diffèrent, du côté des caractéristiques et du prétraitement. Corrigez l’écart avant de passer au direct.

Sans le script, ouvrez le moniteur série (`./scripts/arduino.sh monitor -p PORT -c baudrate=115200`), envoyez `R` et attendez `REPLAY RESUME n=8 ok=8` puis `REPLAY STATUT OK`.

## 6. Classer les gestes en direct

Lancez une commande par geste et commencez le geste juste après avoir appuyé sur Entrée. Chaque essai dure 20 s et donne environ 17 décisions, une toutes les 1,1 s.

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

*Essai de référence. La dernière fenêtre de tapotement, prise pendant l’arrêt du geste, a été classée `stationary`.*

Un meilleur score sous 0,6 déclenche l’indication `(incertain)`. Un score élevé peut aussi accompagner une erreur, notamment pour un geste absent de l’entraînement.

## 7. Mesurer les ressources et vérifier la version

Comparez `feat_us` (calcul des caractéristiques) et `invoke_us` (exécution du modèle) à l’intervalle entre deux décisions. Cet intervalle vaut environ 1,1 s à 116 Hz. Dans l’essai de référence, le calcul des caractéristiques prend 0,62 à 0,67 ms et l’inférence 0,09 à 0,13 ms. Relevez vos mesures ainsi que la mémoire utilisée par le modèle dans l’*arena* (champ `arena_used` dans l’en-tête du rejeu).

En cas d’échec du téléversement, fermez le moniteur et appuyez deux fois rapidement sur RESET. La LED orange pulse quand la carte attend un programme. Relancez `./scripts/upload.sh labs/03-embedded-inference/firmware/infer_nano` avec `REV=rev2` devant la commande si nécessaire. Relancez ensuite `uv run python -m tinyml2027.board replay` : la commande compare l’empreinte `# model_sha256` annoncée par la carte à `model_int8_sha256` dans `artifacts/motion/release_manifest.json`. Le nom `# model_version` ne suffit pas : deux modèles différents peuvent porter le même nom. L’[extension MLOps](../../advanced/edge-mlops/README.md) reprend cette vérification pour gérer plusieurs versions.

Le rejeu et le direct ont été vérifiés sur la Nano originale. La validation de la Rev2 se limite à la compilation. Les [mesures sur carte](../../evidence/tp03/README.md), les [tailles compilées](../../evidence/compilation/README.md) et la [synthèse des essais](../../docs/VALIDATION.md) donnent les résultats de référence.

## Parcours JupyterLab pas à pas

Captures réelles : JupyterLab 4.6.6, macOS 15.6, Nano 33 BLE Sense originale, 3 décembre 2026. Vos nombres peuvent différer ; ce qui doit être identique est indiqué à chaque étape.

### J1. Ouvrir le notebook

**Pourquoi.** JupyterLab doit démarrer dans l’environnement du projet, sinon les modules `tinyml2027` et TensorFlow sont introuvables.

1. Branchez la Nano avec un câble USB de données. Fermez le moniteur série de l’IDE Arduino s’il est ouvert.
2. Ouvrez un terminal à la racine du dépôt : *Terminal* sous macOS, *Git Bash* sous Windows (pas PowerShell : le notebook appelle les scripts `bash` du dépôt), un terminal sous Linux.

   ```sh
   cd chemin/vers/TinyML2027
   uv run jupyter lab labs/03-embedded-inference/notebooks/tp03-quantification-deploiement.ipynb
   ```

3. Le navigateur s’ouvre sur JupyterLab. S’il ne s’ouvre pas, copiez dans le navigateur l’adresse `http://localhost:8888/lab?token=…` affichée par le terminal. Laissez ce terminal ouvert pendant tout le TP : le fermer arrête JupyterLab.

![Le notebook TP03 ouvert dans JupyterLab](../../docs/screenshots/tp03-jupyter-01-ouverture.png)

**Contrôle.** À gauche, le dossier `03-embedded-inference/notebooks/` ; en haut à droite, le noyau `Python 3 (ipykernel)` ; en bas, `Idle`. Si le notebook affiche déjà des résultats, ce sont ceux de l’exécution de référence : ils seront remplacés par les vôtres.

### J2. Régler puis tout exécuter

1. Dans la cellule de l’étape 0, vérifiez les trois réglages :
   - `DATA = None` : vos captures `data/` si elles existent, sinon le jeu publié ;
   - `CARTE = True` avec la Nano, `False` sans carte ;
   - `REV = "original"`, ou `"rev2"` pour une Nano 33 BLE Sense Rev2.
2. Menu **Run → Run All Cells**. Si vous avez déjà exécuté des cellules à la main, choisissez plutôt **Run → Restart Kernel and Run All Cells…**, qui repart d’un noyau vide.

![Menu Run de JupyterLab, commande Run All Cells](../../docs/screenshots/tp03-jupyter-02-run-all.png)

Pendant l’exécution, une cellule en cours affiche `[*]` à sa gauche et la barre d’état indique `Busy`. Comptez environ 5 minutes. Ne fermez pas l’onglet.

![Cellule de réglages exécutée](../../docs/screenshots/tp03-jupyter-03-reglages.png)

**Contrôle.** La cellule affiche la racine du dépôt et le dossier de données. Si une cellule s’arrête avec une erreur rouge, les suivantes ne s’exécutent pas : lisez le message, corrigez, puis relancez **Run → Run Selected Cell and All Below** depuis la cellule fautive.

### J3. Partie A : lire la quantification

![Étapes 3 et 4 : échelle calculée à la main, puis par le convertisseur](../../docs/screenshots/tp03-jupyter-04-calibration.png)

**À vérifier.** L’échelle `(max − min) / 255` calculée à la main sur les entrées de calibration est celle que choisit le convertisseur (ici 0.0187017, zéro −57). `tenseurs par canal : aucun` confirme la compatibilité avec Arduino_TensorFlowLite.

![Étape 6 : l’inférence INT8 refaite avec des entiers](../../docs/screenshots/tp03-jupyter-05-int8-a-la-main.png)

**À vérifier.** Les codes softmax calculés à la main égalent ceux de LiteRT, et la dernière ligne annonce `écart max 0 LSB` sur toutes les fenêtres de test. C’est le calcul que fera le Cortex-M4.

![Étape 7 : FP32 et INT8 sur les mêmes fenêtres de test](../../docs/screenshots/tp03-jupyter-06-fp32-int8.png)

**À vérifier.** Accuracy FP32 et INT8, part des fenêtres où les deux versions choisissent la même classe, et taille des deux fichiers. Les points du nuage doivent rester proches de la diagonale.

### J4. Partie B : plusieurs réseaux

L’étape 9 dure environ 90 s : une ligne s’affiche par réseau.

![Étape 9 : sept réseaux en FP32 et INT8](../../docs/screenshots/tp03-jupyter-07-plusieurs-reseaux.png)

**À vérifier.** La colonne `accord` reste proche de 1,000 pour tous les réseaux, `lsb_main_vs_litert` vaut 0, et `int8_vs_fp32` devient négatif à partir de 16 neurones cachés. Les fichiers `results/tp03/quant_study*.csv` et la figure sont écrits.

### J5. Partie C : préparer le firmware

![Étape 12 : en-têtes écrits et caractéristiques C++ comparées à Python](../../docs/screenshots/tp03-jupyter-08-entetes-cpp.png)

**À vérifier.** `model_data.h contient le modèle converti dans ce notebook`, puis une erreur relative C++/Python très inférieure à 1e-4. Si la compilation C++ échoue, installez le compilateur indiqué par le message (étape 3).

### J6. Compiler, téléverser et rejouer sur la carte

![Étapes 13 et 14 : carte trouvée, compilation et téléversement](../../docs/screenshots/tp03-jupyter-09-carte-compilation.png)

**À vérifier.** `carte trouvée sur …` avec votre port (`/dev/cu.usbmodem…` sous macOS, `COM…` sous Windows, `/dev/ttyACM…` sous Linux), puis la Flash et la RAM annoncées et `PORT=…` à la fin du téléversement. Sans carte détectée, la cellule affiche `ARRÊT` et la liste des ports : branchez la carte, relancez à partir de l’étape 13. Si le téléversement échoue, appuyez deux fois rapidement sur RESET (LED orange qui pulse) et réexécutez la cellule de l’étape 14 (**Shift + Entrée**).

![Étape 15 : rejeu des fenêtres témoins sur la carte](../../docs/screenshots/tp03-jupyter-10-rejeu.png)

**À vérifier, à l’identique.** `rejeu : 8/8 OK, statut OK`, `même modèle` et `REJEU ACCEPTÉ`. Avec `REJEU REFUSÉ`, les étapes suivantes ne lancent pas le direct : lisez la colonne qui indique `ECART` (voir l’étape 5 des commandes).

### J7. Classer les trois gestes en direct

**Run All Cells** enregistre seulement le geste choisi dans `GESTE` (par défaut `stationary`, carte posée sans y toucher). Pour les deux autres gestes :

1. Cliquez dans la cellule de l’étape 16 et remplacez `GESTE = "stationary"` par `GESTE = "periodic"`.
2. Appuyez sur **Shift + Entrée** et commencez aussitôt à faire glisser la carte le long du câble. Gardez le geste pendant les 20 s, jusqu’à l’affichage du résumé.
3. Recommencez avec `GESTE = "impact"` en tapotant avec la force utilisée au TP01. **Ne frappez jamais la carte.**

![Étape 16 : un essai en direct de 20 s](../../docs/screenshots/tp03-jupyter-11-direct.png)

4. Sélectionnez la cellule de l’étape 17 et appuyez sur **Shift + Entrée** pour mettre à jour le bilan.

![Étape 17 : bilan des trois gestes](../../docs/screenshots/tp03-jupyter-12-bilan.png)

**À vérifier.** Une ligne par geste, avec le nombre de bonnes réponses, les fenêtres incertaines et les temps `feat_us` et `invoke_us`. Les scores dépendent de vos gestes : comparez la RMS de chaque fenêtre mal classée à celle des autres essais pour l’expliquer.

### J8. Terminer

1. Menu **File → Save Notebook** (ou **Cmd + S** / **Ctrl + S**) si vous voulez garder vos résultats dans le notebook.
2. Menu **File → Shut Down**, puis fermez le terminal. Le port série est libéré pour l’IDE Arduino.
3. Remettez les fichiers listés à l’étape 18 et les journaux de `results/tp03/`.

### Dépannage JupyterLab

| Symptôme | Cause et solution |
| :-- | :-- |
| `ModuleNotFoundError: tinyml2027` | JupyterLab n’a pas été lancé avec `uv run` : fermez-le et relancez la commande de l’étape J1 |
| `racine du dépôt TinyML2027 introuvable` | Le notebook a été copié hors du dépôt : ouvrez celui de `labs/03-embedded-inference/notebooks/` |
| `bash introuvable` (Windows) | Lancez JupyterLab depuis Git Bash, pas depuis PowerShell |
| `impossible d’ouvrir … Le port est-il déjà ouvert` | Fermez le moniteur série de l’IDE Arduino ou un autre notebook, puis réexécutez la cellule |
| `étape ignorée : pas de carte` | `CARTE = False` ou aucune carte détectée à l’étape 13 : ce n’est pas un résultat sur carte |
| Le noyau reste `Busy` plus de 5 minutes | Menu **Kernel → Interrupt Kernel**, puis relancez depuis la cellule arrêtée |

## Questions et livrables

1. Pourquoi les données de calibration proviennent-elles de l’entraînement ? Que devient une entrée qui dépasse la borne INT8 ?
2. Pourquoi vérifier les codes INT8 d’entrée et de sortie alors que la classe prédite est déjà comparée ?
3. Faites un mouvement absent de l’entraînement. Quelle classe et quel score obtenez-vous ? Que peut-on déduire du seuil d’incertitude ?
4. Si l’*arena* est réduite à 512 octets, que se passe-t-il à l’initialisation sachant que le modèle de référence en utilise 788 ?
5. Dans l’étude sur plusieurs réseaux, pourquoi le fichier INT8 est-il plus grand que le FP32 pour le 4-8-3 et plus petit pour le 4-64-3 ?
6. Pourquoi l’étude sur plusieurs réseaux n’utilise-t-elle pas la session de test, alors qu’elle ne fait que comparer FP32 et INT8 ?

Remettez `comparison.json`, `results/tp03/quant_study_summary.csv`, votre journal du rejeu, des prédictions et des ressources, ainsi que vos réponses. Pour le parcours sur ordinateur, remettez le résultat du test C++.

## Corrigé

<details>
<summary>Afficher les réponses</summary>

1. La calibration fixe les plages de quantification à partir des données d’entraînement. Utiliser le test pour les fixer introduirait des informations du test dans le modèle quantifié avant son évaluation. Une entrée au-delà de la plage est ramenée à la borne la plus proche, −128 ou 127. Des valeurs différentes peuvent alors donner le même code.
2. Une erreur de centrage, d’échelle ou d’arrondi peut modifier les codes INT8 alors que la classe gagnante reste identique. Comparer séparément les codes d’entrée et de sortie aide à localiser l’écart entre le prétraitement et l’inférence.
3. Relevez la classe et le meilleur score affichés pendant votre essai. La classe dépend du mouvement et de la fenêtre. Le modèle choisit parmi ses trois classes apprises. L’indication `(incertain)` s’affiche si le meilleur score est inférieur à 0,6. Un geste inconnu peut tout de même recevoir un score élevé.
4. Avec 512 octets disponibles pour un besoin de 788 octets, l’interpréteur ne peut pas allouer ses tenseurs. Le firmware affiche `ERREUR init=AllocateTensors` et l’inférence ne démarre pas.
5. Les poids passent de 4 octets à 1 octet, mais chaque tenseur porte son échelle et son zéro, et le fichier ajoute les étapes de quantification de l’entrée et de la sortie. Avec 67 paramètres, ce surcoût dépasse l’économie sur les poids. Avec 515 paramètres, les poids dominent le fichier : le gain atteint 27 %.
6. Afficher les scores de sept réseaux sur le test pousserait à choisir le meilleur d’après le test, qui ne serait alors plus indépendant. La validation croisée sur les sessions d’entraînement suffit pour mesurer l’effet de la quantification ; le test reste réservé à l’évaluation unique du modèle choisi au TP02.

</details>
