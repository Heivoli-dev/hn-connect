import hashlib
import os
from pathlib import Path
import socket
import struct
import subprocess
import tempfile
import time
import unittest
from hnconnect.client import Client, ProtocolError, encoded

ROOT = Path(__file__).resolve().parents[1]


def dol_bytes():
    data = bytearray(512)
    struct.pack_into('>I', data, 0, 256)
    struct.pack_into('>I', data, 0x48, 0x80004000)
    struct.pack_into('>I', data, 0x90, 256)
    struct.pack_into('>I', data, 0xe0, 0x80004000)
    return bytes(data)


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.sd = self.root / 'sd'
        self.usb = self.root / 'usb'
        self.sd.mkdir()
        self.usb.mkdir()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            self.port = sock.getsockname()[1]
        env = os.environ.copy()
        if self._testMethodName == 'test_volume_root_ignores_fat_current_directory':
            env['HN_TEST_VOLUME_ROOT'] = str(self.sd)
            env['HN_TEST_VOLUME_CWD'] = str(self.root/'homebrew-cwd')
        self.server = subprocess.Popen([os.environ.get('HN_SIMULATOR', str(ROOT/'build/hn-simulator')), str(self.sd), str(self.usb), str(self.port), '123456'], env=env)
        self.client = Client()
        for _ in range(100):
            try:
                self.client.connect('127.0.0.1', self.port, '123456')
                break
            except ConnectionRefusedError:
                time.sleep(.02)
        else:
            self.fail('Server did not start')

    def tearDown(self):
        self.client.close()
        self.server.terminate()
        self.server.wait(timeout=5)
        self.temp.cleanup()

    def test_volume_root_ignores_fat_current_directory(self):
        cwd = self.root/'homebrew-cwd'
        cwd.mkdir()
        (cwd/'boot.dol').write_bytes(b'current directory')
        (self.sd/'root-folder').mkdir()
        (self.sd/'root-file.txt').write_text('root')
        self.assertEqual({e.name for e in self.client.list('/sd')}, {'root-folder', 'root-file.txt'})
        self.assertEqual({e.name for e in self.client.list('/sd/')}, {'root-folder', 'root-file.txt'})

    def test_heartbeat_preserves_session_and_timeout(self):
        self.client.sock.settimeout(12)
        self.assertEqual(self.client.heartbeat(), self.client.version)
        self.assertEqual(self.client.sock.gettimeout(), 12)
        self.client.mkdir('/sd/alive')
        self.assertEqual(self.client.list('/sd')[0].name, 'alive')

    def test_heartbeat_detects_closed_console(self):
        self.server.terminate()
        self.server.wait(timeout=5)
        with self.assertRaises((OSError, ConnectionError)):
            self.client.heartbeat()
        self.assertIsNone(self.client.sock)

    def test_roundtrip_large_unicode_and_empty(self):
        for name, data in [('école 🎮.bin', os.urandom(2*1024*1024+17)), ('empty', b'')]:
            original = self.root / name
            original.write_bytes(data)
            self.client.upload(original, '/usb/' + name)
            output = self.root / ('out-' + name)
            self.client.download('/usb/' + name, output)
            self.assertEqual(hashlib.sha256(output.read_bytes()).digest(), hashlib.sha256(data).digest())
        self.assertEqual(len(self.client.list('/usb')), 2)

    def test_directory_lifecycle(self):
        self.client.mkdir('/sd/test')
        self.client.rename('/sd/test', '/sd/renamed')
        self.assertEqual(self.client.list('/sd')[0].name, 'renamed')
        self.client.delete('/sd/renamed')
        self.assertEqual(self.client.list('/sd'), [])

    def test_authentication(self):
        self.client.close()
        with self.assertRaises(ProtocolError):
            self.client.connect('127.0.0.1', self.port, '000000')
        self.assertIsNone(self.client.sock)

    def test_no_auth(self):
        self.client.close()
        with socket.create_connection(('127.0.0.1', self.port)) as sock:
            sock.sendall(b'LIST 2f\n')
            self.assertTrue(sock.recv(1024).startswith(b'ERR '))

    def test_path_confinement(self):
        for path in ['/nand', '/sd/../', '/sd/../../etc', '/sd/foo:bar', '/usb/./x', '/sd/a\\b', '/sd/a\n', '/sd//']:
            with self.subTest(path=path), self.assertRaises(ProtocolError):
                self.client.list(path)
        for path in ['/sd', '/usb/']:
            with self.assertRaises(ProtocolError):
                self.client.delete(path)

    def test_symlink_refused(self):
        (self.sd / 'escape').symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ProtocolError):
            self.client.list('/sd/escape')
        self.assertEqual(self.client.list('/sd'), [])

    def test_no_overwrite(self):
        original = self.root / 'file'
        original.write_bytes(b'old')
        self.client.upload(original, '/sd/file')
        original.write_bytes(b'new')
        with self.assertRaises(ProtocolError):
            self.client.upload(original, '/sd/file')
        self.assertEqual((self.sd/'file').read_bytes(), b'old')

    def test_incomplete_upload_removed(self):
        self.client._send(f'PUT {encoded("/sd/interrupted")} 100000')
        self.assertEqual(self.client._header(), 0)
        self.client.sock.sendall(b'partial')
        self.client.close()
        for _ in range(100):
            if not (self.sd/'interrupted.hn-part').exists():
                break
            time.sleep(.01)
        self.assertFalse((self.sd/'interrupted').exists())
        self.assertFalse((self.sd/'interrupted.hn-part').exists())

    def test_wii_install_backup_and_validation(self):
        directory = self.sd / 'apps/hn-connect'
        directory.mkdir(parents=True)
        target = directory / 'boot.dol'
        target.write_bytes(b'previous')
        dol = self.root / 'new.dol'
        dol.write_bytes(b'not a DOL' * 40)
        with self.assertRaises(ProtocolError):
            self.client.install_wii(dol)
        self.assertEqual(target.read_bytes(), b'previous')
        # Client closes on failed streamed operation; reconnect for the next install.
        self.client.connect('127.0.0.1', self.port, '123456')
        dol.write_bytes(dol_bytes())
        self.client.install_wii(dol)
        self.assertEqual(target.read_bytes(), dol_bytes())
        self.assertEqual((directory/'boot.dol.bak').read_bytes(), b'previous')
        with self.assertRaises(ProtocolError):
            self.client.install_wii(dol)

    def test_wrong_digest_refused(self):
        directory = self.sd / 'apps/hn-connect'
        directory.mkdir(parents=True)
        data = dol_bytes()
        self.client._send(f'INSTALL {len(data)} {"0"*64}')
        self.assertEqual(self.client._header(), 0)
        self.client.sock.sendall(data)
        with self.assertRaises(ProtocolError):
            self.client._header()
        self.assertFalse((directory/'boot.dol').exists())
        self.assertFalse((directory/'boot.dol.next').exists())

    def test_update_symlink_refused(self):
        (self.sd/'apps').symlink_to(self.root, target_is_directory=True)
        (self.root/'hn-connect').mkdir()
        dol = self.root/'new.dol'
        dol.write_bytes(dol_bytes())
        with self.assertRaises(ProtocolError):
            self.client.install_wii(dol)
        self.assertFalse((self.root/'hn-connect/boot.dol').exists())

    def test_running_app_protected(self):
        directory = self.sd/'apps/hn-connect'
        directory.mkdir(parents=True)
        (directory/'boot.dol').write_bytes(b'running')
        with self.assertRaises(ProtocolError):
            self.client.delete('/sd/apps/hn-connect/boot.dol')
        with self.assertRaises(ProtocolError):
            self.client.rename('/sd/apps/hn-connect', '/sd/removed')

    def test_local_download_never_overwrites(self):
        (self.sd/'file').write_bytes(b'remote')
        local = self.root/'existing'
        local.write_bytes(b'keep')
        with self.assertRaises(FileExistsError):
            self.client.download('/sd/file', local)
        self.assertEqual(local.read_bytes(), b'keep')


if __name__ == '__main__':
    unittest.main()
