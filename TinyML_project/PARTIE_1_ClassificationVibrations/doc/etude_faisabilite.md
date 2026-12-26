# Étude de faisabilité — Classification de régimes vibratoires (P02)

**Amadou Oury Diallo — Projet TinyML, Instrumentation 3 — campagne du 25 décembre 2026**

## 1. Problématique et montage expérimental

L'objectif est de reconnaître quatre régimes d'excitation mécanique produits par le moteur vibrant d'un smartphone, à partir de mesures accélérométriques de l'Arduino Nano 33 BLE Sense originale (IMU LSM9DS1), puis de déployer un classifieur TensorFlow Lite sur Arduino.

### Choix et optimisation du montage expérimental

La génération des vibrations est assurée par le moteur vibrant d'un smartphone Samsung. Les mesures d'accélération sont réalisées à l'aide de l'IMU LSM9DS1 intégrée à la carte Arduino Nano 33 BLE Sense.

Une première configuration expérimentale (P01), réalisée sur une table rigide, a montré une faible distinction entre les signaux acquis au repos et en vibration continue. Cette observation a motivé une modification du montage afin d'améliorer la séparation des régimes vibratoires.

Dans la seconde configuration (P02), le smartphone et la carte Arduino sont placés sur un support souple (lit), à une distance approximative de 3 cm, sans contact direct entre eux.

![Schéma de principe du montage expérimental P02](figures/00_montage_experimental_p02.png)

*Schéma du montage expérimental P02, non à l'échelle.*

Les résultats expérimentaux montrent une augmentation de l'amplitude des vibrations mesurées ainsi qu'une meilleure distinction entre les états de repos et de vibration continue. Cette configuration a donc été retenue pour la campagne pilote, constituée de douze acquisitions réparties équitablement entre les quatre classes.

L'amélioration observée pourrait s'expliquer par une modification du couplage mécanique entre la source vibratoire, le support et le capteur. Toutefois, l'influence respective de la distance, de la rigidité et de l'amortissement du support n'ayant pas été étudiée séparément, aucune conclusion générale sur les propriétés de transmission des vibrations ne peut être établie à ce stade.

### Définition des quatre régimes vibratoires

Le moteur intégré au smartphone constitue une source de vibrations accessible sans matériel supplémentaire. L'application Android de test du vibreur permet de modifier le motif temporel d'activation, mais le réglage de l'intensité n'est pas disponible sur le téléphone utilisé. Les quatre classes correspondent donc à des **régimes de commande temporelle**, et non à quatre intensités imposées.

| Classe | Activation programmée | Pause programmée | Cadence théorique |
|---|---:|---:|---:|
| repos | 0 | — | — |
| continu | continue | 0 | — |
| intermittent_lent | 1 000 ms | 1 000 ms | 0,5 Hz |
| intermittent_rapide | 200 ms | 200 ms | 2,5 Hz |

![Chronogrammes théoriques des quatre commandes du vibreur](figures/09_regimes_vibratoires.png)

*Illustration des consignes temporelles : ON représente l'activation du vibreur et OFF son arrêt. Les courbes ne sont pas des signaux accélérométriques mesurés.*

Pour les régimes intermittents, la période théorique correspond à la somme des durées d'activation et de pause ; sa fréquence est l'inverse de cette période. Les classes permettent ainsi de distinguer l'absence de vibration, un régime continu et deux cadences de modulation. Ces consignes ne représentent ni la fréquence mécanique de rotation du moteur ni une mesure directe de son comportement réel.

Les deux premiers essais exploratoires non étiquetés P02 ne sont pas inclus dans les statistiques qui suivent.

### Protocole d'acquisition

Le code Arduino lit les trois axes, numérote les échantillons et transmet les horodatages en microsecondes à 115200 bauds via COM4. Le script Python [collecte.py](../1-DataGeneration_Arduino/collecte.py) commande le début et la fin. Trois secondes de préparation avant START, une acquisition brute de 14 s minimum avec marges de 2 s de part et d'autre, et une fenêtre utile de 10 s entre 2 et 12 s. Après contrôle automatique et inspection du graphique, chaque essai est manuellement accepté ou rejeté.

La campagne pilote P02 contient **12 acquisitions acceptées, trois par classe**. La comparaison porte uniquement sur les CSV acceptés P02 : les essais exploratoires et les acquisitions rejetées restent séparés. Les mesures brutes accompagnent les fichiers utiles dans le dossier `dataset/pilot/raw_accepted`.

## 2. Contrôle qualité et fréquence d'échantillonnage

