# Inférence audio embarquée

L'Arduino exécute la chaîne de reconnaissance sans faire appel au PC pour la classification. Le [sketch final `audio_inference.ino`](audio_inference/audio_inference.ino) est disponible dans ce dépôt. Le modèle Edge Impulse V3 quantifié int8 est exporté comme bibliothèque Arduino ; la bibliothèque utilisée s'appelle `TinyML_-_Classification_Audio_inferencing` (1.0.1).

Matériel : Arduino Nano 33 BLE Sense, support de carte Arduino Mbed Nano 4.6.0. Le sketch utilise `PDM.h`, la bibliothèque d'inférence et `run_classifier_continuous`. L'inférence utilise une fenêtre de 1,5 s et trois subdivisions de 500 ms à 16 kHz.

## Compilation et téléversement

Dans Arduino IDE : installer l'archive Arduino Library téléchargée depuis Edge Impulse, sélectionner Arduino Nano 33 BLE Sense et le port correspondant, ouvrir le [sketch](audio_inference/audio_inference.ino), puis compiler et téléverser. Fermer Node-RED avant le téléversement.

Dans l'environnement de travail CLI déjà configuré durant le projet, les commandes utilisées étaient :

```bash
./scripts/arduino.sh compile --fqbn arduino:mbed_nano:nano33ble --build-path "$BUILD" "$SKETCH"
./scripts/arduino.sh upload --fqbn arduino:mbed_nano:nano33ble --port COM4 --input-dir "$BUILD" "$SKETCH"
```

Les chemins `BUILD` et `SKETCH` désignent respectivement le dossier de compilation et le dossier contenant le sketch sur le PC ; le port COM peut varier.

Les résultats sont envoyés en JSON à 115200 bauds. Voir la [documentation technique](../doc/documentation.md).
