"""Build a portable one-file application, then a reproducible update ZIP."""
from pathlib import Path
import argparse
import os
import platform
import plistlib
import json
import shutil
import signal
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'pc'))
from hnconnect.updates import platform_key
from hnconnect import __version__

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=ROOT/'dist')
output = parser.parse_args().output.resolve()
output.mkdir(parents=True, exist_ok=True)

name = 'HN Connect'
command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile',
           '--windowed', '--name', name, '--icon', str(ROOT/'assets/logo.png'), '--paths', str(ROOT/'pc'),
           '--add-data', str(ROOT/'pc/hnconnect/assets') + os.pathsep + 'hnconnect/assets', '--exclude-module', 'PySide6.QtWebEngineCore',
           '--exclude-module', 'PySide6.QtPdf', '--distpath', str(output),
           '--workpath', str(ROOT/'build/pyinstaller'), '--specpath', str(ROOT/'build'),
           '--osx-bundle-identifier', 'network.heivoli.hnconnect', str(ROOT/'pc/run.py')]
env = os.environ.copy()
env['PYINSTALLER_CONFIG_DIR'] = str(ROOT/'build/pyinstaller-cache')
subprocess.run(command, cwd=ROOT, check=True, env=env)
if sys.platform == 'darwin':
    product = output/f'{name}.app'
    plist = product/'Contents/Info.plist'
    metadata = plistlib.loads(plist.read_bytes())
    metadata.update({
        'CFBundleShortVersionString': __version__,
        'CFBundleVersion': __version__,
        'NSHumanReadableCopyright': 'Heivoli Network',
        'NSLocalNetworkUsageDescription': 'HN Connect utilise le réseau local pour transférer des fichiers avec votre Wii.',
        'LSApplicationCategoryType': 'public.app-category.utilities',
        'LSMinimumSystemVersion': '13.0',
        # Qt recommends this for Tahoe native-control rendering issues.
        # Our NSVisualEffectView backdrop remains enabled.
        'UIDesignRequiresCompatibility': True,
    })
    plist.write_bytes(plistlib.dumps(metadata))
    # One-file .app has no framework symlinks. Ad-hoc signing preserves integrity;
    # distribution notarization requires the publisher's Apple credentials.
    subprocess.run(['xattr', '-cr', str(product)], check=True)
    subprocess.run(['codesign', '--force', '--deep', '--sign', '-', str(product)], check=True)
    subprocess.run(['codesign', '--verify', '--deep', '--strict', str(product)], check=True)
    with tempfile.TemporaryDirectory(prefix='hn-connect-check-') as temporary:
        report = Path(temporary)/'report.json'
        check_env = os.environ.copy()
        check_env['QT_QPA_PLATFORM'] = 'cocoa'
        check_env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
        # Launch Services gives the app the same Cocoa lifecycle as a Finder launch.
        try:
            subprocess.run(['open', '-n', '-W', str(product), '--args',
                            '--verify-installation', str(report)],
                           env=check_env, check=True, timeout=120)
        except subprocess.TimeoutExpired:
            if report.exists():
                pid = json.loads(report.read_text(encoding='utf-8')).get('pid')
                if isinstance(pid, int) and pid > 1:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
            raise
        result = json.loads(report.read_text(encoding='utf-8'))
        if result != {'version': __version__, 'native_glass': True}:
            raise RuntimeError(f'Application macOS invalide : {result}')
        print('Application macOS autonome : lancement, rendu et flou natif OK')
else:
    product = output/(name + ('.exe' if os.name == 'nt' else ''))
archive = output/f'hn-connect-{platform_key()}.zip'
with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as bundle:
    paths = sorted(product.rglob('*')) if product.is_dir() else [product]
    for path in paths:
        if path.is_file():
            bundle.write(path, path.relative_to(product.parent).as_posix())
print(f'Built {archive} ({__version__})')
