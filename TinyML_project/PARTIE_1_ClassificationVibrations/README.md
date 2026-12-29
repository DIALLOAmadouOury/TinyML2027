# Projet TinyML — Reconnaissance de régimes vibratoires

**Amadou Oury Diallo — Instrumentation 3**

## 1. Problématique

Comment reconnaître le régime de fonctionnement d'une source de vibrations à partir d'un accéléromètre, sans transmettre les signaux à un ordinateur pour les classifier ?

Dans un contexte de surveillance de machines, une variation du régime vibratoire peut traduire un changement de fonctionnement. Le projet étudie ce principe sur un banc expérimental simple : le vibreur d'un smartphone sert de source mécanique et l'Arduino Nano 33 BLE Sense mesure les vibrations transmises par le support. L'objectif est de distinguer quatre régimes prédéfinis, puis d'exécuter l'ensemble de la classification sur la carte. Il ne s'agit pas de diagnostiquer une panne réelle.

Les essais conduisent à un modèle INT8 capable de distinguer les quatre régimes sur le montage retenu. Lors du dernier test LIVE, les 24 décisions sont correctes, contre 19 sur 24 au premier essai complet. Le détail des essais permet de retracer la démarche, du choix du support à la vérification sur la carte.

La chaîne de traitement est la suivante :

```text
Vibreur → Accéléromètre 3 axes → Fenêtrage → Caractéristiques
        → Modèle MLP quantifié INT8 → Classe prédite sur Arduino
```

## 2. Montage expérimental et définition des classes

Le matériel utilisé se limite à une Arduino Nano 33 BLE Sense originale (IMU LSM9DS1), un smartphone et un ordinateur pour l'acquisition et l'entraînement.

### Choix du support

Les premiers essais sur une table rigide (P01) ont montré une faible différence entre le repos et la vibration continue. Le montage P02, sur un lit, a donné des signaux plus distincts. Le téléphone et la carte sont placés à environ 3 cm l'un de l'autre, sans contact direct.

![Schéma du montage P02](doc/figures/00_montage_experimental_p02.png)

*Figure 1 — Montage expérimental retenu. Les vibrations sont transmises par le support souple.*

### Régimes étudiés

L'application de test du vibreur permet de modifier les durées d'activation et d'arrêt, mais pas l'intensité sur ce téléphone. Les classes correspondent donc à des motifs temporels, et non à quatre niveaux de puissance.

| Classe | Activation | Pause | Cadence théorique |
|---|---:|---:|---:|
| Repos | Arrêt | — | — |
| Continu | Permanente | 0 | — |
| Intermittent lent | 1 s | 1 s | 0,5 Hz |
| Intermittent rapide | 200 ms | 200 ms | 2,5 Hz |

![Chronogrammes des quatre commandes](doc/figures/09_regimes_vibratoires.png)

*Figure 2 — Consignes de commande du vibreur, et non signaux d'accélération mesurés.*

## 3. Du signal mesuré aux signatures vibratoires

L'acquisition est pilotée par Python via la liaison série. Chaque essai comprend 14 s d'enregistrement brut, dont 10 s utiles après retrait des marges initiale et finale. Ce découpage évite de considérer les transitions liées à la manipulation du téléphone. Un contrôle automatique vérifie les séquences, la fréquence d'échantillonnage et les lacunes avant validation.

| Données utiles P02 | Valeur |
|---|---:|
| Acquisitions acceptées | 12 (3 par classe) |
| Durée utile cumulée | 120 s |
| Échantillons utiles | 14 103 |
| Fréquence réelle moyenne | 117,545 Hz |
| Fréquence nominale de l'IMU | 119 Hz |

Les trois axes sont centrés séparément pour retirer la composante moyenne, notamment la contribution statique de la pesanteur. L'analyse de l'enveloppe RMS met alors en évidence les variations d'amplitude au cours du temps.

![Enveloppes RMS des 12 essais](doc/figures/03_enveloppes_rms.png)

*Figure 3 — Enveloppes des signaux mesurés : régime stable au repos et en continu, fluctuations plus marquées dans les régimes intermittents.*

