# Acquisition audio sur Edge Impulse

## Guide de collecte

Le fichier [guide_acquisition.html](guide_acquisition.html) est un assistant visuel intégré à Studio. Il n'enregistre aucun son et ne contrôle pas le port série : Edge Impulse acquiert et stocke les données du microphone PDM. Le guide affiche quatre créneaux de parole dans une acquisition de 10 s et permet de tenir un suivi déclaratif des clips acceptés.

1. Servir le dossier `1-EdgeImpulse` avec le serveur Python local (`python -m http.server 8080 --bind 127.0.0.1`) et ouvrir l’extension **Acquisition guidée TinyML** dans Studio. Configurer l’URL `http://localhost:8080/guide_acquisition.html`, l’échange de clé via postMessage et le rôle Read-only.
2. Connecter l'Arduino à Edge Impulse, choisir le jeu **Training** ou **Testing**, le capteur **Built-in microphone**, 16 kHz, 10 000 ms, et le label indiqué dans le guide.
3. Mettre les deux fenêtres côte à côte. Déclencher l'acquisition dans Edge Impulse et démarrer le guide lorsque l'enregistrement commence.
4. Suivre les consignes visuelles. Aucun bip n'est utilisé pour ne pas polluer les données. Pour `noise`, ne pas parler ; pour `unknown`, prononcer les mots proposés, différents des quatre cibles.
5. Contrôler et écouter l'enregistrement ; découper les mots complets avec **Split sample** et saisir dans le guide le nombre réellement conservé. Pour le bruit, découper des segments représentatifs sans parole cible.

Le guide est synchronisé manuellement : contrôler les marges et le découpage à partir de la forme d'onde réelle. Il ne valide pas automatiquement la qualité des données. Le tableau Studio interroge le dataset via son API en lecture seule et affiche le nombre de fichiers par label et par jeu, sans télécharger l’audio. Le statut de l’appareil indique si Studio le signale connecté en acquisition distante ; il ne constitue pas un test de prise de son. Les compteurs de clips contrôlés restent déclaratifs et distincts. Le CSV affiché est facultatif. Le corpus audio reste sur Edge Impulse.

## Test pilote automatique

Avec une extension configurée avec le rôle Admin, et après connexion distante de la carte, le bouton **Lancer une acquisition réelle** envoie une demande de capture à l’API officielle de Studio (`start-sampling`). L’essai utilise le microphone à 16 kHz, une durée de 10 s et le label temporaire `pilot_resistance` dans le jeu d’apprentissage. Pendant le repère visuel de 15 s, prononcer le mot résistance à intervalles réguliers. Le guide vérifie l’apparition d’un nouvel identifiant de fichier dans Studio ; il ne valide pas le contenu audio. Écouter l’essai, vérifier sa durée et retirer le fichier temporaire avant l’entraînement (ou le relabelliser et le découper si le contenu convient). Ne pas lancer deux acquisitions simultanément. En cas d’échec ou de délai dépassé, vérifier le dataset dans Studio avant de réessayer.

## Limites de l’intégration

L’extension ne peut pas accéder directement au port USB/série ni au microphone dans l’iframe de Studio. La connexion à la carte reste gérée par Edge Impulse. Le déclenchement automatique est limité au test pilote ; la synchronisation précise des créneaux de parole avec le démarrage physique n’est pas encore validée. Les séries de collecte restent manuelles tant que le pilote n’est pas écouté et vérifié. La clé transmise par Studio demeure en mémoire seulement et n’est jamais enregistrée dans le dépôt.

## Dimensionnement initial

Quatre classes cibles : `resistance`, `relais`, `capacite`, `microcontroleur` ; deux classes de rejet : `noise`, `unknown`. Objectif initial ajustable : 40 clips d'apprentissage et 10 clips de test par classe. Réserver les acquisitions entières à un seul jeu avant découpage, varier les conditions de prise de son et conserver les résultats de validation séparément.

Projet Edge Impulse : https://studio.edgeimpulse.com/studio/1201334 (accès privé pendant la réalisation).

La durée de fenêtre du modèle, les paramètres MFCC et l'évaluation seront documentés après l'acquisition et les essais.
