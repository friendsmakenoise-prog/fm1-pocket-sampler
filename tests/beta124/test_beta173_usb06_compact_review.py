"""B173 compact USB06: byte-for-byte B172 wire-response parity and guards.

Compiles two HOST-only simulations of the exact old and proposed real
device receivers with the same mocked panel, idle, clock and OTA frames.
No firmware build, USB/MIDI access or NOR writes. Native size uses Mac.
"""
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta173_fm821_usb06_compact_review as b173
import beta172_fm821_restore_lease_reply_review as b172
import beta171_fm821_restore_lease_size_review as b171
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base
PROJECT=ROOT/"hardware/ac791n/project"

@contextmanager
def configured():
    saved171={k:getattr(b171,k) for k in
        ("CORE","SHARED","USB06","NEW_ADAPTERS","MARK","DEST",
         "SOURCE_NAME","included_core_guards")}
    saved170={k:getattr(b170,k) for k in
        ("CORE","USB06","NEW_ADAPTERS","MARK","DEST","SOURCE_NAME",
         "candidate_source","restore_original","included_core_guards")}
    try:
        b173.configure()
        yield
    finally:
        for k,v in saved171.items():setattr(b171,k,v)
        for k,v in saved170.items():setattr(b170,k,v)

C_HARNESS=r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define BB430_BTN_HOME 0
#define BB430_BTN_SEL 1
#define BB430_PAGE_HOME 7
static uint32_t flash_ok=1,bb430_seq_running=0,bb430_page=BB430_PAGE_HOME;
static struct {uint32_t buttons,notes;} fm1_in={3,0};
static struct {uint8_t active;} bb40_preview={0};
static const uint8_t *usb_bytes;
static uint32_t usb_len,now_ms=100;
static uint8_t sent[16];
static unsigned sent_count=0;
static uint32_t bb_ms(void){return now_ms++;}
static int bb40_audio_idle(void){return 1;}
static int bb71_snapshot_allowed(uint32_t notes){return !notes;}
static int ota_frame_get(const uint8_t **p,uint32_t *n){
    *p=usb_bytes;*n=usb_len;return 1;
}
static void ota_frame_done(void){}
static int ota_wire_send(const uint8_t *b,uint32_t n){
    assert(n==15u);memcpy(sent,b,n);sent_count++;return 1;
}
#ifdef TEST_B173
#include "beta173_restore_auth_service.c"
#else
#include "beta172_restore_auth_service.c"
#endif

