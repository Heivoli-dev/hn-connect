HN Connect 0.2.1 — Heivoli Network

Première version macOS publiée :

- Applications natives pour Mac Apple Silicon (arm64, M1 ou plus récent) et Mac Intel (x64), sans installation de Python, sur macOS 13 ou plus récent. La version Mac utilise Qt 6.10.2 pour la compatibilité avec macOS 26.
- Transparence et flou d’arrière-plan natifs macOS avec NSVisualEffectView.
- Explorateur SD/USB, glisser-déposer, envoi et récupération de fichiers, gestion des dossiers, progression et vitesse des transferts.
- Mises à jour depuis les Releases GitHub, avec vérification SHA-256 et conservation de l’ancienne application.
- Tests du flou natif et des transferts exécutés sur les deux architectures macOS avant publication. Contrôle de la signature ad hoc des applications.

Validation graphique automatisée : macOS 15 sur Apple Silicon et Intel. Le lancement, le rendu et le flou natif ont aussi été vérifiés localement sur un Mac Apple Silicon sous macOS 26. Le rendu natif sous macOS 26 sur Intel reste à confirmer.

Installation macOS : télécharger le ZIP correspondant à son processeur, l’extraire puis déplacer HN Connect.app dans ~/Applications ou un autre dossier accessible en écriture. L’application n’est pas signée avec un certificat Developer ID ni notarisée Apple ; macOS peut demander une autorisation d’ouverture dans Réglages Système > Confidentialité et sécurité.

Les paquets Windows, Linux et Wii sont également fournis en 0.2.1. La Wii conserve la main blanche avec contour bleu et repère 1, le texte lissé, le pointeur IR et le mode 1 + inclinaison de la 0.2.0. La validation des gestes sur une vraie Wii reste à effectuer.
