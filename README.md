<p align="center"><img src="assets/logo.png" width="120" alt="Logo HN Connect"></p>

# HN Connect

**Heivoli Network** — transferts de fichiers entre un PC et une Nintendo Wii, sur le réseau local. Aucun abonnement ni serveur de transfert externe. GitHub sert uniquement à publier et télécharger les mises à jour facultatives.

## Applications

- **Wii** : homebrew C avec devkitPPC/libogc/libfat, interface vitrée blanche et bleue, police Nunito lissée, pointeur IR et navigation par inclinaison de la Wiimote, IP/port, code de six chiffres renouvelé toutes les cinq minutes, carte SD et USB FAT, aucun accès NAND.
- **PC** : Python 3.11+ / PySide6, Windows/macOS/Linux, explorateur SD/USB, envoi/récupération de fichiers, glisser-déposer de fichiers, création/renommage/suppression de dossiers vides, progression et débit, annulation.
- **Verre** : alpha réel Qt, NSVisualEffectView sur macOS et Acrylic Windows. Sous Linux, la transparence et le flou dépendent du compositeur. Aucun faux flou obtenu par capture du bureau.

Les dossiers se parcourent par double-clic. La sélection multiple est disponible. La copie récursive de dossiers, la reprise des transferts et l'écrasement de fichiers existants ne sont pas inclus ; les fichiers existants sont conservés. La version Mac requiert macOS 13 ou plus récent et utilise Qt 6.10.2, compatible avec macOS 26.

## Installer une version publiée

