"""Offline checks for pinned source-only patcher. Never patches the user's app."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/'scripts/install-companion-fm783-projectsync.py'
spec=importlib.util.spec_from_file_location('companion_installer_fm783',SCRIPT)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class InstallerTests(unittest.TestCase):
    def test_pins_all_three_original_components(self):
        self.assertEqual(set(mod.PINNED),{'bboy_projectsync.py','bboy_projectfile.py','bboy_projectui.py'})
        self.assertTrue(all(len(x)==40 for x in mod.PINNED.values()))

    def test_prevents_missing_or_duplicate_anchor(self):
        with self.assertRaisesRegex(ValueError,'one source anchor'):
            mod.substitute('xxx','need','replace','test')
        with self.assertRaisesRegex(ValueError,'one source anchor'):
            mod.substitute('need need','need','replace','test')
        self.assertEqual(mod.substitute('need','need','replace','test'),'replace')

    def test_git_blob_hash_matches_git_format(self):
        import hashlib
        raw=b'hello\n'
        self.assertEqual(mod.git_blob_sha(raw),hashlib.sha1(b'blob 6\0hello\n').hexdigest())

    def test_apply_requires_all_prevalidated_bytes_and_makes_backups(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            old=root/'bboy_projectui.py'
            old.write_bytes(b'a=1\n')
            mod.apply({old:b'a=2\n'},{old:b'a=1\n'},root)
            self.assertEqual(old.read_bytes(),b'a=2\n')
            backups=list((root/'fm783_projectsync_backup').glob('*.bak'))
            self.assertEqual(len(backups),1)
            self.assertEqual(backups[0].read_bytes(),b'a=1\n')

    def test_apply_refuses_stale_source_without_modification(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            f=root/'bboy_projectui.py'
            f.write_bytes(b'changed\n')
            with self.assertRaisesRegex(ValueError,'changed during verification'):
                mod.apply({f:b'a=2\n'},{f:b'a=1\n'},root)
            self.assertEqual(f.read_bytes(),b'changed\n')

if __name__=='__main__':unittest.main()
