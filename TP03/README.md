# TP03 — Quantification et déploiement sur Arduino

## 1. Objectif et matériel

Le réseau du TP02 reconnaît les trois gestes sur la session de test. Mais le passage à un microcontrôleur soulève deux nouvelles questions : la quantification INT8 modifie-t-elle ses décisions et le calcul embarqué reproduit-il celui effectué sur ordinateur ? Le modèle est déployé sur une Arduino Nano 33 BLE Sense (version originale, LSM9DS1), à partir des acquisitions du TP01 et d'un environnement Windows/JupyterLab.

Le rejeu des huit témoins sur Arduino est conforme. En direct, le système obtient 47 décisions correctes sur 51 : un résultat qui montre à la fois la faisabilité du déploiement et les limites du modèle face à de nouveaux gestes.

Le réseau 4-8-3 possède 67 paramètres (56 poids et 11 biais). Les quatre entrées sont la RMS, le facteur de crête, la fréquence dominante et la puissance spectrale de bande (0,5–10 Hz). La RMS et la puissance passent par un logarithme avant standardisation. Le modèle final reste celui du TP02.

La séparation des données reste identique à celle du TP02 : 204 fenêtres de s01 à s04 pour l'entraînement et la calibration, et 51 fenêtres de s05 pour le test.

## 2. Quantification (partie A)

