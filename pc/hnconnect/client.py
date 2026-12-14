"""HNCP/1 synchronous transport. Use from a worker thread, never the Qt UI thread."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import socket
import time
from dataclasses import dataclass
from typing import Callable

Progress = Callable[[int, int, float], None]


class ProtocolError(Exception):
    pass


@dataclass(frozen=True)
class Entry:
    name: str
    is_dir: bool
    size: int
    modified: int


def encoded(path: str) -> str:
    raw = path.encode('utf-8')
    if not raw or len(raw) >= 2048 or b'\0' in raw:
        raise ValueError('Chemin invalide ou trop long')
    return raw.hex()


class Client:
    def __init__(self):
        self.sock: socket.socket | None = None
        self.version = ''

    def connect(self, host: str, port: int, code: str):
        self.close()
        if len(code) != 6 or not code.isascii() or not code.isdigit():
            raise ValueError('Le code doit contenir six chiffres')
        self.sock = socket.create_connection((host, port), timeout=15)
        self.sock.settimeout(60)
        try:
            self.command(f'AUTH {code}')
            self.version = self.info()
        except Exception:
            self.close()
            raise

    def info(self) -> str:
        info = self.command('INFO').decode('ascii').split()
        if len(info) != 3 or info[:2] != ['HNCONNECT', '1']:
            raise ProtocolError('Version du protocole incompatible')
        return info[2]

    def heartbeat(self) -> str:
        if not self.sock:
            raise ConnectionError('Connexion fermée')
        previous = self.sock.gettimeout()
        try:
            self.sock.settimeout(5)
            return self.info()
        except Exception:
            self.close()
            raise
        finally:
            if self.sock:
                self.sock.settimeout(previous)

    def close(self):
        if self.sock:
            self.sock.close()
            self.sock = None

    def abort(self):
        """May be called from the UI to interrupt a blocking transfer."""
        sock = self.sock
        if sock:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def _send(self, command: str):
        if not self.sock:
            raise ConnectionError('Connecte-toi à la Wii')
        if '\n' in command or '\r' in command:
            raise ValueError('Commande invalide')
        self.sock.sendall(command.encode('ascii') + b'\n')

    def _read(self, size: int) -> bytes:
        if not self.sock:
            raise ConnectionError('Connexion fermée')
        result = bytearray()
        while len(result) < size:
            data = self.sock.recv(min(32768, size - len(result)))
            if not data:
                raise ConnectionError('La Wii a fermé la connexion')
            result.extend(data)
        return bytes(result)

    def _header(self) -> int:
        data = bytearray()
        while len(data) < 1024:
            byte = self._read(1)
            if byte == b'\n':
                text = data.decode('utf-8', errors='replace')
                if text.startswith('ERR '):
                    raise ProtocolError(text[4:])
                if text.startswith('OK ') and text[3:].isdigit():
                    return int(text[3:])
                raise ProtocolError('Réponse Wii invalide')
            data.extend(byte)
        raise ProtocolError('Réponse trop longue')

    def command(self, command: str) -> bytes:
        self._send(command)
        size = self._header()
        if size > 2 * 1024 * 1024:
            self.close()
            raise ProtocolError('Réponse trop volumineuse')
        return self._read(size)

    def list(self, path: str) -> list[Entry]:
        rows = self.command(f'LIST {encoded(path)}').decode('ascii').splitlines()
        entries = []
        for row in rows:
            kind, size, modified, name = row.split('\t')
            text = bytes.fromhex(name).decode('utf-8')
            if not text or text in ('.', '..') or '/' in text or '\\' in text or '\0' in text:
                raise ProtocolError('Nom de fichier distant invalide')
            entries.append(Entry(text, kind == 'D', int(size), int(modified)))
        return sorted(entries, key=lambda e: (not e.is_dir, e.name.casefold()))

    def mkdir(self, path: str):
        self.command(f'MKDIR {encoded(path)}')

    def delete(self, path: str):
        self.command(f'DELETE {encoded(path)}')

    def rename(self, source: str, target: str):
        self.command(f'RENAME {encoded(source)} {encoded(target)}')

    def upload(self, local: Path, remote: str, progress: Progress | None = None):
        self._upload(local, f'PUT {encoded(remote)} {local.stat().st_size}', progress)

    def install_wii(self, dol: Path, progress: Progress | None = None):
        with dol.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        self._upload(dol, f'INSTALL {dol.stat().st_size} {digest}', progress)

    def _upload(self, local: Path, command: str, progress: Progress | None):
        total = local.stat().st_size
        with local.open('rb') as stream:
            self._send(command)
            if self._header() != 0:
                raise ProtocolError('Accord de transfert invalide')
            done = 0
            started = time.monotonic()
            try:
                while done < total:
                    data = stream.read(min(32768, total - done))
                    if not data:
                        raise OSError('Le fichier local a changé pendant le transfert')
                    self.sock.sendall(data)
                    done += len(data)
                    if progress:
                        progress(done, total, done / max(time.monotonic() - started, .001))
                if self._header() != 0:
                    raise ProtocolError('Fin de transfert invalide')
                if progress:
                    progress(total, total, total / max(time.monotonic() - started, .001))
            except Exception:
                self.close()  # A partially consumed stream cannot be reused.
                raise

    def download(self, remote: str, local: Path, progress: Progress | None = None):
        if local.exists():
            raise FileExistsError('Le fichier local existe déjà')
        temp = local.with_name(local.name + '.hn-part')
        with temp.open('xb') as stream:
            try:
                self._send(f'GET {encoded(remote)}')
                total = self._header()
                if total > 4294967295:
                    raise ProtocolError('Taille de fichier non prise en charge')
                done = 0
                started = time.monotonic()
                while done < total:
                    data = self._read(min(32768, total - done))
                    stream.write(data)
                    done += len(data)
                    if progress:
                        progress(done, total, done / max(time.monotonic() - started, .001))
                stream.flush()
                os.fsync(stream.fileno())
                if progress:
                    progress(total, total, total / max(time.monotonic() - started, .001))
            except Exception:
                stream.close()
                temp.unlink(missing_ok=True)
                self.close()
                raise
        if local.exists():
            temp.unlink(missing_ok=True)
            raise FileExistsError('Le fichier local a été créé pendant le transfert')
        temp.rename(local)
