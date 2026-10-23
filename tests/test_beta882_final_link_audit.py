"""Independent read-only Beta882 compiled-to-FWSC regression tests.

Tests use the *actual* pinned final FWSC from the Mac if present and recreate
only the known post-link modifications; they cannot flash or patch the unit.
"""
from __future__ import annotations
import importlib.util,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'scripts/report-beta882-linked-resources.py'
spec=importlib.util.spec_from_file_location('beta882_resource_checker',SRC)
check=importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

class AuditTests(unittest.TestCase):
    def test_pinned_geometry(self):
        self.assertEqual(check.APP_SLOT,581564)
        self.assertEqual(check.BANK_BYTES,230400)
        self.assertEqual(check.EXPECTED_APP_FREE,17908)
        self.assertEqual(check.BANK_OFFSET,0x484bb)
        self.assertEqual(check.CAPTION_OFFSET,0x81612)
        self.assertEqual(check.FWSC_ID,b'FM-1_781')
        self.assertEqual(check.COMPILER_ID,b'FM-1_994')
        self.assertEqual(check.BASELINE_780_RAM,95552)
    def test_caption_boundary_is_a_13_byte_region_not_14(self):
        self.assertEqual(len(check.OLD_CAPTION),13)
        self.assertEqual(len(check.NEW_CAPTION),13)
        self.assertEqual(check.CAPTION_PREVIOUS,b'MONO 1 NOTE\x00')
        self.assertEqual(check.CAPTION_FOLLOWING,b'CLEAR TRACK\x00')
        self.assertEqual(check.CAPTION_OFFSET,0x81612)
    def test_comparison_is_byte_exact(self):
        self.assertIn('out[:BANK_OFFSET]==app[:BANK_OFFSET]',SRC.read_text())
        self.assertIn('out[end:]==app[end:len(raw)]',SRC.read_text())
        self.assertNotIn('bboy_beta35.elf',str(check.ELF))
        self.assertIn('image,ram,fast=reconstruct_final_elf()',SRC.read_text())
        self.assertNotIn('image=IMAGE.read_bytes()',SRC.read_text())
    def test_final_elf_section_join_matches_linker_layout(self):
        stub=bytes.fromhex('04818000')+b'ABCD'
        sections={'.text':stub,'.ram_text':b'RT', '.data':b'DATA'}
        addrs={'_rt_load':0x02000120+12,'_data_load':0x02000120+20}
        joined=check.join_elf_sections(sections,'mock',lambda s,k:addrs[k],0x02000120)
        self.assertEqual(joined,stub+b'\xff'*4+b'RT'+b'\xff'*6+b'DATA')
        self.assertEqual(len(joined)%4,0)
    def test_final_elf_section_overlap_stops(self):
        sections={'.text':bytes.fromhex('04818000')+b'ABCD', '.ram_text':b'R'}
        with self.assertRaisesRegex(ValueError,'overlaps'):
            check.join_elf_sections(sections,'mock',lambda s,k:0x02000120+4,0x02000120)
    def test_bad_final_elf_entry_stops(self):
        with self.assertRaisesRegex(ValueError,'entry stub'):
            check.join_elf_sections({'.text':b'FAKE'},'',lambda s,k:0,0x02000120)
    def test_final_elf_is_authoritative_not_cached_bin(self):
        self.assertIn("ELF=BUILD/'bboy_beta43.elf'",SRC.read_text())
        self.assertIn("cached_status=",SRC.read_text())
        self.assertIn('Fresh final ELF byte comparison',SRC.read_text())


class AuditOnMacTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not check.FWSC.is_file():
            raise unittest.SkipTest('Mac-only final FWSC not present')
        from sys import path
        path.insert(0,str(check.TOOLS))
        from beta71_stage_d_finalize import inspect
        fw=check.FWSC.read_bytes()
        if check.sha(fw)!=check.EXPECTED_FW:
            raise RuntimeError('Actual FM-1_781 FWSC not pinned SHA')
        _,_,_,_,cls.app=inspect(fw,'FM-1_781')
        cls.raw=bytearray(cls.app[:len(cls.app.rstrip(b'\xff'))])
        cls.raw[check.CAPTION_OFFSET:check.CAPTION_OFFSET+len(check.OLD_CAPTION)]=check.OLD_CAPTION
        for offset,_ in check.IDENTITIES:
            cls.raw[offset:offset+8]=check.COMPILER_ID
        cls.raw[check.BANK_OFFSET]^=0x7F  # synthetic prebank placeholder

    def test_replays_only_canonical_postlink_edits(self):
        result=check.compare_linked_to_fwsc(bytes(self.raw),self.app)
        self.assertEqual(result['caption_site'],'0x81612')
        self.assertEqual(result['identity_sites'],['0x81024','0x81AC6'])
    def test_preserves_prebank_payload_independence(self):
        synthetic=bytearray(self.raw)
        synthetic[check.BANK_OFFSET+4096]^=0x50
        check.compare_linked_to_fwsc(bytes(synthetic),self.app)
    def test_fails_unexpected_byte_before_bank(self):
        synthetic=bytearray(self.raw);synthetic[0x880]^=1
        with self.assertRaisesRegex(ValueError,'before bank'):
            check.compare_linked_to_fwsc(bytes(synthetic),self.app)
    def test_fails_unexpected_byte_after_bank(self):
        synthetic=bytearray(self.raw);synthetic[0x81820]^=1
        with self.assertRaisesRegex(ValueError,'after bank'):
            check.compare_linked_to_fwsc(bytes(synthetic),self.app)
    def test_fails_wrong_identity_site(self):
        synthetic=bytearray(self.raw);synthetic[0x81024]=ord('X')
        with self.assertRaisesRegex(ValueError,'identity'):
            check.compare_linked_to_fwsc(bytes(synthetic),self.app)
    def test_fails_off_by_one_caption_predecessor_corruption(self):
        synthetic=bytearray(self.raw)
        synthetic[check.CAPTION_OFFSET-1]=ord('X')
        with self.assertRaisesRegex(ValueError,'caption predecessor'):
            check.compare_linked_to_fwsc(bytes(synthetic),self.app)
    def test_fails_off_by_one_caption_successor_corruption(self):
        synthetic=bytearray(self.raw)
        synthetic[check.CAPTION_OFFSET+len(check.NEW_CAPTION)]=ord('X')
        with self.assertRaisesRegex(ValueError,'caption successor'):
            check.compare_linked_to_fwsc(bytes(synthetic),self.app)
    def test_fails_wrong_caption(self):
        synthetic=bytearray(self.raw);synthetic[check.CAPTION_OFFSET]^=1
        with self.assertRaisesRegex(ValueError,'caption'):
            check.compare_linked_to_fwsc(bytes(synthetic),self.app)
    def test_fails_trailing_junk(self):
        app=bytearray(self.app);app[-1]=0x55
        with self.assertRaisesRegex(ValueError,'(size|non-FF)'):
            check.compare_linked_to_fwsc(bytes(self.raw),bytes(app))
    def test_firmware_contains_markers_and_exact_bank(self):
        self.assertEqual(check.sha(self.app[check.BANK_OFFSET:check.BANK_OFFSET+check.BANK_BYTES]),check.EXPECTED_BANK)
        for tok in (b'BB882 FIVE SECOND TAIL FADE 781',b'BB881 WET OUTPUT DECLICK 780',b'BB87 DUAL COMP 773'):
            self.assertEqual(self.app.count(tok),1)
if __name__=='__main__':unittest.main()
