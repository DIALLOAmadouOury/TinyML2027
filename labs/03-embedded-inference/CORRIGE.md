# TP03 — Corrigé

## Exercices du notebook

| Étape | Réponse |
|---|---|
| A1 | Le fichier modèle est en Flash. Les activations de travail occupent de la SRAM, généralement dans l’arena de l’interpréteur. |
| A2 | 0,0093/0,0187 vaut environ 0,497. Le code −57 redonne 0. Le code brut était déjà dans l’intervalle INT8. |
| A3 | Il y a 2,55 unités sur 255 intervalles, donc l’échelle vaut 0,01. Le premier code représente −0,5 avec un point zéro de −78. |
| A4 | Le convertisseur doit produire un schéma, des tenseurs et des opérateurs que la bibliothèque installée sait exécuter. |
| A5 | 32 + 24 = 56 MAC pour les produits et leur accumulation, avec 8 + 3 = 11 biais et donc 67 paramètres. |
| B1 | Le terme avant ReLU vaut 0,625 − 0,75 = −0,125. La sortie vaut 0. |
| B2 | Le biais de −0,75 devient −12. L’accumulateur vaut −2, soit −1 cran de sortie. Le code intermédiaire 4 est relevé à 5 par ReLU et redonne 0. |
| B3 | Comparez d’abord la couche cachée si ses codes ou ses accumulateurs sont observables dans les deux moteurs. Un écart peut se propager aux logits puis aux scores. |
| C1 | 51 − 49 = 2 fenêtres, les mêmes puisque l’accord est de 100 %. |
| C2 | 2 040 − 268 = 1 772 octets au-delà du budget brut des paramètres FP32. Ce résidu recouvre plusieurs contributions du format. |
| C3 | L’arrondi peut produire directement un code extrême valide. Pour compter les écrêtages, comparez le code avant et après bornage. |
| C4 | Exclure s05 garde le test indépendant de toute comparaison exploratoire entre architectures. |
| D1 | Oui. Le test vérifie l’accord avec la prédiction de référence LiteRT, même si celle-ci diffère de l’étiquette. |
| D2 | L’empreinte porte sur les octets du modèle. Les paramètres de prétraitement et le comportement du micrologiciel doivent être validés par le rejeu. |
| D3 | Une erreur relative est mal définie lorsque la référence est nulle. Le contrat établit une branche dédiée pour une RMS sous 10⁻⁶ g. |
| E1 | `snapshot_window` rejette une fenêtre si les instants ne croissent pas ou si une lacune dépasse 1,5 fois la médiane des intervalles. |
| E2 | L’allocation échoue si le besoin de 788 octets reste identique. Le firmware signale `ERREUR init=AllocateTensors`. |
| E3 | Vérifiez `NANO_REV2` et revenez au build `REV=original` utilisant Arduino_LSM9DS1. |
| E4 | Vérifiez l’en-tête du bon port, le SHA-256 du manifeste et l’ordre de génération, compilation puis téléversement. |
| F1 | Le recouvrement est (256 − 64)/256 = 75 %. Le pas donne 64/116,2 ≈ 0,55 s. |
| F2 | La réponse dépend de l’essai. Conservez la classe et le score observés. La sortie classe toujours le geste parmi les trois classes, que le geste soit connu ou inconnu. |
| F3 | 130 µs sur 1,1 s représentent environ 0,012 %. |
| G | Conservez modèle, prétraitement, classes, en-têtes et manifeste avec journaux de compilation, rejeu et direct. Le SHA-256 permet de relier le modèle au rejeu. |

## Six questions de synthèse

1. Pourquoi calibrer avec l’entraînement ? Quand une entrée est-elle écrêtée ?
2. Pourquoi comparer les codes d’entrée et de sortie si la classe prédite est identique ?
3. Pour un geste absent de l’entraînement, que montre le meilleur score et que révèle le seuil ?
4. Que se passe-t-il avec une arena de 512 octets si le modèle de référence en utilise 788 ?
5. Pourquoi le 4–8–3 mesuré occupe-t-il plus d’octets en INT8, alors que le 4–64–3 en occupe moins ?
6. Pourquoi écarter la session de test dans l’étude des sept réseaux ?

<details>
<summary>Afficher les réponses</summary>

1. La calibration ajuste les plages du modèle et doit rester indépendante du test. L’écrêtage intervient si le code arrondi sort de [−128, 127].
2. Un prétraitement incorrect peut modifier les codes sans changer le meilleur score. Le premier écart localise le contrôle à effectuer.
3. Le score indique la sortie softmax associée à la classe gagnante. L’indicateur apparaît sous 0,6. Un geste inconnu peut obtenir un score élevé.
4. Si les besoins restent ceux de la référence, l’allocation échoue et le firmware affiche `ERREUR init=AllocateTensors`.
5. L’économie sur les poids du petit réseau est trop faible pour compenser les autres contributions du format. Le plus grand réseau économise davantage sur ses poids. Dans l’essai de référence, son fichier INT8 est environ 27 % plus petit.
6. La validation croisée suffit pour explorer les effets de la quantification. Le test reste réservé à l’évaluation indépendante du 4–8–3 retenu au TP02.

</details>
