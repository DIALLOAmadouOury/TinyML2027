# TP01 — Du capteur au jeu de données

**Amadou Oury Diallo — 1er et 2 décembre 2026**

## 1. Objectif

La reconnaissance de mouvements commence par une question de mesure : quelles différences l'accéléromètre permet-il d'observer entre une carte immobile, un glissement et des tapotements ? Ce TP part des signaux acquis sur l'Arduino pour construire un jeu de données exploitable au TP02.

La campagne aboutit à **255 fenêtres valides**. L'enjeu n'est toutefois pas uniquement d'obtenir des données en quantité suffisante, mais de comprendre ce qui distingue les gestes et ce qui peut rendre leur classification difficile.

## 2. Matériel et environnement

- Arduino Nano BLE Sense Lite, accéléromètre LSM9DS1, connexion USB sur COM4.
- Windows, Git Bash, Arduino CLI 1.5.1, core Arduino Mbed Nano 4.6.0.
- Python 3.12.16, TensorFlow 2.21.0, NumPy 2.5.5.
- Bibliothèque Arduino_LSM9DS1 1.1.1.

L'installation par `./scripts/setup.sh` a été suivie de `uv run pytest -q` : 56 tests réussis, un ignoré et un avertissement non bloquant.

### Mise au point de l'acquisition

La première compilation utilisait la configuration Rev2 (BMI270). Le firmware répondait sur COM4, mais annonçait 0,39 Hz et un essai d'acquisition ne contenait aucun échantillon. Après vérification du marquage de la carte, la configuration originale a été essayée :

```bash
REV=original ./scripts/compile.sh labs/01-sensor-data/firmware/imu_capture --clean --verbose
REV=original ./scripts/upload.sh labs/01-sensor-data/firmware/imu_capture COM4
uv run python -m tinyml2027.capture info
```

La réponse obtenue était :

```text
COM4 : INFO firmware=imu_capture 0.1.0 board_revision=original imu=LSM9DS1 odr_nominal_hz=119.00
```

Les acquisitions suivantes ont confirmé le fonctionnement du capteur. Les données du premier essai incorrect ont été mises de côté avant de recommencer la campagne.

## 3. Protocole expérimental

Cinq sessions (s01 à s05) ont été réalisées avec trois conditions d'environ 20 secondes chacune : immobilité à plat (`stationary`), glissement dans le sens du câble (`periodic`) et tapotements de la table à proximité de la carte (`impact`). Les consignes prévoient un aller-retour par seconde pour le glissement et une à deux sollicitations par seconde pour les tapotements, sans frapper directement la carte.

```bash
for s in s01 s02 s03 s04 s05; do
    uv run python -m tinyml2027.capture guided --session "$s"
done
uv run python -m tinyml2027.build_features
```

Cette boucle décrit la procédure pour une nouvelle campagne, pas une commande à relancer sur les sessions déjà enregistrées.

Les CSV contiennent le numéro de séquence, le temps en microsecondes et les accélérations en g sur les trois axes. Deux essais de glissement de s02 ont été refusés ; le troisième a été retenu. L'un des refus correspond à une saisie du chiffre 0 au lieu de la lettre O. Les essais refusés ne contribuent pas aux caractéristiques.

## 4. Les acquisitions sont-elles exploitables ?

| Session | Immobilité | Glissement | Tapotements | Total des fenêtres valides |
|---|---:|---:|---:|---:|
| s01 | 17 | 17 | 17 | 51 |
| s02 | 17 | 17 | 17 | 51 |
| s03 | 17 | 17 | 17 | 51 |
| s04 | 17 | 17 | 17 | 51 |
| s05 | 17 | 17 | 17 | 51 |
| **Total** | **85** | **85** | **85** | **255** |

