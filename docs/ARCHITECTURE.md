# Architecture

```text
assets/logo.png                   Logo original fourni
pc/hnconnect/
  app.py                          Fenêtre Qt, explorateur, file de tâches
  glass.py                        Flou natif macOS/Windows
  client.py                       Client HNCP/1, fichiers en streaming
  updates.py                      GitHub Releases, SHA-256, extraction et installation
  launcher.py                     Entrée GUI ou processus auxiliaire de mise à jour
wii/source/
  main.c                          Initialisation vidéo/FAT/réseau, Wiimote et restauration
  ui.c                            Vidéo Wii et conversion RGB565 vers YCbCr par table
  renderer.c                      Rendu portable, polices lissées et panneaux vitrés
  controls.c                      Navigation IR, inclinaison, croix et confirmations
  server.c                        Serveur HNCP/1 et installation DOL bornée
  sha256.c                        SHA-256 streaming sans allocation du fichier entier
  version.h                       Version embarquée
wii/meta.xml                      Métadonnées Homebrew Channel
wii/data/icon.png                 Icône Homebrew Channel
 tools/                           Compilation des ressources, paquets et simulation
 tests/                           Tests du serveur réel et du système de mise à jour
.github/workflows/build.yml       CI multi-plateforme et publication GitHub Releases
```

Le PC possède un thread Qt dédié aux opérations réseau. Une seule opération est exécutée à la fois et l'UI reste disponible. Les données de transfert sont lues en blocs de 32 Kio ; le serveur n'alloue jamais la taille complète d'un fichier. Le listing est limité à 2 Mio. Une connexion PC est active à la fois.

Sur Wii, le thread principal dessine et lit la Wiimote ; le thread réseau configure l'interface, accepte les connexions et sert les fichiers. Le décor et les glyphes Nunito sont générés au build à leurs tailles natives, avec couvertures anticrénelées. Le moteur de rendu C et la logique de navigation sont également exécutables sur PC pour les tests et les aperçus. Une table précalculée convertit les pixels vers le framebuffer Wii ; elle évite de recalculer la conversion colorimétrique à chaque image. L'effet vitré Wii est un rendu artistique, sans flou du bureau : il n'existe pas de bureau derrière un homebrew plein écran.

GitHub ne transporte jamais les fichiers de l'utilisateur. Il héberge uniquement le code et les versions du logiciel. Si la vérification Internet échoue, l'erreur est affichée sans empêcher une connexion locale.

L'installateur PC est un programme auxiliaire extrait de l'exécutable one-file de l'application. Le remplacement a lieu après la fin du processus principal et depuis un staging sur le même volume que la cible. Une sauvegarde de la version précédente reste disponible.

La mise à jour Wii est installée uniquement dans `sd:/apps/hn-connect/`. La NAND n'est ni montée ni exposée par le protocole. Les transferts ordinaires ne peuvent pas modifier directement ce dossier.
