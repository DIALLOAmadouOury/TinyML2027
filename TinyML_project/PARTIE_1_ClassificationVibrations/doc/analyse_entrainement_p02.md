# Entraînement exploratoire et comparaison des modèles — P02

## 1. Dataset et prétraitement

La campagne pilote constitue le corpus retenu : 12 acquisitions P02 (3 par classe), 14 103 échantillons, cadence moyenne 117,545 Hz. Les deux essais exploratoires P01 et les rejets sont exclus. La campagne supplémentaire précédemment proposée n'a pas été réalisée. Ce choix limite le nombre d'expériences indépendantes et la diversité des conditions.

Le [notebook exécuté](../2-Training/notebooks/01_entrainement_vibrations.ipynb) contient les contrôles de séquence, la construction des fenêtres, les modèles et les résultats. Les fenêtres complètes sont découpées par acquisition, avec un recouvrement proche de 50 % et une fréquence de référence de 117,5 Hz.

| Durée nominale (s) | Échantillons par fenêtre | Pas (échantillons) | Fenêtres totales |
|---:|---:|---:|---:|
| 2 | 235 | 117 | 108 |
| 4 | 470 | 235 | 48 |
| 6 | 705 | 352 | 24 |

Les échantillons ne sont pas interpolés. Les axes sont centrés séparément sur chaque fenêtre. Les trois caractéristiques retenues pour la comparaison sont la RMS vectorielle dynamique (mg), le coefficient de variation de l'enveloppe RMS locale (blocs disjoints de 9 échantillons, environ 77 ms) et le facteur de crête. Elles représentent respectivement l'amplitude, la modulation et les transitoires. Elles sont calculables directement en C++ sans FFT. La version RMS seule sert de référence pour identifier l'apport des deux autres caractéristiques.

![Distribution des caractéristiques en fenêtres de 4 s](figures/10_caracteristiques_fenetres.png)

La RMS sépare nettement les classes dans le montage P02. Le coefficient de variation est particulièrement élevé pour le régime intermittent lent, tandis que le facteur de crête apporte une autre description des pics. Cette complémentarité est intéressante, mais la robustesse à d'autres montages n'a pas été mesurée.

## 2. Validation croisée par acquisition

Trois plis équilibrés sont construits en réservant une répétition entière de chaque classe pour l'évaluation. Chaque pli entraîne sur huit acquisitions et évalue quatre acquisitions. Les fenêtres provenant du même enregistrement ne sont jamais réparties entre apprentissage et évaluation. La standardisation est ajustée uniquement sur les données d'apprentissage du pli.

Le F1 macro donne le même poids à chacune des quatre classes ; l'accuracy compte la proportion de classifications correctes. Les scores moyens et les écarts-types entre plis sont rapportés dans les CSV [comparaison des modèles](comparaison_modeles_p02.csv) et [scores par pli](scores_plis_p02.csv). Le vote majoritaire par acquisition complète les scores par fenêtre, car les fenêtres voisines sont corrélées.

## 3. Comparaison

F1 macro moyen (trois plis) :

| Modèle | 2 s | 4 s | 6 s |
|---|---:|---:|---:|
| Naïf | 0,100 | 0,100 | 0,100 |
| Logistique RMS seule | 0,972 | 1,000 | 0,956 |
| Logistique 3 caractéristiques | 1,000 | 1,000 | 1,000 |
| Arbre profondeur 3 | 0,941 | 0,906 | 0,733 |
| MLP 8 neurones | 1,000 | 1,000 | 1,000 |

![F1 macro moyen et dispersion entre plis](figures/11_comparaison_modeles_fenetres.png)

La référence logistique sur 4 s est choisie a priori car cette durée correspond à environ deux cycles lents théoriques. Les 48 fenêtres et les 12 acquisitions sont correctement classées hors pli pour cette référence. À 4 s, la RMS seule obtient également un score parfait sur ce corpus. Les caractéristiques complémentaires peuvent être utiles, notamment pour la fenêtre de 2 s, mais leur apport en conditions nouvelles reste à vérifier.

![Matrices de confusion hors pli : fenêtres et acquisitions](figures/12_matrices_confusion_p02.png)

## 4. Choix à préparer pour l'embarqué

La régression logistique à trois caractéristiques constitue un candidat simple et compact ; un MLP à huit neurones constitue un candidat neural, avec les mêmes scores observés. La fenêtre de 4 s est une référence prudente, tandis que 2 s réduit le délai d'observation et ne couvre qu'une période lente théorique. Le choix définitif doit tenir compte de la conversion INT8, de la mémoire, du temps de calcul et surtout du fonctionnement réel sur Arduino. Aucun modèle TFLite n'est encore créé par cette étape.

## 5. Limites

Les douze acquisitions ont déjà servi à l'étude de faisabilité et à la définition de caractéristiques candidates. Les scores hors pli constituent donc une évaluation exploratoire, et non une estimation indépendante de performance de généralisation. Les fenêtres ne sont pas autant d'observations indépendantes. Les répétitions datent d'une même campagne, sur un même lit et avec un même téléphone. Le résultat de 100 % observé ne permet pas de revendiquer une accuracy de 100 % en conditions réelles.

Les calculs ont été exécutés avec Python, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0 et Matplotlib 3.10.8. Une exécution dans l'environnement local de l'étudiant est à vérifier.
