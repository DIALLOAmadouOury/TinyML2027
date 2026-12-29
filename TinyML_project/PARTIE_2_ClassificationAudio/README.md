# Partie 2 — Classification audio

## 1. Objectif du projet

Développer une reconnaissance de mots-clés en continu sur Arduino Nano 33 BLE Sense, pour identifier quatre noms de composants électroniques avec son microphone PDM :

- `capacite` — capacité ;
- `microcontroleur` — microcontrôleur ;
- `relais` — relais ;
- `resistance` — résistance.

Deux classes supplémentaires permettent de distinguer le bruit ambiant (`noise`) et les mots non ciblés (`unknown`).

Le projet comprend la réalisation d'une extension d'acquisition intégrée à Edge Impulse Studio, la constitution et le contrôle du dataset, plusieurs essais d'entraînement, le déploiement du modèle int8 sur l'Arduino et la supervision des résultats en temps réel dans Node-RED.

### Architecture générale

```mermaid
flowchart LR
    subgraph Apprentissage["Acquisition et entraînement"]
        A["Arduino Nano 33 BLE Sense<br/>Microphone PDM 16 kHz"] --> B["Extension d’acquisition<br/>Edge Impulse Studio"]
        B --> C["Contrôle, découpage<br/>et étiquetage"]
        C --> D["Dataset train / test"]
        D --> E["MFCC + CNN<br/>V1, V2, V3"]
    end
    E --> F["Export Arduino<br/>V3 int8"]
    subgraph Utilisation["Reconnaissance continue"]
        G["Microphone PDM"] --> H["MFCC + modèle<br/>sur Arduino"]
        H --> I["Prédictions JSON<br/>USB série"]
        I --> J["Node-RED<br/>Décision et dashboard"]
    end
    F --> H
```

L'inférence est embarquée : Edge Impulse sert à l'apprentissage et à l'export, mais n'est pas nécessaire pour classer un signal audio après le déploiement.

## 2. Développement d'une extension d'acquisition Edge Impulse

Avant l'entraînement, une extension locale en HTML, CSS et JavaScript a été développée et ajoutée à Edge Impulse Studio : **Acquisition guidée TinyML**. L'objectif était de faciliter la collecte des exemples sur l'Arduino et d'obtenir des clips cohérents, bien étiquetés, sans devoir déclencher et découper manuellement chaque mot.

![Interface de collecte automatique : choix de la classe et du jeu de données](doc/figures/18_extension_collecte.png)

L'extension propose :

- la sélection de l'une des six classes et du jeu Training ou Testing ;
- la demande d'une acquisition réelle de 10 s à 16 kHz depuis Studio ;
- quatre créneaux visuels de parole entrecoupés de pauses ;
- des consignes adaptées à `unknown` (mots différents) et à `noise` (silence/bruit ambiant, sans parole) ;
- l'écoute du fichier brut et le contrôle des segments avant validation ;
- le découpage assisté à 1,5 s via les opérations de segmentation de l'API Studio, et des intervalles fixes pour le bruit ambiant ;
- le contrôle des labels, des durées et des nouveaux identifiants de clips ;
- la désactivation du brut de 10 s une fois les clips vérifiés, sans demander sa suppression ;
- le comptage des clips actifs par classe et par jeu, ainsi que la reprise d'un lot de bruit non découpé.

Le choix du jeu de données est effectué au niveau du lot avant le découpage, afin d'éviter de répartir les segments d'une même acquisition entre l'apprentissage et le test.

Le guide s'exécute dans le navigateur, utilise l'authentification transmise par Studio et limite les opérations au projet. Les clés API et jetons ne sont pas enregistrés dans le journal ; les audios sont stockés sur la plateforme, pas dans le dépôt.

**Code de l'extension :** [guide_acquisition.html](1-EdgeImpulse/guide_acquisition.html).

### 2.1 Problème de synchronisation rencontré

La première version du guide lançait les consignes de parole dès l'envoi de la commande d'acquisition. Or, lors d'un essai réel, le microphone n'a commencé à échantillonner que **43,08 s après la demande**. La parole pouvait donc être prononcée avant le début de l'enregistrement.

Un diagnostic spécifique a été développé pour observer les événements du WebSocket Studio et mesurer le délai réel.

![Outil de diagnostic de synchronisation développé pour le projet](doc/figures/19_extension_diagnostic.png)

| Événement mesuré | Temps depuis la demande |
|---|---:|
| Acceptation API | 0,15 s |
| Demande reçue | 0,27 s |
| Démarrage réel de l'échantillonnage | **43,08 s** |
| Début de lecture | 53,19 s |
| Début du transfert | 94,29 s |
| Nouveau fichier confirmé | 97,09 s |

Le fichier obtenu comportait 161 792 échantillons, soit 10,112 s à 16 kHz. Cette mesure ponctuelle explique la désynchronisation du premier guide. Elle ne constitue pas une caractérisation statistique des délais de Studio.