Le rapport qualité indique 15 enregistrements matériels retenus, de 2 386 à 2 388 échantillons chacun, et une cadence comprise entre 117,6 et 117,7 Hz (valeurs arrondies). Aucune lacune n'est recensée dans ces enregistrements. Les 255 fenêtres sont valides ; une présente un pic spectral ambigu et aucune n'a une RMS nulle. Un pic ambigu n'implique pas automatiquement une fenêtre invalide.

L'écart entre la cadence représentative de 117,7 Hz et la cadence nominale de 119 Hz est d'environ 1,09 %.

## 5. Ce que montrent les signaux mesurés

![Signaux mesurés sur les trois axes, session s01](figures/01_signaux.png)

*Figure 1 — Accélérations mesurées pendant les trois gestes.*

À l'arrêt, l'axe z est proche de 0,97 g, principalement à cause de la pesanteur. Les axes x et y restent proches de zéro. Pendant le glissement, les oscillations se manifestent surtout sur x, avec une amplitude de l'ordre de quelques dixièmes de g. Les tapotements produisent des pics brefs, particulièrement visibles sur z.

Le début du glissement de s01 comporte environ une seconde de faible activité. Les tapotements de cette session sont aussi irrégulièrement espacés. Ce sont des limites du protocole manuel, même si les fenêtres satisfont les critères numériques de qualité.

## 6. Fenêtrage et traitement du signal

![Trois fenêtres successives](figures/02_fenetrage.png)

*Figure 2 — Fenêtres de 256 mesures décalées de 128 mesures sur l'axe x.*

En prenant une cadence représentative de 117,7 Hz :

| Grandeur | Calcul | Valeur |
|---|---|---:|
| Période d'échantillonnage | 1 / fs | 8,50 ms |
| Durée nominale d'une fenêtre | 256 / fs | 2,175 s |
| Durée entre premier et dernier échantillon | 255 / fs | 2,167 s |
| Décalage | 128 / fs | 1,088 s |
| Recouvrement | 128 / 256 | 50 % |
| Fréquence de Nyquist | fs / 2 | 58,85 Hz |
| Espacement des bins FFT | fs / 256 | 0,460 Hz |

Pour chaque fenêtre, la cadence est estimée à partir des horodatages : fs = (N − 1) / (t_fin − t_début), avec les temps en secondes. Pour un enregistrement de 2 387 mesures, le nombre de fenêtres complètes est 1 + floor((2387 − 256) / 128) = 17.

Le signal x est centré en soustrayant sa moyenne. La RMS est la racine carrée de la moyenne des carrés du signal centré ; le facteur de crête est le rapport entre sa valeur absolue maximale et sa RMS. La pondération de Hann suivie de la FFT permet de déterminer la fréquence dominante entre 0,5 et 10 Hz. L'intégration de la densité spectrale de puissance sur cette bande fournit la puissance de bande.

