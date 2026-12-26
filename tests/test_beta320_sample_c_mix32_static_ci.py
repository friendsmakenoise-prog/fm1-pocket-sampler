"""B320 source-reversible exact-sample arithmetic candidate, no FWSC."""
from __future__ import annotations
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta320_sample_c_mix32_source_review as b320

C=r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "b320_chop32.h"
static uint32_t seed=0xB3201234u;
static uint32_t rng(void){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
int main(void){
    uint64_t n=0u;
    int32_t edge[]={-32768,-32767,-32124,-1,0,1,32124,32766,32767};
    uint32_t frac[]={0,1,2,32767,32768,65534,65535};
    uint32_t gain[]={0,1,32767,32768,65534,131064,131068};
    uint32_t extra[]={0,1,16384,32767,32768};
    for(unsigned a=0;a<9;a++)for(unsigned b=0;b<9;b++)
      for(unsigned fi=0;fi<7;fi++){
        int32_t s0=edge[a],s1=edge[b];
        uint32_t f=frac[fi];
        int32_t ref=s0+(int32_t)(((int64_t)(s1-s0)*(int64_t)f)>>16);
        if(ref!=b320_interp32(s0,s1,f))return 1;
        n++;
      }
    for(unsigned i=0;i<1500000u;i++){
        int32_t s0=(int16_t)rng(),s1=(int16_t)rng();
        uint32_t f=rng()&65535u;
        int32_t ref=s0+(int32_t)(((int64_t)(s1-s0)*(int64_t)f)>>16);
        if(ref!=b320_interp32(s0,s1,f))return 2;
        uint32_t g=(uint32_t)(rng()%32768u);
        uint32_t e=extra[rng()%5],v=gain[rng()%7];
        int32_t gr=(int32_t)(((int64_t)g*e)>>15);
        gr=(int32_t)(((int64_t)gr*v)>>15);
        uint32_t gn=(g*e)>>15;
        gn=(gn*v)>>15;
        if(gr!=(int32_t)gn)return 3;
        int32_t x=(int16_t)rng();
        int32_t o=(int32_t)(((int64_t)x*gr)>>9);
        if(o!=b320_output32(x,gn))return 4;
        n++;
    }
    /* Exact unsigned-32 bounds: positive product before negative floor. */
    if((uint64_t)65535u*65535u+65535u>UINT32_MAX)return 5;
    if((uint64_t)32768u*131068u+511u>UINT32_MAX)return 6;
    printf("PASS B320 %llu exact arithmetic comparisons\n",
           (unsigned long long)n);
    return 0;
}
"""
class B320Chop32(unittest.TestCase):
    def test_real_c_arithmetic_ub_sanitized(self):
        compiler=shutil.which("cc")
        if not compiler:self.skipTest("C compiler not installed")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"arith.c").write_text(C)
            for flag in ("-O0","-O2"):
                executable=p/("arith"+flag[1:])
                command=[compiler,"-std=c11",flag,"-Wall","-Wextra","-Werror",
                         "-fsanitize=undefined","-fno-sanitize-recover=all",
                         "-I",str(ROOT/"hardware/ac791n/review/b320"),
                         str(p/"arith.c"),"-o",str(executable)]
                compile=subprocess.run(command,text=True,capture_output=True,timeout=60)
                self.assertEqual(compile.returncode,0,compile.stderr)
                result=subprocess.run([str(executable)],capture_output=True,
                                      text=True,timeout=90)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertIn("PASS B320",result.stdout)

    def test_source_pins_fail_closed_and_no_fwsc(self):
        self.assertEqual(b320.ZIP_SHA,
           "80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32")
        self.assertEqual(b320.MAIN_SHA,
           "87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98")
        self.assertEqual(len(b320.REPLACEMENTS),3)
        self.assertIn("REVIEW_ONLY",b320.OUT)
        self.assertNotIn(".fwsc",b320.OUT)
        code=(ROOT/"scripts/beta320_sample_c_mix32_source_review.py").read_text()
        self.assertIn('need(inverse==s,',code)
        self.assertIn('source_main_sha256=MAIN_SHA',code)
        self.assertIn('emulator_cases_run=0',code)
        self.assertIn('flash_approved=False',code)
        self.assertIn('native_compiled=False',code)

    def test_attested_b313_source_optional_on_owner_machine(self):
        paths=[ROOT/"hardware/ac791n/build"/b320.INPUT,Path.home()/"Downloads"/b320.INPUT,
               Path("/mnt/data")/b320.INPUT]
        paths=[p for p in paths if p.is_file() and
               hashlib.sha256(p.read_bytes()).hexdigest()==b320.ZIP_SHA]
        if not paths:self.skipTest("exact owner B313 source ZIP unavailable in generic CI")
        import zipfile
        with zipfile.ZipFile(paths[0]) as z:
            original=z.read("main_b300.c")
        amended=b320.patch(original)
        self.assertEqual(amended.count(b'b320_interp32('),1)
        self.assertEqual(amended.count(b'b320_output32('),1)
        self.assertIn(b'#include "b320_chop32.h"',amended)
        self.assertIn(b'BB_AUDIO_HALF_US',amended)
        self.assertNotEqual(hashlib.sha256(amended).digest(),
                            hashlib.sha256(original).digest())
if __name__=="__main__":
    unittest.main()
