# Projet final — Deux applications TinyML sur Arduino

Le projet prolonge les TP en confrontant la classification embarquée à deux types de signaux : les vibrations mécaniques et la parole. Dans les deux cas, l'Arduino réalise la prédiction ; l'ordinateur sert à préparer le modèle, à suivre les essais et à afficher les résultats.

## 1. Reconnaissance de régimes vibratoires

Un smartphone sert de source de vibrations. L'accéléromètre de l'Arduino mesure les vibrations transmises par le support, afin de distinguer le repos, le régime continu et deux régimes intermittents.

![Signaux de vibration mesurés lors des douze essais](PARTIE_1_ClassificationVibrations/doc/figures/03_enveloppes_rms.png)

Le dernier essai en direct donne 24 décisions correctes sur 24, après un premier essai à 19/24. Le traitement complet prend au maximum 2,418 ms selon les mesures LIVE. Ces résultats concernent le montage expérimental retenu.

[Montage, acquisitions, modèles et validation matérielle](PARTIE_1_ClassificationVibrations/)

## 2. Reconnaissance audio

Le microphone intégré reconnaît quatre mots-clés : capacité, microcontrôleur, relais et résistance. Une extension développée pour Edge Impulse facilite la collecte des exemples ; les prédictions du modèle quantifié sont ensuite affichées dans Node-RED.

![Tableau de bord de reconnaissance en continu](PARTIE_2_ClassificationAudio/doc/figures/11_dashboard.png)

Trois versions du modèle ont été comparées. La version retenue atteint 87,5 % en validation et 66,67 % sur 48 clips de test. L'analyse des confusions et les essais sur la carte mettent en évidence les difficultés de la reconnaissance en conditions réelles.

[Acquisition audio, entraînement, déploiement et supervision](PARTIE_2_ClassificationAudio/)

## Comparaison des applications

| | Vibrations | Audio |
|---|---|---|
| Capteur | Accéléromètre LSM9DS1 | Microphone PDM |
| Prétraitement | Caractéristiques temporelles | MFCC |
| Modèle | MLP INT8 | Réseau convolutif INT8 |
| Fenêtre | Environ 4 s | 1,5 s |
| Actualisation nominale | Environ 2 s | 500 ms |

Les deux applications montrent le compromis entre durée d'observation, capacité de reconnaissance et contraintes de calcul. Elles restent des prototypes évalués dans les conditions décrites dans leurs rapports.

[Vidéo de démonstration — classification audio](PARTIE_2_ClassificationAudio/doc/demo_classification_audio.mp4)