| Régime | RMS dynamique moyenne (mg) | Écart-type entre essais (mg) |
|---|---:|---:|
| Repos | 1,293 | 0,157 |
| Continu | 4,994 | 0,311 |
| Intermittent lent | 8,697 | 0,376 |
| Intermittent rapide | 12,572 | 0,551 |

Dans ce montage, la RMS du continu est presque quatre fois celle du repos. L'amplitude est donc un premier indicateur discriminant. Cependant, elle dépend du couplage mécanique entre le téléphone, le support et le capteur. Les caractéristiques de modulation et de pics complètent cette mesure.

L'étude fréquentielle a également montré que les pics dominants de l'enveloppe ne coïncident pas toujours avec les cadences programmées. Ils n'ont donc pas été retenus comme critères principaux.

→ [Étude de faisabilité complète, signaux centrés, spectres et autocorrélations](doc/etude_faisabilite.md)

## 4. Des signatures au modèle de classification

### Fenêtrage et caractéristiques

Le signal est découpé en fenêtres de 470 échantillons, soit environ 4 s à 117,5 Hz. Avec un pas de 235 échantillons (50 % de recouvrement), une nouvelle classification est possible environ toutes les 2 s. Les 12 acquisitions produisent 48 fenêtres.

Trois caractéristiques sont calculées sur chacune d'elles :

| Caractéristique | Rôle |
|---|---|
| RMS dynamique vectorielle | Mesurer l'amplitude des fluctuations sur les trois axes |
| Coefficient de variation de l'enveloppe RMS | Décrire la modulation de l'amplitude |
| Facteur de crête | Caractériser les pics par rapport au niveau RMS |

![Distribution des caractéristiques des fenêtres](doc/figures/10_caracteristiques_fenetres.png)

*Figure 4 — L'amplitude sépare les classes sur P02 ; la modulation et le facteur de crête apportent une description complémentaire de leur comportement temporel.*

### Comparaison et validation croisée

La séparation des données est réalisée par acquisition entière, avant l'évaluation : chaque pli utilise huit enregistrements (32 fenêtres) pour l'apprentissage et quatre (16 fenêtres) pour l'évaluation. Ainsi, deux fenêtres voisines du même enregistrement ne peuvent pas se retrouver des deux côtés.

![Comparaison des modèles selon la durée des fenêtres](doc/figures/11_comparaison_modeles_fenetres.png)

*Figure 5 — Comparaison du F1 macro moyen sur les trois plis pour des fenêtres de 2, 4 et 6 s.*

Sur les fenêtres de 4 s, le MLP et la régression logistique atteignent tous deux un F1 macro de 1,000. L'arbre de décision de profondeur 3 obtient 0,906. Le MLP est retenu non parce qu'il est plus précis, mais pour étudier la quantification et le déploiement d'un réseau dense dans la continuité du TP03.

![Architecture du réseau](doc/figures/13_architecture_mlp.png)

*Figure 6 — Réseau 3–8–4 : trois caractéristiques en entrée, huit neurones cachés ReLU, quatre classes en sortie Softmax, 68 paramètres.*

