# HNCP/1

TCP, port par défaut 35021, une commande ASCII terminée par LF. Les chemins et noms UTF-8 sont encodés en hexadécimal minuscule. Taille maximale de chemin : 2047 octets. Maximum d'une ligne : 6143 octets.

Réponse : `OK N\n` suivi d'exactement N octets, ou `ERR texte\n`. Le client doit consommer tout le corps avant la prochaine commande. Une erreur de flux coupe la connexion.

| Commande | Effet |
| --- | --- |
| `AUTH 123456` | Authentifie la connexion avec le code courant |
| `INFO` | Retourne `HNCONNECT 1 X.Y.Z` |
| `LIST chemin_hex` | Liste les éléments : `D/F\ttaille\tmtime_unix\tnom_hex\n` |
| `GET chemin_hex` | Envoie le fichier après l'en-tête `OK taille` |
| `PUT chemin_hex taille` | Accord `OK 0`, réception des octets, puis confirmation `OK 0` |
| `MKDIR chemin_hex` | Crée un dossier |
| `DELETE chemin_hex` | Supprime un fichier ou un dossier vide |
| `RENAME ancien_hex nouveau_hex` | Renomme sans écraser une destination existante |
| `INSTALL taille sha256_hex` | Reçoit un DOL comme PUT, vérifie et installe à la cible SD fixe |

Le chemin virtuel `/` liste `sd` et `usb`. Seuls `/sd` et `/usb` et leurs descendants sont autorisés. Les chemins avec traversée, deux-points, antislash ou caractères de contrôle sont refusés ; les liens symboliques du simulateur sont également refusés. La mutation des racines et du dossier de l'application est refusée.

Les fichiers ordinaires sont limités à 4 Gio moins un octet (FAT32). Les mises à jour DOL sont limitées à 16 Mio. Les écritures ordinaires utilisent un fichier `.hn-part` exclusif puis un renommage après réception complète. Une interruption réseau le supprime ; une coupure d'alimentation peut laisser ce fichier, à supprimer manuellement avant un nouvel envoi.

INSTALL utilise `boot.dol.next`, vérifie SHA-256 et les bornes des sections DOL et son point d'entrée, puis renomme l'ancien fichier en `.bak`. Si le second renommage échoue, le serveur tente de restaurer le précédent. Une coupure d'alimentation entre les deux renommages peut exiger une restauration manuelle de `.bak` depuis un PC/lecteur SD : FAT32 ne fournit pas de transaction sur plusieurs fichiers.
