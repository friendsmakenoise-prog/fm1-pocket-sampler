"""Host-only local tests: no ELF toolchain, USB, flash or device access."""
import importlib.util, unittest
from pathlib import Path
SCRIPT=Path(__file__).resolve().parents[1]/'scripts/report-beta895-final-elf.py'
spec=importlib.util.spec_from_file_location('audit95',SCRIPT)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class Tests(unittest.TestCase):
    def test_expected_identity_and_flash_reserve(self):
        self.assertEqual(mod.APP_SLOT,0x8dfbc)
        self.assertEqual(mod.FREE_TAIL,16804)
        self.assertGreaterEqual(mod.FREE_TAIL,16384)
        self.assertEqual(mod.TARGET_ID,b'FM-1_784')
    def test_pinned_digests(self):
        self.assertEqual(len(mod.EXPECTED),6)
        for digest in mod.EXPECTED.values():self.assertEqual(len(digest),64)
    def test_compiled_requires_exact_app_size(self):
        with self.assertRaisesRegex(ValueError,'linked app length'):
            mod.verify_compiled(b'\x04\x81\x80\x00',b'\xff'*mod.APP_SLOT)
    def test_compiled_rejects_incorrect_prefix(self):
        raw=b'\xff'*(mod.APP_SLOT-mod.FREE_TAIL)
        with self.assertRaises(ValueError):mod.verify_compiled(raw,raw+b'\xff'*mod.FREE_TAIL)
    def test_bad_source_refused(self):
        with self.assertRaisesRegex(ValueError,'missing'):
            mod.pinned_read(Path('/not/a/real/FM784.fwsc'),'fm784')
    def test_elf_entrypoint_failure(self):
        with self.assertRaisesRegex(ValueError,'entrypoint'):
            mod.join_elf_sections({'.text':b'1234'},'',lambda *args:0,0)
    def test_elf_section_overlap_failure(self):
        with self.assertRaisesRegex(ValueError,'overlap'):
            mod.join_elf_sections({'.text':bytes.fromhex('04818000'),'.data':b'abc'},'',lambda *args:2,0)
if __name__=='__main__':unittest.main()
