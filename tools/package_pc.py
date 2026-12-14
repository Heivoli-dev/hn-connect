"""Build a portable one-file application, then a reproducible update ZIP."""
from pathlib import Path
import os
import platform
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'pc'))
from hnconnect.updates import platform_key
from hnconnect import __version__

name = 'HN Connect'
command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile',
           '--windowed', '--name', name, '--paths', str(ROOT/'pc'),
           '--add-data', str(ROOT/'pc/hnconnect/assets') + os.pathsep + 'hnconnect/assets', '--exclude-module', 'PySide6.QtWebEngineCore',
           '--exclude-module', 'PySide6.QtPdf', '--distpath', str(ROOT/'dist'),
           '--workpath', str(ROOT/'build/pyinstaller'), '--specpath', str(ROOT/'build'),
           '--osx-bundle-identifier', 'network.heivoli.hnconnect', str(ROOT/'pc/run.py')]
env = os.environ.copy()
env['PYINSTALLER_CONFIG_DIR'] = str(ROOT/'build/pyinstaller-cache')
subprocess.run(command, cwd=ROOT, check=True, env=env)
if sys.platform == 'darwin':
    product = ROOT/'dist'/f'{name}.app'
    # One-file .app has no framework symlinks. Ad-hoc signing preserves integrity;
    # distribution notarization requires the publisher's Apple credentials.
    # Remove only Finder artwork metadata from this newly built bundle before signing.
    for path in [product, *product.rglob('*')]:
        for attribute in ('com.apple.FinderInfo', 'com.apple.ResourceFork'):
            try:
                os.removexattr(path, attribute)
            except OSError:
                pass
    subprocess.run(['codesign', '--force', '--deep', '--sign', '-', str(product)], check=True)
else:
    product = ROOT/'dist'/(name + ('.exe' if os.name == 'nt' else ''))
archive = ROOT/'dist'/f'hn-connect-{platform_key()}.zip'
with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as bundle:
    paths = sorted(product.rglob('*')) if product.is_dir() else [product]
    for path in paths:
        if path.is_file():
            bundle.write(path, path.relative_to(product.parent).as_posix())
print(f'Built {archive} ({__version__})')
