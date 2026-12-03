# TP02 — Entraînement et évaluation du modèle

**Objectif.** Reconnaître les trois gestes du TP01 à partir de quatre caractéristiques et mesurer les performances sur une session réservée au test.

**Durée.** Environ 4 h.

**Matériel.** Un ordinateur.

**Prérequis.** Préparez l’environnement Python avec le [guide d’installation](../../docs/INSTALLATION.md). Utilisez `results/tp01/features.csv`, produit au [TP01](../01-sensor-data/README.md). Lancez les commandes depuis la racine du dépôt.

Nous comparerons deux méthodes simples et un réseau de neurones. Le réseau sera exporté avec les paramètres nécessaires pour reproduire ses calculs sur la carte au TP03.

## 1. De la donnée au modèle, pas à pas

Les commandes s’exécutent dans un terminal ouvert à la racine du dépôt : Terminal sous macOS et Linux, Git Bash sous Windows. Elles sont identiques sur les trois systèmes. Choisissez votre parcours à l’étape 2 et exécutez les étapes dans l’ordre.

### Étape 1 — Se placer dans le dépôt et vérifier l’environnement

```sh
cd chemin/vers/TinyML2027
uv run python -c "import tinyml2027, tensorflow as tf; print('TensorFlow', tf.__version__)"
```

**Résultat attendu :** `TensorFlow 2.21.0`. Si `uv` est introuvable ou si l’import échoue, reprenez le [guide d’installation](../../docs/INSTALLATION.md).

### Étape 2 — Construire la table des caractéristiques

Cette étape relit les enregistrements bruts, les découpe en fenêtres et calcule les quatre caractéristiques. Elle produit `results/tp01/features.csv`, la seule entrée de l’entraînement.

**Parcours A, avec vos captures du TP01** (dossier `data/`) :

```sh
uv run python -m tinyml2027.build_features
```

**Parcours B, sans carte**, avec les [enregistrements publiés](../../datasets/motion-nano-v1/README.md) :

```sh
uv run python -m tinyml2027.build_features --data datasets/motion-nano-v1
```

**Résultat attendu (parcours B) :**

```text
255 fenêtres, 255 valides -> results/tp01/features.csv
condition   impact  periodic  stationary
session_id
s01             17        17          17
...
s05             17        17          17
```

**Contrôle.** Chaque session doit contenir des fenêtres pour les trois gestes. Avec vos captures, les nombres diffèrent : ils dépendent de votre cadence et de la qualité des essais. Si une case vaut 0, refaites l’essai manquant au TP01 ou excluez cette session du test. L’erreur `aucun enregistrement dans data/manifest.csv` signifie que le dossier `data/` est vide : suivez le parcours B.

### Étape 3 — Contrôler les données avant d’entraîner

Ouvrez `results/tp01/quality_report.md` dans votre éditeur. Vérifiez la cadence mesurée de chaque enregistrement et l’absence de lacunes, puis comparez les médianes des caractéristiques par geste. Tracez ensuite la table :

```sh
uv run python -m tinyml2027.plot_tp01 features
```

**Résultat attendu :** `results/tp01/figures/features_boites.png` et `features_nuages.png`. Repérez les gestes dont les nuages se recouvrent. Ce sont ceux que le modèle confondra le plus probablement.

### Étape 4 — Choisir la session de test

![Répartition des sessions entre entraînement et test](../../docs/figures/tp02-partition-sessions.png)

Deux fenêtres voisines partagent 50 % de leurs mesures. Les répartir au hasard entre entraînement et test permettrait au modèle de retrouver des mesures déjà vues et rendrait le score trop optimiste. Une session entière est donc réservée au test.

Dans le parcours de référence, `s01` à `s04` servent à l’entraînement et `s05` au test. Si vous avez collecté quatre sessions, choisissez la dernière, par exemple `s04`. Décidez-le **avant** de lancer l’entraînement et ne changez plus d’avis en fonction du score de test.

### Étape 5 — Lancer l’entraînement

```sh
uv run python -m tinyml2027.train_motion --test-session s05
```

Remplacez `s05` par votre session de test. L’exécution dure environ 20 s. Le programme ignore les fenêtres invalides, compare trois modèles par validation croisée sur les sessions d’entraînement, réentraîne ces modèles puis les évalue une seule fois sur la session de test.

**Résultat attendu (parcours B) :**

