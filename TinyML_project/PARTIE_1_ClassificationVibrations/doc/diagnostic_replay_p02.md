# Diagnostic du premier REPLAY — modèle INT8 P02

## Observation sur la carte réelle

Carte originale Nano 33 BLE Sense, IMU LSM9DS1 à 119 Hz, bibliothèque Arduino_TensorFlowLite 2.4.0-ALPHA (environnement TP03).

Le premier firmware a été compilé et téléversé. Informations série mesurées : modèle 2 432 octets, arène allouée 8 192 octets, arène utilisée 788 octets.

| Vecteur | Écart entrée (LSB) | Écart sortie max (LSB) | Classe carte | Référence PC | Statut |
|---|---:|---:|---|---|---|
| repos_r01 | 0 | 149 | intermittent_lent | repos | Écart |
| repos_r03 | 0 | 147 | repos | repos | Écart |
| continu_r01 | 0 | 28 | continu | continu | Écart |
| continu_r03 | 0 | 57 | continu | continu | Écart |
| intermittent_lent_r01 | 0 | 1 | intermittent_lent | intermittent_lent | OK |
| intermittent_lent_r03 | 0 | 1 | intermittent_lent | intermittent_lent | OK |
| intermittent_rapide_r01 | 0 | 154 | intermittent_lent | intermittent_rapide | Écart |
| intermittent_rapide_r03 | 0 | 144 | intermittent_lent | intermittent_rapide | Écart |

REPLAY 2/8 conformes ; 5/8 classes identiques. Les temps maximaux mesurés étaient de 13 699 µs pour l'extraction et le prétraitement et de 150 µs pour Invoke. Ces temps et la mémoire concernent le premier binaire, dont les sorties ne sont pas validées.

## Diagnostic

Les trois codes d'entrée sont exactement identiques à la référence pour chaque vecteur. L'écart apparaît après l'entrée du réseau. L'inspection du fichier TFLite INT8 initial a montré que les matrices Dense et leurs biais étaient quantifiés par canal :

| Couche | Nombre d'échelles de poids | Nombre d'échelles de biais |
|---|---:|---:|
| Dense 3 → 8 | 8 | 8 |
| Dense 8 → 4 | 4 | 4 |

La chaîne de quantification du TP03 désactive explicitement la quantification par canal des couches denses et vérifie que chaque tenseur ne possède qu'une seule échelle ; cette contrainte correspond à la bibliothèque Arduino_TensorFlowLite utilisée sur le poste. Le modèle initial de P02 ne respecte pas ce contrat. Cette incompatibilité est une explication directe et plausible de l'écart de sorties ; la correction doit être confirmée par un nouveau REPLAY.

## Correction

Le script de conversion active l'option `_experimental_disable_per_channel_quantization_for_dense_layers = True` utilisée au TP03, continue à exiger les opérateurs INT8 et vérifie l'absence de tenseurs quantifiés par canal avant l'évaluation. Le script de préparation Arduino rejette également un modèle par canal. Le jeu de données, l'architecture 3–8–4, les caractéristiques et les règles de séparation restent inchangés.

Le modèle doit être reconverti, les métriques et figures régénérées, les en-têtes et vecteurs de référence recréés à partir du nouveau fichier INT8, puis le sketch recompilé et téléversé. Le mode LIVE n'est pas validé tant que le nouveau REPLAY n'a pas confirmé la concordance.

Le résultat de la correction et les nouvelles mesures seront ajoutés après exécution sur le poste et la carte.

## Deuxième observation : ancien modèle et lacunes en LIVE

Un nouvel essai a affiché encore 2 432 octets et les mêmes écarts de sortie que le premier REPLAY ; cela indique que le modèle corrigé n'a probablement pas été intégré au binaire exécuté. La vérification de la nouvelle conversion et le téléversement restent nécessaires. Le firmware v02 affiche désormais l'empreinte SHA-256 du modèle générée pendant la préparation pour vérifier l'identité du fichier embarqué.

Lors d'un essai LIVE exploratoire avec le premier modèle (non validé), les fenêtres valides alternaient avec des fenêtres rejetées pour cadence/lacune. Le prétraitement prenait environ 13,5–13,7 ms, soit plus que les ~8,5 ms entre mesures IMU. Cela peut expliquer les pertes pendant le calcul synchrone. La fonction de caractéristiques a été réécrite en float32 avec centrage relatif à la première mesure et variance stable de Welford ; le seuil de qualité n'a pas été relâché. Sur PC, les 48 fenêtres ont donné des écarts absolus maximaux de 3,82e-6 mg (RMS), 1,20e-7 (CV), 2,39e-6 (crête), et aucun changement des codes INT8 avec la calibration initiale. La latence et la concordance sur le microcontrôleur doivent être mesurées de nouveau ; aucune accélération embarquée n'est encore revendiquée.

## Conversion suivante sur TensorFlow 2.21

Le premier correctif limité aux couches denses a été exécuté sur le PC. Le contrôle a refusé deux tenseurs MatMul encore quantifiés par canal avant d'écrire le modèle final. Le convertisseur utilise désormais également l'option globale `_experimental_disable_per_channel = True` ; si la conversion MLIR ne respecte pas le contrat INT8 par tenseur, le quantificateur historique est essayé. Aucun modèle n'est accepté sans vérification effective du nombre d'échelles. Le résultat de cette nouvelle conversion et le nouveau REPLAY restent à confirmer.

## Vérification du FlatBuffer et de l'interpréteur de référence

Les deux méthodes ont été refusées par le contrôle initial utilisant les métadonnées de l'interpréteur, alors que le délégué CPU XNNPACK était actif ; seules les matrices MatMul restaient signalées. L'état du fichier sérialisé doit être distingué des transformations internes du délégué. Le contrôle porte désormais directement sur les échelles du FlatBuffer TFLite, et les prédictions de référence utilisent BUILTIN_REF sans optimisations de délégué. Si les poids restent effectivement par canal dans le fichier, le script prévoit une re-quantification explicite des deux matrices Dense à partir des poids FP32 et de leurs biais, à échelle commune par tenseur, en conservant les échelles d'activation calibrées sur l'apprentissage. Le modèle résultant doit passer l'inspection du fichier et l'allocation de l'interpréteur avant évaluation. Aucun résultat de cette nouvelle procédure n'est encore revendiqué.

## Résultat final

La conversion MLIR par tenseur a produit un fichier INT8 de 2 192 octets, vérifié avant export. Le firmware corrigé donne 8/8 vecteurs conformes sur Arduino, avec des écarts de codes d'entrée et de sortie nuls. Le temps maximal de prétraitement est passé de 13,699 ms (premier REPLAY) à 1,095 ms ; Invoke prend au maximum 0,150 ms. Le dernier test LIVE donne 24/24 décisions correctes, sans fenêtre invalide. Ces résultats confirment la correction sur ce montage. Voir le [journal série final](evidence_live/20261227_020403/journal_serie.txt) et le [rapport de déploiement](deploiement_vibrations.md).