Pour chaque signal utile de N échantillons, la cadence réelle est estimée à partir des instants mesurés :

$$f_s=\frac{N-1}{t_{N-1}-t_0},\qquad \Delta t_i=t_i-t_{i-1}.$$

| Indicateur | Valeur |
|---|---:|
| Échantillons bruts P02 | 19 766 |
| Échantillons utiles P02 | 14 103 |
| Échantillons utiles par acquisition | 1 175–1 176 |
| Durée entre la première et la dernière mesure utile | 9,985–9,999 s |
| Cadence moyenne sur les 12 acquisitions | 117,545 Hz |
| Cadence minimale–maximale | 117,506–117,593 Hz |
| Intervalle maximal observé sur le signal utile | 9,096 ms |
| Fréquence nominale de l'IMU | 119 Hz |

Les 12 séquences et horodatages des CSV bruts et utiles ont été vérifiés ; les fichiers utiles correspondent exactement aux 10 s extraites des fichiers bruts, après réinitialisation de la séquence et du temps. Le script d'acquisition exige une fréquence comprise dans ±10 % de la valeur nominale et un intervalle maximal inférieur ou égal à trois fois l'intervalle médian sur le signal utile, ainsi qu'une couverture temporelle suffisante. Ces seuils sont des choix de contrôle qualité, pas des spécifications imposées par l'enseignant. Tous les essais P02 ont satisfait ces contrôles.

