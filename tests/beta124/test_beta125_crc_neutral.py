"""Beta125 CRC-neutral BBD1 app-tail proof: host Python and native C parity.

Every operation is local memory: no USB, NOR, M-UPGRADE or app installer.
"""
from __future__ import annotations
import ctypes
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta125_crc_neutral_drum as trial
import bboy_beta124_drum_bank as drums

class Slot(ctypes.Structure):
    _fields_=[("data",ctypes.c_void_p),("rate_hz",ctypes.c_uint32),
              ("length",ctypes.c_uint32),("capacity",ctypes.c_uint32)]
class Image(ctypes.Structure):
    _fields_=[("slot",Slot*16),("valid",ctypes.c_uint8)]

def sample_kit():
    return drums.Kit([bytes([i+1])*n for i,n in enumerate(drums.ORIGINAL_LENGTHS)])

def app_fixture():
    before=sample_kit()
    oldbank=drums.image_from_kit(before)
    app=(b"\xa5"*(trial.BASE-trial.APP)+oldbank+
         b"\xff"*(trial.APP_END-trial.END))
    assert len(app)==trial.APP_END-trial.APP
    return before,app

class CRCNeutralHost(unittest.TestCase):
    def test_one_pad_preserves_both_crc_levels_and_other_15_samples(self):
        before,app=app_fixture()
        for key in (1,8,16):
            voice=drums.KEY_TO_VOICE[key-1]
            edited=before.replace_key(key,bytes([0x32])*1000,"NEW")
            output,report=trial.make_crc_neutral(app,edited,key)
            self.assertEqual(trial.crc16(output),trial.crc16(app))
            self.assertEqual(report["physical_key"],key)
            self.assertEqual(report["internal_voice"],voice)
            self.assertTrue(report["crc16_unchanged"])
            self.assertFalse(report["live_nor_transfer_enabled"])
            self.assertFalse(report["power_loss_atomic"])
            self.assertEqual(app[:trial.BASE-trial.APP],
                             output[:trial.BASE-trial.APP])
            self.assertEqual(app[trial.END-trial.APP:],
                             output[trial.END-trial.APP:])
            oldbank=app[trial.BASE-trial.APP:trial.END-trial.APP]
            newbank=output[trial.BASE-trial.APP:trial.END-trial.APP]
            self.assertEqual(len(trial.inspect_neutral(newbank)["pads"]),16)
            for index,a,b in trial.pad_regions():
                if index!=voice:self.assertEqual(oldbank[a:b],newbank[a:b])
            with self.assertRaises(drums.DrumError):
                drums.inspect_image(newbank) # current FM814 cannot read BN25
            # Same CRC16 stays unchanged even with a fixed outer prefix/trailer.
            oldarea=b"header"+app+b"config"
            newarea=b"header"+output+b"config"
            self.assertEqual(trial.crc16(oldarea),trial.crc16(newarea))

    def test_fail_closed_on_two_changed_voices_and_bad_original(self):
        before,app=app_fixture()
        with self.assertRaisesRegex(trial.Stop,"unchanged"):
            trial.make_crc_neutral(app,before,1)
        changed=before.replace_key(1,b"\x24"*1000).replace_key(2,b"\x25"*1000)
        with self.assertRaisesRegex(trial.Stop,"unselected voice"):
            trial.make_crc_neutral(app,changed,1)
        broken=bytearray(app)
        broken[trial.BASE-trial.APP+trial.SECTOR+13]^=1
        with self.assertRaises(drums.DrumError):
            trial.make_crc_neutral(bytes(broken),changed,1)
        with self.assertRaisesRegex(trial.Stop,"valid .bbdk kit"):
            trial.make_crc_neutral(app,changed,0)

    def test_nonce_and_header_tamper_rejected_without_relaxing_audio(self):
        before,app=app_fixture()
        output,_=trial.make_crc_neutral(app,before.replace_key(1,b"\xaa"*1000),1)
        image=output[trial.BASE-trial.APP:trial.END-trial.APP]
        for offset in (trial.SECTOR+32,trial.SECTOR+28,trial.SECTOR+48,
                       2*trial.SECTOR, len(image)-1):
            changed=bytearray(image);changed[offset]^=1
            with self.assertRaises((trial.Stop,drums.DrumError),msg=str(offset)):
                trial.inspect_neutral(bytes(changed))

    def test_second_and_third_updates_preserve_same_app_crc(self):
        kit,baseline=app_fixture()
        first=kit.replace_key(1,b"\x73"*1000,"FIRST")
        app1,proof1=trial.make_crc_neutral(baseline,first,1)
        second=first.replace_key(2,b"\x44"*800,"SECOND")
        app2,proof2=trial.make_crc_neutral(app1,second,2)
        third=second.replace_key(8,b"\x55"*900,"THIRD")
        app3,proof3=trial.make_crc_neutral(app2,third,8)
        self.assertEqual(trial.crc16(baseline),trial.crc16(app1))
        self.assertEqual(trial.crc16(app1),trial.crc16(app2))
        self.assertEqual(trial.crc16(app2),trial.crc16(app3))
        self.assertEqual(proof2["old_bank_sha256"],proof1["new_bank_sha256"])
        self.assertEqual(proof3["old_bank_sha256"],proof2["new_bank_sha256"])
        self.assertEqual(len(trial.inspect_compatible(
            app3[trial.BASE-trial.APP:trial.END-trial.APP])["pads"]),16)
        self.assertFalse(proof3["power_loss_atomic"])

    def test_damaged_bn25_prior_header_is_not_accepted_as_legacy(self):
        kit,app=app_fixture()
        changed,_=trial.make_crc_neutral(app,kit.replace_key(1,b"\x90"*1000),1)
        offset=trial.BASE-trial.APP
        corrupted=bytearray(changed)
        corrupted[offset+trial.SECTOR+trial.MARKER_OFFSET]^=1
        with self.assertRaises((drums.DrumError,trial.Stop)):
            trial.make_crc_neutral(bytes(corrupted),
                kit.replace_key(1,b"\x90"*1000).replace_key(2,b"\x80"*800),2)

    def test_native_c_accepts_neutral_header_and_rejects_corruption(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("host compiler unavailable")
        before,app=app_fixture()
        new,_=trial.make_crc_neutral(app,before.replace_key(1,b"\xfd"*1000),1)
        bank=new[trial.BASE-trial.APP:trial.END-trial.APP]
        with tempfile.TemporaryDirectory() as tmp:
            lib=Path(tmp)/("parser.dylib" if sys.platform=="darwin" else "parser.so")
            args=["-dynamiclib","-fPIC"] if sys.platform=="darwin" else ["-shared","-fPIC"]
            subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",
                    *args,str(ROOT/"hardware/ac791n/project/beta124_drum_image.c"),
                    "-o",str(lib)],check=True,capture_output=True,text=True)
            native=ctypes.CDLL(str(lib))
            native.b124_drum_validate.argtypes=[
                ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(Image)]
            native.b124_drum_validate.restype=ctypes.c_int
            def result(data):
                buf=ctypes.create_string_buffer(data)
                info=Image()
                rc=native.b124_drum_validate(
                    ctypes.addressof(buf),len(data),ctypes.byref(info))
                return rc,info
            self.assertEqual(result(bank)[0],0)
            self.assertEqual(result(bank)[1].valid,1)
            for offset in (trial.SECTOR+28,trial.SECTOR+32,trial.SECTOR+50,8192):
                altered=bytearray(bank);altered[offset]^=1
                self.assertNotEqual(result(bytes(altered))[0],0)
            legacy=app[trial.BASE-trial.APP:trial.END-trial.APP]
            self.assertEqual(result(legacy)[0],0)

if __name__=="__main__":
    unittest.main()
