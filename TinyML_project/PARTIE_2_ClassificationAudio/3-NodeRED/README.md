# Supervision Node-RED

Le flow utilise les modules `node-red-node-serialport` (2.1.1) et `@flowfuse/node-red-dashboard` (1.41.0). La version de Node-RED utilisée lors des essais est 5.0.12 (Node.js 24.24.0 sous Windows).

## Installation et reproduction

1. Installer Node-RED et les deux modules via *Gérer la palette*.
2. Importer le flow final (`flows.json`, enregistré dans la version locale du projet, à synchroniser avec le dépôt).
3. Configurer le nœud Serial In sur le port de la carte (COM4 lors des essais), 115200 bauds, 8 bits, sans parité, 1 bit d'arrêt, découpage sur le saut de ligne `\n`, sortie chaîne de caractères.
4. Fermer tout autre moniteur série et déployer. Le nœud JSON convertit les messages Arduino en objets ; le nœud de décision applique les seuils puis alimente le dashboard.
5. Ouvrir `http://127.0.0.1:1880/dashboard/audio`. L'affichage est optimisé pour une page large ; le widget occupe 12 colonnes et 14 unités de hauteur.

![Flow de supervision](../doc/figures/10_flow_nodered.png)

![Dashboard pendant un essai](../doc/figures/11_dashboard.png)

Le modèle ne tourne pas sur le PC : son exécution est embarquée sur l'Arduino. Le tableau de bord sert à afficher les informations et à filtrer les décisions. L'export CSV contient les prédictions récentes, pas les enregistrements audio.

Pour démarrer Node-RED sous Windows avec fnm si nécessaire :

```powershell
fnm env --shell powershell | Out-String | Invoke-Expression
fnm use 24.24.0
node-red.cmd
```

Arrêter Node-RED avant un nouveau téléversement Arduino afin de libérer le port série.
