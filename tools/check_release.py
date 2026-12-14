from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'pc'))
from hnconnect import __version__
from hnconnect.updates import version_tuple

if len(sys.argv) != 3:
    raise SystemExit('Usage: check_release.py vX.Y.Z DIRECTORY')
version_tuple(sys.argv[1])
if sys.argv[1] != 'v' + __version__:
    raise SystemExit('Le tag doit correspondre à pc/hnconnect/__init__.py')
if f'"{__version__}"' not in (ROOT/'wii/source/version.h').read_text():
    raise SystemExit('La version Wii ne correspond pas à la version PC')
required = ['hn-connect-windows-x64.zip', 'hn-connect-linux-x64.zip',
            'hn-connect-macos-arm64.zip', 'hn-connect-macos-x64.zip',
            'hn-connect-wii.dol', 'hn-connect-wii.zip']
for name in required:
    path = Path(sys.argv[2])/name
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit('Paquet manquant : ' + name)
print('Versions et paquets vérifiés')
