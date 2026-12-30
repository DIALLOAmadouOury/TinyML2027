# Campagne Windows, deux cartes — rapport (30/11/2026)

Poste : Windows 10 Pro 10.0.19045, Git Bash, environnement installé par `setup.sh` (Python 3.12, TensorFlow 2.21, arduino-cli 1.5.1, `arduino:mbed_nano` 4.6.0). Branche `test-windows` (commit `7e2e463`).

Deux cartes, COM14 et COM16, branchées pour tester deux exemplaires (le port est donc donné à chaque commande). Toutes deux identifiées **originales** (LSM9DS1) : la Rev2 n'est toujours pas testée.

**Périmètre, à la demande de l'enseignant :** aucun nouveau geste enregistré. Le code et l'entraînement sont testés avec les données existantes (`datasets/motion-nano-v1`, plus la session `data/w01` enregistrée sous Windows le 24/11). Sur les cartes, seules les étapes qui ne demandent pas de manipulation ont été faites : identification, rejeu des golden vectors, exemples 03/05, direct carte posée.

## Résultats

| Étape | Commande (telle que dans les README) | Résultat | Journal |
|---|---|---|---|
| Tests auto | `uv run pytest -q` | OK, 41 passed, 1 skipped | `00_pytest.txt` |
| Tuto 02 ét. 3 | `board_identify` sur COM14 et COM16 | `verdict=nano33ble_sense_original` ×2 | `02_*`, `03_*` |
| TP01 ét. 1 | compile/upload `imu_capture`, `capture info --port` | OK sur les deux cartes | `10_tp01_etape1.txt` |
| TP01 erreurs | port occupé / mauvais firmware | messages conformes au tableau du TP01 | `11_*`, `12_*` |
| TP01 ét. 6 | `build_features --data datasets/motion-nano-v1` | 255/255 fenêtres | `20_*.txt` |
| TP02 | `train_motion --test-session s05` | test dense 0,961, CV 0,864 (= README) | `20_*.txt` |
| TP02 mini-exp. | `train_motion --test-session s03` | macro-F1 test 0,556 (README : ≈ 0,56) | `42_*.txt` |
| TP02 garde-fou | une seule session | refus « au moins 2 sessions d'entraînement » | `44_*.txt` |
| TP03 ét. 1 | `quantize_motion` **sans option** | **ÉCHEC EXIT=1** (voir défaut 1) | `20_*.txt` |
| TP03 ét. 1 | `quantize_motion --data datasets/motion-nano-v1` | OK : 0,961/0,961, accord 1,000, INT8 2176 o, 8 golden vectors | `21_*.txt` |
| TP03 ét. 2 | `pytest tests/test_features_cpp.py -v` | **skipped** (pas de compilateur C++ hôte) ; README annonce `1 passed` | `22_*.txt` |
| TP03 ét. 3 | compile `infer_nano` | OK, Flash 184 088 o (18 %), RAM 61 792 o (23 %) | `23_*.txt` |
| TP03 ét. 4 | rejeu `R`, modèle réentraîné sous Windows (`c9219c49…`) | **8/8 OK, 0 LSB** sur COM14 et COM16 ; SHA carte = manifest | `25_*.txt` |
| TP03 ét. 5 | direct `L`, cartes posées, 22 s | COM14 18/18 et COM16 17/17 `stationary` ; 1 fenêtre invalide (lacune) signalée sur COM16 | `26_*.txt` |
| Ex. 03 / 05 | train, convert, compile, upload, `verify.py` | FP32 écart 2,4·10⁻⁷, INT8 ≤ 1 LSB ; RÉSULTAT OK sur **les deux cartes** | `40_*.txt`, `45_*.txt` |
| Tuto 01 | `pytest --nbmake tutorials/01-python-jupyter` | 4 passed | `41_*.txt` |
| Hors ligne | modèle s05 sur `w01` (session jamais vue) | FP32 et INT8 51/51 (une seule session : ne pas généraliser) | `43_*.txt` |
| Remise | en-têtes du dépôt, compile, upload, `R` | `023e01b8…`, 8/8 OK, 0 LSB sur les deux cartes | `50_*`, `51_*` |

Non testé : gestes en direct (`periodic`, `impact`), acquisition guidée, débranchement pendant l'enregistrement, MLOps, Arduino IDE, Rev2.

## Défauts et écarts trouvés