![Spectres d'amplitude de la troisième fenêtre de s01](figures/03_fft.png)

*Figure 3 — Spectres d'amplitude FFT de la troisième fenêtre (indices 256 à 511), et non densités spectrales moyennes.*

Dans la bande étudiée, les pics de cette fenêtre sont à 9,65 Hz pour l'immobilité, 0,92 Hz pour le glissement et 9,19 Hz pour les tapotements. Le pic d'immobilité est de très faible amplitude et ne suffit pas à établir un mouvement réel. Celui des tapotements représente une composante vibratoire, pas nécessairement leur rythme de répétition.

## 7. Quelles caractéristiques distinguent les gestes ?

Médianes des 85 fenêtres valides de chaque geste :

| Condition | RMS (g) | Facteur de crête | Fréquence dominante (Hz) | Puissance de bande (g²) |
|---|---:|---:|---:|---:|
| Immobilité | 0,0006985 | 3,046 | 5,513 | 4,687 × 10⁻⁸ |
| Glissement | 0,08898 | 3,124 | 0,9197 | 0,005462 |
| Tapotements | 0,08008 | 6,972 | 9,193 | 0,0005331 |

![Distribution des caractéristiques](figures/04_distributions.png)

*Figure 4 — Diagrammes en boîte des quatre caractéristiques, sur les cinq sessions.*

La RMS du glissement est environ 127 fois celle de l'immobilité, et celle des tapotements environ 115 fois celle de l'immobilité. Les médianes de RMS des deux gestes actifs sont en revanche proches. Le facteur de crête des tapotements est nettement plus élevé (6,972 contre 3,124 pour le glissement), ce qui traduit la présence de pics brefs.

La fréquence dominante médiane du glissement (0,9197 Hz) correspond à une période d'environ 1,09 s. Sa puissance de bande est environ dix fois celle des tapotements. La fréquence dominante seule est peu informative pour l'immobilité en raison de la faible amplitude des mesures.

Les diagrammes montrent une dispersion importante des tapotements et quelques valeurs atypiques. La force des chocs et leur transmission par le support pourraient contribuer à cette dispersion, sans que ces causes aient été mesurées séparément.

![Nuage de points RMS et fréquence dominante](figures/05_separation_classes.png)

*Figure 5 — Représentation de 255 fenêtres dans un espace à deux caractéristiques.*

Le glissement se concentre principalement vers les basses fréquences avec une RMS élevée, alors que l'immobilité se situe surtout en bas du graphique. Les tapotements présentent des fréquences généralement élevées et une RMS plus variable. Certains points se chevauchent : la séparation n'est donc pas parfaite avec ces deux caractéristiques seules. Le TP02 évaluera si la combinaison des quatre caractéristiques améliore cette séparation.

## 8. Questions de compréhension

**Pourquoi faire glisser la carte dans le sens du câble ?** Le déplacement sollicite surtout l'axe x, qui est précisément l'axe retenu pour calculer les caractéristiques. Un déplacement transversal solliciterait davantage y.

**Quelles caractéristiques distinguent les gestes ?** Le glissement se distingue par une fréquence dominante proche de 0,92 Hz et une puissance de bande élevée. Les tapotements se distinguent de l'immobilité par leur RMS (0,08008 contre 0,0006985 g) et leur facteur de crête (6,972 contre 3,046). La dispersion observée impose cependant de combiner les caractéristiques plutôt que de retenir un seuil unique.

**Quels défauts le contrôle qualité repère-t-il ?** Les ruptures de séquence, doublons, horodatages non croissants, lacunes, valeurs non numériques et saturations peuvent être difficiles à discerner sur une courbe. L'examen des CSV et des intervalles temporels permet de les détecter systématiquement.

L'essai spécifique avec un moniteur série occupant le port et les tests ciblés demandés en fin de TP restent à confirmer.

## 9. Conclusion et livrables

La campagne a produit 255 fenêtres valides et équilibrées, soit 85 par geste. Les mesures réelles permettent de distinguer globalement les trois comportements et constituent une base pour la classification. Le TP02 devra conserver s05 comme session de test indépendante (51 fenêtres), les quatre autres sessions représentant 204 fenêtres d'apprentissage et de validation. Les fenêtres voisines se recouvrent : une séparation aléatoire de fenêtres d'un même enregistrement risquerait de fausser l'évaluation.

Livrables associés au rapport :

- [Table des caractéristiques](features.csv)
- [Rapport qualité](quality_report.md)
- [Script de visualisation](scripts/visualize_tp01.py)
- Les cinq figures du dossier `figures/`.

Les mesures brutes et le manifeste sont conservés localement dans `data/`, conformément aux [consignes du TP01](https://github.com/DIALLOAmadouOury/TinyML2027/blob/f6caa58e2df1d69cad19a269f9445a8f4af56b6b/labs/01-sensor-data/README.md).

Pour régénérer les résultats à partir des acquisitions locales :

```bash
uv run python -m tinyml2027.build_features
uv run python scripts/visualize_tp01.py
```
