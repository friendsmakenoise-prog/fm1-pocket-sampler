"""Fails closed for missing/changed USB/OTA/ROM anchors; no target toolchain needed."""
import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'hardware'/'ac791n'/'tools'))
import beta694_readonly_caps as p

LABELS=('ALL SEQ SCREEN PARITY','FM BASS OPERATOR EDIT')
GOOD='''#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)
static void service_update(void)
{
    bb_recovery_usb_poll();
    bb_recovery_ota_service();
}
#include "ota.c"
static __attribute__((noinline,used)) void bb_recovery_ota_service(void)
{
    ota_service();
}
static const char LABEL1[]="ALL SEQ SCREEN PARITY 990";
static const char LABEL2[]="FM BASS OPERATOR EDIT 990";
static const char *r[]={"FM-1_990","FM-1_990","FM-1_990","FM-1_990","FM-1_990"};
'''

class CapsPatchTests(unittest.TestCase):
    def test_recovery_anchor_remains_called_for_unmatched_messages(self):
        result=p.patch(GOOD,LABELS)
        self.assertIn('if (!bb694_caps_service()) bb_recovery_ota_service();',result)
        self.assertIn('    ota_service();',result)
        self.assertEqual(result.count(p.FEATURE),1)
        self.assertEqual(result.count('FM-1_991'),5)
    def test_no_flash_write_or_read_in_new_code(self):
        for forbidden in ('ota_erase(', 'ota_prog(', 'fl_prog', 'fl_erase', 'fl_read_ram(', 'ota_commit('):
            self.assertNotIn(forbidden,p.CORE)
    def test_caps_request_restricted_7bit_and_exact_length(self):
        self.assertIn('n!=BB694_REQ_LEN',p.CORE)
        self.assertIn('p[0]!=0x7Du',p.CORE)
        self.assertIn('p[5]>=0x80u',p.CORE)
        self.assertIn('ota_frame_done();',p.CORE)
    def test_stock_vm_always_reserved_and_write_capacity_zero(self):
        for required in ('0x00097000u','0x000ED000u','bb694_put_u32_7(wire+32u,0u)', 'wire[11]=0u'):
            self.assertIn(required,p.CORE)
    def test_missing_recovery_entry_stops(self):
        with self.assertRaisesRegex(ValueError,'service entry'):
            p.patch(GOOD.replace('    bb_recovery_ota_service();',''),LABELS)
    def test_modified_flash_gate_stops(self):
        with self.assertRaisesRegex(ValueError,'flash-write gate'):
            p.patch(GOOD.replace('0x000E5000u','0x000E6000u'),LABELS)
    def test_stale_identity_stops(self):
        with self.assertRaisesRegex(ValueError,'pristine'):
            p.patch(GOOD.replace('FM-1_990','FM-1_991'),LABELS)
    def test_duplicate_hook_stops(self):
        with self.assertRaisesRegex(ValueError,'service entry'):
            p.patch(GOOD.replace('    bb_recovery_ota_service();','    bb_recovery_ota_service();\n    bb_recovery_ota_service();'),LABELS)
    def test_c_is_7bit_payload_and_bounded(self):
        self.assertIn('#define BB694_WIRE_LEN 39u',p.CORE)
        self.assertIn('for(i=0u;i<5u;i++){p[i]=(uint8_t)(n&0x7Fu);n>>=7u;}',p.CORE)
        self.assertIn('(void)ota_wire_send(wire,BB694_WIRE_LEN);',p.CORE)

if __name__=='__main__':unittest.main()