```text
train : sessions ['s01', 's02', 's03', 's04'], 204 fenêtres ; test : s05, 51 fenêtres
  CV dummy    : macro-F1 par pli [0.167, 0.167, 0.167, 0.167], moyenne 0.167
  CV logistic : macro-F1 par pli [0.941, 1.0, 0.669, 0.98], moyenne 0.898
  CV dense    : macro-F1 par pli [0.941, 1.0, 0.556, 0.961], moyenne 0.864
  TEST dummy    : accuracy 0.333, macro-F1 0.167
  TEST logistic : accuracy 0.980, macro-F1 0.980
  TEST dense    : accuracy 0.961, macro-F1 0.961
matrice de confusion du réseau sur le test (lignes = vrai, colonnes = prédit, ordre ['stationary', 'periodic', 'impact']) :
  stationary [15, 0, 2]
  periodic   [0, 17, 0]
  impact     [0, 0, 17]
artefacts : artifacts/motion
```

Avec les mêmes données, une nouvelle exécution redonne exactement ces valeurs : la graine aléatoire est fixée (`seed` dans `training_config.json`). Les sections 3 et 4 expliquent comment lire ces lignes.

**Contrôle.** La première ligne doit lister uniquement vos sessions d’entraînement, et la session de test ne doit pas y figurer.

**Dépannage.**
- `il faut une session de test et au moins 2 sessions d'entraînement` : l’identifiant passé à `--test-session` n’existe pas dans la table, ou il reste moins de deux autres sessions.
- `train : aucune fenêtre pour {...}` ou `test : aucune fenêtre pour {...}` : un geste manque dans l’un des deux ensembles. Revenez à l’étape 2.
- `No such file or directory: 'results/tp01/features.csv'` : l’étape 2 n’a pas été faite, ou le terminal n’est pas à la racine du dépôt.

### Étape 6 — Vérifier les fichiers produits

```sh
ls artifacts/motion
```

**Résultat attendu :** `calibration_train.npy`, `labels.json`, `metrics.json`, `model.keras`, `model_fp32.tflite`, `preprocessing.json`, `test_predictions.csv` et `training_config.json`. La section 4 décrit leur rôle. Une nouvelle exécution de l’étape 5 remplace ces fichiers.

### Variante — Suivre l’entraînement dans JupyterLab, pas à pas

Le notebook [`tp02-entrainement.ipynb`](notebooks/tp02-entrainement.ipynb) reprend les étapes 2 à 6 cellule par cellule. Il montre en plus l’évolution de l’entraînement : courbes de perte et d’accuracy, mises à jour toutes les 10 époques. Il utilise les fonctions de `train_motion`, avec le même prétraitement, le même réseau et la même graine aléatoire, et aboutit donc au même modèle que la commande de l’étape 5.

Captures réelles : JupyterLab 4.6.6, macOS 15.6, captures de l’enseignant (`data/`, identiques au jeu publié), 3 décembre 2026. Les sessions, les nombres de fenêtres et le message final doivent être identiques chez vous avec les mêmes données ; les durées et les courbes peuvent varier légèrement.

#### J1. Ouvrir le notebook

**Pourquoi.** JupyterLab doit démarrer dans l’environnement du projet, sinon `tinyml2027` et TensorFlow sont introuvables.

1. Ouvrez un terminal à la racine du dépôt : *Terminal* sous macOS, *Git Bash* ou PowerShell sous Windows, un terminal sous Linux.
2. Lancez :

   ```sh
   uv run jupyter lab labs/02-model-training/notebooks/tp02-entrainement.ipynb
   ```

3. Le navigateur s’ouvre sur le notebook. S’il ne s’ouvre pas, copiez l’adresse `http://localhost:8888/lab?token=…` affichée par le terminal. Laissez ce terminal ouvert pendant tout le TP.

![Le notebook TP02 ouvert dans JupyterLab, avec le tableau des étapes](../../docs/screenshots/tp02-jupyter-01-ouverture.png)

**Contrôle.** Le noyau `Python 3 (ipykernel)` en haut à droite, `Idle` en bas à gauche, et le tableau des étapes qui indique lesquelles entraînent un modèle.

#### J2. Exécuter cellule par cellule

Cliquez dans une cellule et appuyez sur **Maj + Entrée** : la cellule s’exécute et la suivante est sélectionnée. Pendant le calcul, `[*]` s’affiche à gauche de la cellule ; à la fin, un numéro le remplace. Lisez chaque résultat avant de continuer.

Pour tout exécuter d’un coup (environ une minute), utilisez le menu **Run → Run All Cells**. Si vous avez déjà exécuté des cellules, préférez **Run → Restart Kernel and Run All Cells…**, qui repart d’un noyau vide.

