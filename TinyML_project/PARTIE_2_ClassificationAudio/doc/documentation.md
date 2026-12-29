# Documentation technique — Classification audio et reconnaissance de mots-clés

## 1. Objectif et matériel

Le projet met en œuvre un système de reconnaissance continue du vocabulaire « capacité », « microcontrôleur », « relais » et « résistance ». Deux classes supplémentaires, `noise` et `unknown`, représentent respectivement le bruit de fond et les mots non ciblés.

Matériel et outils : Arduino Nano 33 BLE Sense (microphone PDM intégré), Edge Impulse Studio, bibliothèque PDM 1.0, plateforme Arduino Mbed Nano 4.6.0, bibliothèque d'inférence exportée 1.0.1, Node-RED et FlowFuse Dashboard 2.0.

Le traitement MFCC et la classification sont embarqués. Node-RED reçoit les probabilités et ne réalise pas l'inférence du modèle.

## 2. Extension locale d'acquisition intégrée à Edge Impulse

### Développement et fonctionnement

Une extension locale, nommée « Acquisition guidée TinyML », a été développée en HTML, CSS et JavaScript puis ajoutée à Edge Impulse Studio pour assister la collecte des données. Elle sert de panneau de contrôle pour l'Arduino Nano 33 BLE Sense connecté en acquisition distante.

