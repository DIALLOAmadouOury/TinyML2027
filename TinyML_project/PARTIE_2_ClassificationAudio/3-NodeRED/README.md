# Supervision Node-RED

Le tableau de bord permet de suivre les mots reconnus, les probabilités des classes et les temps de traitement du modèle en direct. L'inférence reste exécutée sur l'Arduino ; le PC reçoit et présente les décisions.

![Dashboard pendant un essai](../doc/figures/11_dashboard.png)

Le flow utilise les modules `node-red-node-serialport` (2.1.1) et `@flowfuse/node-red-dashboard` (1.41.0). La version de Node-RED utilisée lors des essais est 5.0.12 (Node.js 24.24.0 sous Windows).

## Installation et reproduction

1. Installer Node-RED et les deux modules via *Gérer la palette*.
2. Importer le [flow final `flows.json`](flows.json) depuis ce dépôt.
3. Configurer le nœud Serial In sur le port de la carte (COM4 lors des essais), 115200 bauds, 8 bits, sans parité, 1 bit d'arrêt, découpage sur le saut de ligne `\n`, sortie chaîne de caractères.
4. Fermer tout autre moniteur série et déployer. Le nœud JSON convertit les messages Arduino en objets ; le nœud de décision applique les seuils puis alimente le dashboard.
5. Ouvrir `http://127.0.0.1:1880/dashboard/audio`. L'affichage est optimisé pour une page large, dans un groupe de 12 colonnes.

![Flow de supervision](../doc/figures/10_flow_nodered.png)

Le nœud `Decision audio` applique les seuils de 90 % (capacité), 70 % (microcontrôleur et résistance) et 55 % (relais). Bruit et mot inconnu sont affichés séparément. Le dashboard conserve les prédictions pour consultation et export. L'export CSV contient les prédictions récentes, pas les enregistrements audio.

Pour démarrer Node-RED sous Windows avec fnm si nécessaire :

```powershell
fnm env --shell powershell | Out-String | Invoke-Expression
fnm use 24.24.0
node-red.cmd
```

Arrêter Node-RED avant un nouveau téléversement Arduino afin de libérer le port série.
