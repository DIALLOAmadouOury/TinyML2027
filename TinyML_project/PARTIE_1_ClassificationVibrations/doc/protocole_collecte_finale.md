# Protocole de collecte définitive — Classification des vibrations

> **Statut — protocole proposé, non réalisé.** La stratégie retenue est d'exploiter exclusivement les douze acquisitions P02 existantes, sans lancer cette campagne de 72 acquisitions. Voir [l'analyse d'entraînement exploratoire](analyse_entrainement_p02.md). Le protocole ci-dessous reste une proposition d'amélioration future.

## Objectif

Constituer un dataset indépendant de l'étude pilote P02 pour entraîner puis évaluer un classifieur de quatre régimes vibratoires. Les acquisitions pilotes restent dans `2-Training/dataset/pilot/` ; elles ont servi à choisir le montage et les caractéristiques candidates.

## Montage et consignes

Le smartphone Samsung et la carte Arduino Nano 33 BLE Sense originale (LSM9DS1) reposent sur le lit, à environ 3 cm l'un de l'autre, sans contact direct. Le montage P02 est décrit dans [l'étude de faisabilité](etude_faisabilite.md). Le capteur reste immobile pendant chaque acquisition. Replacer les deux appareils entre les sessions, en conservant la configuration nominale ; noter toute variation importante de position, d'orientation du câble ou du support.

| Classe | Activation | Pause |
|---|---:|---:|
| repos | arrêt | — |
| continu | continue | 0 |
| intermittent_lent | 1 s | 1 s |
| intermittent_rapide | 0,2 s | 0,2 s |

Les consignes temporelles ne sont pas des mesures directes du moteur.

## Dimensionnement prévu

Six sessions de douze enregistrements (quatre classes, trois répétitions chacune), soit 72 enregistrements utiles de 20 s. Chaque acquisition comporte deux marges de 2 s, soit 24 s de données brutes. Le décompte de préparation est de 3 s. Cela représente 24 minutes de données utiles et environ 169 000 échantillons à la cadence moyenne du pilote (117,545 Hz). Ces quantités sont des objectifs prévisionnels, non des résultats mesurés.

| Session | Affectation fixée avant la collecte | Enregistrements prévus |
|---|---|---:|
| s01 | Entraînement | 12 |
| s02 | Entraînement | 12 |
| s03 | Entraînement | 12 |
| s04 | Validation | 12 |
| s05 | Test | 12 |
| s06 | Test | 12 |

À chaque répétition, alterner les quatre classes (par exemple repos, continu, intermittent lent, intermittent rapide), puis effectuer les répétitions suivantes. Les essais rejetés sont conservés séparément et recommencés avec le même numéro ; un essai déjà accepté dans une session ne peut pas être enregistré deux fois par le script.

La séparation s'effectue par session **avant le fenêtrage**. Le jeu de validation sert à choisir les caractéristiques, modèles et hyperparamètres ; les sessions de test sont réservées à l'évaluation finale. Les fenêtres d'un même enregistrement ne doivent pas apparaître dans plusieurs jeux. Les sessions restent réalisées sur un même montage et avec un même appareil : ce protocole n'évalue pas la généralisation à d'autres smartphones ou supports.

## Acquisition

Le script [collecte.py](../1-DataGeneration_Arduino/collecte.py) utilise le firmware d'acquisition déjà validé lors du pilote et le port COM4. L'option `--session` crée un dossier de collecte définitive dans `2-Training/dataset/final/<session>/` (fichiers utiles, bruts, rejets et aperçus séparés). Sans cette option, le mode pilote d'origine reste disponible. La durée utile par défaut d'une session définitive est 20 s.

Depuis l'environnement Python fonctionnel des TP sur le poste Windows :

```bash
cd ~/TinyML2027
COLLECTE="$HOME/TinyML2027_Final/TinyML_project/PARTIE_1_ClassificationVibrations/1-DataGeneration_Arduino/collecte.py"
uv run python "$COLLECTE" --session s01 --classe repos --position p02 --essai 1
```

Le contrôle qualité et la validation manuelle appliqués au pilote sont conservés. Une session est complète lorsque trois essais par classe sont acceptés. La première acquisition définitive permettra de confirmer la compatibilité avec la carte réelle.

## Limites et suivi

Le volume choisi représente un compromis entre qualité de la collecte et temps de manipulation. La diversité des sessions est plus importante qu'une augmentation artificielle du nombre de fenêtres par chevauchement. Le nombre d'enregistrements acceptés, la fréquence d'échantillonnage, les conditions matérielles et les éventuels rejets seront analysés à la fin de la campagne ; aucune performance de classification n'est revendiquée à ce stade.
