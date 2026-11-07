"""Host-compile REAL FM813 drum bridge and simulate one 16-pad boot mount.

Unlike static source inspection, this exercises the same embedded
BBD1 validator, pointer switching, length switching and ROM fallback
code that the FM813 linked source will include. Still NO HARDWARE.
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
import bboy_beta124_drum_bank as bank

class FM813BootMountTests(unittest.TestCase):
    def test_valid_bbd1_mounts_all_16_or_exactly_falls_back(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("C compiler unavailable")
        with tempfile.TemporaryDirectory() as folder:
            src=ROOT/"tests/beta124/fm813_app_bridge_host.c"
            lib=Path(folder)/("fm813_bridge.dylib" if sys.platform=="darwin" else "fm813_bridge.so")
            flags=["-dynamiclib","-fPIC"] if sys.platform=="darwin" else ["-shared","-fPIC"]
            subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra",
                "-Werror",*flags,
                "-I"+str(ROOT/"hardware/ac791n/project"),
                str(src),"-o",str(lib)],check=True,capture_output=True,text=True)
            native=ctypes.CDLL(str(lib))
            native.b124_host_reset.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
            native.b124_host_reset.restype=None
            for fn in ("b124_host_set_flash_ok","b124_host_set_bad_raw",
                       "b124_host_set_encoded_raw",
                       "b124_host_length","b124_host_first_byte","b124_host_is_rom"):
                getattr(native,fn).argtypes=[ctypes.c_uint]
                getattr(native,fn).restype=ctypes.c_uint if fn.startswith("b124_host_") else None
            native.b124_host_mount.argtypes=[]
            native.b124_host_mount.restype=ctypes.c_int
            native.b124_host_wdt_feeds.argtypes=[]
            native.b124_host_wdt_feeds.restype=ctypes.c_uint
            kit=bank.Kit([bytes([i+2])*n for i,n in enumerate(bank.ORIGINAL_LENGTHS)])
            # First drum physically mapped from pad 1 to internal voice 7.
            edited=kit.replace_key(1,b"\x99"*125,"TEST KICK")
            raw=bank.image_from_kit(edited)
            blob=ctypes.create_string_buffer(raw)
            def reset(data=raw):
                copy=ctypes.create_string_buffer(data)
                native.b124_host_reset(ctypes.addressof(copy),len(data))
            reset()
            self.assertEqual(native.b124_host_mount(),1)
            self.assertGreaterEqual(native.b124_host_wdt_feeds(),16)
            for i in range(16):
                self.assertEqual(native.b124_host_is_rom(i),0)
                self.assertEqual(native.b124_host_length(i),len(edited.samples[i]))
                self.assertEqual(native.b124_host_first_byte(i),edited.samples[i][0])
            self.assertEqual(native.b124_host_length(7),125)
            self.assertEqual(native.b124_host_first_byte(7),0x99)
            # Actual app.bin raw SPI below 0x93000 is encrypted, while
            # CPU-mapped XIP is decrypted. The original BBD1 still mounts.
            reset()
            native.b124_host_set_encoded_raw(1)
            self.assertEqual(native.b124_host_mount(),1)
            self.assertEqual(native.b124_host_length(7),125)
            self.assertEqual(native.b124_host_first_byte(7),0x99)
            # Corrupt encrypted physical SPI bytes must be refused.
            reset()
            native.b124_host_set_encoded_raw(1)
            native.b124_host_set_bad_raw(1)
            self.assertEqual(native.b124_host_mount(),0)
            self.assertTrue(all(native.b124_host_is_rom(i)==1 for i in range(16)))
            # Bad header/bank checksum -> ALL original pointers/lengths stay.
            bad=bytearray(raw);bad[8192]^=1
            reset(bytes(bad))
            self.assertEqual(native.b124_host_mount(),0)
            for i in range(16):
                self.assertEqual(native.b124_host_is_rom(i),1)
                self.assertEqual(native.b124_host_length(i),1)
                self.assertEqual(native.b124_host_first_byte(i),i+1)
            # Unreliable raw-vs-XIP flash -> original ROM safe.
            reset()
            native.b124_host_set_bad_raw(1)
            self.assertEqual(native.b124_host_mount(),0)
            self.assertTrue(all(native.b124_host_is_rom(i)==1 for i in range(16)))
            # Missing JEDEC flash permission -> original ROM safe.
            reset()
            native.b124_host_set_flash_ok(0)
            self.assertEqual(native.b124_host_mount(),0)
            self.assertTrue(all(native.b124_host_is_rom(i)==1 for i in range(16)))
            # Erased bank -> original ROM safe.
            reset(b"\xff"*bank.TOTAL_BYTES)
            self.assertEqual(native.b124_host_mount(),0)
            self.assertTrue(all(native.b124_host_is_rom(i)==1 for i in range(16)))

if __name__=="__main__":unittest.main()
