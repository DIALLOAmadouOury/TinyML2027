# TP03 — Rapport de refonte et de validation

## Audit et périmètre

Le support précédent présentait rapidement la calibration, la conversion et le calcul du réseau complet dans les étapes 3 à 6. Il manquait un neurone FP32 de référence avant de dériver la remise à l’échelle. Le passage entre modèle, en-têtes, test C++ puis rejeu masquait la différence entre les contrôles sur poste, sur binaire compilé et sur matériel. La lecture des mesures mélangeait plusieurs versions du modèle.

L’audit a rapproché le notebook et le guide de `quantize_motion.py`, `quant_study.py`, `tflite_tools.py`, `train_motion.py`, `features.py` et `board.py`, de l’implémentation `infer_nano`, du contrat et des tests de conversion, de caractéristiques, de série et de release. Les fichiers d’entraînement, les références de `releases/motion-v1/`, la table du TP01 et les journaux et captures du TP03 ont servi à distinguer les protocoles et les résultats. Le flux de l’extension Edge MLOps reprend exactement les trois en-têtes, le modèle et le manifeste générés par le TP.

## Correspondance des étapes

| Ancien notebook | Notebook refondu | Fonctions et sorties conservées |
|---|---|---|
| 0–1 | 0 | Contexte TP01–TP03, réglages, chargement des artefacts |
| 2 | A1–A2 | Quantification affine, exemple et diagnostic d’arrondi |
| 3–4 | A3–A4 | Calibration sur l’entraînement, conversion et contrôle d’interface |
| 5 | A5 | Formes et types des couches, erreur de reconstruction des poids |
| 6 | B1–B3 | Comparaison avec LiteRT, précédée du calcul d’un même neurone FP32 et INT8 |
| 7–8 | C1–C3 | Comparaison sur s05, tailles et entrées aux bornes |
| 9–10 | C4 | Sept réseaux, mêmes plis et recette, CSV et graphique |
| 11 | D1 | Six fenêtres réelles et deux signaux synthétiques, données et résultats intermédiaires |
| 12 | D2–D3 | Trois en-têtes, empreinte, archives de travail et parité C++ hôte |
| 13–14 | E1–E3 | Détection du port, architecture et mémoire, compilation et téléversement |
| 15 | E4 | Rejeu, tolérances, contrôle SHA-256 et autorisation du direct dans le notebook |
| 16–17 | F1–F3 | Fenêtrage, trois gestes, relecture des journaux, scores et ressources |
| 18 | G | Inventaire, manifeste et continuité Edge MLOps |
| Questions et corrigé README | Exercices par étape et corrigé séparé | Six questions de synthèse historiques et réponses |

## Corrections scientifiques

- L’arrondi Python utilise NumPy sur `x/s + z`. Le firmware utilise `roundf(x/s) + z`. Les cas aux bornes distinguent le code extrême valide de l’écrêtage effectif. Le champ historique `input_saturation` garde sa sémantique de comptage des codes extrêmes.
- Les biais et les accumulateurs du noyau dense ont une largeur de 32 bits. La simulation NumPy élargit ses accumulateurs en INT64 et emploie la virgule flottante pour la remise à l’échelle et le softmax. Un écart mesuré de 0 LSB concerne les fenêtres de l’expérience.
- Les 268/100 octets de paramètres théoriques sont séparés des tailles du FlatBuffer et de la mémoire de travail. Le détail des métadonnées n’a pas été mesuré. Les temporisations couvrent la préparation des entrées et l’appel au modèle. Une comparaison d’accélération vis-à-vis de FP32 demanderait une mesure supplémentaire.
- L’accuracy utilise la vérité terrain et l’accord compare deux prédictions. Le seuil softmax de 0,6 signale certaines fenêtres difficiles. Une prédiction erronée ou un geste inconnu peut obtenir un score élevé.
- Le contrat désigne désormais LiteRT sur ordinateur comme source des codes témoins. Le firmware TFLM mesure l’écart selon les seuils existants. Le notebook demande huit témoins validés et l’empreinte attendue avant le direct.
- La Flash, la SRAM statique, l’arena réservée en SRAM et les octets utilisés par l’interpréteur sont explicitement distingués. Le rejeu teste les calculs sur des entrées connues. Le direct exerce en plus le capteur et le fenêtrage. La compilation V2 valide la construction du binaire pour cette cible.

## Fichiers et références

