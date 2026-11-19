"""B172 shared restore reply observer: host-only C tests and source lineage.

No device I/O or firmware image generation. The owner Mac supplies the
real SHA-locked B164 native link for code-size and physical guards.
"""
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta172_fm821_restore_lease_reply_review as b172
import beta171_fm821_restore_lease_size_review as b171
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base

PROJECT=ROOT/"hardware/ac791n/project"

@contextmanager
def configured():
    a={k:getattr(b170,k) for k in
       ("CORE","USB06","NEW_ADAPTERS","MARK","DEST","SOURCE_NAME",
        "candidate_source","restore_original","included_core_guards")}
    b={k:getattr(b171,k) for k in
       ("CORE","SHARED","USB06","NEW_ADAPTERS","MARK","DEST",
        "SOURCE_NAME","included_core_guards")}
    try:
        b172.configure()
        yield
    finally:
        for k,v in b.items():setattr(b171,k,v)
        for k,v in a.items():setattr(b170,k,v)

C_REPLIES=r"""
#include <stdint.h>
#include <assert.h>
#include "beta171_restore_lease_core.h"
static b170_lease b170_restore_lease;
#include "beta172_restore_shared.h"
static void put(uint8_t *p,uint32_t x){
    p[0]=(uint8_t)x;p[1]=(uint8_t)(x>>8);
    p[2]=(uint8_t)(x>>16);p[3]=(uint8_t)(x>>24);
}
static void item(uint8_t *p,uint8_t s,uint8_t slot,uint8_t op,
                 uint32_t before,uint32_t after){
    p[0]=s;p[1]=slot;p[2]=op;p[3]=0;
    put(p+4,before);put(p+8,after);
}
static void reset(void){
    b170_restore_lease=(b170_lease){0};
}
static void prepared(uint8_t svc,uint8_t slot,uint8_t op,
                     uint32_t before,uint32_t after){
    uint8_t p[12];
    reset();item(p,svc,slot,op,before,after);
    assert(b170_start(&b170_restore_lease,50,1,b170_crc32(0,p,12),1,1)==B170_ACCEPT);
    assert(b170_append(&b170_restore_lease,50,0,p,2,1)==B170_ACCEPT);
    assert(b170_arm(&b170_restore_lease,50,3,1,1,1)==B170_ACCEPT);
    assert(b170_probe(&b170_restore_lease,svc,slot,op,before,4,1,1));
    assert(b170_accepted(&b170_restore_lease,svc,slot,op,before,65,5)==B170_ACCEPT);
}
static void abc(void){
    prepared(B170_S03,1,0x29u,0x11223344u,0x11223344u);
    b172_note_reply(B170_S03,B172_EVENT_OTHER,B172_REPLY_ACCEPT,1,65,6,1,1);
    assert(b170_restore_lease.phase==B170_ACTIVE);
    /* The A/B/C receiver may report VERIFIED for a legitimate chunk. */
    b172_note_reply(B170_S03,B172_EVENT_OTHER,B172_REPLY_VERIFIED,1,65,7,1,1);
    assert(b170_restore_lease.phase==B170_ACTIVE);
    b172_note_reply(B170_S03,B172_EVENT_COMMIT,B172_REPLY_VERIFIED,1,65,8,1,1);
    assert(b170_restore_lease.phase==B170_COMMITTED);
    b172_note_reply(B170_S03,B172_EVENT_READ_END,B172_REPLY_VERIFIED,0,65,9,1,1);
    assert(b170_restore_lease.phase==B170_REVOKED); /* wrong slot denied */

    prepared(B170_S03,1,0x29u,0x11223344u,0x11223344u);
    b172_note_reply(B170_S03,B172_EVENT_COMMIT,B172_REPLY_VERIFIED,1,65,8,1,1);
    b172_note_reply(B170_S03,B172_EVENT_READ_END,B172_REPLY_VERIFIED,1,65,9,1,1);
    assert(b170_restore_lease.phase==B170_VERIFIED);
    assert(b170_next(&b170_restore_lease,50,0x11223344u,10,1,1)==B170_ACCEPT);
    assert(b170_restore_lease.phase==B170_DONE);
}
static void dx(void){
    prepared(B170_S04,0,0x31u,0xabcdef01u,0xabcdef01u);
    /* DX7 intermediate VERIFY is not an accepted DATA reply. */
    b172_note_reply(B170_S04,B172_EVENT_OTHER,B172_REPLY_VERIFIED,0,65,6,1,1);
    assert(b170_restore_lease.phase==B170_REVOKED);

    prepared(B170_S04,0,0x31u,0xabcdef01u,0xabcdef01u);
    b172_note_reply(B170_S04,B172_EVENT_OTHER,B172_REPLY_ACCEPT,0,65,6,1,1);
    b172_note_reply(B170_S04,B172_EVENT_COMMIT,B172_REPLY_VERIFIED,0,65,7,1,1);
    assert(b170_restore_lease.phase==B170_COMMITTED);
    b172_note_reply(B170_S04,B172_EVENT_READ_END,B172_REPLY_VERIFIED,0,65,8,1,1);
    assert(b170_restore_lease.phase==B170_VERIFIED);

    prepared(B170_S04,0,0x31u,0xabcdef01u,0xabcdef01u);
    b172_note_reply(B170_S04,B172_EVENT_ABORT,B172_REPLY_ACCEPT,0,65,6,1,1);
    assert(b170_restore_lease.phase==B170_REVOKED);
}
static void drum(void){
    prepared(B170_S05,3,0x21u,0xabcdef01u,0x12345678u);
    b172_note_reply(B170_S05,B172_EVENT_OTHER,B172_REPLY_VERIFIED,3,65,6,1,1);
    assert(b170_restore_lease.phase==B170_ACTIVE);
    b172_note_reply(B170_S05,B172_EVENT_COMMIT,B172_REPLY_VERIFIED,3,65,7,1,1);
    assert(b170_restore_lease.phase==B170_VERIFIED);
    b172_note_reply(B170_S05,B172_EVENT_DRUM_READ,B172_REPLY_ACCEPT,3,65,8,1,1);
    assert(b170_restore_lease.phase==B170_VERIFIED);
    assert(b170_restore_lease.last_ms==8);
    b172_note_reply(B170_S05,B172_EVENT_DRUM_READ,0,3,65,9,1,1);
    assert(b170_restore_lease.last_ms==8); /* reject unverified progress */
    b172_note_reply(B170_S05,B172_EVENT_ABORT,0,3,65,10,1,1);
    assert(b170_restore_lease.phase==B170_REVOKED);
}
static void common_failures(void){
    prepared(B170_S03,0,0x29u,0x11223344u,0x11223344u);
    b172_note_reply(B170_S03,B172_EVENT_OTHER,B172_REPLY_ACCEPT,0,66,6,1,1);
    assert(b170_restore_lease.phase==B170_REVOKED); /* mismatched nonce */
    prepared(B170_S04,0,0x31u,0x11223344u,0x11223344u);
    b172_note_reply(B170_S04,B172_EVENT_COMMIT,0,0,65,6,1,1);
    assert(b170_restore_lease.phase==B170_REVOKED);
}
int main(void){
    abc();dx();drum();common_failures();
    return 0;
}
"""