1. **TP03 étape 1 : la commande du README échoue** pour qui a suivi le TP02 avec le dataset fourni (cas annoncé « sans carte »). `quantize_motion` lit `data/` par défaut et s'arrête : « aucun enregistrement valide de la session s05… indiquez … --data datasets/motion-nano-v1 ». Le message est clair, mais le README ne mentionne pas l'option. À ajouter, comme dans le TP02 (« Sans données du TP01 ? »). Déjà signalé le 24/11, toujours pas dans le README.
2. **TP03 étape 2 sous Windows** : `1 skipped` au lieu de `1 passed`, sans explication dans le README. Il faut soit documenter l'installation d'un compilateur C++ hôte, soit écrire que le test est sauté sous Windows et ce que cela implique (le rejeu sur la carte reste alors le seul contrôle features C++ = Python).
3. **Libellé de version ambigu** : un modèle réentraîné par l'étudiant s'annonce `model_version=motion-v1`, comme le modèle du dépôt, alors que son SHA est différent (`c9219c49…` contre `023e01b8…`). Seul le SHA permet de les distinguer. Le TP03 (étape 7) le dit bien, mais un libellé distinct éviterait la confusion.
4. **Cadence propre à chaque carte** : COM16 mesure 112,5 Hz, COM14 115,4 Hz, la carte de référence 116 Hz. Le firmware recalcule `fs` par fenêtre, donc rien n'est faussé, mais les README présentent « 116 Hz mesurés » comme la valeur de la carte originale. À formuler comme une mesure d'une carte (« sur la carte de référence »), avec une plage observée (112–116 Hz).
5. **Tuto 02 étape 3** : la sortie de référence liste `0x5F` (HTS221), absent sur les deux cartes de ce test (`0x1E,0x39,0x5C,0x6B`). Le verdict reste juste ; préciser que la liste I2C peut varier selon les lots et que seul `verdict=` compte.
6. Cosmétique : sous Windows, arduino-cli répond en français (« Le croquis utilise… ») alors que le README montre la sortie anglaise ; l'aide de `capture --help` ne décrit pas `record` ni `guided`.

## État laissé

- Les deux cartes exécutent `infer_nano` avec le modèle du dépôt (`motion-v1`, `023e01b8…`).
- En-têtes du firmware remis à l'état du dépôt (`git status` propre hors ce dossier).
- `artifacts/motion/` (ignoré par Git) contient le modèle réentraîné sous Windows, test s05.

## Corrections apportées (30/11/2026, après validation des points 1 à 5)

| Point | Correction | Preuve |
|---|---|---|
| 1 | TP03 étape 1 : deux commandes selon le dataset (`data/` ou `--data datasets/motion-nano-v1`), message d'arrêt expliqué. **CI** : `--data` ajouté aux deux appels de `quantize_motion` (sans lui, l'étape TP03 de la CI échouait dans un clone neuf). | `64_*.txt` |
| 2 | `setup.sh` (Windows) installe **w64devkit 2.11.0** (GCC 16.2.0, Unlicense) dans `.tools/`, version et SHA-256 figés dans `config/versions.lock` (empreinte = champ `digest` de l'API GitHub de la release `skeeto/w64devkit` v2.11.0). Le test le trouve sans modifier le PATH. Le compilateur a révélé un défaut de portabilité : `M_PI` (non standard) dans `features.h`, remplacé par `kPi`, même valeur float. Firmware : même taille (184 088 o), rejeu identique ligne pour ligne. Rev2 compilée (205 040 o). Documentation : TP03 étape 2, INSTALLATION (4 Go sous Windows), README. | `60_*`, `61_*`, `62_*`, `63_*` |
| 3 | `quantize_motion` : version par défaut `motion-local` ; `motion-v1` reste le modèle de référence du dépôt. TP03 explique la différence (poids non reproductibles bit à bit d'un ordinateur à l'autre) et rappelle que seul le SHA-256 fait foi. MLOps : la commande `--model-version motion-v1` précède `release build`. Vérifié : carte COM14 → `model_version=motion-local`, rejeu OK ; `release build --version motion-v1` sur des en-têtes `motion-local` → REFUSÉ avec la commande à lancer. | `65_*`, `66_*`, `67_*` |
| 4 | Tutoriel 02, TP01, DATA_CONTRACT : 116 Hz = carte de référence ; 112,5 et 115,4 Hz mesurés sur deux autres cartes. | — |
| 5 | Tutoriel 02 étape 3 : seule la ligne `verdict=` compte ; liste I2C observée sans `0x5F`. | `03_*` |

Passe finale : `uv run pytest -q` → **42 passed, 0 skipped** ; les deux cartes annoncent `motion-v1` / `023e01b8…`, rejeu 8/8 à 0 LSB.

Non vérifié : la CI GitHub Actions avec ces changements (rien n'a été poussé), w64devkit sous Windows 11, compilation C++ hôte sous macOS/Linux après le passage à `kPi` (changement trivial, mais non relancé sur ces systèmes).
