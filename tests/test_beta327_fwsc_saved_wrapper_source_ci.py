"""B327 review-only wrapper source and optional exact owner ZIP reproduction."""
from __future__ import annotations
import hashlib,json,sys,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta327_fm858_b326_fwsc_saved_wrapper_review as b327
import beta315_fm858_timer_fwsc_candidate_review as b315

class B327Wrapper(unittest.TestCase):
    def test_exact_pins_reproducibility_and_nonflash(self):
        self.assertEqual(b327.B317_SHA,
            "ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5")
        self.assertEqual(b327.B326_SHA,
            "327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec")
        self.assertEqual(b327.B317_FWSC_SHA,
            "9adec1c0e9fba31ba700a2ec035b5f879e739152c6f2cbfda3e8bef076a45a57")
        self.assertEqual(b327.B327_FWSC_SHA,
            "038e0745b1d79bd58b29fd1f0613812125fef612e0a16752d6cc11154f7465a4")
        self.assertEqual(b327.B326_NATIVE_SHA,
            "e84cc0b02ee298da13c80732342ab8336eb02ed63c4482b852362f6ee1b8cc7f")
        self.assertEqual(b327.NATIVE_BYTES,185128)
        self.assertEqual(b327.FM857_OCCUPIED,185180)
        self.assertNotIn(".fwsc",b327.OUTPUT)
        script=(ROOT/"scripts/beta327_fm858_b326_fwsc_saved_wrapper_review.py").read_text()
        for statement in ("oldfw==z317.read(B317_FWSC)",
                          "sha(fw)==B327_FWSC_SHA",
                          "b315.package(native,data,app_bytes=NATIVE_BYTES)",
                          "b315.codec.decrypt_flash",
                          "new_plain[b315.FIRST_BANK:]==old_plain[b315.FIRST_BANK:]",
                          "manufacturer_VM_overlaps_journal=True",
                          "flash_approved=False",
                          "hardware_trial_approved=False",
                          "device_access=False",
                          "report.pop(stale,None)"):
            self.assertIn(statement,script)

    def test_real_accepted_B317_B326_positive_control_when_present(self):
        roots=(ROOT/"hardware/ac791n/build",Path.home()/"Downloads",Path("/mnt/data"))
        options=[]
        for name,want in ((b327.B317,b327.B317_SHA),(b327.B326,b327.B326_SHA)):
            correct=[base/name for base in roots if (base/name).is_file()
                     and hashlib.sha256((base/name).read_bytes()).hexdigest()==want]
            if not correct:
                self.skipTest("Exact owner B317/B326 source ZIPs not in generic CI")
            options.append(correct[0])
        with zipfile.ZipFile(options[0]) as z317,zipfile.ZipFile(options[1]) as z326:
            firmware,receipt=b327.generate(z317,z326)
            self.assertEqual(hashlib.sha256(firmware).hexdigest(),b327.B327_FWSC_SHA)
            self.assertTrue(receipt["original_B317_FWSC_reproduced_bit_exact"])
            self.assertTrue(receipt["decoded_flash_changes_only_app_and_two_jlfs_crcs"])
            self.assertTrue(receipt["seven_nonflash_ufw_members_byte_identical"])
            self.assertEqual(receipt["new_B327_candidate_fwsc_sha256"],b327.B327_FWSC_SHA)
            self.assertEqual(receipt["saved_FM857_executable_headroom_bytes"],52)
            self.assertFalse(receipt["flash_approved"])
            self.assertFalse(receipt["hardware_trial_approved"])
            self.assertFalse(receipt["actual_user_hardware_NOR_bank_readback_verified"])
            self.assertNotIn("source_owner_b314_zip_sha256",receipt)
            bad=bytearray(firmware)
            bad[0]^=1
            with self.assertRaisesRegex(ValueError,"CRC"):
                b315.codec.parse(bytes(bad),b315.VERSION)
            with self.assertRaisesRegex(ValueError,"exact saved FM857"):
                b327.inputs(type("B",(),{"read":lambda _,name:b"bad"})())
if __name__=="__main__":unittest.main()
