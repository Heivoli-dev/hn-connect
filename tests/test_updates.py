import hashlib
import io
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from hnconnect.updates import Asset, extract, fetch, version_tuple


class UpdateTests(unittest.TestCase):
    def test_semver_numeric(self):
        self.assertGreater(version_tuple('v1.10.0'), version_tuple('1.9.9'))
        for value in ['v1.0', 'v1.0.0-rc1', '../../etc']:
            with self.assertRaises(ValueError):
                version_tuple(value)

    def test_checked_download(self):
        data = b'official release data'
        asset = Asset('update.zip', 'https://github.com/x/y', hashlib.sha256(data).hexdigest(), len(data))
        with tempfile.TemporaryDirectory() as tmp:
            with patch('hnconnect.updates._request', return_value=io.BytesIO(data)):
                path = fetch(asset, Path(tmp))
            self.assertEqual(path.read_bytes(), data)
            bad = Asset('bad.zip', asset.url, '0'*64, len(data))
            with patch('hnconnect.updates._request', return_value=io.BytesIO(data)):
                with self.assertRaises(ValueError):
                    fetch(bad, Path(tmp))
            self.assertFalse((Path(tmp)/'bad.zip').exists())
            self.assertFalse((Path(tmp)/'bad.zip.part').exists())

    def test_extract_valid_and_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with zipfile.ZipFile(root/'a.zip', 'w') as bundle:
                info = zipfile.ZipInfo('HN Connect')
                info.external_attr = (stat.S_IFREG | 0o755) << 16
                bundle.writestr(info, b'executable')
            extract(root/'a.zip', root/'out')
            self.assertTrue((root/'out/HN Connect').stat().st_mode & 0o111)

    def test_archive_traversal_and_symlink(self):
        for filename, mode in [('../escape', 0), ('/absolute', 0), ('C:/drive', 0), ('a\\b', 0), ('link', stat.S_IFLNK | 0o777)]:
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                with zipfile.ZipFile(root/'a.zip', 'w') as bundle:
                    info = zipfile.ZipInfo(filename)
                    info.external_attr = mode << 16
                    bundle.writestr(info, b'test')
                with self.assertRaises(ValueError):
                    extract(root/'a.zip', root/'out')
                self.assertFalse((root/'out').exists())

class InstallerTests(unittest.TestCase):
    def test_apply_after_parent_exit_and_keep_backup(self):
        import json
        from hnconnect.updates import apply_plan
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target, source = root/'HN Connect', root/'new'
            target.write_bytes(b'old executable')
            source.write_bytes(b'new executable')
            plan = root/'plan.json'
            plan.write_text(json.dumps({'pid':123,'target':str(target),'source':str(source)}))
            with patch('hnconnect.updates._wait_parent') as wait, patch('hnconnect.updates.subprocess.Popen'):
                self.assertEqual(apply_plan(plan), 0)
            wait.assert_called_once_with(123)
            self.assertEqual(target.read_bytes(), b'new executable')
            self.assertEqual((root/'HN Connect.previous').read_bytes(), b'old executable')

    def test_failed_replace_restores_previous_version(self):
        import json
        from hnconnect.updates import apply_plan
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target, source = root/'HN Connect', root/'absent-payload'
            target.write_bytes(b'working executable')
            plan = root/'plan.json'
            plan.write_text(json.dumps({'pid':123,'target':str(target),'source':str(source)}))
            with patch('hnconnect.updates._wait_parent'):
                self.assertEqual(apply_plan(plan), 1)
            self.assertEqual(target.read_bytes(), b'working executable')
            self.assertTrue(plan.with_suffix('.error.txt').exists())