![Menu Run de JupyterLab](../../docs/screenshots/tp02-jupyter-02-run-all.png)

#### J3. Partie A — Préparer (aucun entraînement)

**Étape 0, réglages.** Choisissez `TEST_SESSION` (par défaut `s05`) **avant** d’exécuter la suite, et n’en changez plus en fonction du score. Laissez `DATA = None`.

![Étape 0 : réglages, racine du dépôt et versions](../../docs/screenshots/tp02-jupyter-03-reglages.png)

**Contrôle.** `racine du dépôt` est votre dossier TinyML2027 ; `données` vaut `data` (vos captures) ou `datasets/motion-nano-v1` ; TensorFlow 2.21.0, graine 2027, 300 époques, 8 neurones cachés.

**Étape 1, données.** La table des caractéristiques est recalculée depuis les enregistrements bruts.

![Étape 1 : fenêtres par session et par geste](../../docs/screenshots/tp02-jupyter-04-donnees.png)

**Contrôle.** `255 fenêtres, 255 valides` avec le jeu de référence, et des fenêtres pour les trois gestes dans chaque session. Si `ATTENTION : la table contient des données SIMULÉES` s’affiche, vous n’entraînez pas sur des mesures réelles.

![Étape 1 : les quatre caractéristiques par geste](../../docs/screenshots/tp02-jupyter-05-figures.png)

**À observer.** Les gestes dont les caractéristiques se recouvrent sont ceux que le modèle risque de confondre.

**Étapes 2 à 4, partition, prétraitement et réseau.**

![Étape 2 : une session entière est réservée au test](../../docs/screenshots/tp02-jupyter-06-partition.png)

![Étape 3 : moyenne et écart-type appris sur l’entraînement, entrées avant et après standardisation](../../docs/screenshots/tp02-jupyter-07-pretraitement.png)

![Étape 4 : le réseau 4-8-3 et ses 67 paramètres](../../docs/screenshots/tp02-jupyter-08-reseau.png)

**Étape 5, récapitulatif.** Arrêtez-vous ici et vérifiez chaque ligne.

![Étape 5 : récapitulatif avant l’entraînement](../../docs/screenshots/tp02-jupyter-09-recapitulatif.png)

**Contrôle.** Sessions d’entraînement `s01, s02, s03, s04`, 204 fenêtres (68 par geste), test `s05` avec 51 fenêtres, prétraitement ajusté sur les sessions d’entraînement seulement. La session de test ne doit apparaître dans aucune autre ligne. Si une ligne ne convient pas, corrigez l’étape 0 et réexécutez la partie A.

#### J4. Partie B — Entraîner

**Étape 6.** Une session d’entraînement (jamais celle du test) sert de validation. Les courbes se redessinent toutes les 10 époques pendant environ 10 s.

![Étape 6 : courbes de perte et d’accuracy, entraînement et validation](../../docs/screenshots/tp02-jupyter-10-courbes.png)

**À observer.** La perte d’entraînement baisse jusqu’à la fin ; la perte de validation se stabilise beaucoup plus haut. L’écart entre les deux courbes mesure ce que le réseau a appris des sessions d’entraînement et qui ne se retrouve pas dans la session de validation. Changez `VAL_SESSION = "s03"` et réexécutez la cellule (**Maj + Entrée**) pour voir le pli le plus difficile.

**Étape 7, validation croisée.** Chaque session d’entraînement sert à son tour de validation.

![Étape 7 : macro-F1 par pli des trois modèles](../../docs/screenshots/tp02-jupyter-11-validation-croisee.png)

**Contrôle.** Les macro-F1 par pli sont ceux des lignes `CV` de la commande de l’étape 5. Le modèle `dummy` (toujours la même classe) donne la référence basse, 0,167.

**Étape 8, entraînement final** sur toutes les sessions d’entraînement : seule la courbe d’entraînement est tracée.

![Étape 8 : entraînement final](../../docs/screenshots/tp02-jupyter-12-entrainement-final.png)

#### J5. Partie C — Évaluer et exporter

**Étape 9.** Le test est utilisé une seule fois.

![Étape 9 : matrice de confusion et fenêtres de test mal classées](../../docs/screenshots/tp02-jupyter-13-test.png)

**À observer.** Avec les données de référence : accuracy 0,961 sur 51 fenêtres ; deux fenêtres `stationary` classées `impact`. Comparez leurs caractéristiques aux médianes du rapport qualité du TP01 pour expliquer l’erreur. Ne modifiez pas le modèle à cause de ce score.

