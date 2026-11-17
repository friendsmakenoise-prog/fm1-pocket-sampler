"""B169 FM822: independent owner SHA pins, parent-only FWSC review guards.

Offline unit fixtures do not contain actual firmware: production CLI
requires original 699956B FM821 B165 and true B167 JieLi linked native,
ELF, generated source and receipt with exact SHA values.
"""
from __future__ import annotations
from pathlib import Path
import hashlib
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta169_fm822_audio_profiler_review_package as b

def sha(x):return hashlib.sha256(x).hexdigest()

class B169FM822ReviewOnly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def fake_native(length,identity,filler):
            bts=bytearray(bytes([filler])*length)
            bts[:4]=bytes.fromhex("04818000")
            bts[1024:1032]=identity
            bts[4096:4104]=identity
            return bytes(bts)
        cls.old=fake_native(b.OLD_NATIVE_LEN,b.OLD,0x12)
        cls.new=fake_native(b.NEW_NATIVE_LEN,b.PLACE,0x34)
        image=bytearray(bytes([0x56])*b.fw.FLASH)
        image[b.APP:b.BASE]=cls.old+b"\xff"*(b.BASE-b.APP-len(cls.old))
        cls.image=bytes(image)

    def splice(self,image=None,new=None,old_sha=None,new_sha=None):
        with patch.object(b,"OLD_NATIVE_SHA",old_sha or sha(self.old.replace(b.OLD,b.PLACE))), \
             patch.object(b,"NEW_NATIVE_SHA",new_sha or sha(self.new)):
            return b.splice_plain(self.image if image is None else image,
                                  self.new if new is None else new)

    def test_exact_real_owner_SHA_and_independent_FW822_firmware(self):
        self.assertEqual(b.OLD_FWSC_SHA,
          "3f1eca2a0971ed0895c23d3b957ea34b3026926a5c386b9e210dbe013b9e80a2")
        self.assertEqual(b.NEW_FWSC_SHA,
          "7752e9d50bd9ada1bd417c2276879216ddbd16590e7cdca834a210671a190793")
        self.assertEqual(b.OLD_NATIVE_SHA,
          "23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d")
        self.assertEqual(b.NEW_NATIVE_SHA,
          "65cf959cc45003ead07b43fae33be56d52475279abdbac1750db2aa23572f442")
        self.assertEqual(b.NEW_SOURCE_SHA,
          "239da18b979311baa75464ccea4df1a6250fd8b0d0b68850fb5ec02abf18fa0c")
        self.assertEqual(b.NEW_ELF_SHA,
          "dbfab4c00972359c80e085098677f49d9fa111db4ef4ba585f4d5bf1b958baf9")
        self.assertEqual((b.OLD,b.NEW,b.PLACE),
                         (b"FM-1_821",b"FM-1_822",b"FM-1_994"))
        self.assertEqual((b.OLD_NATIVE_LEN,b.NEW_NATIVE_LEN,b.GAP,b.FWSC_LEN),
                         (345904,346700,5268,699956))
        self.assertEqual(b.BBD1_SHA,
          "93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db")

    def test_real_native_only_generated_from_B167_owner_MAC_link(self):
        self.assertEqual(b.NATIVE_DIR,b.b167.DEST/("source-"+b.NEW_SOURCE_SHA))
        self.assertEqual(b.SOURCE_PATH,b.NATIVE_DIR/b.b167.SOURCE_NAME)
        self.assertEqual(b.NATIVE_PATH,b.NATIVE_DIR/b.drums.LINKED)
        self.assertEqual(b.ELF_PATH.name,"StageBK9_FM808_REVIEW_ONLY.elf")
        self.assertEqual(b.LINK_RECEIPT.name,"Beta167_FM821_Profiling_Link_Review.json")
        script=(ROOT/"scripts/beta169_fm822_audio_profiler_review_package.py").read_text()
        for anchor in (
            "sha(src)==NEW_SOURCE_SHA",
            "sha(native)==NEW_NATIVE_SHA",
            "sha(elf)==NEW_ELF_SHA",
            'report.get("ram_text_bytes")==10572',
            'report.get("drum_BBD1_gap_bytes")==GAP',
            'report.get("CPU_improvement_measured") is False',
            'report.get("flash_approved") is False',
            'native.count(drums.MARK)==1',
            'native.count(drums.previous.BRIDGE_MARK)==1',
        ):
            self.assertIn(anchor,script)

    def test_new_image_replaces_only_app_and_FF_padding(self):
        out=self.splice()
        self.assertEqual(out[:b.APP],self.image[:b.APP])
        self.assertEqual(out[b.BASE:],self.image[b.BASE:])
        self.assertEqual(out[b.APP:b.APP+b.NEW_NATIVE_LEN],
                         self.new.replace(b.PLACE,b.NEW))
        self.assertEqual(out[b.APP+b.NEW_NATIVE_LEN:b.BASE],b"\xff"*b.GAP)
        self.assertEqual(out[b.APP:b.BASE].count(b.NEW),2)
        self.assertEqual(out[b.APP:b.BASE].count(b.OLD),0)

    def test_original_BBD1_boot_and_other_assets_unmodified(self):
        out=self.splice()
        for begin,end in ((0,b.APP),(b.BASE,b.BANK_END),
                          (b.BANK_END,b.fw.FLASH)):
            self.assertEqual(out[begin:end],self.image[begin:end])
        self.assertEqual(len(out),b.fw.FLASH)

    def test_reject_modified_covered_parent_native_even_if_identity_remains(self):
        damaged=bytearray(self.image)
        damaged[b.APP+100]=0x43
        with self.assertRaisesRegex(b.Stop,"installed FM821 exact app"):
            self.splice(image=bytes(damaged))

    def test_reject_parent_nonblank_gap_and_changed_erase_window(self):
        damaged=bytearray(self.image)
        damaged[b.APP+b.OLD_NATIVE_LEN+7]=0
        with self.assertRaisesRegex(b.Stop,"erased gap"):
            self.splice(image=bytes(damaged))

    def test_reject_wrong_native_sha_length_and_prepromoted_identity(self):
        with self.assertRaisesRegex(b.Stop,"owner Mac linked profiler native"):
            self.splice(new_sha="0"*64)
        with self.assertRaisesRegex(b.Stop,"owner Mac linked profiler native"):
            self.splice(new=self.new[:-4])
        hacked=self.new.replace(b.PLACE,b.NEW,1)
        with self.assertRaisesRegex(b.Stop,"owner Mac linked profiler native"):
            self.splice(new=hacked,new_sha=sha(hacked))

    def test_reject_missing_app_region_or_parent_length(self):
        with self.assertRaisesRegex(b.Stop,"physical flash/JLFS original geometry"):
            self.splice(image=self.image[:-32])

    def test_full_FWSC_reparse_JLFS_CRC_UFW_byte_preservation_guards(self):
        code=(ROOT/"scripts/beta169_fm822_audio_profiler_review_package.py").read_text()
        for x in (
            "fw.parse(parent,OLD.decode())",
            'sha(old[BASE:BANK_END])==BBD1_SHA',
            "fw.set_jlfs_crc(result,0x4020,result[APP:be.CFG])",
            "fw.set_jlfs_crc(result,0x4000,result[0x4020:be.CFG+be.CFG_LEN])",
            "fw.rewrap(parent,logical,fw.encrypt_flash(plain),NEW.decode())",
            "sha(final)==NEW_FWSC_SHA",
            'fw.decrypt_flash(items[0]["raw"])==plain',
            '[i["raw"] for i in items[1:]]==[i["raw"] for i in olditems[1:]]',
            "all(i in allowed or APP<=i<BASE for i,(x,y) in",
            'sha(plain[BASE:BANK_END])==BBD1_SHA',
        ):
            self.assertIn(x,code)

    def test_original_companion_and_review_output_are_separate(self):
        self.assertIn("1.3.11 FM821 Complete.app",str(b.COMPANION))
        self.assertEqual(b.OLD_PARENT,b.b165.DEST/("fwsc-"+b.OLD_FWSC_SHA)/b.b165.TRIAL_NAME)
        self.assertNotEqual(b.DEST,b.b165.DEST)
        self.assertNotEqual(b.DEST,b.b167.DEST)
        self.assertEqual(b.FWSC_NAME,"FM822_Beta169_Audio_Phase_Profiler_REVIEW_ONLY_DO_NOT_FLASH.fwsc")
        self.assertIn("DO_NOT_FLASH",b.ZIP_NAME)
        code=(ROOT/"scripts/beta169_fm822_audio_profiler_review_package.py").read_text()
        self.assertIn('sha(raw)==OLD_FWSC_SHA',code)
        self.assertIn('"fm821_verified/"',code)
        self.assertIn("not path.is_symlink()",code)
        self.assertIn("existing B169 review output changed, do not overwrite",code)

    def test_production_builder_explicit_review_only_and_no_device_IO(self):
        code=(ROOT/"scripts/beta169_fm822_audio_profiler_review_package.py").read_text()
        for forbidden in ("mido.open_input(","mido.open_output(",
                          "ota_fwrite(","fl_erase(","usb_write(",
                          "M-UPGRADE(","send_firmware(","flash_device(",
                          "subprocess.run(","os.system("):
            self.assertNotIn(forbidden,code)
        for marker in ('a.package_review_only',
                       '"flash_approved":False',
                       '"physical_writes":False',
                       '"hardware_access":False',
                       'base.safe_write(path,data)',
                       'len(items)==len(olditems)==8'):
            self.assertIn(marker,code)

if __name__=="__main__":
    unittest.main()
