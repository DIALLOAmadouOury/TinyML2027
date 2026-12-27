# Partie 1 — Classification des vibrations

## Objectif et montage

Identifier quatre régimes de vibration à partir de l'accéléromètre d'une Arduino Nano 33 BLE Sense (LSM9DS1) et exécuter la classification directement sur la carte. Le moteur vibrant d'un Samsung Galaxy A06 sert de source mécanique. Un premier essai sur une table rigide a donné des signaux peu distincts ; le montage retenu (P02) place le téléphone et la carte sur un lit, à environ 3 cm, sans contact.

![Montage expérimental retenu](doc/figures/00_montage_experimental_p02.png)

| Régime | Commande du vibreur |
|---|---|
| Repos | Arrêt |
| Continu | Vibration sans pause |
| Intermittent lent | 1 s ON / 1 s OFF |
| Intermittent rapide | 200 ms ON / 200 ms OFF |

![Illustration des quatre régimes vibratoires](doc/figures/09_regimes_vibratoires.png)

## Acquisition et apprentissage

Le corpus P02 contient 12 acquisitions utiles de 10 s (trois par classe), à environ 117,5 Hz. Les fenêtres de 470 échantillons (4 s) se chevauchent à 50 %. Trois caractéristiques ont été retenues : RMS dynamique vectorielle, coefficient de variation de l'enveloppe RMS et facteur de crête. Elles décrivent respectivement l'amplitude, la modulation et les pics du signal.

![Comparaison des caractéristiques](doc/figures/10_caracteristiques_fenetres.png)

Le MLP 3–8–4 comporte 68 paramètres. Il a été choisi dans la continuité du TP03, même si la régression logistique obtient le même score sur ce corpus. La validation croisée sépare les acquisitions entières entre apprentissage et évaluation pour éviter les fuites entre fenêtres chevauchantes. Les modèles FP32 et INT8 classent correctement les 48 fenêtres hors pli (F1 macro = 1). Le modèle final INT8 par tenseur occupe 2 192 octets, contre 2 064 octets pour le FP32 ; les métadonnées expliquent le surcoût malgré la réduction des paramètres.

![Architecture du MLP 3–8–4](doc/figures/13_architecture_mlp.png)

![Comparaison des tailles et performances FP32/INT8](doc/figures/15_taille_performance_quantification.png)

## Déploiement et résultats

L'acquisition, l'extraction des caractéristiques et l'inférence TensorFlow Lite Micro s'exécutent sur Arduino. Le PC reçoit les résultats par liaison série. Après correction de la quantification et optimisation du calcul, le REPLAY confirme la concordance avec le PC sur les huit vecteurs de référence.

Le dernier essai réel du 27 décembre 2026 a donné les résultats suivants :

| Régime | Prédictions correctes |
|---|---:|
| Repos | 6/6 |
| Continu | 6/6 |
| Intermittent lent | 6/6 |
| Intermittent rapide | 6/6 |
| **Total** | **24/24** |

![Validation sur la carte](doc/evidence_live/20261227_020403/validation_live.png)

Aucune fenêtre invalide ou saturée ; une décision correcte mais incertaine. Le traitement complet prend au maximum 2,418 ms, avec une arène utilisée de 788 octets sur 8 192 alloués. Une première session avait donné 19/24 : les essais précédents restent disponibles. Les résultats valident le fonctionnement dans le montage P02, sans démontrer la généralisation à d'autres montages.

## Fichiers et détails

- [Acquisition et analyse des signaux](doc/etude_faisabilite.md)
- [Entraînement et comparaison des modèles](doc/analyse_entrainement_p02.md)
- [Quantification FP32/INT8](doc/choix_mlp_quantification.md)
- [Déploiement, protocole et mesures](doc/deploiement_vibrations.md)
- [Preuves des essais LIVE](doc/evidence_live/)
- [Firmware d'inférence](3-Inference_Arduino/vibration_inference/)
