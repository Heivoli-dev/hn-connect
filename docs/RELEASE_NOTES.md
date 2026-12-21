HN Connect 0.2.2 — Heivoli Network

Correction de la fenêtre vide sous macOS : le panneau de flou natif était ajouté comme enfant de la vue Qt et pouvait masquer tous les contrôles. Il est maintenant placé dans une vue sœur, derrière le contenu Qt. La transparence et le flou natif sont conservés, avec des coins arrondis.

Le contrôle de l’application Mac compilée vérifie désormais l’ordre des vues natives : le panneau de flou doit être derrière l’interface et ne doit pas recouvrir son contenu. Le rendu réel a aussi été vérifié visuellement sur un Mac Apple Silicon sous macOS 26, avec les boutons et l’explorateur visibles.

Les tests utilisent leurs propres fichiers de préférences, sans modifier l’adresse de connexion ou les options enregistrées par l’utilisateur.

Télécharger le ZIP correspondant à son Mac, quitter l’ancienne version puis la remplacer par HN Connect.app extraite du nouveau ZIP. macOS 13 minimum ; l’application reste signée ad hoc et non notarisée par Apple. Les paquets Windows, Linux et Wii portent la même version pour le mécanisme de mise à jour commun.
