"""Native host-only parity tests for Beta124 BBD1 C parser.

No JieLi firmware link and no NOR/USB routines. This compiles the small
read-only C parser with host cc and exercises the exact Python image bytes.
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
sys.path.insert(0,str(ROOT/"companion"))
import bboy_beta124_drum_bank as drums

class Slot(ctypes.Structure):
    _fields_=[("data",ctypes.c_void_p),("rate_hz",ctypes.c_uint32),
              ("length",ctypes.c_uint32),("capacity",ctypes.c_uint32)]
class Image(ctypes.Structure):
    _fields_=[("slot",Slot*16),("valid",ctypes.c_uint8)]

class BBD1CParity(unittest.TestCase):
    def test_host_c_parser_matches_python_image_and_rejects_damage(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("host C compiler unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            src=ROOT/"hardware/ac791n/project/beta124_drum_image.c"
            mac=sys.platform=="darwin"
            lib=Path(tmp)/("b124_native.dylib" if mac else "b124_native.so")
            flags=["-dynamiclib","-fPIC"] if mac else ["-shared","-fPIC"]
            subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra",
                            "-Werror",*flags,str(src),
                            "-o",str(lib)],check=True,capture_output=True,text=True)
            native=ctypes.CDLL(str(lib))
            native.b124_drum_validate.argtypes=[
                ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(Image)]
            native.b124_drum_validate.restype=ctypes.c_int
            native.b124_physical_key_to_voice.argtypes=[ctypes.c_uint]
            native.b124_physical_key_to_voice.restype=ctypes.c_uint
            for key in range(1,17):
                self.assertEqual(native.b124_physical_key_to_voice(key),
                                 drums.KEY_TO_VOICE[key-1])
            self.assertEqual(native.b124_physical_key_to_voice(0),0xffffffff)
            self.assertEqual(native.b124_physical_key_to_voice(17),0xffffffff)
            kit=drums.Kit([bytes([i+1])*n
                for i,n in enumerate(drums.ORIGINAL_LENGTHS)])
            raw=drums.image_from_kit(kit)
            def check(blob):
                buf=ctypes.create_string_buffer(blob)
                image=Image()
                value=native.b124_drum_validate(
                    ctypes.addressof(buf),len(blob),ctypes.byref(image))
                return value,image
            result,parsed=check(raw)
            self.assertEqual(result,0)
            self.assertEqual(parsed.valid,1)
            self.assertEqual([s.length for s in parsed.slot],
                             list(drums.ORIGINAL_LENGTHS))
            self.assertEqual([s.rate_hz for s in parsed.slot],list(drums.RATES))
            for offset in [0,24,28,4096,8192,229375]:
                altered=bytearray(raw);altered[offset]^=1
                result,parsed=check(bytes(altered))
                self.assertNotEqual(result,0,f"C accepted corrupted byte {offset}")
                self.assertEqual(parsed.valid,0)

if __name__=="__main__":unittest.main()
