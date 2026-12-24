"""B316: portable size-preserving overlay compactness and no-flash guards."""
from __future__ import annotations
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta314_owner_visible_timer_pretrial_review as b314
import beta315_fm858_timer_fwsc_candidate_review as b315
import beta316_compact_fm858_pretrial_review as b316

class CompactTimerReview(unittest.TestCase):
    def test_original_185180_budget_must_not_be_waived(self):
        self.assertEqual(b316.TARGET_BYTES,185180)
        self.assertEqual(b315.B314_APP_BYTES-b316.TARGET_BYTES,188)
        self.assertEqual(b316.B314_B265_SHA,
            "dc4137cac443bc6f55d30cff7d2227873cd0cfea517d7f0c7693a5f005e9bbbe")
        self.assertTrue(b316.OUTPUT.endswith("REVIEW_ONLY.zip"))
        self.assertTrue(b316.REVIEW_FWSC.endswith("DO_NOT_FLASH.fwsc"))
        self.assertGreaterEqual(len(b316.VARIANTS),6)
        self.assertEqual(b316.VARIANTS[0][:2],("oz_original","-Oz"))
        self.assertTrue(all(v[1] in ("-Oz","-Os") for v in b316.VARIANTS))
        source=(ROOT/"scripts/beta316_compact_fm858_pretrial_review.py").read_text()
        self.assertIn("if n>TARGET_BYTES:",source)
        self.assertIn("b314.emulator(",source)
        self.assertIn("b315.parent_inputs(",source)
        self.assertIn("b315.package(",source)
        self.assertIn("firmware_generated=False",source)
        self.assertIn("flash_approved=False",source)
        self.assertIn("device_access=False",source)
        self.assertIn("companion_fm858_supported_verified=False",source)

    def test_full_status_labels_existing_fmus_and_cpu1_signalling_retained(self):
        c=b316.COMPACT_FOOTER
        for string in ('"C0PK"','"FLASH"','"WORK"','"AUDIO"','"POWER"','"SING"',
                       "b314_footer_decimal5","b313_peak_voice_ticks",
                       "b313_voice_count","bb903_text(px,sy,x,y,s,color,scale)",
                       "if(x==144||x==185)","if(x!=75&&x!=114)"):
            self.assertIn(string,c)
        self.assertEqual(c.count("bb903_text("),2)
        self.assertNotIn("bb_audio_service(",c)
        self.assertNotIn("bb265_worker",c)
        self.assertNotIn("M.ack=",c)
        self.assertNotIn("b313_start_tick=",c)

    def test_compact_bcd_header_exhaustive_100000_values_and_timer_wraps(self):
        src=r"""
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include "b314_telemetry.h"
int main(void){
    char v[6];
    for(uint32_t n=0;n<=99999u;n++){
        b314_footer_decimal5(v,n,1u);
        assert(strlen(v)==5u);
        uint32_t value=0u;
        for(unsigned i=0;i<5u;i++){
            assert(v[i]>='0'&&v[i]<='9');
            value=value*10u+(uint32_t)(v[i]-'0');
        }
        assert(value==n);
    }
    b314_footer_decimal5(v,0xffffffffu,1u);
    assert(strcmp(v,"OVER!")==0);
    b314_footer_decimal5(v,2u,0u);
    assert(strcmp(v,"-----")==0);
    for(uint32_t phase=0;phase<4096u;phase++){
        uint32_t t=phase<<20u;
        uint32_t old=b314_footer_stamp(2u,t);
        assert(b314_footer_due(old,2u,t+(23u<<20u),1u)==0u);
        assert(b314_footer_due(old,2u,t+(24u<<20u),1u)==1u);
        assert(b314_footer_due(old,2u,t+(24u<<20u),0u)==0u);
        assert(b314_footer_due(old,3u,t,0u)==1u);
    }
    return 0;
}
"""
        cc=shutil.which("cc")
        if not cc:self.skipTest("No C compiler")
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            (p/"b314_telemetry.h").write_bytes(b316.telemetry_header(True))
            (p/"runner.c").write_text(src)
            run=subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra",
                   "-Werror","-fsanitize=undefined",
                   "-fno-sanitize-recover=all","-I",str(p),
                   str(p/"runner.c"),"-o",str(p/"runner")],
                   capture_output=True,text=True,timeout=90)
            self.assertEqual(run.returncode,0,run.stderr)
            proc=subprocess.run([str(p/"runner")],capture_output=True,text=True,timeout=90)
            self.assertEqual(proc.returncode,0,proc.stderr)

    def test_compact_footer_real_c_compiles_and_renders_identical_state_labels(self):
        prelude=r"""
#include <assert.h>
#include <string.h>
#include <stdint.h>
#include "b314_telemetry.h"
enum {B265_OFF=0,B265_ON=1,B265_FLASH=2,B265_AUDIO=3,B265_WORK=4,B265_POWER=5};
static unsigned st;
static uint32_t word[8]={0};
static volatile uint32_t b313_peak_voice_ticks=6720,b313_voice_count=3;
static unsigned calls;
static char texts[4][16];
static unsigned positions[4];
static unsigned state(void){return st;}
static uint32_t *gate(void){return word;}
static void bb903_text(uint16_t *px,uint32_t sy,int32_t x,int32_t y,
 const char *str,uint16_t color,uint32_t scale){
    (void)px;(void)sy;(void)color;(void)scale;
    assert(y==220 && calls<4);
    positions[calls]=(unsigned)x;
    strcpy(texts[calls],str);
    calls++;
}
"""
        body=r"""
int main(void){
    const char *states[]={"SING","C0PK","FLASH","AUDIO","WORK","POWER"};
    for(unsigned mode=0;mode<6;mode++){
        st=mode;calls=0;word[6]=17u;
        b265_footer(0,0,75,220,"HPEK",0,1);
        b265_footer(0,0,114,220,"00000",0,1);
        b265_footer(0,0,144,220,"FMUS",0,1);
        b265_footer(0,0,185,220,"6000",0,1);
        assert(calls==4);
        assert(strcmp(texts[0],states[mode])==0);
        if(mode==1)assert(strcmp(texts[1],"06720")==0);
        else if(mode==4)assert(strcmp(texts[1],"00017")==0);
        else assert(strcmp(texts[1],"-----")==0);
        assert(strcmp(texts[2],"FMUS")==0);
        assert(strcmp(texts[3],"6000")==0);
        assert(positions[0]==75&&positions[1]==114);
    }
    return 0;
}
"""
        cc=shutil.which("cc")
        if not cc:self.skipTest("No host C compiler")
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            (p/"b314_telemetry.h").write_bytes(b316.telemetry_header(False))
            (p/"footer.c").write_text(prelude+b316.COMPACT_FOOTER+body)
            run=subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra",
                "-Werror","-fsanitize=undefined",
                "-fno-sanitize-recover=all","-I",str(p),
                str(p/"footer.c"),"-o",str(p/"footer")],
                capture_output=True,text=True,timeout=90)
            self.assertEqual(run.returncode,0,run.stderr)
            proc=subprocess.run([str(p/"footer")],
                capture_output=True,text=True,timeout=90)
            self.assertEqual(proc.returncode,0,proc.stderr)

    def test_actual_source_roundtrip_when_pinned_b314_zip_exists(self):
        paths=[b315.BUILD/b315.B314_NAME,
               Path.home()/"Downloads"/b315.B314_NAME]
        paths.extend(b315.BUILD.glob("B314*/"+b315.B314_NAME))
        good=[p for p in paths if p.is_file() and
              hashlib.sha256(p.read_bytes()).hexdigest()==b315.B314_SHA]
        if not good:self.skipTest("No original owner B314 ZIP in generic CI")
        with b315.safezip(good[0]) as z:
            accepted=z.read("b265_live.c")
            self.assertEqual(hashlib.sha256(accepted).hexdigest(),
                             b316.B314_B265_SHA)
            for retire,compact in ((False,False),(True,False),
                                   (False,True),(True,True)):
                transformed=b316.display_transform(accepted,retire,compact)
                self.assertGreater(len(transformed),0)
                self.assertEqual(transformed.count(b"bb_audio_service();"),1)

if __name__=="__main__":
    unittest.main()