**Étape 10.** La cellule lance la commande de l’étape 5 et vérifie qu’elle donne le même modèle que le notebook.

![Étape 10 : export de artifacts/motion/ et égalité avec la commande](../../docs/screenshots/tp02-jupyter-14-export.png)

**Contrôle.** Le bloc `Saved artifact at … TensorSpec …` vient du convertisseur TensorFlow Lite : il est normal. La dernière ligne doit être `Le notebook et la commande donnent le même modèle. Passez au TP03 avec artifacts/motion/.` Si la cellule s’arrête sur `le notebook et la commande ne donnent pas le même modèle`, ne passez pas au TP03 et signalez-le à l’enseignant.

#### J6. Terminer

1. **File → Save Notebook** (**Cmd + S** / **Ctrl + S**) pour garder vos résultats.
2. **File → Shut Down**, puis fermez le terminal.
3. Vérifiez que `artifacts/motion/` contient les fichiers listés à l’étape 6.

#### Dépannage JupyterLab

| Symptôme | Cause et solution |
| :-- | :-- |
| `ModuleNotFoundError: tinyml2027` | JupyterLab n’a pas été lancé avec `uv run` : relancez la commande de J1 |
| `racine du dépôt TinyML2027 introuvable` | Le notebook a été copié hors du dépôt : ouvrez celui de `labs/02-model-training/notebooks/` |
| `aucune fenêtre pour la session s05` | `TEST_SESSION` n’existe pas dans vos données : choisissez une session listée à l’étape 1 |
| `il faut au moins deux sessions d’entraînement` | Enregistrez au moins trois sessions au TP01 (deux pour l’entraînement, une pour le test) |
| `NameError: name 'train_dense' is not defined` | La cellule qui définit `LivePlot` et `train_dense` (étape 6) n’a pas été exécutée : exécutez-la, puis la suivante |
| Le noyau reste `Busy` plus de 3 minutes | **Kernel → Interrupt Kernel**, puis relancez depuis la cellule arrêtée |

## 2. Vérifier le prétraitement

Le prétraitement transforme les caractéristiques avant de les fournir au modèle. Le logarithme réduit l’étendue des valeurs de RMS et de puissance de bande. Les petites constantes évitent de calculer le logarithme de zéro. Vérifiez l’ordre des entrées dans `artifacts/motion/preprocessing.json`.

1. `log10(rms_g + 10⁻⁶)`
2. `crest_factor`
3. `dominant_hz`
4. `log10(band_power_g2 + 10⁻¹²)`

Nous standardisons ensuite chaque entrée en soustrayant sa moyenne et en divisant par son écart-type. Ces paramètres sont calculés sur les données d’entraînement et appliqués tels quels aux données à évaluer. Vérifiez que `fitted_on_sessions` contient uniquement les sessions d’entraînement. Le TP03 réutilise ces mêmes paramètres.

![Prétraitement des quatre entrées](../../docs/figures/tp02-pretraitement.png)

*Le schéma indique les paramètres calculés sur les sessions de référence `s01` à `s04`.*

## 3. Comparer les modèles en validation croisée

La classe majoritaire prédit toujours le geste le plus fréquent de l’entraînement. La régression logistique combine linéairement les entrées pour estimer les scores de classe. Le réseau dense reçoit quatre entrées, les combine dans huit neurones cachés avec une activation ReLU (la partie positive de chaque valeur), puis produit trois scores dont la somme vaut un grâce à la fonction softmax.

Nous comparons les modèles par **validation croisée par session**. À chaque passage, appelé pli, une session d’entraînement sert à la validation et les autres servent à ajuster le prétraitement et le modèle. La session de test reste réservée à l’évaluation finale.

Lisez les lignes `CV` ou la section `cv_train` de `metrics.json`. Le macro-F1 est la moyenne du F1 des trois classes. Pour une classe, le F1 combine la précision (part des prédictions de cette classe qui sont correctes) et le rappel (part des fenêtres de cette classe que le modèle retrouve).

![Puissance des fenêtres selon le geste et la session](../../docs/figures/tp02-derive-s03.png)

*Données de référence. En `s03`, la puissance des tapotements atteint celle de certains glissements.*

Repérez le pli le moins bien classé. Sur les données de référence, le réseau obtient un macro-F1 de 0,556 sur le pli `s03`, pour une moyenne de 0,864. Reliez cette baisse au recouvrement des caractéristiques entre gestes. Les [scores détaillés de référence](../../evidence/linux/TP02_entrainement.log) donnent les résultats par pli.