class B172RestoreReplySizeTests(unittest.TestCase):
    def test_no_original_nor_or_audio_changes_and_reversible_source(self):
        with configured():
            b172.included_core_guards()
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
                self.assertEqual(new.count('#include "'+b172.USB06+'"'),1)
                for f in b172.ADAPTERS:
                    self.assertEqual(new.count('#include "'+f+'"'),1)

    def test_source_guards_halt_on_tampered_old_nor_receiver(self):
        with configured():
            b172.included_core_guards()
            s=(PROJECT/b172.ADAPTERS[0]).read_text()
            self.assertIn("b126_receive(&b126_live,&f,idle,confirmed",s)
            dx=(PROJECT/b172.ADAPTERS[2]).read_text()
            self.assertIn("op=n>=5u?frame[4]:0u;",dx)
            self.assertIn("b172_note_reply(",dx)

    def test_physical_drum_program_multiline_body_unchanged(self):
        # The original function declaration is split across multiple
        # lines; verify its full body rather than weakening safety audit.
        old=(PROJECT/b172.PREVIOUS_ADAPTERS[0]).read_text()
        new=(PROJECT/b172.ADAPTERS[0]).read_text()
        def body(src):
            return src.split("static int b126_flash_program(",1)[1].split(
                "static int b126_current_bank(",1)[0]
        self.assertEqual(body(old),body(new))
        self.assertIn("b126_program_ram",body(old))

    def test_protected_resource_gates_and_no_write_or_fwsc(self):
        self.assertEqual((b170.MIN_STATIC_RAM,b170.MIN_BANK_GAP),(3072,4096))
        script=(ROOT/"scripts/beta172_fm821_restore_lease_reply_review.py").read_text()
        self.assertIn("b170.build(link=a.link_review)",script)
        for x in ("mido.open_output(","flash_device(","fl_erase(","M-UPGRADE(",
                  "fw.rewrap("):
            self.assertNotIn(x,script)
        self.assertIn('physical_writes":False',script)

    def test_actual_shared_C_state_machine_reply_edges(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("Host C compiler missing")
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"b172_reply_harness.c"
            binary=Path(folder)/"harness"
            f.write_text(C_REPLIES)
            cp=subprocess.run(
                [cc,"-std=c11","-Wall","-Wextra","-Werror",
                 "-Wno-unused-function","-I",str(PROJECT),
                 str(f),"-o",str(binary)],
                capture_output=True,text=True,timeout=40)
            self.assertEqual(cp.returncode,0,cp.stdout+"\n"+cp.stderr)
            proc=subprocess.run([str(binary)],capture_output=True,text=True,timeout=10)
            self.assertEqual(proc.returncode,0,proc.stdout+"\n"+proc.stderr)

if __name__=="__main__":
    unittest.main()
