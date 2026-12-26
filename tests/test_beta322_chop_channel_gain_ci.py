"""B322 physically bounded A/B/C channel-volume equivalence, real C + UBSan."""
from __future__ import annotations
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta322_chop_channel_gain_source_review as b322

PRELUDE=r"""
#include <stdint.h>
#include <limits.h>
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
static volatile uint8_t bb53_level[5]={100,100,100,65,100};
static uint8_t bb53_mute[5]={0};
"""
MAIN=r"""
static uint32_t rng=0xB322CC8Fu;
static uint32_t next(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
static void check(int32_t value,uint8_t level,uint8_t muted,unsigned channel){
    bb53_level[channel]=level;
    bb53_mute[channel]=muted;
    int32_t r=ref_gain(value,channel);
    if(r!=gain_signed32(value,channel)||
       r!=gain_signed32_fast100(value,channel)||
       r!=gain_signed32_fast100_zero(value,channel)||
       r!=gain_signed64_fast100(value,channel)){
        fprintf(stderr,"gain mismatch input=%d level=%u mute=%u ch=%u\n",
                value,(unsigned)level,(unsigned)muted,channel);
        abort();
    }
}
int main(void){
    assert((int64_t)8388352*255<=INT32_MAX);
    const int32_t ends[]={0,1,-1,2,-2,99,-99,100,-100,
             32767,-32768,32124,-32124,8388352,-8388352,
             8388351,-8388351,4194304,-4194304};
    for(unsigned ch=0;ch<3;ch++)
      for(unsigned level=0;level<=255;level++)
        for(unsigned mute=0;mute<2;mute++)
          for(unsigned i=0;i<sizeof(ends)/sizeof(ends[0]);i++)
            check(ends[i],(uint8_t)level,(uint8_t)mute,ch);
    for(unsigned i=0;i<1000000;i++){
        int32_t value=(int32_t)(next()%16776705u)-8388352;
        unsigned ch=next()%3;
        uint8_t level=(uint8_t)next();
        uint8_t muted=(uint8_t)(next()&1u);
        check(value,level,muted,ch);
    }
    printf("PASS B322 all four native-source-compatible channel gain variants\n");
    return 0;
}
"""
class B322ChannelGain(unittest.TestCase):
    def test_proven_unsigned_sample_bounds_and_source_only(self):
        self.assertEqual(b322.MAX_RENDER_ABS,8388352)
        self.assertEqual(b322.MAX_PRODUCT,2139029760)
        self.assertLessEqual(b322.MAX_PRODUCT,2**31-1)
        self.assertEqual(len(b322.VARIANTS),4)
        self.assertEqual(b322.MAIN_SHA,
          "87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98")
        self.assertIn("REVIEW_ONLY",b322.OUTPUT)
        self.assertNotIn(".fwsc",b322.OUTPUT)
        script=(ROOT/"scripts/beta322_chop_channel_gain_source_review.py").read_text()
        for term in ("edit.replace(VARIANTS[variant],ORIGINAL,1)==s",
                     "mix.count(\"bb53_gain_i32(\")==2",
                     "if(bb53_mute[channel])return 0;",
                     "if(level==100)return input;",
                     "compiled_native=False","firmware_generated=False",
                     "flash_approved=False","device_access=False"):
            self.assertIn(term,script)

    def test_actual_original_and_all_four_variants_under_c_ubsan(self):
        c=shutil.which("cc")
        if not c:self.skipTest("No host C compiler")
        functions=[b322.ORIGINAL.replace("bb53_gain_i32","ref_gain")]
        functions+=[
            text.replace("bb53_gain_i32","gain_"+name)
            for name,text in b322.VARIANTS.items()
        ]
        source=PRELUDE+"\n\n".join(functions)+"\n"+MAIN
        with tempfile.TemporaryDirectory(prefix="b322-chop-gain-") as d:
            path=Path(d)
            (path/"test.c").write_text(source)
            for opt in ("-O0","-O2"):
                exe=path/("gain"+opt[1:])
                compile=subprocess.run([c,"-std=c11",opt,"-Wall","-Wextra",
                   "-Werror","-fsanitize=undefined",
                   "-fno-sanitize-recover=all",str(path/"test.c"),"-o",str(exe)],
                   capture_output=True,text=True,timeout=90)
                self.assertEqual(compile.returncode,0,compile.stderr)
                result=subprocess.run([str(exe)],capture_output=True,
                                      text=True,timeout=90)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertIn("PASS B322",result.stdout)

    def test_original_b313_archive_patch_inverse_when_local(self):
        paths=[ROOT/"hardware/ac791n/build"/b322.INPUT,
               Path.home()/"Downloads"/b322.INPUT,
               Path("/mnt/data")/b322.INPUT]
        files=[p for p in paths if p.is_file() and
               hashlib.sha256(p.read_bytes()).hexdigest()==b322.ZIP_SHA]
        if not files:self.skipTest("original owner B313 input absent in generic CI")
        with zipfile.ZipFile(files[0]) as z:
            original=z.read("main_b300.c")
        for name in b322.VARIANTS:
            edited=b322.patch(original,name)
            self.assertNotEqual(edited,original)
            self.assertEqual(edited.count(b"bb53_gain_i32("),3)
            self.assertIn(b"bb76_insert_bus(t,bus)",edited)
            self.assertIn(b"bb_chop_render_voice",edited)

if __name__=="__main__":unittest.main()
