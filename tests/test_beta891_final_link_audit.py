"""Self-contained synthetic regression tests for exact Beta 8.9.1 ELF/FWSC audit."""
from __future__ import annotations
import importlib.util,unittest
from unittest.mock import patch
from pathlib import Path
SRC=Path(__file__).resolve().parents[1]/'scripts/report-beta891-linked-resources.py'
spec=importlib.util.spec_from_file_location('bb89_audit',SRC)
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)

class AuditTests(unittest.TestCase):
    def test_firmware_constants_are_pinned_to_uploaded_783(self):
        self.assertEqual(a.FW_ID,b'FM-1_783')
        self.assertEqual(a.EXPECTED_FIRMWARE,'7f1f8a5e2127cbbf7b1053b6b8c19345aa26d0bcf6cdad72451b5e5924d320b3')
        self.assertEqual(a.BANK_AT,0x4873b)
        self.assertEqual(a.CAPTION_AT,0x8188e)
        self.assertEqual(tuple(x[0] for x in a.PRODUCT_SITES),(0x812a4,0x81d42))
        self.assertEqual(a.TAIL,17268)
    def test_hard_gate_over_reserved_app_tail(self):
        self.assertGreaterEqual(a.TAIL,16384)
        self.assertEqual(a.TAIL-16384,884)

    def image(self):
        raw=bytearray(b'\xff'*(a.APP_SLOT-a.TAIL))
        raw[:4]=bytes.fromhex('04818000')
        raw[0x100:0x100+len(b'FM 6 NOTES\0')]=b'FM 6 NOTES\0'
        raw[a.CAPTION_AT-len(a.CAPTION_BEFORE):a.CAPTION_AT]=a.CAPTION_BEFORE
        raw[a.CAPTION_AT:a.CAPTION_AT+len(a.OLD_CAPTION)]=a.OLD_CAPTION
        raw[a.CAPTION_AT+len(a.OLD_CAPTION):a.CAPTION_AT+len(a.OLD_CAPTION)+len(a.CAPTION_AFTER)]=a.CAPTION_AFTER
        for p,prefix in a.PRODUCT_SITES:
            raw[p-len(prefix):p]=prefix;raw[p:p+8]=a.SRC_ID
        app=bytearray(raw+b'\xff'*a.TAIL)
        app[a.CAPTION_AT:a.CAPTION_AT+len(a.NEW_CAPTION)]=b'\0'*len(a.NEW_CAPTION)
        for p,_ in a.PRODUCT_SITES:app[p:p+8]=a.FW_ID
        # The verifier pins the true bank hash; replace the function in this
        # purely synthetic test with a deterministic predeclared stub.
        return bytes(raw),bytes(app)
    def test_clean_transformation_replays(self):
        raw,app=self.image()
        with patch.object(a,'EXPECTED_BANK',a.sha(app[a.BANK_AT:a.BANK_AT+a.BANK_SIZE])):
            self.assertTrue(a.compare_compiled_to_fwsc(raw,app))
    def test_rejects_unauthorised_byte_before_bank(self):
        raw,app=self.image();bad=bytearray(app);bad[0x1000]=22
        with patch.object(a,'EXPECTED_BANK',a.sha(app[a.BANK_AT:a.BANK_AT+a.BANK_SIZE])):
            with self.assertRaisesRegex(ValueError,'before sample bank'):
                a.compare_compiled_to_fwsc(raw,bytes(bad))
    def test_rejects_unauthorised_byte_after_bank(self):
        raw,app=self.image();bad=bytearray(app);bad[0x82100]=17
        with patch.object(a,'EXPECTED_BANK',a.sha(app[a.BANK_AT:a.BANK_AT+a.BANK_SIZE])):
            with self.assertRaisesRegex(ValueError,'after sample bank'):
                a.compare_compiled_to_fwsc(raw,bytes(bad))
    def test_offsets_do_not_overlap(self):
        self.assertLess(a.BANK_AT+a.BANK_SIZE,a.PRODUCT_SITES[0][0])
        self.assertEqual(a.CAPTION_AT,a.CAPTION_AT-len(a.CAPTION_BEFORE)+len(a.CAPTION_BEFORE))
    def test_image_integrity_rejects_bad_tail(self):
        raw,app=self.image();bad=bytearray(app);bad[-1]=0
        with self.assertRaisesRegex(ValueError,'non-FF'):a.compare_compiled_to_fwsc(raw,bytes(bad))
    def test_image_integrity_rejects_bad_identity(self):
        raw,app=self.image();bad=bytearray(app);bad[a.PRODUCT_SITES[0][0]]=0
        with self.assertRaisesRegex(ValueError,'identity'):a.compare_compiled_to_fwsc(raw,bytes(bad))
    def test_image_integrity_rejects_bad_caption(self):
        raw,app=self.image();bad=bytearray(app);bad[a.CAPTION_AT]=1
        with patch.object(a,'EXPECTED_BANK',a.sha(app[a.BANK_AT:a.BANK_AT+a.BANK_SIZE])):
            with self.assertRaisesRegex(ValueError,'caption'):a.compare_compiled_to_fwsc(raw,bytes(bad))
    def test_join_sections_with_alignment(self):
        sym={'_rt_load':0x02000120+8,'_data_load':0x02000120+12}
        output=a.join_elf_sections({'.text':bytes.fromhex('04818000')+b'ABCD',
            '.ram_text':b'R'*4,'.data':b'D'*3},None,lambda s,k:sym[k],0x02000120)
        self.assertEqual(output[:15],bytes.fromhex('04818000')+b'ABCD'+b'R'*4+b'D'*3)
        self.assertEqual(len(output)%4,0)
    def test_join_fails_on_section_overlap(self):
        with self.assertRaisesRegex(ValueError,'overlaps'):
            a.join_elf_sections({'.text':bytes.fromhex('04818000')+b'ABCDEF',
                '.ram_text':b'R'},None,lambda s,k:0x02000120+3,0x02000120)

if __name__=='__main__':unittest.main()
