# Acquisition audio sur Edge Impulse

## Protocole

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

Les paramètres MFCC, la fenêtre et l'évaluation seront documentés après l'acquisition et les essais.