**Correction :** déclencher les créneaux uniquement lors de l'événement réel `sampling-started`, corrélé à l'identifiant de la demande d'acquisition. Le principe a été vérifié en simulation, puis lors d'une acquisition réelle.

[Journal de mesure CSV](doc/evidence_sync/chronologie_test_sync.csv) · [Protocole détaillé](1-EdgeImpulse/instructions.md)

### 2.2 Utilisation du guide

Depuis le dossier `1-EdgeImpulse`, lancer :

```bash
python -m http.server 8080 --bind 127.0.0.1
```

Dans Studio, configurer l'extension avec l'URL `http://localhost:8080/guide_acquisition.html`, l'accès au projet et le rôle nécessaire. Connecter l'Arduino dans *Data acquisition*, garder cette page ouverte, choisir la classe et le jeu, puis suivre les indications de l'extension. Contrôler chaque lot avant de poursuivre.

## 3. Constitution du dataset

Les mots longs, comme « microcontrôleur », ont motivé le choix d'une durée de clip de 1,5 s. Les acquisitions brutes de 10 s sont découpées après écoute et vérification ; les clips incomplets, bruités ou mal étiquetés ne doivent pas être conservés comme exemples valides.

La configuration relevée dans Studio contient :

| Jeu | Nombre de clips | Durée |
|---|---:|---:|
| Apprentissage | 80 | 2 min |
| Test indépendant | 48 | 1 min 12 s |
| **Total** | **128** | **3 min 12 s** |

![Dataset Edge Impulse avec l'onglet de l'extension Acquisition guidée TinyML](doc/figures/01_dataset.png)

Le test indépendant est distinct de la validation interne utilisée pendant l'entraînement. La taille limitée du dataset et les variations de prononciation sont des facteurs à prendre en compte dans l'interprétation des résultats.

## 4. Création de l'impulsion Edge Impulse

La chaîne choisie est **audio → MFCC → classification à six classes**. La fenêtre couvre 24 000 échantillons audio à 16 kHz et produit une matrice de 75 trames par 13 coefficients, soit 975 caractéristiques.