![Panneau d'acquisition automatique](figures/18_extension_collecte.png)

Le guide permet de sélectionner le label et le jeu de données Training ou Testing, demander à l'Arduino une acquisition de 10 s à 16 kHz, puis guider quatre prononciations par des créneaux visuels. Pour les mots inconnus, il propose d'autres mots ; pour le bruit ambiant, la consigne est de ne pas parler. Le jeu reste associé au lot lors du découpage pour éviter un mélange des segments d'un même brut entre les deux ensembles.

L'application récupère la clé API transmise par le parent Studio via `postMessage`, vérifie l'origine de la réponse, filtre les demandes au projet configuré et exige le rôle nécessaire avant une opération d'acquisition. Les secrets ne sont pas inclus dans le journal de diagnostic.

### Diagnostic de synchronisation

La première version déclenchait les consignes au moment de la demande d'acquisition. Le microphone ne démarrait cependant pas immédiatement, ce qui a conduit à une capture sans la parole attendue. Un mode diagnostic temporaire a donc été implémenté pour relever la chronologie des événements Studio.

![Mode diagnostic ajouté au guide](figures/19_extension_diagnostic.png)

| Événement | Temps depuis la demande (s) |
|---|---:|
| Acceptation API | 0,15 |
| Demande reçue | 0,27 |
| Démarrage d'échantillonnage | 43,08 |
| Lecture du buffer | 53,19 |
| Début du transfert | 94,29 |
| Nouveau fichier dans Studio | 95,12 |
| Fin de l'acquisition | 95,19 |
| Confirmation du fichier par le guide | 97,09 |

Le fichier test contenait 161 792 échantillons, soit 10,112 s à 16 kHz. L'extension a été corrigée en ouvrant le WebSocket avant la demande et en attendant l'événement `sampling-started-<id>` correspondant à l'identifiant de cette acquisition. Le signal visuel de parole ne démarre donc pas sur un simple délai arbitraire. La correction a été vérifiée sur une simulation reprenant cette chronologie, puis confirmée en acquisition réelle. La mesure est ponctuelle et ne décrit pas la variabilité de la latence.

[Chronologie CSV](evidence_sync/chronologie_test_sync.csv).

### Contrôle et découpage

Les fichiers bruts restent dans Studio. Le guide affiche les propositions de segmentation via `find-segments`, permet l'écoute puis la sélection manuelle des segments appropriés et appelle `segment` après confirmation. Quatre créneaux fixes sont proposés pour le bruit ambiant, pour lequel la détection de parole ne convient pas. Le guide permet aussi de reprendre un lot de bruit brut non découpé.

Il vérifie les identifiants des clips créés, le label, la durée et l'état actif. Quand les clips sont vérifiés, le brut resté actif peut être désactivé sans être supprimé, ce qui permet de le conserver pour traçabilité sans fausser les compteurs. Le contrôle automatique ne remplace pas l'écoute humaine.

Le tableau de suivi compte les clips actifs à 16 kHz de durée proche de la durée cible. Le code se trouve dans [guide_acquisition.html](../1-EdgeImpulse/guide_acquisition.html) ; les étapes d'installation et de collecte sont documentées dans [instructions.md](../1-EdgeImpulse/instructions.md).

### Dataset constitué

| Jeu de données | Nombre de fenêtres | Durée |
|---|---:|---:|
| Apprentissage | 80 | 2 min |
| Test indépendant | 48 | 1 min 12 s |
| Ensemble | 128 | 3 min 12 s |

![Répartition du dataset et onglet Acquisition guidée TinyML dans Studio](figures/01_dataset.png)

Les clips durent 1,5 s ; les données de test ne servent pas à ajuster les poids du modèle. La validation interne est distincte du test indépendant.

## 3. Prétraitement

L'impulsion d'Edge Impulse reçoit un signal audio mono à 16 kHz, soit 24 000 échantillons par fenêtre de 1,5 s. Le bloc MFCC utilise 13 coefficients, des trames de 20 ms sans recouvrement, 32 filtres Mel, une FFT de 512 points, une fenêtre de normalisation de 101 et une préemphase de 0,98. Le classificateur reçoit 975 valeurs.

![Impulsion à six classes](figures/02_impulse.png)

![Paramétrage MFCC et estimation du DSP](figures/03_mfcc.png)

![Explorateur des caractéristiques d'apprentissage](figures/04_features.png)

L'explorateur montre que les classes ne forment pas toutes des groupes séparés. Certaines zones se recouvrent, ce qui aide à comprendre les confusions ultérieures.

## 4. Optimisation du classificateur

Plusieurs entraînements ont été réalisés afin d'améliorer la reconnaissance, en variant les paramètres d'entraînement et l'augmentation des données. La configuration initiale relevée utilisait 100 époques, un taux d'apprentissage de 0,005 et un lot de 32. Parmi les essais suivants figurent 50 époques, un taux de 0,001, un lot de 8, la validation à 20 % et l'augmentation audio. La capture d'augmentation prise entre V2 et V3 montre les trois options (bruit, masques temporels et fréquentiels) au niveau Low.

![Réglages d'entraînement pendant les essais](figures/16_reglages_entrainement.png)

![Augmentation audio expérimentée](figures/17_augmentation_audio.png)

La première architecture observée est un CNN 1D : entrée de 975 caractéristiques, remodelage en 13 colonnes, deux blocs convolutifs de 8 et 16 filtres (noyaux de taille 3), dropout de 0,25 après chaque bloc, aplatissement puis sortie à six classes. Les captures n'établissent pas avec certitude l'ensemble des hyperparamètres exacts de chaque version ; le projet Edge Impulse reste la référence pour les réglages sauvegardés.

### Résultats successifs en validation (int8)

| Version | Exactitude | Perte | ROC-AUC | Précision pondérée | Rappel pondéré | F1 pondéré |
|---|---:|---:|---:|---:|---:|---:|
| V1 | 50,0 % | 0,85 | 0,95 | 0,58 | 0,50 | 0,43 |
| V2 | 75,0 % | 0,67 | 0,97 | 0,85 | 0,75 | 0,70 |
| V3 | 87,5 % | 0,38 | 1,00 | 0,85 | 0,88 | 0,85 |

L'exactitude de validation progresse de 37,5 points entre V1 et V3. Les résultats sont des observations de plusieurs entraînements ; ils ne constituent pas une étude d'ablation et ne prouvent pas l'effet isolé des paramètres modifiés.

#### V1 : premier classificateur

Le modèle reconnaît certaines classes, mais le relais et le mot inconnu sont mal distingués. Le relais est correctement classé dans seulement 20 % des fenêtres de validation de cette classe et l'inconnu dans 0 %.

![Validation V1](figures/12_validation_v1.png)

[Métriques détaillées V1](figures/13_metriques_v1.png).

#### V2 : amélioration intermédiaire

Le score atteint 75 %. La reconnaissance de l'inconnu s'améliore, mais le relais reste confondu avec la résistance et l'inconnu.

![Validation V2](figures/14_validation_v2.png)

[Métriques détaillées V2](figures/15_metriques_v2.png).

#### V3 : modèle retenu

La validation atteint 87,5 % (perte 0,38). Le relais atteint 80 % dans la matrice de validation, mais le bruit ambiant est confondu avec la capacité. La petite taille de l'ensemble de validation limite la portée des pourcentages par classe.

![Validation V3](figures/05_validation.png)

![Métriques V3](figures/06_metriques_validation.png)

## 5. Évaluation sur un jeu de test indépendant

Le test de V3 donne une exactitude de **66,67 %**, une précision pondérée de 0,72, un rappel pondéré de 0,67, un F1 pondéré de 0,67 et une ROC-AUC de 0,86.

![Résultats du test indépendant](figures/08_test.png)

| Classe réelle | Rappel par classe | F1 |
|---|---:|---:|
| Capacité | 62,5 % | 0,59 |
| Microcontrôleur | 62,5 % | 0,71 |
| Bruit ambiant | 87,5 % | 0,88 |
| Relais | 87,5 % | 0,67 |
| Résistance | 50,0 % | 0,67 |
| Inconnu | 50,0 % | 0,50 |

![Matrice de confusion du test indépendant](figures/09_confusion_test.png)

Sur les 48 fenêtres étiquetées (8 par classe), 32 sont correctement classées. La résistance est parfois reconnue comme relais, tandis que des mots inconnus sont confondus avec des mots cibles. La capacité reçoit également des faux positifs issus de plusieurs classes. Le marqueur temporaire `testing` visible dans l'explorateur ne constitue pas une classe cible.

L'écart entre validation et test montre une généralisation encore limitée. L'exactitude de test ne doit pas être confondue avec le taux de fenêtres acceptées affiché par le dashboard.


### Calibration de la détection d'événements

La fonctionnalité Performance Calibration a été essayée avec des échantillons de test superposés à du bruit de fond artificiel. La classe temporaire `testing`, absente des classes d'apprentissage, a d'abord empêché l'exécution ; la calibration a ensuite pu être réalisée. La configuration sauvegardée visible dans les captures donne un seuil de détection de 0,22, un FAR moyen de 11,1 % et un FRR moyen de 46,9 %.

![Courbe de compromis FAR et FRR](figures/20_calibration_far_frr.png)

![Résultats de la configuration de calibration](figures/21_calibration_resultats.png)

La capacité présente notamment un FAR de 36,5 % dans cet essai, ce qui confirme sa tendance aux fausses activations. Ces taux d'événements simulés ne sont pas comparables directement à l'exactitude du test de clips ; les réglages de calibration Studio ne doivent pas non plus être confondus avec les seuils de décision appliqués ensuite dans Node-RED.

## 6. Déploiement et inférence continue sur Arduino

Le modèle V3 est exporté en bibliothèque Arduino quantifiée int8, avec le compilateur EON. Le [programme Arduino](../2-ArduinoMicrophone/audio_inference/audio_inference.ino) initialise le microphone PDM à 16 kHz avec un gain de 127, utilise deux buffers audio et appelle `run_classifier_continuous`. Les premières prédictions ne sont émises qu'après le remplissage de la fenêtre complète.

Initialement, la fenêtre de 1,5 s était divisée en quatre blocs de 6 000 échantillons (375 ms). Les essais en direct ont révélé des détections très brèves et des confusions. La configuration retenue utilise trois blocs de 8 000 échantillons, soit 500 ms ; ce pas est un multiple entier de la trame MFCC de 20 ms. La fenêtre globale reste de 24 000 échantillons. Le comportement a paru plus stable pendant les essais, mais aucun gain d'exactitude chiffré n'a été validé après cette modification.

### Estimation et mesure

Le profil Edge Impulse du classificateur int8 indique 5 ms, 13,5 K de RAM maximale et 47,2 K de flash dans l'écran de profilage. Ces valeurs sont des estimations pour le classificateur et non des mesures du temps complet en acquisition continue.

![Estimation sur appareil](figures/07_estimation_classificateur.png)

Le dashboard du système réel montre, lors d'un essai à trois subdivisions, 137 ms de DSP MFCC, 9 ms de classification, soit 146 ms de calcul. La cadence observée est de 2 prédictions/s. Il s'agit d'une observation ponctuelle, pas d'une moyenne sur l'intégralité des essais. Le cumul calculé n'inclut ni la durée de la fenêtre audio, ni la transmission USB, ni l'affichage.

## 7. Communication et supervision Node-RED

Chaque prédiction est transmise sur USB série à 115200 bauds sous forme d'un objet JSON contenant l'identifiant de prédiction, le temps Arduino, la classe maximale, la confiance, les temps de calcul et les six scores.

Le [flow Node-RED publié](../3-NodeRED/flows.json) reçoit la ligne série, décode le JSON, applique une décision puis transmet le résultat au dashboard. Les scores du modèle sont préservés. Des seuils de confiance spécifiques permettent de rejeter les prédictions incertaines : un seuil plus élevé pour `capacite` et plus faible pour `relais`. Les classes `noise` et `unknown` ne sont pas acceptées comme mots cibles. Le réglage effectivement présent dans le flow publié est 90 % pour capacité, 55 % pour relais, 70 % pour microcontrôleur et résistance.

![Flow Node-RED](figures/10_flow_nodered.png)

Le dashboard affiche les probabilités des six classes, la classe courante, le dernier mot accepté, la confiance, le temps MFCC, le temps d'inférence et l'historique. Une détection positive reste affichée pendant quatre secondes, puis le système revient à l'état « En écoute », sans interrompre l'acquisition. Les 120 dernières prédictions peuvent être exportées au format CSV.

![Dashboard réel pendant un essai continu ; seuil capacité de 95 % à ce moment](figures/11_dashboard.png)

La capture provient d'un essai antérieur au dernier ajustement des seuils. Elle permet d'observer le rejet d'une prédiction de capacité à 69,9 %, la cadence de 2 prédictions/s et les valeurs de latence.

## 8. Bilan et limites

Le pipeline complet — acquisition, MFCC, entraînement, export int8, inférence embarquée et affichage Node-RED — a été mis en œuvre. Les principaux problèmes rencontrés sont la synchronisation initiale des acquisitions, les confusions entre classes (en particulier capacité et mots inconnus) et la difficulté de détection de certains mots dans un flux continu.

La reconnaissance fonctionne avec des limites : les données disponibles sont peu nombreuses, et les détections peuvent varier selon la prononciation, la distance au microphone et le bruit ambiant. Des seuils ont été expérimentés, ainsi qu'une confirmation temporelle pour capacité, finalement abandonnée car trop restrictive. Ces réglages ne changent pas la précision intrinsèque du modèle. Pour améliorer les résultats, un jeu de test plus représentatif et une quantification rigoureuse du comportement en continu seraient nécessaires.

Les captures sont celles des essais effectués et fournies avec le projet. Les résultats de validation, de test et les mesures ponctuelles en direct sont présentés séparément.
