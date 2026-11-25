"""Offline C/Python parity for packed candidate; not native USB proof."""
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"companion"))
import bboy_beta183_packed128_codec as codec

class Packed128Tests(unittest.TestCase):
    def test_geometry(self):
        self.assertEqual((codec.RAW,codec.PACKED,codec.FRAMED,codec.EVENTS),
                         (128,147,162,54))
        self.assertEqual((271+2)//3,91)
        self.assertEqual(64-codec.EVENTS,10)

    def test_all_bank_blocks(self):
        rng=random.Random(183)
        for _ in range(3584):
            raw=bytes(rng.randrange(256) for _ in range(128))
            packed=codec.pack(raw)
            self.assertEqual(len(packed),147)
            self.assertTrue(all(v<128 for v in packed))
            self.assertEqual(codec.unpack(packed),raw)

    def test_bad_input(self):
        for raw in (b"",bytes(127),bytes(129)):
            with self.assertRaises(ValueError):codec.pack(raw)
        valid=codec.pack(bytes(128))
        bad=bytearray(valid);bad[144]=4
        for encoded in (valid[:-1],valid+b"\0",b"\x80"+valid[1:],bytes(bad)):
            with self.assertRaises(ValueError):codec.unpack(encoded)

    def test_c_python_parity(self):
        src=r'''
#include <stdio.h>
#include <string.h>
#include "beta183_packed128_codec.h"
int main(void){
    uint8_t raw[128],out[148];
    if(fread(raw,1,128,stdin)!=128)return 1;
    memset(out,0xa5,sizeof(out));
    if(b183_pack128(raw,127,out,147)!=0 ||
       b183_pack128(raw,128,out,146)!=0 ||
       b183_pack128(NULL,128,out,147)!=0 ||
       b183_pack128(raw,128,NULL,147)!=0)return 2;
    for(size_t i=0;i<sizeof(out);i++)if(out[i]!=0xa5)return 3;
    if(b183_pack128(raw,128,out,147)!=147 || out[147]!=0xa5)return 4;
    return fwrite(out,1,147,stdout)==147?0:5;
}
'''
        rng=random.Random(821)
        vectors=[bytes(128),bytes([255])*128,bytes(range(128)),
                 bytes(range(128,256)),bytes([127,128])*64]
        vectors += [bytes(rng.randrange(256) for _ in range(128))
                    for _ in range(16)]
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/"codec.c";exe=Path(td)/"codec"
            source.write_text(src)
            subprocess.run(["cc","-std=c99","-O2","-Wall","-Wextra","-Werror",
                            "-I",str(ROOT/"hardware/ac791n/project"),
                            str(source),"-o",str(exe)],check=True,capture_output=True)
            for raw in vectors:
                actual=subprocess.run([str(exe)],input=raw,check=True,
                                      capture_output=True).stdout
                self.assertEqual(actual,codec.pack(raw))
                self.assertEqual(codec.unpack(actual),raw)

if __name__=="__main__":unittest.main()
