# Acquisition audio sur Edge Impulse

## Protocole

![Panneau de collecte automatique de l'extension](../doc/figures/18_extension_collecte.png)


Le microphone PDM de l'Arduino Nano 33 BLE Sense acquiert des signaux à 16 kHz. Edge Impulse stocke les acquisitions et entraîne le modèle. Le guide [guide_acquisition.html](guide_acquisition.html) est une extension locale qui pilote la carte via l'API Studio, sans conserver de fichier audio sur disque ni de clé API.

1. Servir le dossier `1-EdgeImpulse` avec le serveur Python local (`python -m http.server 8080 --bind 127.0.0.1`). Ouvrir l'extension dans Studio (URL : `http://localhost:8080/guide_acquisition.html`, authentification postMessage, rôle Admin, accès limité au projet).
2. Connecter la carte depuis Data acquisition et garder cet onglet ouvert pour maintenir la connexion distante.
3. Sélectionner la classe et le jeu Training ou Testing dans l'unique sélecteur commun aux deux modes. Vérifier la classe affichée sur le bouton de lancement, puis lancer un lot de 10 s. Le guide affiche le label demandé et vérifie le label du fichier reçu avant tout découpage. Suivre les signaux visuels : prononcer une fois le mot pendant chaque créneau, conserver le silence pendant les pauses. Pour `unknown`, prononcer les mots différents proposés ; pour `noise`, ne pas parler. Le guide ouvre le WebSocket de Studio avant la demande puis attend l’événement exact `sampling-started-<id>` pour lancer les quatre créneaux. L'identifiant de la réponse API permet de filtrer les événements d'autres acquisitions. Les événements `sampling-reading`, `sampling-uploading` et `sampling-finished` signalent la lecture, l'envoi et la fin. Si le départ n'est pas confirmé, le guide n'affiche pas de signal de parole. Garder l'onglet visible.
4. Attendre la confirmation d'un nouvel identifiant de fichier dans Studio. Le délai affiché inclut l'acquisition et le transfert. Le lot complet n'est pas encore un ensemble de clips validés.
5. Écouter l'audio dans Studio ou via le lecteur de l'extension (mémoire du navigateur uniquement). Pour la parole, demander les propositions de découpage à l'API Studio `find-segments` et vérifier leurs limites. Cocher uniquement les segments complets et pertinents, confirmer puis appliquer `segment`. Le résultat est contrôlé à partir des nouveaux identifiants du dataset, de leur état actif et de leur durée. Si le brut de 10 s est conservé actif par Studio, le guide demande sa désactivation après confirmation explicite et vérification des nouveaux clips, sans le supprimer ; en cas de réponse ambiguë, ne pas répéter l'opération sans vérifier Studio.
6. Pour le bruit ambiant (`noise`), sélectionner quatre segments fixes proposés par le guide, sans détection de parole. À 1,5 s, les intervalles sont 0,65–2,15 s, 2,90–4,40 s, 5,15–6,65 s et 7,40–8,90 s. Écouter le brut et vérifier l’absence de parole avant de confirmer. Le guide peut reprendre un brut de bruit actif de 10 s déjà présent dans Studio (sélection du jeu, liste des bruts, identification et confirmation qu’il n’a jamais été découpé). Pour un résultat de mauvaise qualité ou un échec de découpage, traiter ou désactiver le lot brut manuellement avant de relancer. Le guide manuel reste replié par défaut et utilise les mêmes sélecteurs en secours.

La durée de clip initiale proposée est 1,5 s en raison des mots français longs, notamment microcontrôleur ; elle reste à confirmer sur les premiers découpages. Conserver une durée cohérente dans toutes les classes et définir la fenêtre du modèle en conséquence. Un seuil de détection de segments n'est pas une validation du contenu : conserver des mots complets et variés et éviter les clips tronqués ou mal étiquetés. Les bruts conservés sont désactivés pour la traçabilité et exclus des compteurs de clips. Le tableau compte uniquement les clips actifs à 16 kHz de durée proche de 1 000 ou 1 500 ms (±75 ms) ; l'écoute est indispensable. Ne commencer l'entraînement qu'une fois tous les bruts et labels temporaires exclus.

## Diagnostic du démarrage réel

L’ancien guide déclenchait les consignes à l’envoi de la demande, ce qui a conduit à une capture sans parole. Le diagnostic a mis en évidence une forte latence de démarrage. Le bouton **Lancer le test de synchronisation** ouvre une connexion au WebSocket de Studio via son jeton de projet, puis demande une acquisition temporaire de 10 s sous le label `test_sync`. Le journal horodate la commande, la réponse API, les événements reçus et la confirmation du nouveau fichier. Les clés et jetons sont exclus du journal. Le test demande de compter à voix haute pendant 30 s. Le format des événements a été confirmé lors d'un test réel. Le chronomètre du guide principal est désormais déclenché par le véritable événement de démarrage, et non par un délai fixe. Retirer le label temporaire avant l'entraînement.

![Module de diagnostic du démarrage](../doc/figures/19_extension_diagnostic.png)

### Mesure du test réel

| Événement | Temps depuis la demande (s) |
|---|---:|
| Réponse API : demande acceptée | 0,15 |
| Demande reçue | 0,27 |
| Démarrage de l'échantillonnage | 43,08 |
| Début de lecture du buffer | 53,19 |
| Début de l'envoi | 94,29 |
| Nouveau fichier sur Studio | 95,12 |
| Événement de fin | 95,19 |
| Fichier confirmé par le guide | 97,09 |

Le fichier de test (ID 3289884214) comporte 161 792 échantillons à 16 kHz, soit 10,112 s. La latence initiale de 43,08 s explique pourquoi l'ancien guide, limité à 15 s après la demande, pouvait être complètement désynchronisé. Une seule mesure ne suffit pas à caractériser la variabilité de la latence. La correction a d'abord été vérifiée sur une simulation reprenant cette chronologie, puis confirmée par l'utilisateur lors d'une acquisition réelle. Données de mesure : [chronologie CSV](../doc/evidence_sync/chronologie_test_sync.csv).

## Validation du pilote

Le premier essai réel a créé le fichier `pilot_resistance.7arudrp3` (ID 3289883589) sur Edge Impulse. Le contenu a été contrôlé par écoute dans Studio et le délai total annoncé est d'environ 100 s. Ce label temporaire est à retirer du dataset final ou à relabelliser et découper s'il est exploitable. Un essai réel ultérieur a produit quatre clips annoncés valides ; le fichier source non découpé reste présent. La politique retenue est de conserver ce fichier désactivé. L'automatisation de cette désactivation doit encore être confirmée sur Studio.

## Dimensionnement initial

Quatre classes cibles : `resistance`, `relais`, `capacite`, `microcontroleur` ; deux classes de rejet : `noise`, `unknown`. Objectif pilote ajustable : au moins 12 clips d'apprentissage et 8 clips de test par classe, puis enrichissement si les résultats le nécessitent. Réserver les acquisitions entières à un seul jeu avant découpage, varier les conditions de prise de son et conserver les résultats de validation séparément.

Projet Edge Impulse : https://studio.edgeimpulse.com/studio/1201334 (accès privé pendant la réalisation).

La suite présente la configuration et les résultats relevés après les acquisitions et les essais.


## Dataset retenu

La capture Studio présente 3 min 12 s de données : 80 fenêtres d'apprentissage (2 min) et 48 de test (1 min 12 s). La durée des fenêtres est fixée à 1,5 s. Les six classes sont conservées. Le jeu de test indépendant est évalué séparément de la validation interne.

![Dataset Edge Impulse](../doc/figures/01_dataset.png)

## Création de l'impulsion

Dans *Create impulse*, sélectionner Audio (mono), une fréquence de 16 kHz, une fenêtre et un décalage d'entraînement de 1 500 ms, le traitement MFCC puis le bloc de classification à six classes. Le zero-padding est activé dans la capture.

![Configuration de l'impulsion](../doc/figures/02_impulse.png)

### Paramètres MFCC

| Paramètre | Valeur relevée |
|---|---:|
| Coefficients | 13 |
| Longueur de trame | 0,02 s |
| Pas de trame | 0,02 s |
| Filtres Mel | 32 |
| FFT | 512 |
| Fenêtre de normalisation | 101 |
| Fréquence basse | 0 Hz |
| Fréquence haute | Par défaut, non renseignée dans la capture |
| Coefficient de préemphase | 0,98 |

La sortie du bloc comporte 975 caractéristiques (75 trames × 13 coefficients). Générer les caractéristiques pour afficher l'explorateur de données.

![Paramètres MFCC](../doc/figures/03_mfcc.png)

## Essais d'entraînement : V1, V2, V3

L'expérimentation a porté sur le nombre d'époques, le taux d'apprentissage, la taille du lot et l'augmentation audio. Les réglages initiaux relevés pendant les essais étaient 100 cycles, un taux de 0,005 et un lot de 32. Une autre configuration documentée utilise 50 cycles, un taux de 0,001, un lot de 8, 20 % de validation, CPU et profil int8. L'architecture observée comportait deux blocs de convolution 1D (8 puis 16 filtres de noyau 3), dropout 0,25, aplatissement et sortie à six classes. Ces réglages documentent les essais, sans permettre de certifier la combinaison exacte conservée pour chaque version.

![Réglages d'entraînement relevés](../doc/figures/16_reglages_entrainement.png)

L'augmentation audio a également été testée : ajout de bruit, masquage de bandes temporelles et fréquentielles. Une capture prise entre les essais V2 et V3 indique le niveau Low pour les trois options et aucun warping temporel.

![Essai d'augmentation audio](../doc/figures/17_augmentation_audio.png)

| Version int8 | Exactitude validation | Perte | ROC-AUC | F1 pondéré |
|---|---:|---:|---:|---:|
| V1 | 50,0 % | 0,85 | 0,95 | 0,43 |
| V2 | 75,0 % | 0,67 | 0,97 | 0,70 |
| V3 | 87,5 % | 0,38 | 1,00 | 0,85 |

V3 est retenue pour le déploiement. Les hyperparamètres exacts sauvegardés pour cette version doivent être vérifiés dans le projet Studio : les captures disponibles ne permettent pas d'attribuer avec certitude chaque réglage à une version. Les résultats ne prouvent pas à eux seuls l'effet isolé d'un hyperparamètre.

Tester V3 sur le jeu indépendant via *Model testing*. L'exactitude observée est de 66,67 %. Voir la [documentation technique](../doc/documentation.md) pour les matrices et l'analyse.

## Export

Dans *Deployment*, sélectionner Arduino Library, modèle quantifié int8 et compilateur EON. Télécharger l'archive de bibliothèque générée (version utilisée : 1.0.1) puis l'installer dans l'environnement Arduino du projet.
