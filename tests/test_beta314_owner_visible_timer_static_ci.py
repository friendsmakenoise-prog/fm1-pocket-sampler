"""B314 portable low-overhead timer footer, native-compatible C host tests."""
from __future__ import annotations
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta314_owner_visible_timer_pretrial_review as b314

class TimerFooterTests(unittest.TestCase):
    def compile_run(self,src: str):
        cc=shutil.which("cc")
        if not cc:self.skipTest("No host C compiler")
        with tempfile.TemporaryDirectory(prefix="b314-ui-") as d:
            p=Path(d)
            f=p/"test.c"
            exe=p/"test"
            f.write_text(src)
            command=[cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",
                     "-fsanitize=undefined","-fno-sanitize-recover=all",
                     "-I",str(ROOT/"hardware/ac791n/review/b314"),
                     str(f),"-o",str(exe)]
            proc=subprocess.run(command,capture_output=True,text=True,timeout=60)
            self.assertEqual(proc.returncode,0,proc.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=60)
            self.assertEqual(run.returncode,0,run.stderr)

    def test_pure_footer_policy_wrap_no_continuous_redraw(self):
        src=r"""
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include "b314_telemetry.h"
int main(void){
    char out[6];
    b314_footer_decimal5(out,0,0);
    assert(strcmp(out,"-----")==0);
    b314_footer_decimal5(out,0,1);assert(strcmp(out,"00000")==0);
    b314_footer_decimal5(out,42,1);assert(strcmp(out,"00042")==0);
    b314_footer_decimal5(out,12345,1);assert(strcmp(out,"12345")==0);
    b314_footer_decimal5(out,99999,1);assert(strcmp(out,"99999")==0);
    b314_footer_decimal5(out,100000,1);assert(strcmp(out,"OVER!")==0);
    b314_footer_decimal5(out,0xffffffffu,1);assert(strcmp(out,"OVER!")==0);
    uint32_t t=107u<<20,stamp=b314_footer_stamp(2,t);
    assert((stamp&7u)==2u);
    assert(b314_footer_due(0,2,t,0)==1u);
    assert(b314_footer_due(stamp,2,t,1)==0u);
    assert(b314_footer_due(stamp,2,t+(23u<<20),1)==0u);
    assert(b314_footer_due(stamp,2,t+(24u<<20),1)==1u);
    assert(b314_footer_due(stamp,2,t+(24u<<20),0)==0u);
    assert(b314_footer_due(stamp,3,t,0)==1u);
    /* Wrap 32-bit register at phase 4095 -> 0, exactly one phase later. */
    uint32_t old=b314_footer_stamp(2,0xfff00000u);
    assert(b314_footer_due(old,2,0u,1)==0u);
    assert(b314_footer_due(old,2,(24u<<20),1)==1u);
    /* Eventual new voice when inactive shouldn't force continuous redraw. */
    assert(b314_footer_due(b314_footer_stamp(1,0),1,(30u<<20),0)==0u);
    return 0;
}
"""
        self.compile_run(src)

    def test_actual_footer_replaces_hpek_only_and_passes_fmus_through(self):
        prelude=r"""
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include "b314_telemetry.h"
enum {B265_OFF=0,B265_ON=1,B265_FLASH=2,B265_AUDIO=3,B265_WORK=4,B265_POWER=5};
static unsigned current=B265_ON;
static uint32_t gate_words[8]={0};
static volatile uint32_t b313_peak_voice_ticks=12345u,b313_voice_count=4u;
static unsigned calls=0;
static int32_t seen_x[8];
static char seen_label[8][32];
static unsigned state(void){return current;}
static volatile uint32_t *gate(void){return gate_words;}
static void bb903_text(uint16_t *px,uint32_t sy,int32_t x,int32_t y,const char *s,uint16_t color,uint32_t scale){
    (void)px;(void)sy;(void)color;(void)scale;
    assert(y==220);
    assert(calls<8);
    seen_x[calls]=x;
    assert(strlen(s)<sizeof(seen_label[calls]));
    strcpy(seen_label[calls],s);
    calls++;
}
"""
        body=r"""
int main(void){
    b265_footer(0,208,75,220,"HPEK",0,1);
    b265_footer(0,208,114,220,"6",0,1);
    b265_footer(0,208,144,220,"FMUS",0x07e0u,1);
    b265_footer(0,208,185,220,"5912",0x07e0u,1);
    assert(calls==4);
    assert(seen_x[0]==75 && strcmp(seen_label[0],"C0PK")==0);
    assert(seen_x[1]==114 && strcmp(seen_label[1],"12345")==0);
    assert(seen_x[2]==144 && strcmp(seen_label[2],"FMUS")==0);
    assert(seen_x[3]==185 && strcmp(seen_label[3],"5912")==0);
    current=B265_WORK;gate_words[6]=6;calls=0;
    b265_footer(0,208,75,220,"HPEK",0,1);
    b265_footer(0,208,114,220,"6",0,1);
    assert(calls==2 && strcmp(seen_label[0],"WORK")==0);
    assert(strcmp(seen_label[1],"00006")==0);
    current=B265_ON;b313_voice_count=0;calls=0;
    b265_footer(0,208,114,220,"6",0,1);
    assert(strcmp(seen_label[0],"-----")==0);
    b313_voice_count=1;b313_peak_voice_ticks=100000;calls=0;
    b265_footer(0,208,114,220,"6",0,1);
    assert(strcmp(seen_label[0],"OVER!")==0);
    return 0;
}
"""
        self.compile_run(prelude+b314.NEW_FOOTER+body)

    def test_b314_only_reuses_original_ui_footer_not_cpu_worker(self):
        src=(ROOT/"scripts/beta314_owner_visible_timer_pretrial_review.py").read_text()
        self.assertIn('B313_SHA="80fc4c09',src)
        self.assertIn("ensure_b313(z)",src)
        self.assertIn("B313_NATIVE_PARENT_UNCHANGED_REVIEW_ONLY.bin",src)
        self.assertIn('b308.emulator_pass(',src)
        self.assertIn('b308.compare(reference,new)',src)
        self.assertIn('"b314_telemetry.h"',src)
        self.assertIn("b314_footer_due(",b314.NEW_POLL)
        self.assertIn("b314_footer_stamp(",b314.NEW_POLL)
        self.assertIn("bb903_dirty_mask|=0x6000u",b314.NEW_POLL)
        self.assertIn("!bb903_prepared&&!bb903_dirty_mask",b314.NEW_POLL)
        self.assertNotIn("b312_probe_pending",b314.NEW_POLL+b314.NEW_FOOTER)
        self.assertIn('if(x==144||x==185)',b314.NEW_FOOTER)
        self.assertIn("b314_footer_decimal5",b314.NEW_FOOTER)
        self.assertNotIn("FWSC",b314.OUTPUT)
        h=(ROOT/"hardware/ac791n/review/b314/b314_telemetry.h").read_text()
        self.assertIn("#define B314_REFRESH_PHASES 24u",h)
        self.assertIn("B314_PHASE_BITS 20u",h)

    def test_native_filter_include_closure_is_explicitly_pinned(self):
        # B314's first owner archive demonstrated an omitted transitive
        # dependency: b271_fast.h -> b237_filter.h -> b237_coeff.h.
        # Keep both exact-B307/B313 header pins in the target staging logic.
        src=(ROOT/"scripts/beta314_owner_visible_timer_pretrial_review.py").read_text()
        self.assertIn('"b237_filter.h":"d3dadb7cd54b8d30dcfbd176c40f12c2db691abd397f0e5d3727d23014b8ea2c"',src)
        self.assertIn('"b237_coeff.h":"fad826ded3f29607ee8ce16ab99b11fb9297f3a6e084871d205ffd0fd9a721a0"',src)
        self.assertIn('raw=z.read(name)',src)
        self.assertIn('exact B307/B313 filter header checksum mismatch',src)

    def test_pinned_original_b313_archive_if_present(self):
        # CI may not have local owner input archives. Mac acceptance always
        # checks exact ZIP SHA and the reversible source transformation.
        names=[b314.BUILD/b314.B313_NAME,
               Path.home()/"Downloads"/b314.B313_NAME]
        names+=list(b314.BUILD.glob("B313*/"+b314.B313_NAME))
        eligible=[p for p in names if p.is_file()
                  and b314.sha(p.read_bytes())==b314.B313_SHA]
        if not eligible:self.skipTest("SHA-pinned B313 archive not in CI")
        with b314.readzip(eligible[0]) as z:
            b314.ensure_b313(z)
            src=b314.patch_footer(z.read("b265_live.c"))
            self.assertIn(b"if(x==144||x==185)",src)
            self.assertNotIn(b"if(x!=75)return;",src)
            # Catch an incomplete B271 filter include staging before trying
            # expensive Mac JieLi native linking.
            import hashlib
            pins={
                "b237_filter.h":"d3dadb7cd54b8d30dcfbd176c40f12c2db691abd397f0e5d3727d23014b8ea2c",
                "b237_coeff.h":"fad826ded3f29607ee8ce16ab99b11fb9297f3a6e084871d205ffd0fd9a721a0"
            }
            for n,h in pins.items():
                self.assertEqual(hashlib.sha256(z.read(n)).hexdigest(),h)
            self.assertIn(b'#include "b237_filter.h"',z.read("b271_fast.h"))
            self.assertIn(b'#include "b237_coeff.h"',z.read("b237_filter.h"))
            cc=shutil.which("cc")
            if cc:
                with tempfile.TemporaryDirectory(prefix="b314-filter-") as td:
                    p=Path(td)
                    for n in ("b271_fast.c","b271_fast.h",*pins):
                        (p/n).write_bytes(z.read(n))
                    run=subprocess.run([cc,"-std=c11","-Os","-Wall",
                        "-Wextra","-Werror","-I",str(p),"-c",
                        str(p/"b271_fast.c"),"-o",str(p/"filter.o")],
                        capture_output=True,text=True,timeout=60)
                    self.assertEqual(run.returncode,0,run.stderr)

if __name__=="__main__":unittest.main()
