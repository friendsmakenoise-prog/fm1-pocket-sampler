"""B170 genuine device-side USB 0x06 restore lease: C harness + FM821 source guards.

No real-device access, NOR, MIDI, M-UPGRADE or updater.
Actual JieLi source/link requires owner's Mac and exact real B164 source SHA.
"""
from __future__ import annotations
import difflib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta170_fm821_restore_lease_native_review as b
import beta164_fm821_drum_velocity_cpu_review as b164
import beta162_fm821_cpu_bypass_review as b162
import beta158_fm820_fx_context_seq_glow_review as b158
import beta155_fm819_fx_return_glow_review as b155
import beta152_fm818_seq_led_dim_lab as b152
import beta147_fm816_timer5_shared_inline_lab as b147
import beta136_fm816_mpc_review as base
import beta138_fm816_led_lcd_audit as audit

CORE=ROOT/"hardware/ac791n/project/beta170_restore_lease_core.h"
C_HARNESS=r'''
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include "beta170_restore_lease_core.h"

static void put_u32(uint8_t *p,uint32_t x){
    p[0]=(uint8_t)x;p[1]=(uint8_t)(x>>8);
    p[2]=(uint8_t)(x>>16);p[3]=(uint8_t)(x>>24);
}
static void item(uint8_t *p,uint8_t svc,uint8_t target,uint8_t op,
                 uint32_t before,uint32_t after){
    p[0]=svc;p[1]=target;p[2]=op;p[3]=0u;
    put_u32(p+4,before);put_u32(p+8,after);
}
static uint32_t three_crc(const uint8_t a[12],
                          const uint8_t d[12],const uint8_t c[12]){
    return b170_crc32(b170_crc32(b170_crc32(0,a,12),d,12),c,12);
}
static void success(void){
    b170_lease x={0};
    uint8_t a[12],d[12],c[12];
    uint32_t crc;
    item(a,0x03,0,0x29,0x11223344,0x11223344);
    item(d,0x04,0,0x31,0x55667788,0x55667788);
    item(c,0x05,2,0x21,0x99aabbcc,0x12345678);
    crc=three_crc(a,d,c);
    assert(b170_start(&x,200,3,crc,1,1)==B170_ACCEPT);
    assert(b170_append(&x,200,0,a,2,1)==B170_ACCEPT);
    assert(b170_append(&x,200,1,d,3,1)==B170_ACCEPT);
    assert(b170_append(&x,200,2,c,4,1)==B170_ACCEPT);
    assert(b170_arm(&x,200,5,1,1,0)==B170_LOCKED);
    assert(!b170_probe(&x,0x03,0,0x29,0x11223344,6,1,1));
    assert(b170_arm(&x,200,7,1,1,1)==B170_ACCEPT);
    assert(!b170_probe(&x,0x03,0,0x2a,0x11223344,8,1,1));
    assert(!b170_probe(&x,0x04,0,0x31,0x55667788,8,1,1));
    assert(b170_probe(&x,0x03,0,0x29,0x11223344,8,1,1));
    assert(b170_accepted(&x,0x03,0,0x29,0x11223344,501,9)==B170_ACCEPT);
    assert(x.phase==B170_ACTIVE);
    b170_activity(&x,0x03,501,12,1,1);
    b170_observe_commit(&x,0x03,501,15,1);
    assert(x.phase==B170_COMMITTED);
    assert(b170_next(&x,200,0x11223344,16,1,1)==B170_ORDER);
    b170_observe_readback(&x,0x03,17,1);
    assert(x.phase==B170_VERIFIED);
    assert(b170_next(&x,200,0x11223344,18,1,1)==B170_ACCEPT);
    assert(x.phase==B170_ARMED && x.index==1);
    assert(b170_probe(&x,0x04,0,0x31,0x55667788,19,1,1));
    assert(b170_accepted(&x,0x04,0,0x31,0x55667788,502,20)==B170_ACCEPT);
    b170_observe_commit(&x,0x04,502,21,1);
    assert(x.phase==B170_COMMITTED);
    b170_observe_readback(&x,0x04,22,1);
    assert(b170_next(&x,200,0x55667788,23,1,1)==B170_ACCEPT);
    assert(b170_probe(&x,0x05,2,0x21,0x99aabbcc,24,1,1));
    assert(b170_accepted(&x,0x05,2,0x21,0x99aabbcc,503,25)==B170_ACCEPT);
    b170_observe_commit(&x,0x05,503,26,1);
    assert(x.phase==B170_VERIFIED);
    assert(b170_next(&x,200,0x12345678,27,1,1)==B170_ACCEPT);
    assert(x.phase==B170_DONE && x.index==3 && x.nonce==0);
    assert(!b170_probe(&x,0x03,0,0x29,0x11223344,28,1,1));
}
static void bad_manifest_and_duplicates(void){
    b170_lease x={0};uint8_t a[12],b[12];
    item(a,0x03,0,0x29,0x1111,0x1111);
    item(b,0x03,0,0x29,0x1111,0x1111);
    assert(b170_start(&x,100,0,0,1,1)==B170_LOCKED);
    assert(b170_start(&x,100,21,0,1,1)==B170_LOCKED);
    assert(b170_start(&x,100,2,0,1,1)==B170_ACCEPT);
    assert(b170_append(&x,100,0,a,2,1)==B170_ACCEPT);
    assert(b170_append(&x,100,1,b,3,1)==B170_INVALID);
    assert(x.phase==B170_REVOKED);
    item(b,0x03,1,0x2a,0x1111,0x1111); /* replace-anyway FORBIDDEN */
    assert(b170_start(&x,101,1,0,4,1)==B170_ACCEPT);
    assert(b170_append(&x,101,0,b,5,1)==B170_INVALID);
    item(b,0x05,2,0x21,0x1111,0x1111); /* old/new CRC same forbidden */
    assert(b170_start(&x,102,1,0,6,1)==B170_ACCEPT);
    assert(b170_append(&x,102,0,b,7,1)==B170_INVALID);
    item(b,0x04,1,0x31,0x1111,0x1111); /* DX7 target must be zero */
    assert(b170_start(&x,103,1,0,8,1)==B170_ACCEPT);
    assert(b170_append(&x,103,0,b,9,1)==B170_INVALID);
    item(b,0x03,0,0x21,0x1111,0x1111);
    assert(b170_start(&x,104,1,0,10,1)==B170_ACCEPT);
    assert(b170_append(&x,104,0,b,11,1)==B170_ACCEPT);
    assert(b170_arm(&x,104,12,1,1,1)==B170_CRC);
    assert(x.phase==B170_REVOKED);
}
static void timeout_and_mismatch(void){
    b170_lease x={0};uint8_t a[12];uint32_t crc;
    item(a,0x03,0,0x21,0x11223344,0x11223344);
    crc=b170_crc32(0,a,12);
    assert(b170_start(&x,300,1,crc,0,1)==B170_ACCEPT);
    assert(b170_append(&x,300,0,a,1,1)==B170_ACCEPT);
    assert(b170_arm(&x,300,2,1,1,1)==B170_ACCEPT);
    assert(!b170_probe(&x,0x03,1,0x21,0x11223344,3,1,1));
    assert(!b170_probe(&x,0x03,0,0x21,0x11223344,3,0,1));
    assert(!b170_probe(&x,0x03,0,0x21,0x11223344,3,1,0));
    assert(b170_start(&x,301,1,crc,4,1)==B170_BUSY);
    assert(!b170_probe(&x,0x03,0,0x21,0x11223344,2+B170_IDLE_MS,1,1));
    assert(x.phase==B170_REVOKED);
    assert(b170_start(&x,302,1,crc,0,1)==B170_ACCEPT);
    assert(b170_append(&x,302,0,a,1,1)==B170_ACCEPT);
    assert(b170_arm(&x,302,2,1,1,1)==B170_ACCEPT);
    assert(b170_accepted(&x,0x03,0,0x21,0x11223344,600,3)==B170_ACCEPT);
    b170_observe_commit(&x,0x03,600,4,0); /* no physical COMMIT/verify */
    assert(x.phase==B170_REVOKED);
}
int main(void){
    success();
    bad_manifest_and_duplicates();
    timeout_and_mismatch();
    return 0;
}
'''

