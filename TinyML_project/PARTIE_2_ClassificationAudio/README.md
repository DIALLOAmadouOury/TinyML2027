# Partie 2 — Classification audio

## Objectif

Reconnaissance en continu de quatre noms de composants électroniques (capacité, microcontrôleur, relais et résistance) sur Arduino Nano 33 BLE Sense. Le modèle est entraîné sous Edge Impulse, puis déployé sur la carte. Les prédictions sont transmises à Node-RED par liaison série USB.

Deux classes supplémentaires complètent le vocabulaire : `noise` pour le bruit ambiant et `unknown` pour les mots non ciblés.

```mermaid
flowchart LR
    A["Microphone PDM<br/>16 kHz"] --> B["Extraction MFCC"]
    B --> C["Classificateur int8<br/>Arduino"]
    C --> D["JSON<br/>USB série"]
    D --> E["Node-RED<br/>Supervision"]
```

## 1. Acquisition et préparation des données

La collecte repose sur le microphone PDM intégré à l'Arduino, échantillonné à 16 kHz. Une extension locale, **Acquisition guidée TinyML**, a été développée en HTML, CSS et JavaScript et intégrée à Edge Impulse Studio. Elle facilite la sélection des classes et des jeux de données, l'enregistrement de lots de 10 secondes et le découpage des clips après contrôle du contenu.

![Interface de collecte automatique intégrée à Edge Impulse](doc/figures/18_extension_collecte.png)

Un diagnostic a mis en évidence un délai de 43,08 s entre la demande d'acquisition et le démarrage effectif du microphone lors d'un essai. Les consignes de parole sont désormais synchronisées sur l'événement de démarrage émis par Studio. Cette approche évite de prononcer le mot avant l'enregistrement.

Le choix d'une durée de clip de 1,5 s tient compte des mots longs, notamment « microcontrôleur ». Les enregistrements incomplets ou incorrectement étiquetés doivent être écartés. Le jeu de données est constitué en réservant chaque lot à l'apprentissage ou au test avant découpage.

| Jeu | Nombre de clips | Durée |
|---|---:|---:|
| Apprentissage | 80 | 2 min |
| Test indépendant | 48 | 1 min 12 s |
| **Total** | **128** | **3 min 12 s** |

![Répartition du dataset Edge Impulse](doc/figures/01_dataset.png)

[Code de l'extension](1-EdgeImpulse/guide_acquisition.html) · [Protocole d'acquisition et diagnostic de synchronisation](1-EdgeImpulse/instructions.md)

## 2. Création de l'impulsion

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

## 3. Entraînement et choix du modèle

L'entraînement a donné lieu à plusieurs essais portant sur le nombre de cycles, le taux d'apprentissage, la taille du lot et l'augmentation des données audio. Les réglages relevés comprennent notamment 100 cycles, un taux de 0,005 et un lot de 32, puis 50 cycles, un taux de 0,001 et un lot de 8.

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

## 4. Évaluation du modèle

Sur le jeu de test indépendant, V3 obtient **66,67 % d'exactitude**, soit 32 clips correctement classés sur 48. Le F1 pondéré est de 0,67 et la ROC-AUC de 0,86.

![Matrice de confusion du test indépendant](doc/figures/09_confusion_test.png)

Les classes résistance et inconnu présentent un rappel de 50 %. Le relais et le bruit ambiant atteignent 87,5 %. La capacité reçoit également des faux positifs provenant d'autres classes. L'écart entre validation et test révèle les limites de généralisation du modèle.

Une calibration de la détection d'événements a également été réalisée sous Edge Impulse. La configuration capturée donne un FAR moyen de 11,1 % et un FRR moyen de 46,9 %. Ces mesures sur audio simulé sont distinctes de l'exactitude de classification sur les clips.

[Résultats de test](doc/figures/08_test.png) · [Calibration FAR/FRR](doc/figures/20_calibration_far_frr.png)

## 5. Déploiement sur Arduino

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

[Instructions de déploiement](2-ArduinoMicrophone/README.md)

## 6. Supervision avec Node-RED

Le flow reçoit les messages série, décode le JSON et applique des seuils de confiance spécifiques aux classes. Ce post-traitement rejette les détections incertaines sans modifier les probabilités calculées par le modèle.

![Flow Node-RED](doc/figures/10_flow_nodered.png)

Le dashboard permet de consulter les six probabilités, la classe prédite, le dernier mot reconnu et les temps de calcul. Une détection acceptée reste visible quatre secondes, puis l'affichage revient à l'état « En écoute », sans interrompre l'inférence. Un historique des dernières prédictions est disponible avec export CSV.

![Dashboard réel pendant un essai à deux prédictions par seconde](doc/figures/11_dashboard.png)

La capture montre 137 ms d'extraction MFCC et 9 ms de classification, soit un temps de calcul cumulé de 146 ms. La cadence est de deux prédictions par seconde. Ces mesures ponctuelles ne comprennent ni la durée d'acquisition de la fenêtre, ni la transmission série, ni l'affichage.

[Configuration et reproduction du flow](3-NodeRED/README.md)

## Conclusion

Le système assure une reconnaissance continue des mots-clés directement sur l'Arduino, avec une transmission des résultats vers un tableau de bord de supervision. L'extension d'acquisition a facilité la constitution du corpus et résolu un problème de synchronisation lors des enregistrements.

La validation atteint 87,5 %, contre 66,67 % sur le jeu indépendant. Les confusions observées, notamment avec la capacité et les mots inconnus, montrent l'intérêt d'un corpus plus représentatif et d'une évaluation complémentaire en conditions réelles.

## Ressources

- [Projet Edge Impulse](1-EdgeImpulse/link_to_edge_impulse.md)
- [Extension et protocole d'acquisition](1-EdgeImpulse/instructions.md)
- [Documentation technique détaillée](doc/documentation.md)
- [Captures expérimentales](doc/figures/)
- [Déploiement Arduino](2-ArduinoMicrophone/README.md)
- [Supervision Node-RED](3-NodeRED/README.md)

Le sketch Arduino et le flow définitifs sont sauvegardés dans le projet local ; leur version exacte reste à synchroniser avec ce dépôt.