![Codage affine et zones d'écrêtage](figures/codage_affine.png)

Cette figure est issue du notebook et sert uniquement d'illustration ; elle ne représente pas la calibration du modèle étudié.

Le codage affine utilise q = clip(round(x/s + z), -128, 127) et le décodage x̂ = (q − z)s. Les poids INT8 occupent un octet chacun, mais les biais restent en INT32.

Les valeurs extrêmes mesurées pour la calibration sont -1,6661 et 2,9516. Le calcul (max − min)/255 donne une échelle de 0,0181083 et un point zéro de -36, conformément au résultat du convertisseur.

| Tenseur | Type | Forme | Échelle | Point zéro |
|---|---|---|---:|---:|
| Entrée | INT8 | (1, 4) | 0,0181083 | -36 |
| Sortie | INT8 | (1, 3) | 0,00390625 | -128 |

Le fichier utilise deux opérateurs FULLY_CONNECTED et un SOFTMAX, avec une seule échelle par tenseur de poids. L'erreur maximale sur les poids de la première couche est 0,01144, inférieure au demi-cran de 0,01161.

## 3. Inférence quantifiée (partie B)

Dans l'exemple à deux entrées du notebook, les produits FP32 valent 0,125 et 0,5. Avec le biais -0,125, la sortie ReLU est 0,5. En INT8, les produits centrés sont 2 et 8, le biais entier vaut -2 et l'accumulateur vaut 8. Le code de sortie est 9, qui se décode en (9 − 5) × 0,125 = 0,5.

Sur le réseau réel, la fenêtre s05_stationary_t01@1280 donne les entrées [-105, -82, -103, -100]. Les codes après ReLU sont [-124, -128, -116, -128, -128, -44, -86, -39]. Les logits sont [30, 8, 26] et les codes Softmax [74, -128, -74], soit les scores 0,7890625, 0 et 0,2109375. La classe prédite est stationary.

La comparaison des sorties de la simulation NumPy et de LiteRT sur les 51 fenêtres donne 153 codes identiques (0 LSB d'écart). La simulation utilise encore des entiers élargis et des calculs flottants pour la remise à l'échelle et le Softmax. Une vérification sur la carte reste donc nécessaire.

## 4. Ce que change la conversion INT8 (partie C)

| Mesure sur s05 | FP32 | INT8 |
|---|---:|---:|
| Accuracy | 1,000 | 1,000 |
| Prédictions correctes | 51/51 | 51/51 |
| Paramètres seuls (octets) | 268 | 100 |
| Fichier TFLite (octets) | 2040 | 2176 |

Les deux modèles classent correctement les 51 fenêtres. Les scores diffèrent légèrement : l'écart maximal est de 0,0408 (10,4 crans de 1/256), sans changement de classe.

![Comparaison des scores FP32 et INT8](figures/fp32_int8_scores.png)

Le fichier INT8 est légèrement plus volumineux que le FP32 (+136 octets, soit 6,7 %), alors que les paramètres seuls prennent 168 octets de moins (-62,7 %). Le réseau étant de petite taille, les informations supplémentaires du fichier compensent le gain sur les poids. La taille de chaque élément du FlatBuffer n'a pas été mesurée.

Sur les 204 composantes du test, le code minimal est -105 et le maximal 83. Aucun code n'atteint -128 ou 127 : il n'y a pas d'écrêtage observé sur s05. Le tableau C3 est donc vide.

### Étude de sept architectures

Sept architectures sont comparées sur les sessions s01 à s04. À chaque pli, trois sessions servent à l'entraînement et à la calibration, et la quatrième à la validation (51 fenêtres). Le réseau 4-8-3 est retenu pour le déploiement sur la carte.

![Étude de quantification des sept réseaux](figures/quant_study.png)

| Réseau | Paramètres | FP32 (o) | INT8 (o) | Variation | Accuracy FP32 | Accuracy INT8 | Accord |
|---|---:|---:|---:|---:|---:|---:|---:|
| 4-3 | 15 | 1360 | 1520 | +11,76 % | 96,57 % | 96,57 % | 100 % |
| 4-4-3 | 35 | 1904 | 2120 | +11,34 % | 95,10 % | 95,10 % | 100 % |
| 4-8-3 | 67 | 2040 | 2176 | +6,67 % | 97,06 % | 97,06 % | 100 % |
| 4-16-3 | 131 | 2316 | 2272 | -1,90 % | 96,57 % | 96,57 % | 100 % |
| 4-32-3 | 259 | 2832 | 2456 | -13,28 % | 96,57 % | 96,57 % | 100 % |
| 4-64-3 | 515 | 3856 | 2808 | -27,18 % | 97,06 % | 96,57 % | 99,51 % |
| 4-16-16-3 | 403 | 3868 | 3160 | -18,30 % | 95,59 % | 95,59 % | 100 % |

Valeurs issues de quant_study_summary.csv, arrondies pour la lecture.

Sur les 28 comparaisons FP32/INT8, l'accord moyen le plus faible pour un réseau est de 0,995 et la plus grande baisse moyenne d'accuracy est de 0,005. Les codes NumPy et LiteRT ne présentent aucun écart (0 LSB).

Pour le réseau 4-64-3, le fichier passe de 3856 à 2808 octets (-27,18 %).

| Validation | Accuracy FP32 | Accuracy INT8 |
|---|---:|---:|
| s01 | 0,941176 | 0,941176 |
| s02 | 0,980392 | 0,960784 |
| s03 | 0,960784 | 0,960784 |
| s04 | 1,000000 | 1,000000 |

Une décision change sur s02, soit une erreur supplémentaire sur les 204 fenêtres de validation de ce réseau. Le plus grand écart de score sur ce pli est 0,216914. Dans les architectures étudiées à une couche cachée, le fichier INT8 devient plus petit à partir de 16 neurones cachés.

## 5. Préparation du firmware (partie D)

Le recalcul des caractéristiques de six fenêtres à partir des fichiers bruts reproduit les valeurs de features.csv. Les deux signaux synthétiques du notebook (constante et sinus à 2 Hz) complètent l'ensemble de huit témoins. LiteRT les classe tous correctement.

![Première fenêtre témoin](figures/golden_stationary.png)

Pour s05_stationary_t01@0, la RMS vaut 0,0008511 g, le facteur de crête 3,533567, la fréquence dominante 5,974168 Hz et la puissance de bande 1,427623 × 10⁻⁷ g². Les entrées INT8 sont [-99, -63, -23, -87] et les sorties [127, -128, -128]. La classe est stationary. La fenêtre synthétique constante atteint trois fois la borne -128 en entrée ; ce cas ne fait pas partie des 51 fenêtres de test.

Les fichiers model_data.h, model_params.h et golden.h ont été générés. Les assertions du notebook confirment l'identité du fichier INT8 avec la conversion précédente.

Le calcul C++ sur ordinateur est ensuite comparé à Python :

| Contrôle | Mesure | Tolérance |
|---|---:|---:|
| Erreur relative maximale | 8,1 × 10⁻⁶ | 10⁻⁴ |
| Écart de fréquence dominante (arrondi) | 0,0000 Hz | 1 case spectrale |
| Fenêtre constante | Caractéristiques nulles | Règle spécifique |

Le test automatique a donné : `1 passed in 3.32s`. Voir [la sortie du test](test_cpp.txt).

## 6. Vérifier la concordance PC–Arduino (partie E)

Carte : Nano 33 BLE Sense originale, LSM9DS1, port COM4. Firmware infer_nano 0.1.0, plateforme arduino:mbed_nano 4.6.0, Arduino_TensorFlowLite 2.4.0-ALPHA et Arduino_LSM9DS1 1.1.1.

Une erreur « Access is denied » concernant arm-none-eabi-gcc.exe est apparue lors de la première compilation. La compilation et le téléversement sur COM4 ont ensuite abouti. La cause exacte de l'erreur initiale n'a pas été établie.

| Ressource | Utilisée | Disponible au total |
|---|---:|---:|
| Flash programme | 183904 o | 983040 o |
| SRAM statique | 61792 o | 262144 o |
| Tensor Arena | 788 o | 4096 o |

La SRAM statique inclut l'arena réservée. Les 788 octets ne représentent pas la consommation totale de SRAM à l'exécution.

| Témoin | Classe obtenue | Écart entrée/sortie | Préparation (µs) | Invoke (µs) |
|---|---|---|---:|---:|
| s05_stationary_t01@0 | stationary | 0 / 0 LSB | 637 | 99 |
| s05_stationary_t01@1024 | stationary | 0 / 0 LSB | 665 | 108 |
| s05_periodic_t01@0 | periodic | 0 / 0 LSB | 666 | 99 |
| s05_periodic_t01@1024 | periodic | 0 / 0 LSB | 621 | 127 |
| s05_impact_t01@0 | impact | 0 / 0 LSB | 668 | 90 |
| s05_impact_t01@1024 | impact | 0 / 0 LSB | 663 | 99 |
| synthetique_constante | stationary | 0 / 0 LSB | 173 | 108 |
| synthetique_sinus_2hz | periodic | 0 / 0 LSB | 640 | 99 |

Les huit témoins sont validés lors du rejeu (8/8 OK). Les caractéristiques sont conformes et le SHA-256 affiché par la carte correspond au manifeste. Les deux calculs prennent ensemble entre 281 et 773 µs. Cette étape permet de vérifier le calcul embarqué avec des signaux connus avant de tester de nouveaux gestes.

## 7. De la vérification numérique aux essais en direct (partie F)

Trois essais de 20 secondes sont réalisés en reprenant les gestes du TP01. Chaque essai contient 17 décisions.

![Scores et RMS mesurés en direct](figures/live-scores.png)

| Geste | Corrects | Accuracy | Incertaines | Score gagnant moyen (arrondi) | feat_us | invoke_us |
|---|---:|---:|---:|---:|---:|---:|
| stationary | 17/17 | 100 % | 0 | 0,99 | 630–660 | 90–127 |
| periodic | 16/17 | 94,12 % | 0 | 1,00 | 613–662 | 91–128 |
| impact | 14/17 | 82,35 % | 0 | 0,95 | 614–660 | 90–151 |

Matrice de confusion (lignes : geste demandé ; colonnes : classe prédite) :

| | stationary | periodic | impact |
|---|---:|---:|---:|
| stationary | 17 | 0 | 0 |
| periodic | 0 | 16 | 1 |
| impact | 0 | 3 | 14 |

Au total, 47 prédictions sur 51 sont correctes, soit 92,16 % d'accuracy et 92,13 % de macro-F1. Pour le glissement, seule la première fenêtre est mal classée. Son facteur de crête est de 8,84 : le mouvement de départ a peut-être été trop brusque. Trois fenêtres de tapotements (0, 1 et 11) sont classées à tort comme periodic. La manière de tapoter pourrait expliquer ces erreurs, mais les mesures seules ne permettent pas de le confirmer.

La carte ne signale aucune prédiction incertaine, même pour les quatre erreurs. Le seuil de 0,6 ne suffit donc pas à repérer toutes les erreurs. L'essai sur un geste inconnu demandé en F2 n'est pas encore documenté.

À la fréquence mesurée de 117,6 Hz, une fenêtre de 256 échantillons dure nominalement 2,177 s et le pas de 128 vaut 1,088 s. Le recouvrement est de 50 %. L'addition des maxima de préparation (662 µs) et d'inférence (151 µs) donne une borne de 813 µs, soit environ 0,075 % du pas de décision. Elle exclut l'acquisition et la transmission série. Aucun benchmark FP32 sur la carte n'a été réalisé.

## 8. Réponses aux exercices du notebook

- **A1 :** le modèle est stocké en Flash et les activations de travail en SRAM.
- **A2 :** 0,0093 donne le code -57 et se décode en 0. L'erreur est -0,0093 ; il n'y a pas d'écrêtage.
- **A3 :** pour [-0,5 ; 2,05], s = 2,55/255 = 0,01 et z = -128 + 50 = -78.
- **A4 :** les opérateurs, types et échelles générés doivent être pris en charge par la bibliothèque embarquée, notamment la quantification des couches denses.
- **A5 :** 67 paramètres et 56 multiplications-accumulations par fenêtre dans les couches denses.
- **B1 :** avec b = -0,75, la somme avant ReLU vaut -0,125 et la sortie est 0.
- **B2 :** le biais entier vaut -12 et l'accumulateur -2. Le code avant ReLU vaut 4, puis 5 après ReLU (zéro réel).
- **B3 :** comparer d'abord les accumulateurs de la couche cachée, puis les codes après ReLU pour localiser un écart.
- **C1 :** les modèles de référence du cours se trompent ensemble sur deux fenêtres. Aucune erreur n'est observée sur la session de test utilisée dans ce TP.
- **C2 :** 2040 − 268 = 1772 octets de différence entre fichier FP32 et paramètres seuls.
- **C3 :** un code extrême peut être obtenu par arrondi valide ; comparer le code brut au code écrêté.
- **C4 :** s05 doit rester indépendante de l'entraînement et de la calibration, même lors d'une étude de taille.
- **D1 :** oui, le rejeu peut accepter une classe erronée si elle correspond à la référence LiteRT et que les autres contrôles passent.
- **D2 :** le SHA-256 identifie le modèle, pas la conformité du prétraitement ni des calculs du firmware.
- **D3 :** l'erreur relative est mal définie pour une caractéristique nulle ; vérifier séparément le cas quasi nul.
- **E1 :** snapshot_window contrôle les intervalles irréguliers en direct.
- **E2 :** une arena de 512 octets est insuffisante si 788 sont nécessaires ; AllocateTensors peut échouer.
- **E3 :** pour une V1, vérifier Arduino_LSM9DS1 et la révision original, pas BMI270.
- **E4 :** vérifier les en-têtes, la compilation, le téléversement et la concordance avec le manifeste avant de passer au direct.
- **F1 :** avec un pas de 64, le recouvrement est 75 % et le pas de décision environ 0,55 s à 116,2 Hz.
- **F2 :** un score élevé n'exclut pas un geste inconnu. Les quatre erreurs en direct illustrent déjà cette limite ; l'essai hors classes reste à réaliser.
- **F3 :** 130 µs / 1,1 s × 100 = 0,0118 %.
- **G :** conserver les données, le prétraitement, les modèles, les témoins, le manifeste, les en-têtes, les résultats de compilation et les journaux liés à la même empreinte.

## 9. Traçabilité

Version du modèle : motion-local.

SHA-256 : `6f53f83a428a1e06b084c500482d43e49fb4e5fc3a8cfb5c5d97136eeefbf3ec`.

Le manifeste déclare original (LSM9DS1) et « non testé sur carte ». Il a été généré avant le rejeu ; le journal du 4 décembre 2026 apporte la preuve de l'acceptation matérielle. Le statut initial du manifeste est conservé.

Fichiers de travail locaux : artifacts/motion/model_int8.tflite (2176 o), comparison.json (282 o), golden_vectors.npz (36534 o), release_manifest.json (1231 o). Les trois en-têtes générés sont dans labs/03-embedded-inference/firmware/infer_nano/.

Livrables à associer au rapport :

- [Comparaison FP32/INT8](comparison.json)
- [Manifeste](release_manifest.json)
- [Étude détaillée](quant_study.csv) et [synthèse](quant_study_summary.csv)
- [Rejeu](replay-20261204T172033Z.txt)
- [Immobilité](live-stationary-20261204T172352Z.txt), [glissement](live-periodic-20261204T172551Z.txt), [tapotements](live-impact-20261204T172927Z.txt)
- [Consignes du TP03](https://github.com/DIALLOAmadouOury/TinyML2027/blob/f6caa58e2df1d69cad19a269f9445a8f4af56b6b/labs/03-embedded-inference/README.md)

## 10. Conclusion

Le passage en INT8 ne modifie pas les classes prédites sur s05 et le calcul embarqué reproduit les codes INT8 des huit témoins. Le déploiement est donc fonctionnel, avec un temps de calcul inférieur au délai entre deux prédictions. L'essai en direct révèle toutefois un écart avec le test sur données enregistrées : 47/51 décisions correctes, les tapotements étant le geste le plus difficile à reconnaître. Cette différence justifie de distinguer la conformité du calcul et la qualité de reconnaissance en conditions réelles.

Ces résultats restent limités à la carte utilisée et aux trois essais retenus. Les fenêtres se recouvrent, donc les 51 décisions ne sont pas 51 expériences indépendantes. De nouvelles acquisitions de tapotements et de glissements avec différentes intensités, suivies de tests sur des sessions indépendantes, permettraient d'approfondir l'évaluation du modèle.

## Annexe — Sorties détaillées du notebook

Les valeurs ci-dessous sont celles affichées pendant les manipulations. Les scores du direct sont arrondis par le notebook ; 1,00 ne signifie pas un score INT8 exactement égal à 1.

### A2 — Exemple de quantification

| x | Arrondi | Code INT8 | Décodé | Erreur | Écrêtage |
|---:|---:|---:|---:|---:|---|
|0|-57|-57|0|0|Non|
|0,5|-30|-30|0,5049|0,0049|Non|
|-2|-164|-128|-1,3277|0,6723|Oui|
|4|157|127|3,4408|-0,5592|Oui|
|3,445|127|127|3,4408|-0,0042|Non|
|0,0093|-57|-57|0|-0,0093|Non|

### A3 — Calibration par entrée

| Entrée | Minimum | Maximum |
|---|---:|---:|
|log10(rms_g + 1e-6)|-1,666|1,251|
|crest_factor|-1,168|2,952|
|dominant_hz|-1,204|1,280|
|log10(band_power_g2 + 1e-12)|-1,469|1,269|

### A5 — Tenseurs du réseau

| Couche | Poids | Biais | Échelle entrée | Zéro entrée | Échelle poids | Échelle sortie | Zéro sortie |
|---|---|---|---:|---:|---:|---:|---:|
|1|INT8 (8,4)|INT32 (8,)|0,018108|-36|0,023220|0,033509|-128|
|2|INT8 (3,8)|INT32 (3,)|0,033509|-128|0,037761|0,331325|32|

Premier neurone : poids FP32 [0,4439, -1,1394, -0,8938, 1,7408] ; INT8 [19, -49, -38, 75] ; décodés [0,4412, -1,1378, -0,8824, 1,7415].

### B3 — Accumulateurs

[345, -85, 979, -11734, -12745, 6727, 3322, 7090]. Logits décodés : [-0,6626504, -7,951805, -1,9879513].

### D1 — Premières mesures brutes

| t (µs) | ax (g) |
|---:|---:|
|0|0,04797|
|8511|0,04944|
|16874|0,04883|
|25574|0,04980|
|33987|0,04797|

| Caractéristique | Unité | Mesure | Standardisée | Code INT8 |
|---|---|---:|---:|---:|
|rms_g|g|8,511229e-04|-1,138144|-99|
|crest_factor|1|3,533567|-0,491492|-63|
|dominant_hz|Hz|5,974168|0,232839|-23|
|band_power_g2|g²|1,427623e-07|-0,926751|-87|

| Classe | Code sortie | Score |
|---|---:|---:|
|stationary|127|0,996094|
|periodic|-128|0|
|impact|-128|0|

| Fenêtre | Geste | Entrées INT8 | Sorties INT8 | Prédit |
|---|---|---|---|---|
|s05_stationary_t01@0|stationary|[-99,-63,-23,-87]|[127,-128,-128]|stationary|
|s05_stationary_t01@1024|stationary|[-104,-71,-45,-99]|[127,-128,-128]|stationary|
|s05_periodic_t01@0|periodic|[10,-38,-95,13]|[-128,127,-128]|periodic|
|s05_periodic_t01@1024|periodic|[22,-50,-88,31]|[-128,127,-128]|periodic|
|s05_impact_t01@0|impact|[7,83,27,-4]|[-128,-128,127]|impact|
|s05_impact_t01@1024|impact|[19,-13,20,8]|[-128,-128,127]|impact|
|synthetique_constante|stationary|[-128,-128,-117,-128]|[127,-128,-128]|stationary|
|synthetique_sinus_2hz|periodic|[9,-110,-88,25]|[-128,127,-128]|periodic|

### D3 — Caractéristiques calculées en C++

| Fenêtre | rms_g | crest_factor | dominant_hz | band_power_g2 | fs_hz |
|---|---:|---:|---:|---:|---:|
|s05_stationary_t01@0|0,000851|3,533596|5,974168|0,000000|117,645157|
|s05_stationary_t01@1024|0,000693|3,192845|4,595457|0,000000|117,643692|
|s05_periodic_t01@0|0,074210|4,602503|1,378589|0,001657|117,639565|
|s05_periodic_t01@1024|0,121206|4,085718|1,837420|0,008630|117,594864|
|s05_impact_t01@0|0,065634|9,792003|9,186527|0,000320|117,587547|
|s05_impact_t01@1024|0,107538|5,668680|8,720831|0,000962|117,501717|
|synthetique_constante|0|0|0|0|116,279068|
|synthetique_sinus_2hz|0,070967|1,500176|1,816860|0,005000|116,279068|

Les puissances affichées à zéro peuvent être non nulles avant arrondi.

### F2 — Prédictions détaillées

Toutes les fenêtres ont incertain=False. Scores dans l'ordre stationary, periodic, impact.

#### stationary

| n | Classe | p_stationary | p_periodic | p_impact | rms | crest | dom | fs | feat_us | invoke_us |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|0|stationary|1|0|0|.0008|2.80|4.13|117.6|641|108|
|1|stationary|1|0|0|.0008|3.22|5.05|117.6|656|107|
|2|stationary|1|0|0|.0007|2.70|3.22|117.7|659|107|
|3|stationary|1|0|0|.0008|4.61|3.68|117.6|644|124|
|4|stationary|.91|0|.09|.0007|5.22|1.38|117.6|659|107|
|5|stationary|1|0|0|.0011|7.35|3.67|117.6|639|108|
|6|stationary|1|0|0|.0012|7.24|3.67|117.6|660|108|
|7|stationary|.97|0|.03|.0037|6.16|8.27|117.6|658|108|
|8|stationary|.99|0|.01|.0039|5.96|4.60|117.7|632|107|
|9|stationary|1|0|0|.0016|2.75|5.97|117.6|644|124|
|10|stationary|1|0|0|.0012|3.67|6.89|117.7|657|99|
|11|stationary|1|0|0|.0007|2.98|3.68|117.7|630|108|
|12|stationary|1|0|0|.0008|5.81|6.89|117.6|642|99|
|13|stationary|1|0|0|.0008|6.01|6.89|117.6|631|127|
|14|stationary|1|0|0|.0006|3.11|9.65|117.6|634|90|
|15|stationary|1|0|0|.0006|2.67|7.81|117.6|645|108|
|16|stationary|1|0|0|.0006|2.67|7.81|117.6|634|118|

#### periodic

| n | Classe | p_stationary | p_periodic | p_impact | rms | crest | dom | fs | feat_us | invoke_us |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|0|impact|0|0|1|.0444|8.84|5.52|117.7|615|91|
|1|periodic|0|.96|.04|.1283|4.54|9.65|117.6|615|107|
|2|periodic|0|1|0|.1626|3.85|7.35|117.6|662|99|
|3|periodic|0|1|0|.1659|2.83|1.38|117.6|660|98|
|4|periodic|0|1|0|.3999|6.02|1.84|117.7|615|91|
|5|periodic|0|1|0|.4795|5.10|1.38|117.7|654|91|
|6|periodic|0|1|0|.4042|2.96|1.38|117.7|615|99|
|7|periodic|0|1|0|.3771|3.25|1.38|117.7|614|100|
|8|periodic|0|1|0|.3969|3.95|1.38|117.6|659|99|
|9|periodic|0|1|0|.4462|4.07|1.38|117.6|660|99|
|10|periodic|0|1|0|.4881|3.74|1.38|117.6|615|128|
|11|periodic|0|1|0|.4542|3.89|1.38|117.6|660|99|
|12|periodic|0|1|0|.4506|4.24|1.38|117.6|631|99|
|13|periodic|0|1|0|.4371|4.29|1.38|117.6|613|126|
|14|periodic|0|1|0|.3387|3.41|2.30|117.6|661|98|
|15|periodic|0|1|0|.3420|3.26|1.38|117.6|642|100|
|16|periodic|0|1|0|.3819|3.11|1.38|117.6|641|100|

#### impact

| n | Classe | p_stationary | p_periodic | p_impact | rms | crest | dom | fs | feat_us | invoke_us |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|0|periodic|0|.88|.12|.1752|5.48|7.81|117.5|615|108|
|1|periodic|0|.84|.16|.1775|5.20|8.73|117.6|652|107|
|2|impact|0|.12|.88|.1781|5.38|9.18|117.6|659|107|
|3|impact|0|.34|.66|.1885|5.04|9.64|117.6|615|151|
|4|impact|0|.05|.95|.1891|5.37|8.73|117.6|614|107|
|5|impact|0|0|1|.1459|7.00|9.65|117.6|660|91|
|6|impact|0|0|1|.0907|5.26|9.65|117.6|615|99|
|7|impact|0|0|1|.1043|5.46|9.19|117.6|615|99|
|8|impact|0|0|1|.1152|5.51|9.65|117.6|659|99|
|9|impact|0|0|1|.1107|5.74|9.65|117.7|631|99|
|10|impact|0|0|1|.1191|5.28|9.65|117.6|641|99|
|11|periodic|0|.93|.07|.1288|4.60|9.65|117.6|660|107|
|12|impact|0|0|1|.0994|5.82|9.65|117.6|630|99|
|13|impact|0|0|1|.0817|5.94|9.65|117.6|643|99|
|14|impact|0|0|1|.0818|5.80|9.65|117.6|659|99|
|15|impact|0|0|1|.0996|7.39|9.65|117.6|641|90|
|16|impact|0|0|1|.1180|6.24|9.19|117.6|641|116|

### G — Inventaire

| Fichier | Octets |
|---|---:|
|model_int8.tflite|2176|
|comparison.json|282|
|golden_vectors.npz|36534|
|release_manifest.json|1231|
|quant_study_summary.csv|610|
|quant_study.png|83412|
|model_data.h|13903|
|model_params.h|698|
|golden.h|40272|

Les résultats complets des 28 comparaisons sont dans [quant_study.csv](quant_study.csv). Les tableaux de cette annexe reprennent les sorties communiquées, et ne remplacent pas les journaux bruts.