class B170DeviceRestoreLease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ref=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        ref=base.variant_source(ref,"combined")
        ref=b147.variants(ref,"combined")
        ref=b152.candidate_source(ref)
        ref=b155.candidate_source(ref)
        ref=b158.candidate_source(ref)
        ref=b162.candidate_source(ref)
        cls.fixture=b164.candidate_source(ref)

    def test_exact_real_mac_B164_native_source_pin(self):
        self.assertEqual(b.PARENT_C_SHA,
             "37c9b63aae15b249e9391582832760f2f62f9938c4ff0fa6a70ec3a615c37b12")
        self.assertEqual(b.PARENT_NATIVE_SHA,
             "23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d")
        self.assertEqual((b.PARENT_RAM_FREE,b.PARENT_BBD1_GAP,b.PARENT_FAST_CODE),
                         (10800,6064,10572))
        self.assertNotEqual(base.sha(self.fixture.encode()),b.PARENT_C_SHA)

    def test_refuses_synthetic_parent_for_actual_mac_build(self):
        with patch.object(b.b164,"parent_source",return_value=self.fixture), \
             patch.object(b.b164,"candidate_source",side_effect=lambda x:x):
            with self.assertRaisesRegex(base.Stop,"real B164/FM821"):
                b.parent_source()

    def test_native_C_uses_only_exact_four_include_dispatch_edits(self):
        # The historical FM793 synthetic test fixture predates B126 and
        # does not contain any actual live NOR 0x03/04/05 adapters.
        # Exercise the four exact source splice anchors with a minimal
        # stub; the production generator separately SHA-pins ACTUAL B164.
        stub=(
            '#include "beta126_drum_firmware.c"\n'
            '#include "beta101_abc_swap_service.c"\n'
            '#include "bk11k_firmware_service.c"\n'
            'if (!(b126_usb_service() || bk11j_usb_service())'
        )
        with patch.object(b,"PARENT_C_SHA",base.sha(stub.encode())), \
             patch.object(b,"guards",return_value=None):
            result=b.candidate_source(stub)
            self.assertEqual(b.restore_original(result),stub)
        self.assertEqual(result.count('#include "beta170_restore_auth_service.c"'),1)
        self.assertEqual(result.count('#include "beta170_abc_restore_service.c"'),1)
        self.assertEqual(result.count('#include "beta170_dx7_restore_service.c"'),1)
        self.assertEqual(result.count('#include "beta170_drum_restore_service.c"'),1)
        self.assertEqual(result.count("b170_usb_service()"),1)

    def test_connected_real_C_safety_source_markers(self):
        b.included_core_guards()
        root=ROOT/"hardware/ac791n/project"
        for name in (b.CORE,b.USB06,*b.NEW_ADAPTERS):
            self.assertTrue((root/name).is_file())
        c=(root/b.CORE).read_text()
        self.assertIn("return x->slot<3u",c)
        self.assertIn("x->begin_op==0x29u",c)
        self.assertNotIn("x->begin_op==0x2au",c)
        self.assertIn("r->phase=B170_REVOKED",c)
        self.assertIn("r->actual_manifest_crc=b170_crc32(",c)

    def test_all_three_legacy_NOR_handlers_are_copied_not_replaced(self):
        root=ROOT/"hardware/ac791n/project"
        paths=(
            ("beta126_drum_firmware.c","beta170_drum_restore_service.c",
             ("b126_current_bank","b126_final_bank","b126_flash_erase",
              "b126_flash_program","b126_flash")),
            ("beta101_abc_swap_service.c","beta170_abc_restore_service.c",
             ("beta100_dismount","beta101_hal_erase")),
            ("bk11k_firmware_service.c","beta170_dx7_restore_service.c",()),
        )
        for old,new,names in paths:
            oldsrc=(root/old).read_text()
            newsrc=(root/new).read_text()
            with self.subTest(adapter=new):
                self.assertGreater(
                    difflib.SequenceMatcher(None,oldsrc,newsrc,autojunk=False).ratio(),0.55)
                for fn in names:
                    if fn=="b126_flash_program":
                        # The original protected C function's parameters
                        # are split across two physical lines; the generic
                        # single-line extractor deliberately can't parse it.
                        oldblock=oldsrc.split("static int b126_flash_program(",1)[1].split(
                            "static int b126_current_bank(",1)[0]
                        newblock=newsrc.split("static int b126_flash_program(",1)[1].split(
                            "static int b126_current_bank(",1)[0]
                        self.assertEqual(oldblock,newblock,fn)
                    else:
                        self.assertEqual(audit.function_source(oldsrc,fn),
                                         audit.function_source(newsrc,fn),fn)
                self.assertIn("b170_probe(&b170_restore_lease",newsrc)

    def test_c_core_compiles_and_exercises_physical_single_chord_fuzz(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("host C compiler unavailable")
        with tempfile.TemporaryDirectory() as temporary:
            d=Path(temporary)
            src=d/"main.c";out=d/"core_test"
            src.write_text(C_HARNESS)
            c=subprocess.run(
                [cc,"-std=c11","-Wall","-Wextra","-Werror",
                 "-Wno-unused-function","-I",str(CORE.parent),
                 str(src),"-o",str(out)],text=True,capture_output=True,
                timeout=30)
            self.assertEqual(c.returncode,0,c.stdout+"\n"+c.stderr)
            run=subprocess.run([str(out)],text=True,capture_output=True,timeout=5)
            self.assertEqual(run.returncode,0,run.stdout+"\n"+run.stderr)

    def test_device_arming_never_trusts_host_claim_or_fake_permit(self):
        root=ROOT/"hardware/ac791n/project"
        s=(root/b.USB06).read_text()
        self.assertIn("b170_physical_chord()",s)
        self.assertIn("b170_home()",s)
        self.assertIn("bb430_page==BB430_PAGE_HOME",s)
        self.assertIn("frame[3]!=0x06u",s)
        self.assertIn("b170_usb_service(void)",s)
        self.assertIn("b170_arm(&b170_restore_lease,nonce,now,",s)
        for name in b.NEW_ADAPTERS:
            code=(root/name).read_text()
            self.assertIn("if(!lease_begin)b170_revoke(&b170_restore_lease);",code)
            self.assertIn("b170_accepted(&b170_restore_lease",code)

    def test_original_FM821_always_needs_per_BEGIN_home_select(self):
        src=(ROOT/"companion/bboy_beta168_restore_session_contract.py").read_text()
        self.assertIn("def device_requires_per_begin_confirmation(",src)
        self.assertIn("    return True",src)
        # New C is NOT in the verified full FM821 B166 app or firmware.
        old=(ROOT/"scripts/install_beta166_fm821_complete_companion_v1311.py").read_text()
        self.assertNotIn("BB170_RESTORE",old)
        self.assertNotIn("beta170_restore_auth_service.c",old)

    def test_budget_reports_exact_shortfall_but_never_weakens_guard(self):
        parent=b.budget_status(10800,6064,345904)
        self.assertTrue(parent["passes_both_hard_gates"])
        self.assertEqual(parent["static_RAM_shortfall_bytes"],0)
        self.assertEqual(parent["drum_bank_gap_shortfall_bytes"],0)
        ram=b.budget_status(2000,5000,347000)
        self.assertFalse(ram["passes_both_hard_gates"])
        self.assertEqual(ram["static_RAM_shortfall_bytes"],1072)
        self.assertEqual(ram["drum_bank_gap_shortfall_bytes"],0)
        flash=b.budget_status(8500,4000,348000)
        self.assertFalse(flash["passes_both_hard_gates"])
        self.assertEqual(flash["drum_bank_gap_shortfall_bytes"],96)
        self.assertEqual(flash["linked_native_delta_vs_B164_bytes"],2096)
        both=b.budget_status(3071,4095,348000)
        self.assertFalse(both["passes_both_hard_gates"])
        self.assertEqual(both["static_RAM_shortfall_bytes"],1)
        self.assertEqual(both["drum_bank_gap_shortfall_bytes"],1)
        edge=b.budget_status(3072,4096,347872)
        self.assertTrue(edge["passes_both_hard_gates"])
        for wrong in (None,3.0,"1000",True):
            with self.subTest(wrong=wrong),self.assertRaises(base.Stop):
                b.budget_status(wrong,4096,347872)
        script=(ROOT/"scripts/beta170_fm821_restore_lease_native_review.py").read_text()
        for marker in (
            "Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip",
            "Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.json",
            '"flash_approved":False',
            'budget=budget_status(free,gap,len(binary))',
            'if not budget["passes_both_hard_gates"]:',
            'need(False,"reserve exhausted:',
            'NO FWSC / DO NOT FLASH.',
        ):
            self.assertIn(marker,script)

    def test_existing_native_budget_uses_linked_ELF_without_relink(self):
        p=(ROOT/"scripts/beta170_inspect_existing_native_budget.py").read_text()
        for marker in (
            "review.output_folder(source)",
            "review.budget_status(free,gap,len(native))",
            'compiler.symval(syms,"_bss_end")-compiler.RAM_ORIGIN',
            "origin.BASE-origin.APP-len(native)",
            "Beta170_Existing_Link_Resource_Diagnostic_ONLY.zip",
            '"full_native_safety_audit_completed":False',
            '"flash_approved":False',
        ):
            self.assertIn(marker,p)
        for forbidden in (
            "linker.actual_link(","subprocess.run(",
            "mido.open_input(","mido.open_output(",
            "fw.rewrap(","ota_fwrite(","M-UPGRADE(","fl_erase(",
        ):
            self.assertNotIn(forbidden,p)

    def test_no_fwsc_device_hardware_access_or_native_claim_before_mac(self):
        script=(ROOT/"scripts/beta170_fm821_restore_lease_native_review.py").read_text()
        for forbidden in (
            "mido.open_input(","mido.open_output(","M-UPGRADE(",
            "ota_fwrite(","fl_erase(","usb_write(","fw.rewrap(",
            "flash_device(","send_firmware(",
        ):
            self.assertNotIn(forbidden,script)
        for required in (
            '"flash_approved":False',
            '"hardware_access":False',
            '"physical_writes":False',
            '"full_companion_one_button_integration_complete":False',
            'linker.actual_link(',
            'unique("b170_usb_service",".text")',
            'unique("bb145_timer5_irq",".ram_text")',
            'budget=budget_status(free,gap,len(binary))',
            'if not budget["passes_both_hard_gates"]:',
            'ram_short=max(0,MIN_STATIC_RAM-free)',
            'gap_short=max(0,MIN_BANK_GAP-gap)',
            "Beta170_FM821_One_Gesture_Restore_Native_Link_Review_Bundle.zip",
        ):
            self.assertIn(required,script)
        self.assertNotEqual(b.DEST,b164.DEST)
        self.assertEqual(b.MIN_BANK_GAP,4096)

if __name__=="__main__":
    unittest.main()
