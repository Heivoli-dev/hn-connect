HN Connect 0.1.2 — Heivoli Network

Correction de l'explorateur Wii : les racines SD/USB sont maintenant résolues en chemins absolus (`sd:/` et `usb:/`). Les chemins nus (`sd:` et `usb:`) pouvaient être interprétés relativement au dossier courant par libfat, ce qui produisait une liste vide ou incorrecte. Un test reproduit ce comportement propre à la console.

Le client PC vérifie la connexion toutes les 15 secondes lorsqu'il est inactif. Cela entretient la session et permet de retirer l'indication de connexion si la Wii ferme le serveur. Cette vérification utilise le protocole existant et ne touche aucun fichier.

L'interface distingue maintenant le stockage non chargé, le nombre d'éléments affichés et un dossier vide. Les dates invalides ne bloquent plus l'affichage. Des tests graphiques couvrent le listing immédiatement après connexion et la détection d'une console arrêtée.

Installer la version Wii dans sd:/apps/hn-connect/. Si la connexion 0.1.1 est utilisable, le client PC peut transmettre le nouveau DOL ; sinon remplacer boot.dol sur la SD depuis le ZIP Wii.

La refonte de la police Wii et le contrôle avec les mouvements de la Wiimote restent prévus pour la prochaine mise à jour d'interface. macOS reste reporté. Le fonctionnement matériel doit être confirmé sur console réelle.