## 4. Interpréter le test et vérifier les exports

Le programme réentraîne les modèles sur toutes les sessions d’entraînement, puis les évalue sur la session réservée. Comparez les lignes `TEST`. L’*accuracy* est la proportion de fenêtres bien classées. Lisez ensuite la matrice de confusion, avec les classes réelles en ligne et les classes prédites en colonne.

![Matrice de confusion du réseau sur s05](../../docs/figures/tp02-confusion-test-s05.png)

*Résultat de référence sur 51 fenêtres de `s05`. Le réseau atteint 0,961 d’accuracy et confond deux fenêtres immobiles avec des tapotements. La régression logistique atteint 0,980.*

Ces scores décrivent une seule session. Le modèle attribue aussi un geste parmi les trois classes à une fenêtre issue d’un mouvement inconnu. Gardez les scores de test pour le bilan. Si vous vous en servez pour modifier le modèle, réservez une nouvelle session pour la prochaine évaluation finale. Le réseau dense est exporté pour étudier sa quantification et son déploiement au TP03.

Vérifiez le contenu d’`artifacts/motion/`.

- `model.keras` et `model_fp32.tflite` contiennent le réseau entraîné.
- `preprocessing.json` et `labels.json` donnent le prétraitement et l’ordre des classes (`stationary`, `periodic`, `impact`).
- `calibration_train.npy` contient les entrées d’entraînement standardisées qui serviront à déterminer l’échelle INT8.
- `metrics.json`, `test_predictions.csv` et `training_config.json` documentent les scores, les prédictions et la configuration.

Le [schéma des fichiers utilisés au TP03](../../docs/figures/tp02-fichiers-vers-tp03.png) indique leur rôle dans la suite du parcours.

## Questions et livrables

1. Quelle information du test pourrait se retrouver dans l’entraînement si l’on répartissait les fenêtres au hasard ?
2. La régression logistique obtient un meilleur score que le réseau sur `s05`. Quels arguments justifient le choix du réseau pour le TP03 ? Que compareriez-vous pour choisir un modèle à déployer ?
3. Que permettent de conclure les 51 fenêtres d’une seule session sur les performances avec une autre personne, une autre table ou une Rev2 ?
4. Dans `preprocessing.json`, relevez la moyenne utilisée pour `crest_factor`. Pour une ligne de `test_predictions.csv`, comparez la valeur standardisée avec cette moyenne puis avec une moyenne supposée nulle. Expliquez l’effet d’une erreur de ce type sur l’entrée du réseau.

Remettez `metrics.json`, `test_predictions.csv` et vos réponses. Conservez le dossier `artifacts/motion/` pour le [TP03](../03-embedded-inference/README.md).

## Corrigé

<details>
<summary>Afficher les réponses</summary>

1. Deux fenêtres voisines se recouvrent sur 128 mesures. Une fenêtre de test peut donc contenir des mesures déjà utilisées pour entraîner le modèle. Des fenêtres éloignées d’une même session partagent aussi le montage et la façon de faire le geste. La séparation par session réduit ces deux sources de fuite.
2. Le réseau permet d’étudier la conversion FP32 vers INT8, le prétraitement embarqué et le rejeu avec TensorFlow Lite Micro. Pour choisir un modèle à déployer, comparez les erreurs par classe et la stabilité sur plusieurs sessions indépendantes, puis la Flash, la RAM et la latence sur la cible. Les 51 fenêtres de `s05` donnent un résultat de référence. Le choix du modèle peut s’appuyer sur la validation croisée, avec une session séparée pour le bilan final.
3. Les 51 fenêtres décrivent les performances sur `s05`, dans les conditions de cette collecte. Comme elles se recouvrent et viennent d’une seule session, elles ne représentent pas 51 essais indépendants. Il faut d’autres sessions, avec d’autres personnes, tables ou cartes, pour mesurer l’effet de ces changements.
4. Pour la première fenêtre de référence (`s05_stationary_t01`, `start=0`), `crest_factor` vaut 3,54686. La moyenne d’entraînement vaut environ 4,43068 et l’écart-type 2,05859.

   - Avec la moyenne apprise, `(3,54686 − 4,43068) / 2,05859 ≈ −0,429`.
   - Avec une moyenne supposée nulle, `3,54686 / 2,05859 ≈ 1,723`.

   L’erreur décale cette entrée d’environ +2,152 pour chaque fenêtre. Elle peut modifier les scores et parfois la classe prédite. Reprenez le calcul avec vos fichiers si vous avez utilisé vos propres captures.

</details>