→ [Notebook d'entraînement](2-Training/notebooks/01_entrainement_vibrations.ipynb) · [Analyse et comparaison détaillées](doc/analyse_entrainement_p02.md)

## 5. Faire fonctionner le modèle sur Arduino

Le modèle est converti en INT8 avec TensorFlow Lite. Les 48 prédictions hors pli restent correctes dans les deux formats.

| Indicateur | FP32 | INT8 final |
|---|---:|---:|
| Accuracy hors pli | 100 % | 100 % |
| F1 macro hors pli | 1,000 | 1,000 |
| Taille théorique des paramètres | 272 octets | 104 octets |
| Fichier TFLite | 2 064 octets | 2 192 octets |

![Comparaison des tailles et performances FP32/INT8](doc/figures/15_taille_performance_quantification.png)

*Figure 7 — La quantification réduit le stockage des paramètres de 61,8 %, mais le fichier INT8 complet reste légèrement plus grand (+6,2 %) en raison des métadonnées.*

Lors du premier téléversement, les codes INT8 d'entrée étaient corrects mais les sorties du réseau ne correspondaient pas toujours aux références PC : le REPLAY ne donnait que 2 vecteurs conformes sur 8. La conversion par tenseur, compatible avec la bibliothèque utilisée sur Arduino, a corrigé ce problème. Le calcul des caractéristiques a également été optimisé pour ne pas interrompre l'acquisition.

Le firmware final réalise lui-même l'acquisition, le calcul des caractéristiques, la standardisation, la quantification et l'inférence. Le PC sert à afficher et enregistrer les résultats reçus sur le port série.

→ [Quantification](doc/choix_mlp_quantification.md) · [Diagnostic et correction du REPLAY](doc/diagnostic_replay_p02.md)

## 6. Le modèle reconnaît-il les régimes en direct ?

Deux tests complémentaires ont été effectués le 27 décembre 2026.

- **REPLAY :** reproduction sur Arduino de huit fenêtres enregistrées, afin de vérifier la concordance numérique avec le PC. Les huit vecteurs sont conformes, sans écart sur les codes quantifiés d'entrée et de sortie.
- **LIVE :** acquisition en direct sur la carte, pendant 15 s par régime, avec le montage P02. Le premier essai complet a donné 19/24 prédictions correctes, avec cinq erreurs sur le continu. Une mauvaise manipulation a été suspectée, sans cause établie. Le test ciblé du continu puis le protocole complet ont été répétés à la même distance.

| Régime | Dernier essai LIVE |
|---|---:|
| Repos | 6/6 |
| Continu | 6/6 |
| Intermittent lent | 6/6 |
| Intermittent rapide | 6/6 |
| **Total** | **24/24** |

![Matrice de confusion et résultats LIVE](doc/evidence_live/20261227_020403/validation_live.png)

*Figure 8 — Dernier essai sur la carte physique : aucune fenêtre invalide ou saturée, une prédiction correcte mais incertaine.*

### Ressources et temps de calcul

| Mesure embarquée | Valeur |
|---|---:|
| Prétraitement maximal (REPLAY) | 1,095 ms |
| Inférence maximale (Invoke, REPLAY) | 0,150 ms |
| Traitement complet maximal (LIVE) | 2,418 ms |
| Arène utilisée / allouée | 788 / 8 192 octets |

Le traitement complet reste inférieur à l'intervalle moyen entre deux mesures du capteur (environ 8,5 ms). La classification est donc compatible avec la cadence d'acquisition observée. Le délai de première décision reste d'environ 4 s, correspondant au remplissage initial de la fenêtre. L'arène ne représente pas la RAM totale du firmware.

→ [Protocole de déploiement et résultats](doc/deploiement_vibrations.md) · [Journal série réel](doc/evidence_live/20261227_020403/journal_serie.txt) · [Prédictions CSV](doc/evidence_live/20261227_020403/predictions_live.csv)

## 7. Conclusion et limites

Le choix du support et des caractéristiques s'est révélé aussi important que celui du modèle. Après la correction de la conversion INT8, les essais valident le calcul embarqué et montrent qu'il est possible de reconnaître quatre régimes à partir de trois caractéristiques simples, sans calcul de prédiction sur le PC. Le traitement reste compatible avec la cadence d'acquisition.

Ces performances restent liées au corpus de 12 acquisitions et au montage P02. Les fenêtres chevauchantes ne sont pas indépendantes et le modèle déployé n'a pas été validé sur un autre support ou avec un autre moteur. Une validation sur plusieurs configurations serait nécessaire avant une application industrielle.

---

### Organisation des fichiers

| Dossier | Contenu |
|---|---|
| [1-DataGeneration_Arduino](1-DataGeneration_Arduino/) | Firmware d'acquisition et script de collecte |
| [2-Training](2-Training/) | Données, notebook, scripts et modèles |
| [3-Inference_Arduino](3-Inference_Arduino/) | Firmware INT8 et scripts de validation |
| [doc](doc/) | Analyses, figures et preuves expérimentales |

---

## 8. Reproduire le projet

La reproduction peut se faire à partir des 12 acquisitions P02 et du modèle INT8 fournis. Une nouvelle collecte n'est donc pas nécessaire pour vérifier les résultats existants.

### Prérequis

- Arduino Nano 33 BLE Sense originale (LSM9DS1), smartphone avec commande du vibreur et câble USB.
- Arduino IDE, plateforme Arduino Mbed OS Nano Boards (4.6.0), bibliothèques Arduino_LSM9DS1 et Arduino_TensorFlowLite utilisées au TP03.
- Python 3.12 avec NumPy, pandas, matplotlib, scikit-learn, pyserial et TensorFlow (2.21.0 lors des essais). JupyterLab est nécessaire uniquement pour ouvrir le notebook.

### Étape 1 — Récupérer le projet et préparer Python

Dans Git Bash, sous Windows :

```bash
git clone https://github.com/DIALLOAmadouOury/TinyML2027.git
cd TinyML2027/TinyML_project/PARTIE_1_ClassificationVibrations
python -m venv .venv
source .venv/Scripts/activate
python -m pip install numpy pandas matplotlib scikit-learn pyserial tensorflow==2.21.0
```

Si le dépôt est déjà présent, ouvrir directement le dossier de cette partie. Le port série COM4 correspond au matériel utilisé lors des essais ; l'adapter à la carte connectée.

### Étape 2 — Exploiter les acquisitions

Les [données P02](2-Training/dataset/pilot/accepted/) sont déjà disponibles. Le montage consiste à placer le smartphone et la carte sur un support souple, à environ 3 cm l'un de l'autre, sans contact direct.

Pour refaire la collecte, travailler sur une copie du projet séparée des données fournies, retirer de cette copie les anciens CSV acceptés correspondant aux répétitions P02 et téléverser le [firmware d'acquisition](1-DataGeneration_Arduino/data_generation/). Exemple d'un enregistrement de 10 s utiles :

```bash
python 1-DataGeneration_Arduino/collecte.py --classe repos --position p02 --essai 1 --duree 10 --port COM4
```

Répéter pour les trois essais de chacune des quatre classes : `repos`, `continu`, `intermittent_lent` (1 s/1 s) et `intermittent_rapide` (200 ms/200 ms). Vérifier chaque signal avant de valider l'acquisition.

### Étape 3 — Entraîner et quantifier le modèle

Le [notebook](2-Training/notebooks/01_entrainement_vibrations.ipynb) présente l'analyse des caractéristiques et la comparaison des modèles. Pour reproduire l'entraînement MLP, la conversion INT8 et la préparation des témoins :

```bash
python 2-Training/quantification_vibrations.py
python 3-Inference_Arduino/prepare_inference.py
```

Ces scripts régénèrent les modèles, les résultats et les en-têtes du firmware. Pour simplement tester le modèle fourni, cette étape peut être ignorée : le sketch contient déjà les fichiers nécessaires. Utiliser une copie de travail pour ne pas écraser les résultats expérimentaux d'origine.

### Étape 4 — Déployer et vérifier sur Arduino

Ouvrir [vibration_inference.ino](3-Inference_Arduino/vibration_inference/vibration_inference.ino) dans Arduino IDE, sélectionner Arduino Nano 33 BLE Sense (version originale), choisir le port de la carte, compiler puis téléverser.

Ouvrir le moniteur série à 115200 bauds et envoyer les commandes suivantes :

| Commande | Fonction |
|---|---|
| `I` | Vérifier le modèle et le capteur |
| `R` | Rejouer les huit vecteurs de référence |
| `L` | Démarrer ou arrêter la reconnaissance en direct |

Le REPLAY doit indiquer 8/8 témoins conformes avec le modèle fourni. Activer ensuite les quatre régimes successivement en attendant le remplissage de la fenêtre (~4 s) après chaque changement.

Pour reproduire le test LIVE guidé et enregistrer les résultats, fermer le moniteur série puis exécuter :

```bash
python 3-Inference_Arduino/test_live.py --port COM4
```

Les résultats sont enregistrés dans `doc/evidence_live/`. Le dernier essai de référence est de 24/24 décisions correctes sur le montage P02 ; ce nombre n'est pas garanti lors d'une nouvelle manipulation.

[Protocole de déploiement et vérification détaillée](doc/deploiement_vibrations.md)
