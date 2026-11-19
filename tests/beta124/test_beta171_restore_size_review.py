"""B171 FM821 restore lease source-size pilot — no device access or firmware.

The real PI32V2 link remains an owner-Mac-only gate. These tests compile the
HAL-free lease core and shared helpers, check original B170 C ownership
guards, and require byte-exact reversal to the linked FM821/B164 parent.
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
import beta171_fm821_restore_lease_size_review as b171
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base
from test_beta170_restore_lease_native_review import C_HARNESS

PROJECT=ROOT/"hardware/ac791n/project"

@contextmanager
def configured():
    """Never leak B171 build bindings into the original B170 regression suite."""
    original={k:getattr(b170,k) for k in b171.ORIGINAL}
    try:
        b171.configure()
        yield
    finally:
        for k,v in original.items():
            setattr(b170,k,v)

SHARED_HARNESS=r"""
#include <assert.h>
#include <stdint.h>
#include "beta171_restore_lease_core.h"
static b170_lease b170_restore_lease;
#include "beta171_restore_shared.h"

static void put(uint8_t*p,uint32_t x){
    p[0]=(uint8_t)x;p[1]=(uint8_t)(x>>8);
    p[2]=(uint8_t)(x>>16);p[3]=(uint8_t)(x>>24);
}
static void item(uint8_t *p,uint8_t svc,uint8_t slot,uint8_t op,
                 uint32_t before,uint32_t after){
    p[0]=svc;p[1]=slot;p[2]=op;p[3]=0;
    put(p+4,before);put(p+8,after);
}
int main(void){
    uint8_t wire[20]={0},raw[12],lease=99;
    uint16_t n=77;
    wire[11]=1;wire[12]=2;wire[13]=3;wire[14]=4;
    wire[15]=5;wire[16]=6;wire[17]=7;wire[18]=8;
    assert(b171_begin_crc(wire)==0x78563412u);
    /* Legacy physical confirmation is honoured only with no batch. */
    assert(b171_begin_permission(B170_S03,0,0x29,0,1,1,1,1,&lease)==1);
    assert(lease==0);
    assert(b171_begin_permission(B170_S03,0,0x29,0,1,1,1,0,&lease)==0);
    item(raw,B170_S03,0,0x29,0x11223344u,0x11223344u);
    assert(b170_start(&b170_restore_lease,n,1,b170_crc32(0,raw,12),1,1)==B170_ACCEPT);
    assert(b170_append(&b170_restore_lease,n,0,raw,2,1)==B170_ACCEPT);
    assert(b171_begin_permission(B170_S03,0,0x29,0x11223344u,3,1,1,1,&lease)==0);
    assert(lease==0); /* PREPARE may not use a legacy chord. */
    assert(b170_arm(&b170_restore_lease,n,4,1,1,1)==B170_ACCEPT);
    assert(b171_begin_permission(B170_S03,0,0x29,0x11223344u,5,1,1,0,&lease)==1);
    assert(lease==1); /* One prior real HOME+SELECT is sufficient. */
    assert(b170_accepted(&b170_restore_lease,B170_S03,0,0x29,
                         0x11223344u,12,6)==B170_ACCEPT);
    assert(b171_begin_permission(B170_S03,1,0x29,0x11223344u,7,1,1,1,&lease)==0);
    assert(lease==0); /* No unrelated BEGIN within an active batch. */
    b170_revoke(&b170_restore_lease);
    assert(b171_begin_permission(B170_S03,0,0x29,0,8,1,1,1,&lease)==1);

    /* An armed mismatch must revoke the complete lease. */
    assert(b170_start(&b170_restore_lease,88,1,b170_crc32(0,raw,12),9,1)==B170_ACCEPT);
    assert(b170_append(&b170_restore_lease,88,0,raw,10,1)==B170_ACCEPT);
    assert(b170_arm(&b170_restore_lease,88,11,1,1,1)==B170_ACCEPT);
    assert(b171_begin_permission(B170_S03,1,0x29,0x11223344u,
                                 12,1,1,1,&lease)==0);
    assert(b170_restore_lease.phase==B170_REVOKED);
    return 0;
}
"""

class B171SizeRefinement(unittest.TestCase):
    def test_parent_safety_guards_and_unchanged_non_usb_source(self):
        with configured():
            b171.included_core_guards()
            # GitHub CI lacks owner's ignored B126/B164 native link files.
            # Prove reversible four-edit dispatch independently on a pinned
            # synthetic source; production B171 --source-only/--link-review
            # still require the REAL B164 source SHA on the owner's Mac.
            stub=(
                '#include "beta126_drum_firmware.c"\\n'
                '#include "beta101_abc_swap_service.c"\\n'
                '#include "bk11k_firmware_service.c"\\n'
                'if (!(b126_usb_service() || bk11j_usb_service())'
            )
            with patch.object(b170,"PARENT_C_SHA",base.sha(stub.encode())), \\
                 patch.object(b170,"guards",return_value=None):
                candidate=b171.candidate_source(stub)
                self.assertEqual(b171.restore_original(candidate),stub)
            self.assertEqual(b170.PARENT_C_SHA,
                "37c9b63aae15b249e9391582832760f2f62f9938c4ff0fa6a70ec3a615c37b12")
            self.assertEqual(candidate.count('#include "'+b171.USB06+'"'),1)
            for n in b171.NEW_ADAPTERS:
                self.assertEqual(candidate.count('#include "'+n+'"'),1)
            self.assertEqual(candidate.count("b170_usb_service()"),1)

    def test_original_b170_files_unmodified_shadow_overlays_only(self):
        with configured():
            b171.included_core_guards()
            self.assertNotEqual(b171.CORE,b171.ORIGINAL["CORE"])
            self.assertNotEqual(b171.USB06,b171.ORIGINAL["USB06"])
            self.assertTrue(all(x!=y for x,y in
                 zip(b171.NEW_ADAPTERS,b171.OLD_ADAPTERS)))
            for p in b171.NEW_ADAPTERS:
                s=(PROJECT/p).read_text()
                self.assertIn("b170_idle()",s)
                self.assertIn("b171_begin_permission(",s)
                self.assertIn("b171_begin_crc(frame)",s)

    def test_signed_receive_paths_and_banked_ownership_remain(self):
        with configured():
            b171.included_core_guards()
        for old,new in zip(b171.OLD_ADAPTERS,b171.NEW_ADAPTERS):
            a=(PROJECT/old).read_text()
            b=(PROJECT/new).read_text()
            for marker in ("b170_accepted(&b170_restore_lease",
                           "b170_observe_commit(&b170_restore_lease",
                           "b170_revoke(&b170_restore_lease"):
                self.assertIn(marker,a)
                self.assertIn(marker,b)
        self.assertIn("b170_physical_chord()",
                      (PROJECT/b171.USB06).read_text())

    def test_unchanged_memory_reserves_and_no_fwsc_or_live_writer(self):
        self.assertEqual((b170.MIN_STATIC_RAM,b170.MIN_BANK_GAP),(3072,4096))
        self.assertEqual((b170.PARENT_RAM_FREE,b170.PARENT_BBD1_GAP),(10800,6064))
        src=(ROOT/"scripts/beta171_fm821_restore_lease_size_review.py").read_text()
        self.assertIn("b170.build(link=args.link_review)",src)
        for forbidden in ("M-UPGRADE(", "mido.open_output(",
                          "flash_device(", "fl_erase(", "fw.rewrap("):
            self.assertNotIn(forbidden,src)
        self.assertIn('flash_approved":False',src)
        self.assertIn('physical_writes":False',src)

    def _compile(self,code):
        cc=shutil.which("cc")
        if not cc:self.skipTest("No native host C compiler")
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            src=p/"b171_harness.c";dst=p/"harness"
            src.write_text(code)
            c=subprocess.run([cc,"-std=c11","-Wall","-Wextra","-Werror",
                "-Wno-unused-function","-I",str(PROJECT),str(src),"-o",str(dst)],
                capture_output=True,text=True,timeout=30)
            self.assertEqual(c.returncode,0,c.stdout+"\n"+c.stderr)
            v=subprocess.run([str(dst)],capture_output=True,text=True,timeout=10)
            self.assertEqual(v.returncode,0,v.stdout+"\n"+v.stderr)

    def test_exact_b170_lease_C_harness_works_with_b171_core(self):
        self._compile(C_HARNESS.replace("beta170_restore_lease_core.h",
                                        "beta171_restore_lease_core.h"))

    def test_shared_helpers_malformed_order_and_real_ARM(self):
        self._compile(SHARED_HARNESS)

if __name__=="__main__":
    unittest.main()
