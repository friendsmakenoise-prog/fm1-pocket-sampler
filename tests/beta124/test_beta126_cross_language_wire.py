"""Verify Companion FM816 SysEx framing against ACTUAL compiled C receiver.

No MIDI/device IO, no NOR writes and no firmware packaging.
The host C shim returns READ data from a synthetic deterministic 32B map,
while all op parsing/checksums remain the production C implementation.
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
sys.path[:0]=[str(ROOT/"companion")]
import bboy_beta126_drum_wire as wire

NATIVE=ROOT/"tests/beta124/beta126_python_c_wire_bridge.c"
HEADER=ROOT/"hardware/ac791n/project/beta126_drum_wire_core.h"

class FM816HostNativeWireParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc=shutil.which("cc") or shutil.which("clang")
        if not cc:raise unittest.SkipTest("No native host C compiler")
        cls.tmp=tempfile.TemporaryDirectory()
        lib=Path(cls.tmp.name)/("b126_py_c.dylib" if sys.platform=="darwin" else "b126_py_c.so")
        args=["-dynamiclib","-fPIC"] if sys.platform=="darwin" else ["-shared","-fPIC"]
        build=subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra",
                              "-Werror",*args,"-I",str(HEADER.parent),
                              str(NATIVE),"-o",str(lib)],
                             capture_output=True,text=True)
        if build.returncode!=0:
            cls.tmp.cleanup()
            raise AssertionError("FM816 native codec failed to compile:\n"+build.stderr)
        cls.native=ctypes.CDLL(str(lib))
        cls.native.b126_test_reset.argtypes=[]
        cls.native.b126_test_reset.restype=None
        cls.native.b126_test_exchange.argtypes=[ctypes.c_void_p,ctypes.c_size_t,
                 ctypes.c_void_p,ctypes.c_size_t,ctypes.c_uint8,ctypes.c_uint8]
        cls.native.b126_test_exchange.restype=ctypes.c_int

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.native.b126_test_reset()

    def exchange(self,op,nonce,slot=0,index=0,payload=b"",idle=1,chord=0):
        request=wire.packet(op,nonce,slot=slot,index=index,payload=payload)
        inp=ctypes.create_string_buffer(request)
        out=ctypes.create_string_buffer(128)
        n=self.native.b126_test_exchange(inp,len(request),out,len(out),idle,chord)
        self.assertIn(n,(15,79),"C receiver rejected Python frame, n="+str(n))
        response=out.raw[:n]
        self.assertEqual(response[0],0xF0)
        self.assertEqual(response[-1],0xF7)
        status,body=wire.parse_reply(response[1:-1],op=op,nonce=nonce,
                            slot=slot,index=index,with_data=(n==79))
        return status,body,response

    def test_caps_nonce_edge_and_reply_roundtrip(self):
        for nonce in (1,127,128,8191,16383):
            status,body,reply=self.exchange(wire.CAPS,nonce)
            self.assertEqual(status,wire.OK)
            self.assertEqual(body,b"")
            self.assertEqual(len(reply),15)

    def test_live_raw_sector_read_decodes_32_bytes_correctly(self):
        for slot,index in ((0,0),(1,127),(17,0),(18,127),(55,64)):
            nonce=810
            status,data,reply=self.exchange(wire.READ,nonce,slot,index)
            self.assertEqual(status,wire.ACCEPT)
            self.assertEqual(len(reply),79)
            expected=bytes(((wire.BASE+slot*4096+index*32+i)&255)
                           for i in range(32))
            self.assertEqual(data,expected)
            self.assertEqual(len(data),32)

    def test_midi_begin_uses_chord_and_exact_u32_fingerprint(self):
        payload=(0x12345678).to_bytes(4,"little")
        self.assertEqual(self.exchange(wire.BEGIN,42,slot=2,payload=payload,
                                       chord=0)[0],wire.LOCKED)
        self.assertEqual(self.exchange(wire.BEGIN,42,slot=2,payload=payload,
                                       chord=1)[0],wire.ACCEPT)
        # A lost BEGIN ACK is safely repeatable, without repeating unmount.
        self.assertEqual(self.exchange(wire.BEGIN,42,slot=2,payload=payload,
                                       chord=0)[0],wire.ACCEPT)
        self.assertEqual(self.exchange(wire.READ,42,slot=17,index=1)[0],
                         wire.LOCKED)
        self.assertEqual(self.exchange(wire.ABORT,42)[0],wire.ACCEPT)
        self.assertEqual(self.exchange(wire.READ,42,slot=17,index=1)[0],
                         wire.ACCEPT)

    def test_unexpected_unowned_sector_and_raw_crc_refused(self):
        payload=(0x12345678).to_bytes(4,"little")
        self.assertEqual(self.exchange(wire.BEGIN,256,slot=2,payload=payload,
                                       chord=1)[0],wire.ACCEPT)
        bad=(0).to_bytes(4,"little")+(1).to_bytes(4,"little")
        self.assertEqual(self.exchange(wire.SELECT,256,slot=16,payload=bad)[0],
                         wire.LOCKED)
        self.assertEqual(self.exchange(wire.SELECT,256,slot=17,payload=bad)[0],
                         wire.CRC)

    def test_corrupted_wire_checksum_rejected_by_C_parser(self):
        request=bytearray(wire.packet(wire.CAPS,5))
        request[-1]^=1
        inp=ctypes.create_string_buffer(bytes(request))
        out=ctypes.create_string_buffer(100)
        n=self.native.b126_test_exchange(inp,len(request),out,len(out),1,0)
        self.assertEqual(n,15)
        status,_=wire.parse_reply(out.raw[1:n-1],
                        op=wire.CAPS,nonce=5,slot=0,index=0)
        self.assertEqual(status,wire.INVALID)

if __name__=="__main__":
    unittest.main()