![Figure 1 – Qualité d'acquisition des 12 essais P02](figures/01_qualite_acquisition.png)

La fréquence varie peu d'une classe à l'autre ; l'écart de la moyenne à la fréquence nominale est d'environ 1,22 %. Ce contrôle est essentiel : une erreur de cadence décalerait les fréquences calculées et fausserait le fenêtrage. La limite de Nyquist associée à la cadence moyenne est d'environ 58,77 Hz.

## 3. Prétraitement et visualisation temporelle

Les mesures sont en g (1 g ≈ 9,81 m/s²) ; les figures utilisent des milli-g (mg, 1 mg = 0,001 g). On centre chaque axe séparément :

$$a'_k[n]=a_k[n]-\overline{a_k},\quad k\in\{x,y,z\}.$$

Ce centrage retire la composante moyenne (notamment la contribution statique de la pesanteur en orientation fixe). Il ne retire pas les effets dynamiques dus à un changement d'orientation : le montage doit rester fixe pendant l'essai. Les graphiques suivants montrent la première répétition choisie par une règle fixe pour les quatre classes, sans sélection du meilleur essai. Les axes verticaux sont identiques pour comparer les amplitudes.

![Figure 2 – Signaux accélérométriques centrés](figures/02_signaux_centres.png)

**Interprétation :** le repos présente de faibles fluctuations ; le régime continu produit une oscillation persistante ; les régimes intermittents comportent des pics et des alternances visibles. On observe des transitoires importants dans les deux classes intermittentes, ce qui pourrait expliquer leur amplitude globale plus élevée. Cette hypothèse ne constitue pas une identification directe des phénomènes internes du moteur.

## 4. Choix des caractéristiques descriptives

### 4.1 Écart-type par axe

$$\sigma_k=\sqrt{\frac{1}{N}\sum_{n=0}^{N-1}(a'_k[n])^2}.$$

L'écart-type de population mesure l'amplitude des fluctuations sur un axe, en g. Il est ici égal à la RMS de l'axe centré. Les trois axes sont conservés car la répartition vibratoire entre X, Y, Z varie selon les répétitions (en particulier pour la classe continue).

### 4.2 RMS dynamique vectorielle

$$V=\sqrt{\frac1N\sum_{n=0}^{N-1}\left[(a'_x[n])^2+(a'_y[n])^2+(a'_z[n])^2\right]}=\sqrt{\sigma_x^2+\sigma_y^2+\sigma_z^2}.$$

Elle résume l'énergie quadratique moyenne du mouvement mesuré sur trois axes, dans l'unité d'accélération. Elle n'est ni la RMS du module brut (qui inclurait la gravité), ni une mesure d'énergie mécanique en joules. Elle est calculée sur les valeurs originales et non interpolées des signaux utiles.

| Classe | RMS moyenne (mg) | Écart-type entre les 3 essais (mg, N-1) | Coefficient de variation |
|---|---:|---:|---:|
| Repos | 1,293 | 0,157 | 12,15 % |
| Continue | 4,994 | 0,311 | 6,23 % |
| Intermittente lente | 8,697 | 0,376 | 4,32 % |
| Intermittente rapide | 12,572 | 0,551 | 4,38 % |

Le coefficient de variation est le rapport entre l'écart-type *entre répétitions* et la moyenne, exprimé en pourcentage. Il quantifie la répétabilité relative. La dispersion entre répétitions n'est pas un intervalle de confiance.

![Figure 3 – RMS globale et écarts-types par axe](figures/06_comparaison_metriques.png)

Les plages individuelles de RMS mesurées ne se chevauchent pas entre les quatre classes pour les 12 essais P02. La moyenne de la vibration continue est environ 3,86 fois celle du repos. L'énergie est donc une caractéristique candidate utile. Cependant, le nombre d'essais et la diversité des conditions sont trop limités pour conclure à une généralisation du classifieur. L'objectif n'est pas de mémoriser uniquement des seuils d'amplitude : une autre surface ou un autre couplage peut modifier l'énergie reçue.

### 4.3 Enveloppe RMS locale et modulation

Pour l'analyse temporelle de la modulation et le calcul des spectres, les signaux sont d'abord interpolés linéairement sur une grille régulière à la cadence moyenne propre à chaque acquisition. Cette opération corrige la petite irrégularité des horodatages ; elle peut atténuer les hautes fréquences, et n'est pas utilisée dans le calcul de la RMS globale ci-dessus.

L'enveloppe est la racine de la moyenne glissante de la somme des carrés des trois axes centrés. La fenêtre glissante de **80 ms environ** (9 échantillons à 117,55 Hz, soit ≈76,6 ms) est suffisamment courte par rapport à la pause rapide visée de 200 ms. Elle réduit les oscillations rapides sans supprimer complètement les transitions de modulation. Il s'agit d'une fenêtre centrée, avec prolongement des valeurs en bordure, utilisée ici hors ligne ; une future version embarquée devra appliquer un calcul causal ou exactement le prétraitement d'entraînement.

![Figure 4 – Enveloppes RMS des 12 essais](figures/03_enveloppes_rms.png)

Le repos et le continu ont des enveloppes relativement peu modulées. La classe lente montre des phases séparées de faible activité, des plateaux et des transitoires. La classe rapide montre des variations rapprochées et une structure qui se répète. L'écart-type moyen de l'enveloppe vaut 0,283 mg au repos, 0,328 mg en continu, 5,783 mg pour la classe lente et 4,746 mg pour la rapide. Cette métrique de modulation est complémentaire de la RMS globale.

## 5. Analyse fréquentielle

### 5.1 Spectre de l'accélération

Le périodogramme utilise une fenêtre de Hann pour réduire la fuite spectrale, et calcule une densité spectrale de puissance (DSP) en mg²/Hz ; les DSP des trois axes sont additionnées. La fenêtre d'observation de 10 s donne une résolution fréquentielle nominale proche de 0,1 Hz. Les figures présentent 10 log10(DSP / (1 mg²/Hz)) en dB.

![Figure 5 – Spectres de l'accélération dynamique](figures/07_spectres_acceleration.png)

Le régime continu concentre une partie importante de sa puissance dans les basses fréquences mesurées (notamment autour de 5 à 11 Hz), tandis que les deux régimes intermittents présentent un spectre plus large, cohérent avec les transitoires temporels. Le repos présente quelques pics isolés malgré sa faible énergie globale.

Il s'agit du contenu fréquentiel **effectivement échantillonné** par l'IMU. Les fréquences mécaniques au-dessus de la limite de Nyquist (~58,77 Hz) ne sont pas identifiables avec cette cadence ; le repliement spectral peut rendre ambigu un pic. On ne déduit donc pas de ces spectres la vitesse réelle de rotation du vibreur.

### 5.2 Spectre de l'enveloppe et cadence de modulation

Le même périodogramme est appliqué à l'enveloppe RMS, après retrait de sa moyenne, pour étudier principalement la modulation lente de l'énergie. On cherche le plus grand pic entre 0,25 et 5 Hz. Cette bande couvre les cadences programmées et quelques harmoniques ; un maximum de faible puissance au repos ne doit pas être interprété comme un régime périodique fiable.

![Figure 6 – Spectres de l'enveloppe RMS](figures/04_spectres_enveloppe.png)

| Classe | Consigne | Pics dominants mesurés (r01, r02, r03) |
|---|---:|---|
| Intermittente lente | 0,5 Hz | 0,899 ; 0,900 ; 0,901 Hz |
| Intermittente rapide | 2,5 Hz | 3,001 ; 2,301 ; 2,300 Hz |

Les pics dominants **ne coïncident pas systématiquement** avec les consignes. Un pic dominant d'enveloppe peut correspondre à un harmonique ou à des transitoires plutôt qu'à la période complète. Le comportement effectif de l'application et de l'actionneur n'a pas été mesuré indépendamment ; il ne faut pas attribuer automatiquement ces écarts à une erreur de réglage.

### 5.3 Autocorrélation de l'enveloppe

L'autocorrélation est ici estimée par la corrélation de Pearson entre l'enveloppe et une copie retardée, sur leur partie commune pour chaque retard de 0,2 à 3 s. Elle mesure la similarité de la forme à différents décalages et complète le spectre.

![Figure 7 – Autocorrélations des enveloppes lentes et rapides](figures/05_autocorrelation_enveloppe.png)

Pour les essais lents, un maximum local apparaît vers 2,034 s, proche de la période programmée de 2 s, avec une corrélation modérée (environ 0,36–0,44). Un maximum concurrent autour de 1,08 s est également visible. Pour les essais rapides, une répétition partielle vers 0,408 s est visible, mais les maxima autour de 1,32 s et 2,65 s sont beaucoup plus forts (corrélations d'environ 0,85 à 0,93). On ne peut pas affirmer que le motif rapide est un créneau idéal de période 0,4 s. Ces signatures reproductibles restent pertinentes pour distinguer les classes de commande.

## 6. Conclusions et choix pour la suite

L'étude pilote confirme que le montage P02 transmet suffisamment les vibrations pour distinguer les 4 conditions observées. Les caractéristiques candidates à évaluer dans le notebook d'entraînement sont :

- RMS dynamique globale et écarts-types par axe : amplitude et répartition spatiale ;
- écart-type de l'enveloppe ou rapport de modulation, par exemple écart-type / moyenne de l'enveloppe (avec protection contre une division par zéro) : comportement intermittent ;
- facteur de crête : présence de transitoires, avec protection contre la RMS nulle ;
- caractéristiques spectrales de l'enveloppe (énergie par bande, pic dominant et puissance du pic) : organisation temporelle, en tenant compte des ambiguïtés relevées ;
- autocorrélation à des retards caractéristiques, si elle s'avère utile et compatible avec la mémoire et le temps de calcul sur Arduino.

Ces caractéristiques sont **candidates**, pas encore un ensemble final validé. La RMS globale est mathématiquement redondante avec les trois écarts-types si ceux-ci sont déjà utilisés ; on comparera les ensembles de caractéristiques avant de choisir une solution compacte. Les figures présentes reposent sur des fenêtres entières de 10 s pour la faisabilité. Pour le futur modèle, une fenêtre d'environ 4 s est un premier choix à évaluer (elle comprend environ deux cycles lents théoriques) ; elle impose un compromis entre latence, résolution fréquentielle et mémoire. Le tableau des performances devra comparer les choix sur des sessions indépendantes.

La collecte définitive devra comporter davantage de répétitions/sessions et conserver un jeu de test indépendant. Le découpage train/validation/test devra s'effectuer **par enregistrement ou session, avant le fenêtrage**, pour éviter toute fuite de données entre fenêtres voisines. Un modèle simple sera comparé à des références, et ses performances (accuracy, F1 macro, matrice de confusion) ainsi que sa mémoire et sa latence seront mesurées. Aucun modèle n'est entraîné ou déployé à ce stade de l'étude pilote.

## 7. Reproduction des figures

Le script [analyse_pilot.py](../2-Training/analyse_pilot.py) lit les 12 CSV P02 acceptés et génère sept PNG, un [CSV de métriques par essai](metriques_pilot_p02.csv) et un [résumé statistique par classe](resume_metriques_pilot_p02.csv). Il requiert Python, NumPy, pandas, SciPy et Matplotlib.

Sur le poste de travail existant (ancien environnement Python des TP) :

```bash
cd ~/TinyML2027
uv run python "$HOME/TinyML2027_Final/TinyML_project/PARTIE_1_ClassificationVibrations/2-Training/analyse_pilot.py"
```

Le script ne modifie aucun fichier d'acquisition. Il actualise les sept figures de mesure et les tables d'analyse dans `doc/`. Les deux illustrations de principe (montage P02 et consignes de vibration) complètent ces résultats expérimentaux et ne sont pas générées par ce script. Les figures et les liens relatifs ci-dessus sont compatibles avec Markdown GitHub ; le rapport final pourra reprendre ces sections avec les autres résultats.