![Configuration de l'impulsion audio](doc/figures/02_impulse.png)

| Paramètre MFCC | Valeur |
|---|---:|
| Fenêtre audio | 1,5 s |
| Pas de fenêtre à l'entraînement | 1,5 s |
| Fréquence d'échantillonnage | 16 kHz |
| Longueur et pas d'une trame | 20 ms |
| Coefficients cepstraux | 13 |
| Filtres Mel | 32 |
| FFT | 512 |
| Fenêtre de normalisation | 101 |
| Préemphase | 0,98 |

[Capture des paramètres MFCC](doc/figures/03_mfcc.png) · [Explorateur des caractéristiques](doc/figures/04_features.png)

## 5. Entraînement et comparaison V1, V2, V3

Plusieurs entraînements ont été réalisés. Nous avons expérimenté les époques, le taux d'apprentissage, la taille du lot et l'augmentation audio (bruit et masquage de bandes temporelles et fréquentielles).

Une configuration initiale relevée était de 100 cycles, un taux de 0,005 et un lot de 32. Une autre configuration capturée utilisait 50 cycles, un taux de 0,001, un lot de 8 et une validation de 20 %. Une capture d'augmentation entre V2 et V3 montre les trois options au niveau Low.

La CNN 1D observée pendant les essais comprend deux blocs à 8 et 16 filtres, noyau 3 et dropout 0,25, puis une couche de sortie à six classes. Les captures n'établissent pas les hyperparamètres exacts sauvegardés pour chaque version.

| Version int8 | Exactitude en validation | Perte | F1 pondéré | ROC-AUC |
|---|---:|---:|---:|---:|
| V1 — premier modèle | 50,0 % | 0,85 | 0,43 | 0,95 |
| V2 — essai intermédiaire | 75,0 % | 0,67 | 0,70 | 0,97 |
| **V3 — modèle retenu** | **87,5 %** | **0,38** | **0,85** | **1,00** |

V1 et V2 reconnaissaient mal le relais. V3 a amélioré le rappel de cette classe dans la validation, mais le bruit pouvait encore être confondu avec la capacité.

![Matrice de confusion de validation V3](doc/figures/05_validation.png)

[Matrice V1](doc/figures/12_validation_v1.png) · [Matrice V2](doc/figures/14_validation_v2.png) · [Réglages d'entraînement](doc/figures/16_reglages_entrainement.png) · [Augmentation audio](doc/figures/17_augmentation_audio.png)

Le gain de 37,5 points sur la validation est observé entre V1 et V3. Les paramètres ayant été modifiés au cours des essais, il n'est pas possible d'attribuer ce gain à un seul changement sans expérience contrôlée.

## 6. Évaluation et calibration

Le modèle V3 quantifié a été testé sur 48 clips indépendants : 32 sont correctement classés, soit **66,67 %**. Le F1 pondéré est de 0,67 et la ROC-AUC de 0,86.

![Matrice de confusion sur le jeu de test](doc/figures/09_confusion_test.png)

La résistance et l'inconnu ont un rappel de 50 %. Le relais et le bruit atteignent chacun 87,5 % sur ce jeu. Les résultats montrent aussi une tendance à prédire capacité pour certains exemples d'autres classes.

Nous avons également utilisé la calibration des performances Edge Impulse sur de l'audio simulé avec bruit de fond. La configuration capturée donne un taux moyen de fausses activations (FAR) de 11,1 % et de faux rejets (FRR) de 46,9 %, pour un seuil de 0,22. Ce sont des résultats d'une calibration d'événements, distincts de l'exactitude de classification et des seuils Node-RED.

[Résultats de test](doc/figures/08_test.png) · [Courbe FAR/FRR](doc/figures/20_calibration_far_frr.png) · [Résultats détaillés de calibration](doc/figures/21_calibration_resultats.png)

## 7. Déploiement sur Arduino

Le modèle V3 est exporté en bibliothèque Arduino quantifiée int8 (version 1.0.1), avec le compilateur EON. Le sketch utilise le microphone PDM à 16 kHz, un gain de 127, un double buffer et `run_classifier_continuous`.

Les premiers essais utilisaient quatre subdivisions de 375 ms. Nous avons essayé trois subdivisions de 500 ms, qui correspondent à un nombre entier de trames MFCC de 20 ms. La fenêtre globale reste de 1,5 s et le comportement a paru plus stable en direct. Cette amélioration n'a pas encore été mesurée par un test contrôlé.

| Paramètre | Configuration retenue |
|---|---|
| Fenêtre globale | 24 000 échantillons / 1 500 ms |
| Subdivisions | 3 × 8 000 échantillons / 500 ms |
| Cadence nominale | 2 prédictions/s |
| Modèle | V3 int8 |
| Interface | USB série, 115200 bauds, JSON |

Chaque message transmet la classe prédite, la confiance, les six probabilités, les temps de calcul et un identifiant.

[Instructions Arduino](2-ArduinoMicrophone/README.md)

## 8. Supervision continue Node-RED

Le flow reçoit les messages série, les convertit en JSON et applique un post-traitement avant l'affichage.

![Flow Node-RED](doc/figures/10_flow_nodered.png)

Nous avons réalisé un dashboard personnalisé à l'aide de FlowFuse Dashboard 2.0. Il affiche l'état d'écoute, le mot reconnu, la classe en direct, les six probabilités, l'historique, les temps de calcul et le taux de fenêtres acceptées. Un mot reconnu reste visible quatre secondes sans interrompre le microphone. Les 120 dernières prédictions peuvent être exportées en CSV.

Des seuils spécifiques ont été expérimentés pour limiter les faux positifs de capacité et faciliter l'acceptation de relais. Une confirmation temporelle supplémentaire pour capacité a été abandonnée car elle s'est avérée trop restrictive pendant les essais. Les scores du modèle ne sont pas modifiés.

![Dashboard réel pendant un essai à 2 prédictions par seconde](doc/figures/11_dashboard.png)

La capture montre 137 ms pour les MFCC, 9 ms pour le réseau neuronal, soit 146 ms de traitement cumulé. La cadence est de 2 prédictions/s. Il s'agit de mesures ponctuelles, distinctes du profil de performance estimé par Edge Impulse. Le seuil de 95 % affiché correspond à cet essai.

[Configuration et reproduction du flow](3-NodeRED/README.md).

## 9. Bilan

Le système réalise la chaîne complète : acquisition assistée dans Edge Impulse, constitution du dataset, entraînement et comparaison de trois versions, déploiement embarqué, transmission série et supervision continue. Le développement du guide a permis de traiter un problème réel de synchronisation lors des acquisitions.

La reconnaissance reste perfectible, notamment pour certains mots inconnus et la classe capacité. La généralisation doit être évaluée à partir des 66,67 % sur le jeu indépendant, et non uniquement des 87,5 % en validation. Une amélioration future nécessiterait un corpus plus représentatif et une évaluation contrôlée en continu.

## 10. Organisation des ressources

- [Projet Edge Impulse](1-EdgeImpulse/link_to_edge_impulse.md) — projet Studio, accès selon les permissions configurées.
- [Extension d'acquisition](1-EdgeImpulse/guide_acquisition.html) — code HTML/CSS/JavaScript.
- [Protocole d'acquisition et paramètres](1-EdgeImpulse/instructions.md).
- [Documentation technique détaillée](doc/documentation.md).
- [Captures expérimentales](doc/figures/).
- [Déploiement Arduino](2-ArduinoMicrophone/README.md).
- [Node-RED](3-NodeRED/README.md).

Le sketch Arduino et le flow définitifs sont sauvegardés dans le projet local ; leur version exacte reste à synchroniser avec ce dépôt.
