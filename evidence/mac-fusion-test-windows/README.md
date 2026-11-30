# Contrôle sur carte après la fusion de test-windows (30/11/2026)

Poste : macOS 15 (Darwin 24.6.0), Mac M4, environnement de `setup.sh` (arduino-cli 1.5.1, `arduino:mbed_nano` 4.6.0). Commit `d2d24d6` (fusion de `test-windows` dans `main`). Une Nano 33 BLE Sense **originale** (LSM9DS1) sur `/dev/cu.usbmodem114101`.

| Étape | Commande | Résultat | Journal |
|---|---|---|---|
| TP03 ét. 3 | `./scripts/compile.sh` puis `upload.sh` `infer_nano` (en-têtes du dépôt) | Flash 183 968 o (18 %), RAM 61 792 o (23 %), téléversement OK | `01_*` |
| TP03 ét. 4 | rejeu `R` | `REPLAY RESUME n=8 ok=8`, 0 LSB, `STATUT OK` ; `model_version=motion-v1`, SHA `023e01b8…` = manifest | `02_*` |
| TP03 ét. 5 | direct `L`, carte posée, 22 s | 18/18 `stationary`, aucune fenêtre invalide ; fs mesurée 112,5 Hz ; feat 0,62–0,66 ms, invoke 0,09–0,12 ms | `03_*` |
| TP03 ét. 5 | direct `L`, tentative de glissement, 26 s | carte restée immobile (rms 0,0005 g pendant toute la capture) : l'enseignant n'avait pas encore reçu la consigne. Essai inexploitable, conservé | `04a_*` |
| TP03 ét. 5 | direct `L`, 120 s, glissement puis tapotements, enchaînés par l'enseignant | voir ci-dessous | `04b_*` |

Firmware compilé avec `kPi` à la place de `M_PI` : 183 968 octets sur ce Mac, contre 184 088 octets sous Windows (`evidence/windows-2cartes/62_*`). L'écart de 120 octets n'a pas été expliqué. Le rejeu est identique ligne pour ligne pour les classes et les écarts (0 LSB).

## Gestes en direct (`04b_*`)

Le découpage ci-dessous vient de la RMS mesurée par la carte : la chronologie exacte des gestes n'a pas été notée pendant l'essai.

| Temps | RMS mesurée | Classes affichées | Lecture |
|---|---|---|---|
| 0 à 62 s | 0,0005 g (repos) | 53 `stationary` | carte immobile avant le début des gestes |
| 64 à 66 s | 0,011 à 0,021 g | 3 `impact` | transition (prise en main) |
| 67 à 81 s | 0,06 à 0,72 g, pic ≈ 1 Hz | 11 `periodic`, 1 `impact` | glissement |
| 82 à 91 s | 0,005 à 0,007 g | 9 `impact` | tapotements |
| 92 à 108 s | 0,0006 à 0,0008 g | `stationary`, 2 `impact` (95-96 s) | pause ou tapotements trop doux : non déterminé |
| 110 à 112 s | 0,003 à 0,007 g, facteur de crête 10 à 12 | 3 `impact` | tapotements |
| 113 à 120 s | retour à 0,0006 g | `stationary` | carte au repos |

Aucune ligne `ERREUR`, aucune fenêtre invalide, aucune indication `(incertain)` ; cadence 112,3 Hz. Le glissement était plus énergique qu'à l'entraînement (rms jusqu'à 0,7 g contre ≈ 0,1 g dans les fenêtres témoins). Ce n'est **pas** une mesure de taux de réussite : sans chronologie des consignes, on ne peut pas compter les erreurs. Pour une mesure propre, refaire un geste à la fois, 20 s chacun.

Non testé ici : acquisition TP01, Rev2 sur carte.
