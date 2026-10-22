"""Regression of FM-1_994 -> FM-1_779 linker/package identity handoff."""
from __future__ import annotations
import runpy,unittest,zipfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ns=runpy.run_path(str(ROOT/'scripts/report-beta880-linked-resources.py'),run_name='audit_import_only')
compare=ns['compare_prebank_to_packed_app']
normalise=ns['apply_historical_caption_fixes']
identity=ns['apply_pinned_identity_repack']
LOC=ns['IDENTITY_SITES']
SRC=ns['SOURCE_ID'];DEST=ns['TARGET_ID']
BANK_OFF=ns['BANK_OFF'];BANK_SIZE=ns['BANK_SIZE'];APP_SLOT=ns['APP_SLOT']
OLD=ns['OLD_CAPTION'];NEW=ns['NEW_CAPTION'];MARKER=ns['SIX_NOTE_MARKER']


def synthetic():
    # Authenticated firmware-like string layout, with a 13-byte caption after
    # the bank, exact two original 994 strings and alternate ROM bank.
    image=bytearray(b'\x33'*(APP_SLOT-16384))
    label=0x815EA
    image[label:label+len(OLD)]=OLD
    image[label+100:label+100+len(MARKER)]=MARKER
    for off,prefix in LOC:
        image[off-len(prefix):off]=prefix
        image[off:off+8]=SRC
    target,desc=normalise(bytes(image))
    image2=bytearray(target)
    for off,_ in LOC:image2[off:off+8]=DEST
    image2[BANK_OFF:BANK_OFF+BANK_SIZE]=b'\xA1'*BANK_SIZE
    app=bytes(image2)+b'\xff'*(APP_SLOT-len(image2))
    return bytes(image),app,label


class IdentityAudit(unittest.TestCase):
    def test_full_historical_roundtrip(self):
        image,app,label=synthetic()
        result=compare(image,app)
        self.assertEqual(result['caption']['caption_offset'],label)
        self.assertEqual(result['identities']['identity_sites'],[f'0x{p:05X}' for p,_ in LOC])
    def test_reproduced_user_error_only_identity(self):
        img,app,_=synthetic()
        captioned,_=normalise(img)
        off=LOC[0][0]
        self.assertEqual((captioned[off+5],app[off+5]),(0x39,0x37))
        renamed,_=identity(captioned,app)
        self.assertEqual(renamed[off:off+8],DEST)
    def test_extra_compiler_identity_rejected(self):
        img,app,_=synthetic();data=bytearray(img);data[600:608]=SRC
        with self.assertRaisesRegex(SystemExit,'raw linker image has unexpected'):
            compare(bytes(data),app)
    def test_missing_or_changed_site_rejected(self):
        img,app,_=synthetic();data=bytearray(img);data[LOC[1][0]+2]^=1
        with self.assertRaisesRegex(SystemExit,'identity'):
            compare(bytes(data),app)
    def test_context_modified_rejected(self):
        img,app,_=synthetic();data=bytearray(app);data[LOC[0][0]-1]^=1
        with self.assertRaisesRegex(SystemExit,'identity site context'):
            compare(img,bytes(data))
    def test_unrelated_byte_change_not_masked(self):
        img,app,_=synthetic();data=bytearray(app);data[0x81800]^=1
        with self.assertRaisesRegex(SystemExit,'unexpected difference'):
            compare(img,bytes(data))
    def test_sample_bank_change_outside_allowed_rejected(self):
        img,app,_=synthetic();data=bytearray(app);data[BANK_OFF-1]^=1
        with self.assertRaisesRegex(SystemExit,'compiled app mismatch before sample bank'):
            compare(img,bytes(data))
    def test_no_flash_or_sdk_operations(self):
        s=(ROOT/'scripts/report-beta880-linked-resources.py').read_text()
        for forbidden in ('ota_fwrite(', 'fl_erase(', 'fl_prog(', 'serial.Serial(', 'mido.open_output(', 'subprocess.run('):
            self.assertNotIn(forbidden,s)
    def test_uploaded_production_firmware_identity_contract(self):
        # The full project build is not needed to test a packaged FWSC; this
        # optional Mac-specific check is run only where the compiled output exists.
        build=ROOT/'hardware/ac791n/build'
        fw=build/'FM1_BBoy_Beta880_MemoryRecovery_FM-1_779_REVIEW_ONLY.fwsc'
        if not fw.is_file():self.skipTest('FM-1_779 firmware only present on Mac build')
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
        from beta71_stage_d_finalize import inspect
        _,_,_,_,app=inspect(fw.read_bytes(),'FM-1_779')
        self.assertEqual(app.count(DEST),2)
        for off,prefix in LOC:
            self.assertEqual(app[off-len(prefix):off],prefix)
            self.assertEqual(app[off:off+8],DEST)

if __name__=='__main__':unittest.main()
