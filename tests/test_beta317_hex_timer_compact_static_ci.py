"""B317 raw-HEX CPU0 TIMER portable C and source-only safety regressions."""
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
import beta317_hex_timer_compact_pretrial_review as b317

class HexTimerReview(unittest.TestCase):
    def compile_run(self,source:str):
        compiler=shutil.which("cc")
        if not compiler:self.skipTest("Host C compiler unavailable")
        with tempfile.TemporaryDirectory(prefix="b317-hex-c-") as td:
            root=Path(td)
            (root/"b314_telemetry.h").write_bytes(b317.telemetry_header(True))
            (root/"test.c").write_text(source)
            proc=subprocess.run([compiler,"-std=c11","-O2","-Wall","-Wextra",
                 "-Werror","-fsanitize=undefined","-fno-sanitize-recover=all",
                 "-I",str(root),str(root/"test.c"),"-o",str(root/"test")],
                 capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            run=subprocess.run([str(root/"test")],
                 capture_output=True,text=True,timeout=90)
            self.assertEqual(run.returncode,0,run.stderr)

    def test_all_1048576_native_timer_hex_values_and_every_wrap_phase(self):
        self.compile_run(r"""
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include "b314_telemetry.h"
int main(void){
    char digits[6];
    const char *p;
    p=b317_footer_hex5(digits,0,0u);
    assert(strcmp(p,"-----")==0);
    p=b317_footer_hex5(digits,0x100000u,1u);
    assert(strcmp(p,"OVER!")==0);
    p=b317_footer_hex5(digits,0xffffffffu,1u);
    assert(strcmp(p,"OVER!")==0);
    for(uint32_t tick=0;tick<=0xfffffu;tick++){
        p=b317_footer_hex5(digits,tick,1u);
        assert(p==digits && p[5]==0);
        for(unsigned i=0;i<5u;i++){
            unsigned nib=(tick>>(16u-4u*i))&15u;
            char expect=(char)(nib+(nib<10u?'0':('A'-10)));
            assert(p[i]==expect);
        }
    }
    for(uint32_t phase=0;phase<4096u;phase++){
        uint32_t now=phase<<20u;
        uint32_t stamp=b314_footer_stamp(2,now);
        assert(b314_footer_due(stamp,2,now+(23u<<20u),1u)==0u);
        assert(b314_footer_due(stamp,2,now+(24u<<20u),1u)==1u);
        assert(b314_footer_due(stamp,2,now+(24u<<20u),0u)==0u);
        assert(b314_footer_due(stamp,3,now,0u)==1u);
    }
    return 0;
}
""")

    def test_actual_c_footer_preserves_all_six_labels_fmus_and_fault_code(self):
        prelude=r"""
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include "b314_telemetry.h"
enum {B265_OFF=0,B265_ON=1,B265_FLASH=2,B265_AUDIO=3,B265_WORK=4,B265_POWER=5};
static unsigned now_state=B265_ON;
static uint32_t gate_words[8]={0};
static volatile uint32_t b313_peak_voice_ticks=0xa1b2cu,b313_voice_count=3u;
static unsigned calls;
static char output[4][16];
static int32_t xs[4];
static unsigned state(void){return now_state;}
static uint32_t *gate(void){return gate_words;}
static void bb903_text(uint16_t *px,uint32_t sy,int32_t x,int32_t y,
  const char *s,uint16_t color,uint32_t scale){
    (void)px;(void)sy;(void)color;(void)scale;
    assert(y==220 && calls<4u && strlen(s)<16u);
    xs[calls]=x;strcpy(output[calls],s);calls++;
}
"""
        main=r"""
int main(void){
    const char *labels[]={"SING","C0HX","FLASH","AUDIO","WORK","POWER"};
    for(unsigned i=0;i<6u;i++){
        now_state=i;gate_words[6]=11;calls=0;
        b265_footer(0,0,75,220,"OLD",0,1);
        b265_footer(0,0,114,220,"OLD",0,1);
        b265_footer(0,0,144,220,"FMUS",0,1);
        b265_footer(0,0,185,220,"6144",0,1);
        assert(calls==4u);
        assert(strcmp(output[0],labels[i])==0);
        assert(strcmp(output[2],"FMUS")==0);
        assert(strcmp(output[3],"6144")==0);
        assert(xs[0]==75&&xs[1]==114&&xs[2]==144&&xs[3]==185);
        if(i==B265_ON)assert(strcmp(output[1],"A1B2C")==0);
        else if(i==B265_WORK)assert(strcmp(output[1],"0000B")==0);
        else assert(strcmp(output[1],"-----")==0);
    }
    now_state=B265_ON;b313_voice_count=0;calls=0;
    b265_footer(0,0,114,220,"OLD",0,1);
    assert(strcmp(output[0],"-----")==0);
    b313_voice_count=1;b313_peak_voice_ticks=0x100000;calls=0;
    b265_footer(0,0,114,220,"OLD",0,1);
    assert(strcmp(output[0],"OVER!")==0);
    return 0;
}
"""
        self.compile_run(prelude+b317.B317_HEX_FOOTER+main)

    def test_two_original_fmus_calls_are_reused_without_new_memory(self):
        # The alternate source only renders x75/x114; the original two
        # source CALL instructions at x144/x185 remain bb903_text.
        self.assertEqual(set(b317.NATIVE_FMUS_CALL_SITES),
                         {0x0200b796,0x0200b7aa})
        self.assertNotIn("if(x==144||x==185)",b317.B317_DIRECT_FMUS_FOOTER)
        self.assertIn("if(x!=75&&x!=114)return;",b317.B317_DIRECT_FMUS_FOOTER)
        self.assertIn('b317_footer_hex5(',b317.B317_DIRECT_FMUS_FOOTER)
        source=(ROOT/"scripts/beta317_hex_timer_compact_pretrial_review.py").read_text()
        self.assertIn('len(restored)==2 and len(patched)==7',source)
        self.assertIn('h["replacement"]="bb903_text"',source)
        self.assertIn('h["after"]=h["before"]',source)
        self.assertIn('all_changes_within_original_nine_sites',source)
        self.assertIn('b314_nine_hooks.json',source)
        cc=shutil.which("cc")
        if not cc:self.skipTest("Host C compiler unavailable")
        harness=r"""
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include "b314_telemetry.h"
enum { B265_OFF=0,B265_ON=1,B265_FLASH=2,
       B265_AUDIO=3,B265_WORK=4,B265_POWER=5 };
static unsigned st=B265_ON;
static uint32_t regs[8]={0};
static volatile uint32_t b313_peak_voice_ticks=0xcafeu,b313_voice_count=1u;
static int count;
static unsigned state(void){return st;}
static uint32_t *gate(void){return regs;}
static void bb903_text(uint16_t *px,uint32_t sy,int32_t x,int32_t y,
 const char *t,uint16_t color,uint32_t scale){
    (void)px;(void)sy;(void)color;(void)scale;
    assert(y==220 && (x==75||x==114));
    if(x==75)assert(strcmp(t,"C0HX")==0);
    else assert(strcmp(t,"0CAFE")==0);
    count++;
}
"""
        main=r"""
int main(void){
    b265_footer(0,0,75,220,"HPEK",0,1);
    b265_footer(0,0,114,220,"00000",0,1);
    /* These two never call the display overlay because their native
       application CALL instruction remains the *original* bb903_text. */
    b265_footer(0,0,144,220,"FMUS",0,1);
    b265_footer(0,0,185,220,"6000",0,1);
    assert(count==2);
    return 0;
}
"""
        self.compile_run(harness+b317.B317_DIRECT_FMUS_FOOTER+main)

    def test_source_rewrites_preserve_cpu0_cpu1_audio_and_hard_185180b_ceiling(self):
        self.assertEqual(b316.TARGET_BYTES,185180)
        self.assertEqual(b315.B314_APP_BYTES-b316.TARGET_BYTES,188)
        self.assertGreaterEqual(len(b317.VARIANTS),12)
        self.assertEqual(len({v[0] for v in b317.VARIANTS}),len(b317.VARIANTS))
        self.assertTrue(any("directfmus" in v[0] for v in b317.VARIANTS))
        self.assertTrue(all(row[1] in ("-Oz","-Os") and row[4] is True
                        for row in b317.VARIANTS))
        self.assertIn("HEX",b317.__doc__.upper())
        self.assertIn('"C0HX"',b317.B317_HEX_FOOTER)
        self.assertIn("b317_footer_hex5(",b317.B317_HEX_FOOTER)
        self.assertIn("bb903_text(px,sy,x,y,s,color,scale);",b317.B317_HEX_FOOTER)
        self.assertNotIn("bb_audio_service();",b317.B317_HEX_FOOTER)
        self.assertNotIn("M.ack=",b317.B317_HEX_FOOTER)
        self.assertNotIn("b313_start_tick=",b317.B317_HEX_FOOTER)
        script=(ROOT/"scripts/beta316_compact_fm858_pretrial_review.py").read_text()
        self.assertIn("if n>TARGET_BYTES:",script)
        self.assertIn("need(selected is not None,",script)
        self.assertIn("b314.emulator(",script)
        self.assertIn("b315.parent_inputs(",script)
        self.assertIn("b315.package(",script)
        self.assertIn("flash_approved=False",script)
        self.assertIn("device_access=False",script)
        self.assertIn("companion_fm858_supported_verified=False",script)
        self.assertTrue(b317.FWSC.endswith("DO_NOT_FLASH.fwsc"))
        self.assertTrue(b317.OUTPUT.endswith("REVIEW_ONLY.zip"))

    def test_exact_b314_transform_reversible_when_owner_archive_present(self):
        files=[b315.BUILD/b315.B314_NAME,
               Path.home()/"Downloads"/b315.B314_NAME]
        files+=list(b315.BUILD.glob("B314*/"+b315.B314_NAME))
        candidates=[x for x in files if x.is_file() and
                    hashlib.sha256(x.read_bytes()).hexdigest()==b315.B314_SHA]
        if not candidates:self.skipTest("Owner SHA-pinned B314 source not present in generic CI")
        with b315.safezip(candidates[0]) as z:
            original=z.read("b265_live.c")
            self.assertEqual(hashlib.sha256(original).hexdigest(),
                             b316.B314_B265_SHA)
            for label,_,launch,quiet,_ in b317.VARIANTS:
                modified=b317.display_transform(original,launch,quiet,label)
                self.assertIn(b'"C0HX"',modified)
                self.assertIn(b'bb_audio_service();',modified)
                self.assertIn(b'bb903_dirty_mask|=0x6000u;',modified)

if __name__=="__main__":
    unittest.main()
