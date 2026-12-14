# Sécurité et limites de confiance

HN Connect est prévu pour un réseau local de confiance. **HNCP/1 n'est pas chiffré** : un autre appareil du réseau susceptible d'observer le trafic peut lire le code et les fichiers. Ne pas exposer le port sur Internet ; il n'existe pas de configuration de redirection automatique.

Le code de six chiffres change toutes les cinq minutes. Trois erreurs ferment la connexion ; chaque erreur impose un délai d'une seconde. Une session déjà authentifiée reste valide. La génération Wii utilise une graine temporelle matérielle et un mélange entier : ce mécanisme d'association locale n'est pas un secret cryptographique ni une protection contre un attaquant actif du réseau. Le serveur peut être monopolisé par un seul client ; un délai d'inactivité de 60 secondes limite ce cas.

Les seules racines du protocole sont `sd:/` et `usb:/`. Aucun chemin NAND, fonction d'écriture NAND, endpoint d'exécution arbitraire ou installation de WAD n'est présent. L'utilisateur garde la responsabilité des fichiers SD/USB supprimés ; les dossiers non vides ne sont pas supprimés récursivement.

Les mises à jour proviennent du dépôt public `Heivoli-dev/hn-connect` par HTTPS avec validation normale des certificats. Le client exige le SHA-256 de l'asset fourni par l'API GitHub, vérifie la taille et le hash, puis la Wii recalcule le hash du DOL. Les archives PC refusent les chemins absolus, la traversée, les liens symboliques et les dépassements des limites. Le dépôt et le compte GitHub de l'éditeur constituent l'ancre de confiance : le SHA-256 n'est pas une signature éditeur indépendante et ne protège pas contre une compromission du compte de publication.

Les binaires sont actuellement non signés par certificat Windows et non notarisés Apple. La signature ad hoc macOS assure l'intégrité technique du bundle sans attester l'identité de l'éditeur. Aucune clé privée ni jeton de publication n'est embarqué dans les applications.

Les mises à jour sont automatiques si l'option correspondante est activée. La version Wii ne remplace jamais la NAND et conserve une sauvegarde jusqu'à validation au prochain lancement. Voir `docs/PROTOCOL.md` pour les limites de récupération après coupure de courant.
