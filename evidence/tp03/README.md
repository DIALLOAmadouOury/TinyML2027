# TP03 — inférence de mouvements sur la Nano : validé sur matériel

**Date :** 23/11/2026. **Poste :** macOS 15.6 (Apple Silicon). **Carte :** Nano 33 BLE Sense V1 (LSM9DS1).
**Chaîne :** Arduino CLI 1.5.1, mbed_nano 4.6.0, Arduino_TensorFlowLite `7948b85e` (kissfft incluse), Arduino_LSM9DS1 1.1.1.
**Modèle :** `motion-v1`, INT8, SHA-256 `023e01b8d61b1f962f30a660ff1528a50a8716862fec1f1b459b377944db2879` (annoncé par la carte au démarrage). Entraînement sur s01 à s04, test sur s05.

| Étape | Résultat | Statut |
|---|---|---|
| Compilation, carte originale | 183 872 octets de Flash (18 %), 61 792 octets de RAM statique (23 %), voir `tp03-infer_nano-compile-original.log` | compilé |
| Compilation, Rev2 (`REV=rev2`) | voir `tp03-infer_nano-compile-rev2.log` | **compilé seulement** (pas de carte Rev2) |
| Parité des features C++/Python sur le Mac | `tests/test_features_cpp.py` : réussi | testé (hôte) |
| Rejeu des 8 golden vectors sur la carte | 8/8 OK ; 0 cran d'écart en entrée et en sortie ; features ≤ 668 µs ; `Invoke()` ≤ 108 µs ; arena 788/4096 octets (`tp03-replay-macos15.6-v1.txt`) | **validé sur matériel** |
| Direct, immobile (20 s) | 17/17 « stationary » (`tp03-live-stationary-macos15.6-v1.txt`) | **validé sur matériel** |
| Direct, glisser (20 s) | 17/17 « periodic » (`tp03-live-periodic-macos15.6-v1.txt`) | **validé sur matériel** |
| Direct, tapoter (20 s) | 16/17 « impact » ; la dernière fenêtre, classée « stationary » (crest 3,3), a sans doute été prise après la fin des tapotements (`tp03-live-impact-macos15.6-v1.txt`) | **validé sur matériel** |

Pendant le test en direct, le geste était fait par l'enseignant, à la consigne donnée dans la conversation. Le journal brut de chaque essai est enregistré à partir de l'envoi de la commande `L`.

## TP03 v2 : plusieurs réseaux, notebook et pilotage de la carte (3 décembre 2026)

**Poste :** macOS 15.6 (Apple M4), Python 3.12.7, TensorFlow 2.21.0. **Carte :** Nano 33 BLE Sense originale (LSM9DS1), `/dev/cu.usbmodem11101`. **Données :** captures de l'enseignant, identiques octet pour octet à `datasets/motion-nano-v1`.
**Modèle :** `motion-local` (4-8-3 réentraîné par le notebook du TP02), INT8, 2 192 octets, SHA-256 `742109a1f32c2c42…`. Les en-têtes de ce modèle ne sont pas commités : le firmware du dépôt garde ceux de `motion-v1`.

| Étape | Résultat | Statut |
|---|---|---|
| Étude sur 7 réseaux (`quant_study`) | 28 couples FP32/INT8 sur les sessions d'entraînement ; accord des classes ≥ 0,995 ; 0 LSB entre l'inférence entière à la main et LiteRT (`tp03-quant-study-macos15.6.csv`) | testé (hôte) |
| Notebook `tp03-quantification-deploiement.ipynb` | exécuté de haut en bas par nbconvert, carte branchée, sans erreur | testé |
| Compilation, carte originale | 183 984 octets de Flash (18 %), 61 792 octets de RAM statique (23 %) | compilé |
| Rejeu des 8 golden vectors | 8/8 OK, 0 LSB, même SHA-256, arena 788/4096 octets (`tp03-replay-macos15.6-motion-local.txt`) | **validé sur matériel** |
| Rejeu lu pendant le redémarrage | le rejeu automatique du démarrage, lu sans en-tête, est refusé (`MODÈLE DIFFÉRENT`) ; corrigé dans `board.py`, qui attend la fin du démarrage (`tp03-replay-sans-en-tete-refuse.txt`) | défaut corrigé |
| Direct, immobile (20 s) | 15/17 « stationary » ; fenêtres 12 et 13 classées « impact » (scores 0,80 et 0,84) avec une rms de 0,0007 à 0,0008 g contre 0,0005 g juste avant : petite vibration probable (`tp03-live-stationary-macos15.6-motion-local.txt`) | **validé sur matériel** |
| Direct, glisser (20 s) | 17/17 « periodic » (`tp03-live-periodic-macos15.6-motion-local.txt`) | **validé sur matériel** |
| Direct, tapoter (20 s) | 17/17 « impact », rms ≈ 0,015 g, plus forte qu'à l'enregistrement (`tp03-live-impact-macos15.6-motion-local.txt`) | **validé sur matériel** |

Figure : `docs/figures/tp03-live-scores-motion-local.png`. Non testé : Rev2, Windows et Linux pour ce nouveau parcours.

**Exécution du notebook pour les captures** (même jour, même carte, carte posée) : rejeu 8/8 OK, même SHA-256 (`tp03-replay-macos15.6-motion-local-notebook.txt`) ; direct immobile 17/17 « stationary » (`tp03-live-stationary-macos15.6-motion-local-notebook.txt`). Captures JupyterLab 4.6.6 dans `docs/screenshots/tp03-jupyter-*.png`, prises avec Chromium headless (Playwright) sur ce notebook déjà exécuté, sans exécuter de cellule.