Télécharger le paquet de sa plateforme depuis [Releases](https://github.com/Heivoli-dev/hn-connect/releases).

1. Wii : extraire `hn-connect-wii.zip` à la racine d'une SD FAT32. Le chemin doit être `sd:/apps/hn-connect/boot.dol`. Lancer depuis Homebrew Channel. Aucun WAD ou accès NAND n'est nécessaire.
2. PC : extraire le ZIP puis lancer **HN Connect**. Sur macOS, choisir `macos-arm64` pour un Mac Apple Silicon (M1 ou plus récent), ou `macos-x64` pour un Mac Intel. Glisser **HN Connect.app** dans `~/Applications` (ou un autre dossier accessible en écriture) pour les mises à jour. Les paquets ne sont pas encore signés par un certificat éditeur ni notarisés Apple.
3. Connecter le PC et la Wii au même réseau local. Saisir l'IP affichée, le port **35021** et le code temporaire Wii.
4. Utiliser les boutons ou déposer des fichiers dans l'explorateur.

Une première installation Wii depuis la SD reste nécessaire. Le réseau Wii doit être configuré dans les paramètres de la console. L'accès USB dépend du périphérique et du montage effectué par libfat.

## Mises à jour automatiques

L'option **Automatiques**, activée par défaut, vérifie les Releases publiques au lancement du PC et ensuite toutes les heures. Elle peut être désactivée. Les transferts locaux restent utilisables sans Internet.

- **PC installé** : téléchargement HTTPS depuis le dépôt configuré, vérification de la taille et du SHA-256 fourni par GitHub, extraction contrôlée, remplacement par un processus auxiliaire après fermeture du programme, puis relancement. L'ancienne installation est conservée avec le suffixe `.previous`.
- **Wii connectée** : le PC télécharge le DOL officiel et le transmet à la Wii après authentification. La Wii vérifie à nouveau le SHA-256 et la structure DOL, écrit un fichier temporaire, sauvegarde `boot.dol.bak`, puis installe `boot.dol`. Quitter et relancer : choisir **Conserver** pour valider la version, ou **Restaurer** puis confirmer pour revenir à l'ancienne. La croix et **A** fonctionnent aussi ; **B** ouvre la confirmation de restauration sur cet écran. Une nouvelle mise à jour est refusée tant que la précédente n'est pas validée.
- **Mode source PC** : les mises à jour exécutables sont remplacées par une indication `git pull` ; le client ne modifie pas les sources ou l'environnement Python.

La Wii ne contacte pas GitHub directement : le PC joue le relais HTTPS, sans ajout de service externe. Aucun jeton GitHub n'est embarqué. Une release doit contenir tous les paquets et leur digest GitHub pour être distribuée automatiquement.


## Interface Wii et Wiimote

La version 0.2.0 utilise la police libre Nunito, rendue avec anticrénelage aux tailles natives de l’interface. Les grands chiffres et titres ne sont plus agrandis depuis un petit bitmap. La définition physique de sortie de la Wii reste de 480 lignes.

- **Avec une barre de capteurs** : pointer l’écran déplace le curseur ; **A** clique sur le bouton survolé.
- **Sans barre de capteurs** : maintenir **1** et incliner la Wiimote déplace le curseur ; relâcher **1** puis le maintenir de nouveau recale la position neutre. **A** sélectionne. Aucun MotionPlus n’est nécessaire.
- **Croix directionnelle** : sélectionner les boutons, puis **A** pour les activer.
- **B** : revenir à l’accueil ; **HOME** : quitter. Une confirmation protège les boutons Quitter et Restaurer. Un transfert en cours bloque la sortie par le menu/HOME.

Les pages **Connexion** et **Manette** expliquent les commandes sur la console. Le survol est animé et les clics produisent une courte vibration. Le rendu et les mouvements sont calculés à chaque cycle d’affichage, avec une cible de 30 Hz (25 Hz en PAL 50 Hz) ; les performances doivent être confirmées sur console réelle.

## Développer et compiler

### PC

```sh
python3 -m venv .venv
# macOS/Linux
. .venv/bin/activate
# Windows : .venv\Scripts\activate
python -m pip install ./pc pyinstaller==6.22.3 pillow
python -m hnconnect
python tools/package_pc.py
```

Le paquet portable est créé dans `dist/hn-connect-<système>-<architecture>.zip`. La compilation doit être exécutée sur le système cible : PyInstaller ne réalise pas de compilation croisée.

### Wii

Installer le groupe officiel **wii-dev** de devkitPro, ainsi que Python et Pillow pour compiler les ressources.

```sh
export DEVKITPRO=/opt/devkitpro
export DEVKITPPC="$DEVKITPRO/devkitPPC"
python3 -m pip install pillow
make wii
```

Résultat : `wii/boot.dol`. Copier `boot.dol`, `wii/meta.xml` et `wii/data/icon.png` dans `sd:/apps/hn-connect/`.

La CI utilise l'image officielle `devkitpro/devkitppc` et compile Windows x64, Linux x64 et macOS en deux versions natives : Apple Silicon arm64 et Intel x64. Chaque build macOS vérifie le flou natif, les transferts via le simulateur Wii et la signature ad hoc de l'application. PyInstaller est fixé à la version 6.22.3 pour conserver le mode autonome utilisé par l'auxiliaire de mise à jour.

### Serveur de simulation et tests

```sh
make test
mkdir -p build/sd build/usb
./build/hn-simulator build/sd build/usb 35021 123456
```

Le simulateur exécute le même serveur C que la Wii sur deux dossiers locaux. Le code `123456` est fixe uniquement dans ce simulateur. Les tests couvrent les transferts, l'authentification, les chemins, les interruptions, la validation DOL/SHA-256, les sauvegardes et les archives de mise à jour. Pour rendre l'interface sans connexion : `python tools/smoke_gui.py`.

## Publier une mise à jour

1. Mettre la même version stable `X.Y.Z` dans `pc/hnconnect/__init__.py`, `pc/pyproject.toml`, `wii/source/version.h` et `wii/meta.xml`.
2. Mettre à jour `docs/RELEASE_NOTES.md`, valider et pousser les changements.
3. Pousser un tag `vX.Y.Z`, ou publier une Release de ce nom dans GitHub.
4. Le workflow compile Windows, Linux, macOS Apple Silicon et Intel, et Wii, teste puis joint les paquets et `SHA256SUMS`. Toutes les plateformes doivent réussir avant publication. La publication depuis un tag reste en brouillon jusqu'à la réussite de tous les builds. GitHub fournit le digest de chaque asset via son API.

## Architecture et limites

Voir [architecture](docs/ARCHITECTURE.md), [protocole](docs/PROTOCOL.md) et [sécurité](SECURITY.md). La validation sur une vraie Wii et les signatures éditeur restent nécessaires avant de considérer cette version comme prête pour une diffusion large.

Le logo fourni par Heivoli Network est conservé dans `assets/logo.png`. Voir [les dépendances et leurs licences](THIRD_PARTY.md).
