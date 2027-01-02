# Partie 2 — Classification audio

## Principe du projet

Reconnaître un mot en continu à partir d'un microphone impose de distinguer la parole utile du bruit, mais aussi de réagir rapidement sans interrompre l'écoute. L'application étudiée reconnaît quatre noms de composants électroniques : capacité, microcontrôleur, relais et résistance. Le modèle tourne directement sur l'Arduino Nano 33 BLE Sense ; Node-RED reçoit les prédictions par liaison série USB et permet de suivre le résultat.

![Supervision audio pendant un essai réel](doc/figures/11_dashboard.png)

Trois versions du modèle ont été évaluées sous Edge Impulse. La version retenue atteint 87,5 % en validation et 66,67 % sur le test indépendant. Ce contraste illustre les difficultés d'une reconnaissance vocale sur un corpus limité.

Deux classes supplémentaires complètent le vocabulaire : `noise` pour le bruit ambiant et `unknown` pour les mots non ciblés.

```mermaid
flowchart LR
    A["Microphone PDM<br/>16 kHz"] --> B["Extraction MFCC"]
    B --> C["Classificateur int8<br/>Arduino"]
    C --> D["JSON<br/>USB série"]
    D --> E["Node-RED<br/>Supervision"]
```

## 1. Acquisition et préparation des données

La constitution du corpus a nécessité une collecte répétée et régulière des différents mots. Pour faciliter cette étape, une extension locale, **Acquisition guidée TinyML**, a été développée en HTML, CSS et JavaScript et intégrée à Edge Impulse Studio. Elle pilote l'enregistrement de lots de 10 secondes via le microphone PDM de l'Arduino (16 kHz), guide les créneaux de parole et facilite le découpage des clips après écoute, en distinguant apprentissage et test.

![Interface de collecte automatique intégrée à Edge Impulse](doc/figures/18_extension_collecte.png)

Les premiers essais ont révélé un problème de synchronisation : un diagnostic a mesuré un délai de 43,08 s entre la demande et le démarrage du microphone. L'extension déclenche donc les consignes de parole sur l'événement de démarrage réel émis par Studio, plutôt que sur un délai fixe.

Le choix d'une durée de clip de 1,5 s tient compte des mots longs, notamment « microcontrôleur ». Les enregistrements incomplets ou incorrectement étiquetés doivent être écartés. Le jeu de données est constitué en réservant chaque lot à l'apprentissage ou au test avant découpage.

| Jeu | Nombre de clips | Durée |
|---|---:|---:|
| Apprentissage | 80 | 2 min |
| Test indépendant | 48 | 1 min 12 s |
| **Total** | **128** | **3 min 12 s** |

![Répartition du dataset Edge Impulse](doc/figures/01_dataset.png)

[Code de l'extension](1-EdgeImpulse/guide_acquisition.html) · [Protocole d'acquisition et diagnostic de synchronisation](1-EdgeImpulse/instructions.md)

## 2. Transformer la parole en caractéristiques MFCC

L'impulsion associe le traitement MFCC à un réseau neuronal de classification à six sorties. Une fenêtre audio de 1,5 s contient 24 000 échantillons, transformés en 975 caractéristiques (75 trames de 13 coefficients).

