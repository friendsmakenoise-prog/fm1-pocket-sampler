"""Host-only negative tests for the FM-1_780 postlink resource attestation.
No SDK, hardware, flashing or third-party packages required.
"""
import importlib.util
import pathlib
import unittest

FILE=pathlib.Path(__file__).resolve().parents[1]/'scripts/report-beta881-linked-resources.py'
spec=importlib.util.spec_from_file_location('audit881',FILE)
audit=importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

def fixtures(caption=b'POLY 6 NOTES\0'):
    assert len(caption)==13
    image=bytearray(b'\xff'*563576)
    # Real addresses and contexts recovered independently from uploaded 780 FWSC.
    image[audit.CAPTION_SITE:audit.CAPTION_SITE+13]=caption
    image[0x815F8:0x815F8+11]=audit.SIX_NOTE_MARKER
    for off,prefix in audit.IDENTITY_SITES:
        image[off-len(prefix):off]=prefix
        image[off:off+8]=audit.SOURCE_ID
    image[audit.BANK_OFF:audit.BANK_OFF+audit.BANK_SIZE]=b'A'*audit.BANK_SIZE
    pkg=bytearray(image+b'\xff'*(audit.APP_SLOT-len(image)))
    pkg[audit.CAPTION_SITE:audit.CAPTION_SITE+13]=b'\x00'*13
    for off,prefix in audit.IDENTITY_SITES:pkg[off:off+8]=audit.TARGET_ID
    pkg[audit.BANK_OFF:audit.BANK_OFF+audit.BANK_SIZE]=b'B'*audit.BANK_SIZE
    return bytes(image),bytes(pkg)

class Audit881Tests(unittest.TestCase):
    def test_exact_layout_pins(self):
        self.assertEqual(audit.BANK_OFF,0x4846f)
        self.assertEqual(audit.CAPTION_SITE,0x815c6)
        self.assertEqual([x for x,_ in audit.IDENTITY_SITES],[0x80fd8,0x81a7a])
        self.assertEqual(audit.EXPECTED_FW,'6c878ab27fe3c642a0145c6160e4437f7a5d5b178d0a61471f9132a43c4002ef')

    def test_valid_compiler_six_notes_caption(self):
        raw,pkg=fixtures()
        data=audit.compare_prebank_to_packed_app(raw,pkg)
        self.assertEqual(data['caption_offset'],audit.CAPTION_SITE)
        self.assertFalse(data['old_label_was_present'])

    def test_historical_two_notes_caption(self):
        raw,pkg=fixtures(b'POLY 2 NOTES\0')
        data=audit.compare_prebank_to_packed_app(raw,pkg)
        self.assertTrue(data['old_label_was_present'])

    def test_full_sample_swap_legal(self):
        raw,pkg=fixtures()
        self.assertEqual(audit.compare_prebank_to_packed_app(raw,pkg)['identities']['firmware_id'],'FM-1_780')

    def test_code_corruption_rejected(self):
        raw,pkg=fixtures()
        bad=bytearray(pkg);bad[0x400]=0
        with self.assertRaisesRegex(SystemExit,'compiled app mismatch before sample bank'):
            audit.compare_prebank_to_packed_app(raw,bytes(bad))

    def test_hidden_change_after_bank_rejected(self):
        raw,pkg=fixtures()
        bad=bytearray(pkg);bad[0x81B30]=3
        with self.assertRaisesRegex(SystemExit,'unexpected difference after allowed caption fixes'):
            audit.compare_prebank_to_packed_app(raw,bytes(bad))

    def test_extra_identity_rejected(self):
        raw,pkg=fixtures()
        bad=bytearray(pkg);bad[1000:1008]=audit.TARGET_ID
        with self.assertRaisesRegex(SystemExit,'identity multiplicity'):
            audit.compare_prebank_to_packed_app(raw,bytes(bad))

    def test_modified_identity_site_rejected(self):
        raw,pkg=fixtures()
        bad=bytearray(pkg);bad[0x80FD8:0x80FE0]=b'FM-1_780' # no change here
        bad[0x80FD8:0x80FE0]=b'FM-1_779'
        with self.assertRaisesRegex(SystemExit,'product identity multiplicity'):
            audit.compare_prebank_to_packed_app(raw,bytes(bad))

    def test_relocated_caption_rejected(self):
        raw,pkg=fixtures()
        bad=bytearray(raw)
        bad[audit.CAPTION_SITE:audit.CAPTION_SITE+13]=b'\xff'*13
        bad[0x81500:0x8150D]=audit.NEW_CAPTION
        with self.assertRaisesRegex(SystemExit,'caption relocated unexpectedly'):
            audit.compare_prebank_to_packed_app(bytes(bad),pkg)

    def test_bad_identity_context_rejected(self):
        raw,pkg=fixtures()
        bad=bytearray(raw);bad[0x80FCD]=0
        with self.assertRaisesRegex(SystemExit,'identity site context changed'):
            audit.compare_prebank_to_packed_app(bytes(bad),pkg)

    def test_unexpected_app_tail_rejected(self):
        raw,pkg=fixtures()
        bad=bytearray(pkg);bad[-1]=0
        with self.assertRaisesRegex(SystemExit,'unexpected non-FF bytes'):
            audit.compare_prebank_to_packed_app(raw,bytes(bad))

    def test_source_and_final_fwsc_hashes_from_review_bundle(self):
        # Source fixture not distributed; on the user's Mac these are the
        # downloaded and independently preflighted .fwsc and final generated C.
        if not audit.FIRMWARE.exists() or not audit.SOURCE.exists():
            self.skipTest('pinned Mac build artefacts not present in standalone test folder')
        self.assertEqual(audit.sha(audit.FIRMWARE.read_bytes()),audit.EXPECTED_FW)
        self.assertEqual(audit.sha(audit.SOURCE.read_bytes()),audit.EXPECTED_SOURCE)

if __name__=='__main__':unittest.main()
