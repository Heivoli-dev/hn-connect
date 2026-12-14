HN Connect 0.1.1 — Heivoli Network

Correction de la connexion refusée sur Wii : le serveur utilise désormais un tampon d'adresse et une longueur valides, obligatoires avec net_accept de libogc. La version 0.1.0 passait des pointeurs NULL, acceptés sur PC mais refusés par la bibliothèque Wii, ce qui fermait immédiatement le serveur.

L'écran distingue maintenant la configuration réseau du démarrage du serveur et affiche l'étape et le code d'erreur en cas d'échec (Socket, Bind, Listen, Accept).

Des tests de non-régression exécutent les transferts contre un serveur simulant le contrat plus strict de net_accept sur Wii.

Pour corriger une Wii restée en version 0.1.0, remplacer manuellement sd:/apps/hn-connect/boot.dol depuis le paquet Wii 0.1.1 : l'ancienne version ne peut pas recevoir de mise à jour tant que son serveur ne fonctionne pas.

Windows et Wii restent prioritaires ; macOS est reporté. Le protocole local reste non chiffré et la version doit être vérifiée sur console réelle.