![Configuration de l'impulsion audio](doc/figures/02_impulse.png)

| Paramètre MFCC | Valeur |
|---|---:|
| Fréquence d'échantillonnage | 16 kHz |
| Fenêtre audio | 1 500 ms |
| Pas de fenêtre à l'entraînement | 1 500 ms |
| Longueur et pas d'une trame | 20 ms |
| Coefficients cepstraux | 13 |
| Filtres Mel | 32 |
| Longueur FFT | 512 |
| Fenêtre de normalisation | 101 |
| Préemphase | 0,98 |

[Paramètres MFCC](doc/figures/03_mfcc.png) · [Explorateur des caractéristiques](doc/figures/04_features.png)

## 3. Comparer les versions V1, V2 et V3

Le premier modèle donne des résultats insuffisants, notamment pour le relais. Plusieurs essais d'entraînement ont donc été menés en modifiant le nombre de cycles, le taux d'apprentissage, la taille du lot et l'augmentation des données audio. Les réglages relevés comprennent notamment 100 cycles, un taux de 0,005 et un lot de 32, puis 50 cycles, un taux de 0,001 et un lot de 8.

L'architecture observée repose sur deux blocs de convolution 1D (8 puis 16 filtres), des couches de dropout de 0,25 et une sortie à six classes. Des variations de l'ajout de bruit et du masquage de bandes temporelles et fréquentielles ont été expérimentées.

### Résultats en validation

| Modèle int8 | Exactitude | Perte | F1 pondéré | ROC-AUC |
|---|---:|---:|---:|---:|
| V1 | 50,0 % | 0,85 | 0,43 | 0,95 |
| V2 | 75,0 % | 0,67 | 0,70 | 0,97 |
| **V3** | **87,5 %** | **0,38** | **0,85** | **1,00** |

V1 et V2 présentent notamment des difficultés sur le relais. V3 est retenu pour le déploiement en raison de ses meilleurs résultats de validation. Les variations observées ne permettent pas d'attribuer le gain à un seul hyperparamètre ; les réglages exacts sauvegardés par version restent à vérifier dans Studio.

![Matrice de confusion de V3 en validation](doc/figures/05_validation.png)

[Matrice V1](doc/figures/12_validation_v1.png) · [Matrice V2](doc/figures/14_validation_v2.png) · [Réglages expérimentés](doc/figures/16_reglages_entrainement.png) · [Augmentation audio](doc/figures/17_augmentation_audio.png)

## 4. Au-delà de la validation : le test indépendant

Sur le jeu de test indépendant, V3 obtient **66,67 % d'exactitude**, soit 32 clips correctement classés sur 48. Le F1 pondéré est de 0,67 et la ROC-AUC de 0,86.

![Matrice de confusion du test indépendant](doc/figures/09_confusion_test.png)

Les classes résistance et inconnu présentent un rappel de 50 %. Le relais et le bruit ambiant atteignent 87,5 %. La capacité reçoit également des faux positifs provenant d'autres classes. L'écart entre validation et test révèle les limites de généralisation du modèle.

Une calibration de la détection d'événements a également été réalisée sous Edge Impulse. La configuration capturée donne un FAR moyen de 11,1 % et un FRR moyen de 46,9 %. Ces mesures sur audio simulé sont distinctes de l'exactitude de classification sur les clips.

[Résultats de test](doc/figures/08_test.png) · [Calibration FAR/FRR](doc/figures/20_calibration_far_frr.png)

## 5. Passer à l'écoute continue sur Arduino

Le modèle V3 est exporté en bibliothèque Arduino quantifiée int8 (version 1.0.1), avec le compilateur EON. Le sketch initialise le microphone PDM et utilise un double buffer pour alimenter l'inférence continue.

La première implémentation divisait la fenêtre de 1,5 s en quatre subdivisions de 375 ms. Le passage à trois subdivisions de 500 ms permet un alignement entier avec les trames MFCC de 20 ms. Le comportement en direct a paru plus stable, sans mesure contrôlée permettant de quantifier cette amélioration.

| Paramètre | Configuration retenue |
|---|---|
| Fenêtre audio | 24 000 échantillons / 1 500 ms |
| Subdivisions | 3 × 8 000 échantillons / 500 ms |
| Cadence nominale | 2 prédictions/s |
| Gain PDM | 127 |
| Communication | USB série, 115200 bauds, JSON |

L'extraction MFCC et la classification s'effectuent entièrement sur l'Arduino, sans connexion Internet.

[Sketch Arduino](2-ArduinoMicrophone/audio_inference/audio_inference.ino) · [Instructions de déploiement](2-ArduinoMicrophone/README.md)

## 6. Visualiser et stabiliser les décisions avec Node-RED

Le flow reçoit les messages série, décode le JSON et applique des seuils de confiance spécifiques aux classes. Ce post-traitement rejette les détections incertaines sans modifier les probabilités calculées par le modèle. Le flow final fixe les seuils à 90 % pour capacité, 70 % pour microcontrôleur et résistance, et 55 % pour relais. Les classes `noise` et `unknown` restent distinctes des mots cibles.

![Flow Node-RED](doc/figures/10_flow_nodered.png)

Le dashboard permet de consulter les six probabilités, la classe prédite, le dernier mot reconnu et les temps de calcul. Une détection acceptée reste visible quatre secondes, puis l'affichage revient à l'état « En écoute », sans interrompre l'inférence. Un historique des dernières prédictions est disponible avec export CSV.

La capture montre 137 ms d'extraction MFCC et 9 ms de classification, soit un temps de calcul cumulé de 146 ms. La cadence est de deux prédictions par seconde. Ces mesures ponctuelles ne comprennent ni la durée d'acquisition de la fenêtre, ni la transmission série, ni l'affichage.

[Flow Node-RED](3-NodeRED/flows.json) · [Configuration et reproduction du flow](3-NodeRED/README.md)

[Vidéo de démonstration](doc/demo_classification_audio.mp4) (extrait de 28 s : résistance, capacité et microcontrôleur).

## Conclusion

La chaîne fonctionne depuis la collecte des exemples jusqu'à l'affichage des prédictions issues de l'Arduino. L'extension a apporté une solution concrète au problème de synchronisation des acquisitions ; le passage à l'inférence continue et le dashboard ont permis d'observer les décisions en situation réelle.

Le meilleur modèle en validation (87,5 %) n'atteint que 66,67 % sur le jeu indépendant. Le post-traitement facilite la lecture des résultats, mais ne corrige pas les erreurs du modèle lui-même. Les confusions, notamment avec la capacité et les mots inconnus, restent un axe d'amélioration du corpus et du système de reconnaissance.

## Ressources

- [Projet Edge Impulse](1-EdgeImpulse/link_to_edge_impulse.md)
- [Extension et protocole d'acquisition](1-EdgeImpulse/instructions.md)
- [Documentation technique détaillée](doc/documentation.md)
- [Captures expérimentales](doc/figures/)
- [Déploiement Arduino](2-ArduinoMicrophone/README.md)
- [Supervision Node-RED](3-NodeRED/README.md)

Le sketch Arduino et le flow utilisés pour la supervision sont disponibles dans ce dépôt.

---

## 7. Reproduire le projet

La reproduction suit quatre opérations : constituer ou réutiliser le corpus dans Edge Impulse, entraîner et exporter le modèle, programmer l'Arduino, puis connecter le tableau de bord.

### Prérequis

- Arduino Nano 33 BLE Sense originale, microphone PDM intégré et câble USB.
- Compte Edge Impulse Studio et carte connectée en acquisition distante.
- Arduino IDE avec la plateforme Arduino Mbed OS Nano Boards (4.6.0).
- Python pour servir l'extension locale, Node.js et Node-RED avec FlowFuse Dashboard 2.0.

### Étape 1 — Récupérer le projet et préparer le corpus

```bash
git clone https://github.com/DIALLOAmadouOury/TinyML2027.git
cd TinyML2027/TinyML_project/PARTIE_2_ClassificationAudio/1-EdgeImpulse
python -m http.server 8080 --bind 127.0.0.1
```

Le [projet Edge Impulse d'origine](1-EdgeImpulse/link_to_edge_impulse.md) contient les acquisitions et les essais d'entraînement ; son accès dépend des autorisations Studio. Avec un nouveau projet, utiliser le panneau *Data acquisition* de Studio ou ajouter l'[extension d'acquisition guidée](1-EdgeImpulse/guide_acquisition.html) à l'adresse `http://localhost:8080/guide_acquisition.html`. Dans ce second cas, adapter l'identifiant de projet (actuellement 1201334) et les liens Studio dans le fichier HTML au nouveau projet, puis suivre le [protocole d'installation](1-EdgeImpulse/instructions.md). Ne pas publier de clé API.

Connecter la carte, enregistrer les quatre mots `capacite`, `microcontroleur`, `relais`, `resistance`, ainsi que `noise` (silence/bruit ambiant) et `unknown` (autres mots). Échantillonner à 16 kHz, découper les enregistrements en clips complets de 1,5 s et vérifier les labels par écoute. Réserver les acquisitions entières à l'apprentissage ou au test avant découpage. Le corpus de référence comporte 80 clips d'apprentissage et 48 de test.

### Étape 2 — Créer et entraîner l'impulsion

Dans Edge Impulse Studio :

1. Créer une impulsion avec une fenêtre de 1 500 ms et un pas d'entraînement de 1 500 ms.
2. Ajouter le bloc MFCC et reprendre les paramètres du tableau de la section 2 (13 coefficients, trames de 20 ms, 32 filtres Mel).
3. Ajouter le bloc de classification à six classes et reprendre l'architecture convolutive décrite en section 3.
4. Générer les caractéristiques, entraîner le modèle, puis vérifier sa matrice de confusion en validation et dans *Model testing* sur les clips réservés.
5. Pour retrouver exactement V3, réutiliser sa configuration sauvegardée dans Studio. Les captures documentent les essais mais ne suffisent pas à identifier avec certitude tous ses hyperparamètres.

Dans *Deployment*, sélectionner **Arduino Library**, quantification **int8** et **EON Compiler**, puis générer et télécharger l'archive de la bibliothèque.

### Étape 3 — Programmer l'Arduino

Dans Arduino IDE, installer l'archive ZIP de bibliothèque exportée depuis Edge Impulse. Ouvrir le [sketch d'inférence continue](2-ArduinoMicrophone/audio_inference/audio_inference.ino), sélectionner Arduino Nano 33 BLE Sense, compiler et téléverser.

La configuration retenue est une fenêtre de 24 000 échantillons, trois subdivisions de 500 ms, un gain PDM de 127 et une liaison série USB à 115200 bauds. Le programme transmet un objet JSON par prédiction, avec la classe, la confiance, les latences et les six scores.

Voir les [instructions Arduino](2-ArduinoMicrophone/README.md) et la [documentation technique](doc/documentation.md).

### Étape 4 — Connecter le dashboard et vérifier les prédictions

Dans un terminal Windows où Node.js est accessible :

```bash
npm install -g node-red@5.0.12
node-red.cmd
```

Ouvrir `http://127.0.0.1:1880`, puis installer dans *Gérer la palette* les modules `node-red-node-serialport` (2.1.1) et `@flowfuse/node-red-dashboard` (1.41.0). Importer le [flow final `flows.json`](3-NodeRED/flows.json).

Configurer la liaison série sur le port de l'Arduino (COM4 lors des essais), 115200 bauds, 8 bits, sans parité, 1 bit d'arrêt, découpage sur le saut de ligne `\n`. Fermer le moniteur série Arduino avant de déployer le flow.

Ouvrir `http://127.0.0.1:1880/dashboard/audio`. Tester d'abord le bruit ambiant, puis prononcer les quatre mots séparément. Vérifier la classe prédite, les probabilités et le temps de calcul. Comparer les résultats avec le [test indépendant et les captures](doc/documentation.md), sans assimiler le score de confiance à une garantie de reconnaissance.

[Configuration Node-RED détaillée](3-NodeRED/README.md)

> **Fichiers de reproduction :** l'extension, le sketch Arduino et le flow Node-RED sont disponibles dans ce dépôt. Le corpus, les réglages exacts de V3 et la bibliothèque d'inférence quantifiée à exporter restent accessibles via le projet Edge Impulse, sous réserve des autorisations nécessaires. Leur disponibilité est requise pour reproduire exactement le modèle utilisé.