- `notebooks/tp03-quantification-deploiement.ipynb` est le support principal. Il démarre avec `CARTE = False` et relit les journaux historiques si aucun journal local n’est disponible pour un geste.
- `README.md` garde les commandes et les ancres de l’extension, les tableaux, les graphiques et la provenance des captures. `CORRIGE.md` rassemble séparément les réponses.
- `docs/DATA_CONTRACT.md`, `src/tinyml2027/quantize_motion.py` et `src/tinyml2027/quant_study.py` précisent la source de référence, la simulation et l’exclusion du test. `src/tinyml2027/board.py` lit aussi le champ historique `consigne` pour résumer les anciens journaux.
- Deux captures neuves ont été ajoutées dans `docs/screenshots/`. Le rejeu V1 et le direct V1 sans étiquette sont documentés par deux nouveaux journaux dans `evidence/tp03/`.
- Les références `motion-v1`, les données et le firmware sont conservés. Les deux en-têtes déjà modifiés localement avant la refonte ont été préservés. Les nouvelles générations ont été réalisées dans une copie temporaire. Aucune dépendance du projet n’a été ajoutée.

Le test de référence `motion-v1` conserve 51 fenêtres, 96,1 % d’accuracy pour les deux fichiers, 100 % d’accord et les tailles 2 040/2 176 octets. L’étude des sept réseaux garde les 28 comparaisons, l’accord minimal de 0,995 et l’écart de simulation de 0 LSB. Les mesures historiques V1 des trois gestes, les temps de calcul, les deux compilations et l’arena de 788/4 096 octets restent accessibles. [Archive expérimentale](../../evidence/tp03/README.md)

## Vérifications exécutées

Poste macOS 15.6 Apple Silicon, Python 3.12.7, TensorFlow 2.21.0 et Arduino CLI 1.5.1. Le parcours et les compilations ont utilisé une copie isolée avec les artefacts locaux du TP02 et les signaux du jeu publié.

| Vérification | Résultat observé |
|---|---|
| Notebook depuis un noyau vierge, `CARTE = False` | Les 38 cellules de code ont été exécutées. Le parcours série était désactivé. Les journaux du direct lus en F sont identifiés par chemin. |
| Suite Python et C++, `python -m pytest -ra` | 74 tests réussis, avec neuf avertissements TensorFlow de conversion. Le test C++ est aussi exécuté par le notebook. Erreur relative maximale observée de 6,1 × 10⁻⁷ pour les trois caractéristiques contrôlées en relatif. |
| Conversion et génération par la CLI (*command-line interface*, interface en ligne de commande) | `quantize_motion --data datasets/motion-nano-v1` avec dossiers de sortie isolés. Modèle INT8, `comparison.json` et `golden_vectors.npz` identiques octet pour octet aux fichiers locaux correspondants. |
| Comparaison des fichiers historiques | Métriques recalculées et identiques aux JSON respectifs de `motion-v1` et `motion-local`. Le modèle local occupe 2 064/2 192 octets. L’écart maximal des scores est de 0,0270 dans les deux comparaisons. |
| Étude par la CLI et par le notebook | 28 lignes détaillées et sept lignes de synthèse. Le CSV de synthèse est identique octet pour octet à celui archivé. |
| Compilation V1 et V2 du modèle de travail | V1 : 183 968 octets de Flash et 61 792 octets de SRAM statique. V2 : 204 928 et 62 448 octets. Les valeurs de Flash diffèrent de celles des compilations archivées. |
| Liens et captures | Les liens relatifs et leurs ancres ont été contrôlés, y compris le lien entrant de l’extension. Deux captures JupyterLab ont été prises sur le notebook refondu et exécuté. Les douze captures précédentes sont archivées. |
| Mise en release Edge MLOps | `release build --version motion-local`, puis `release validate` ont vérifié 17 fichiers, dont le firmware compilé et le modèle d’empreinte `742109a1f32c2c42…`. |
| Rejeu physique et vérification de l’empreinte | V1 déjà équipée de `motion-local` : 8/8 OK, 0 LSB en entrée et en sortie, empreinte concordante et arena 788/4 096 octets. Maxima des phases mesurées : 667 et 136 µs. [Journal de rejeu](../../evidence/tp03/tp03-replay-refonte-v1.txt) |
| Verrou du notebook | Acceptation du journal réel. Refus de trois variantes de test : compte à deux fenêtres, empreinte absente et erreur d’initialisation. |
| Direct physique et résumé CLI | V1, six secondes sans étiquette, quatre décisions reçues. Le résumé CLI a également relu les trois journaux historiques V1 étiquetés. [Journal du direct](../../evidence/tp03/tp03-live-refonte-v1-sans-etiquette.txt) |

## Limites et manipulations nécessitant une intervention humaine

La V1 a été interrogée avec le firmware déjà chargé. Les deux binaires compilés pendant la refonte sont documentés par leurs mesures de compilation. Pour évaluer à nouveau les trois gestes, une personne doit les reproduire pendant les essais étiquetés. Le direct de six secondes sans consigne n’entre pas dans le calcul d’accuracy. La V2 reste au stade de la compilation pour ce TP. Le rejeu et les gestes sur cette révision nécessitent une carte V2 accessible. Les captures historiques des étapes matérielles restent identifiées par leur provenance. Les résultats actuels concernent macOS.
