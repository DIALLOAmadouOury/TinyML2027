# Contrôle sur carte après la fusion de test-windows (30/11/2026)

Poste : macOS 15 (Darwin 24.6.0), Mac M4, environnement de `setup.sh` (arduino-cli 1.5.1, `arduino:mbed_nano` 4.6.0). Commit `d2d24d6` (fusion de `test-windows` dans `main`). Une Nano 33 BLE Sense **originale** (LSM9DS1) sur `/dev/cu.usbmodem114101`.

| Étape | Commande | Résultat | Journal |
|---|---|---|---|
| TP03 ét. 3 | `./scripts/compile.sh` puis `upload.sh` `infer_nano` (en-têtes du dépôt) | Flash 183 968 o (18 %), RAM 61 792 o (23 %), téléversement OK | `01_*` |
| TP03 ét. 4 | rejeu `R` | `REPLAY RESUME n=8 ok=8`, 0 LSB, `STATUT OK` ; `model_version=motion-v1`, SHA `023e01b8…` = manifest | `02_*` |
| TP03 ét. 5 | direct `L`, carte posée, 22 s | 18/18 `stationary`, aucune fenêtre invalide ; fs mesurée 112,5 Hz ; feat 0,62–0,66 ms, invoke 0,09–0,12 ms | `03_*` |

Le premier firmware compilé avec `kPi` (à la place de `M_PI`) donne sur Mac la même taille que sous Windows (à quelques octets près, selon le chemin du build) et un rejeu identique.

Non testé ici : gestes `periodic` et `impact` en direct, acquisition TP01, Rev2 sur carte.