static void fill_u32(uint8_t*p,uint32_t v){
    p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);
    p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);
}
static void run(uint8_t op,uint16_t nonce,uint8_t slot,
                const uint8_t *data,uint8_t plen,int tweak){
    uint8_t req[48]={0};
    uint32_t i,n=12u+(uint32_t)plen*2u,sum=0,prior=sent_count;
    req[0]=0x7d;req[1]=0x42;req[2]=0x42;req[3]=0x06;req[4]=op;
    req[5]=(uint8_t)(nonce&127u);
    req[6]=(uint8_t)((nonce>>7u)&127u);
    req[7]=slot;req[8]=0;req[9]=0;req[10]=plen;
    for(i=0;i<plen;i++){
        req[11+2*i]=(uint8_t)(data[i]>>4);
        req[12+2*i]=(uint8_t)(data[i]&15);
    }
    if(tweak==2)req[8]=1;         /* invalid index */
    if(tweak==3&&plen)req[11]=16; /* invalid nibble */
    if(tweak==4)req[10]=13;       /* inconsistent length */
    if(tweak==5)req[5]=128;      /* not 7bit clean */
    if(tweak==6)req[2]=0x43;     /* not our service */
    if(tweak==7)n=6;             /* truncated message */
    if(tweak==8){n=36;req[10]=0;} /* mismatched length */
    for(i=0;i<n-1;i++)sum+=req[i];
    req[n-1]=(uint8_t)((127u-(sum&127u))&127u);
    if(tweak==1)req[n-1]^=1;     /* bad checksum */
    usb_bytes=req;usb_len=n;
    int handled=(int)b170_usb_service();
    printf("%d:%u:",handled,sent_count-prior);
    if(sent_count>prior){
        for(i=0;i<15u;i++)printf("%02x",sent[i]);
    }
    putchar('\n');
}
int main(void){
    uint8_t item[12]={3,0,0x29,0};
    uint8_t manifest[4],single[4];
    fill_u32(item+4,0x11223344u);
    fill_u32(item+8,0x11223344u);
    fill_u32(manifest,b170_crc32(0,item,12));
    fill_u32(single,0x11223344u);
    run(B170_CAPS,23,0,0,0,0);
    run(B170_STATUS,23,0,0,0,0);
    run(B170_START,23,1,manifest,4,0);
    run(B170_ITEM,23,0,item,12,0);
    fm1_in.buttons=0;
    run(B170_ARM,23,0,0,0,0); /* physical chord must fail */
    fm1_in.buttons=3;
    run(B170_ARM,23,0,0,0,0); /* physical chord */
    run(B170_NEXT,23,0,single,4,0); /* before verified: denied */
    run(B170_STATUS,23,0,0,0,0);
    run(B170_ABORT,23,0,0,0,0);
    run(B170_STATUS,23,0,0,0,0);
    /* Negative framing cases must be identical to B172 byte-for-byte. */
    run(B170_START,63,1,manifest,4,1);
    run(B170_START,63,1,manifest,4,2);
    run(B170_ITEM,63,0,item,12,3);
    run(B170_START,63,1,manifest,4,4);
    run(B170_CAPS,63,0,0,0,5);
    run(B170_CAPS,63,0,0,0,6);
    run(B170_CAPS,63,0,0,0,7);
    run(B170_CAPS,63,0,0,0,8);
    run(B170_START,0,0,manifest,4,0);
    run(B170_ITEM,23,3,item,12,0);
    run(B170_ARM,23,1,0,0,0);
    run(B170_NEXT,23,1,single,4,0);
    run(B170_ABORT,23,1,0,0,0);
    run(B170_CAPS,23,0,0,0,0);
    return 0;
}
"""

class B173Usb06CompactReviewTests(unittest.TestCase):
    def test_source_ancestry_and_complete_legacy_nor_guards(self):
        with configured():
            b173.included_core_guards()
            stub=(
                '#include "beta126_drum_firmware.c"\n'
                '#include "beta101_abc_swap_service.c"\n'
                '#include "bk11k_firmware_service.c"\n'
                'if (!(b126_usb_service() || bk11j_usb_service())'
            )
            with (patch.object(b170,"PARENT_C_SHA",base.sha(stub.encode())),
                  patch.object(b170,"guards",return_value=None)):
                new=b171.candidate_source(stub)
                self.assertEqual(b171.restore_original(new),stub)
                self.assertEqual(new.count('#include "'+b173.USB06+'"'),1)
                for f in b172.ADAPTERS:
                    self.assertEqual(new.count('#include "'+f+'"'),1)

    def test_hard_memory_and_no_fwsc_or_device(self):
        self.assertEqual((b170.MIN_BANK_GAP,b170.MIN_STATIC_RAM),(4096,3072))
        s=(ROOT/"scripts/beta173_fm821_usb06_compact_review.py").read_text()
        self.assertIn("b170.build(link=args.link_review)",s)
        # Check the executable build path, excluding the preceding
        # fail-closed denylist that necessarily names prohibited functions.
        self.assertIn("def configure():",s)
        build_path=s.split("def configure():",1)[1]
        for deny in ("fw.rewrap(","M-UPGRADE(","flash_device(","mido.open_output(",
                     "ota_fwrite(","fl_erase("):
            self.assertNotIn(deny,build_path)
        self.assertIn('"physical_writes":False',build_path)

    def test_original_USB06_and_compact_wire_responses_match(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("Host C compiler unavailable")
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            src=folder/"usb06_parity.c"
            src.write_text(C_HARNESS)
            outputs=[]
            for new in (False,True):
                out=folder/("new" if new else "old")
                cmd=[cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",
                     "-Wno-unused-function","-I",str(PROJECT),str(src),
                     "-o",str(out)]
                if new:cmd.insert(1,"-DTEST_B173")
                c=subprocess.run(cmd,text=True,capture_output=True,timeout=30)
                self.assertEqual(c.returncode,0,c.stderr)
                q=subprocess.run([str(out)],text=True,capture_output=True,timeout=10)
                self.assertEqual(q.returncode,0,q.stderr)
                outputs.append(q.stdout)
            self.assertEqual(outputs[0],outputs[1],
                             "B173 changed actual device response to B172 frame")
            self.assertEqual(len(outputs[0].splitlines()),24)
            self.assertTrue(outputs[0].startswith("1:1:f0"))

if __name__=="__main__":
    unittest.main()
