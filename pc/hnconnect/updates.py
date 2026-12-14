"""Public GitHub Releases updater. Downloads are bounded, HTTPS verified, digest checked.

Trust anchor: the configured GitHub repository and GitHub's HTTPS/API asset digest.
No claim of independent publisher code signing is made.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from . import REPOSITORY, __version__

MAX_ASSET = 600 * 1024 * 1024


def version_tuple(value: str) -> tuple[int, int, int]:
    match = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', value)
    if not match:
        raise ValueError('Version stable invalide')
    return tuple(map(int, match.groups()))


def platform_key() -> str:
    system = {'Windows': 'windows', 'Darwin': 'macos', 'Linux': 'linux'}[platform.system()]
    arch = platform.machine().lower()
    arch = 'arm64' if arch in ('arm64', 'aarch64') else 'x64' if arch in ('amd64', 'x86_64') else arch
    return f'{system}-{arch}'


@dataclass(frozen=True)
class Asset:
    name: str
    url: str
    sha256: str
    size: int


@dataclass(frozen=True)
class Release:
    version: str
    assets: dict[str, Asset]

    def pc_asset(self) -> Asset:
        return self.assets[f'hn-connect-{platform_key()}.zip']

    def wii_asset(self) -> Asset:
        return self.assets['hn-connect-wii.dol']


def _request(url: str):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != 'https' or parsed.hostname not in (
        'api.github.com', 'github.com', 'release-assets.githubusercontent.com',
        'objects.githubusercontent.com',
    ):
        raise ValueError('Source de mise à jour interdite')
    request = urllib.request.Request(url, headers={
        'User-Agent': f'HN-Connect/{__version__}', 'Accept': 'application/vnd.github+json',
    })
    import certifi
    context = ssl.create_default_context(cafile=certifi.where())
    response = urllib.request.urlopen(request, timeout=30, context=context)
    final = urllib.parse.urlsplit(response.url)
    if final.scheme != 'https' or final.hostname not in ('api.github.com', 'github.com',
            'release-assets.githubusercontent.com', 'objects.githubusercontent.com'):
        response.close()
        raise ValueError('Redirection de téléchargement non sécurisée')
    return response


def latest() -> Release | None:
    try:
        with _request(f'https://api.github.com/repos/{REPOSITORY}/releases/latest') as response:
            raw = response.read(2 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError('Réponse GitHub trop grande')
    data = json.loads(raw)
    if data.get('draft') or data.get('prerelease'):
        return None
    version = data['tag_name'].removeprefix('v')
    version_tuple(version)
    assets = {}
    for item in data.get('assets', []):
        digest = item.get('digest') or ''
        url = item.get('browser_download_url', '')
        if (re.fullmatch(r'sha256:[a-f0-9]{64}', digest)
                and url.startswith(f'https://github.com/{REPOSITORY}/releases/download/')
                and 0 < item['size'] <= MAX_ASSET):
            assets[item['name']] = Asset(item['name'], url, digest[7:], item['size'])
    return Release(version, assets)


def fetch(asset: Asset, directory: Path, progress=None) -> Path:
    if Path(asset.name).name != asset.name or asset.size <= 0 or asset.size > MAX_ASSET:
        raise ValueError('Archive invalide')
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / asset.name
    partial = target.with_suffix(target.suffix + '.part')
    sha = hashlib.sha256()
    done = 0
    start = time.monotonic()
    try:
        with _request(asset.url) as response, partial.open('xb') as stream:
            while chunk := response.read(65536):
                done += len(chunk)
                if done > asset.size:
                    raise ValueError('Taille de téléchargement incorrecte')
                sha.update(chunk)
                stream.write(chunk)
                if progress:
                    progress(done, asset.size, done / max(time.monotonic() - start, .001))
            stream.flush()
            os.fsync(stream.fileno())
        if done != asset.size or sha.hexdigest() != asset.sha256:
            raise ValueError('Échec de vérification SHA-256 de la mise à jour')
        partial.replace(target)
        return target
    finally:
        partial.unlink(missing_ok=True)


def extract(archive: Path, destination: Path):
    """Reject traversal, links, duplicate paths and zip bombs before writing anything."""
    with zipfile.ZipFile(archive) as bundle:
        infos = bundle.infolist()
        if len(infos) > 15000 or sum(i.file_size for i in infos) > 1500 * 1024 * 1024:
            raise ValueError('Archive trop volumineuse')
        seen = set()
        for info in infos:
            path = PurePosixPath(info.filename)
            mode = info.external_attr >> 16
            if (not path.parts or path.is_absolute() or '..' in path.parts
                    or '\\' in info.filename or ':' in info.filename
                    or stat.S_ISLNK(mode) or info.filename.casefold() in seen):
                raise ValueError('Chemin ou lien interdit dans l’archive')
            seen.add(info.filename.casefold())
        destination.mkdir(parents=True, exist_ok=False)
        for info in infos:
            path = destination / info.filename
            if info.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(info) as source, path.open('xb') as target:
                    shutil.copyfileobj(source, target)
                path.chmod(0o755 if (info.external_attr >> 16) & 0o111 else 0o644)


def installed_target() -> Path:
    executable = Path(sys.executable).resolve()
    if sys.platform == 'darwin':
        for parent in executable.parents:
            if parent.suffix == '.app':
                return parent
    return executable


def prepare_pc_update(archive: Path) -> Path:
    """Return a plan for the bundled one-file helper, with staging on the target volume."""
    if not getattr(sys, 'frozen', False):
        raise RuntimeError('En mode source, mets à jour avec git pull puis relance l’application')
    target = installed_target()
    staging = Path(tempfile.mkdtemp(prefix='.hn-update-', dir=target.parent))
    extracted = staging / 'payload'
    try:
        extract(archive, extracted)
        source = extracted / target.name
        if not source.exists() or len(list(extracted.iterdir())) != 1:
            raise ValueError('Le paquet ne correspond pas à cette installation')
        helper = staging / ('hn-updater.exe' if os.name == 'nt' else 'hn-updater')
        shutil.copy2(sys.executable, helper)
        plan = staging / 'plan.json'
        plan.write_text(json.dumps({
            'pid': os.getpid(), 'target': str(target), 'source': str(source),
            'executable': str(Path(sys.executable).resolve()), 'helper': str(helper),
        }), encoding='utf-8')
        return plan
    except Exception:
        shutil.rmtree(staging)
        raise


def launch_helper(plan: Path):
    data = json.loads(plan.read_text(encoding='utf-8'))
    env = os.environ.copy()
    # PyInstaller one-file child must unpack its own runtime after the parent quits.
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    subprocess.Popen([data['helper'], '--apply-update', str(plan)], env=env,
                     close_fds=True, start_new_session=(os.name != 'nt'))


def _wait_parent(pid: int):
    if os.name == 'nt':
        import ctypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel.OpenProcess(0x00100000, False, pid)
        if handle:
            result = kernel.WaitForSingleObject(handle, 120000)
            kernel.CloseHandle(handle)
            if result != 0:
                raise TimeoutError('L’application ne s’est pas fermée')
    else:
        for _ in range(240):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(.5)
        raise TimeoutError('L’application ne s’est pas fermée')


def apply_plan(plan: Path) -> int:
    """Runs in a copy of the one-file executable, without loading Qt."""
    data = json.loads(plan.read_text(encoding='utf-8'))
    target, source = Path(data['target']), Path(data['source'])
    backup = target.with_name(target.name + '.previous')
    try:
        _wait_parent(int(data['pid']))
        if backup.exists():
            if backup.is_dir():
                shutil.rmtree(backup)
            else:
                backup.unlink()
        target.rename(backup)
        try:
            source.rename(target)
        except Exception:
            backup.rename(target)
            raise
        env = os.environ.copy()
        env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
        if target.suffix == '.app':
            subprocess.Popen(['open', str(target)], env=env)
        else:
            subprocess.Popen([str(target)], env=env, close_fds=True)
        return 0
    except Exception as error:
        plan.with_suffix('.error.txt').write_text(str(error), encoding='utf-8')
        return 1
