"""Stage H local/offline safety tests. Never connect to MIDI/USB."""
import hashlib, importlib.util, os, shutil, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
import beta71_stage_h_nor_model as nor
import beta71_stage_h_ownership_audit as audit

class StageHChecks(unittest.TestCase):
    def test_two_copy_power_fail_nor(self):
        self.assertGreaterEqual(nor.run_exhaustive_model(),40)

    def test_known_gap_slices_and_journal_capacity(self):
        self.assertEqual(nor.GAP,4*nor.SECTOR)
        self.assertEqual(nor.SLOT,2*nor.SECTOR)
        self.assertEqual(nor.DATA_CAP,nor.SLOT-nor.PAGE)
        self.assertEqual(nor.META,nor.DATA_CAP)
        self.assertEqual(nor.COMMIT,nor.SLOT-len(nor.DONE))
        self.assertEqual(8192-nor.DATA_CAP,256)

    def test_erase_does_not_touch_other_slot(self):
        f=nor.Flash()
        before=b'A'*300
        for op in nor.make_steps(0,before,1):nor.apply(f,op)
        a=bytes(f.data[:nor.SLOT])
        for op in nor.make_steps(1,b'B'*1024,2):nor.apply(f,op)
        self.assertEqual(bytes(f.data[:nor.SLOT]),a)

    def test_generation_rollover(self):
        f=nor.Flash()
        for op in nor.make_steps(0,b'1'*100,0xffffffff):nor.apply(f,op)
        for op in nor.make_steps(1,b'2'*100,0):nor.apply(f,op)
        self.assertEqual(nor.latest(f)[0],1)

    def test_reject_unsafe_program_range(self):
        f=nor.Flash()
        for addr, content in [(-1,b'\xff'),(16384,b'\x00'),(255,b'\x00'*2)]:
            with self.assertRaises(nor.NorError):f.prog(addr,content)
        with self.assertRaises(nor.NorError):f.erase4k(16383)

    def test_unchanged_byte_commit_does_not_activate_early(self):
        f=nor.Flash()
        for op in nor.make_steps(0,b'old',2):nor.apply(f,op)
        steps=list(nor.make_steps(1,b'new',3))
        for step in steps[:-1]:nor.apply(f,step)
        self.assertEqual(nor.latest(f)[0],0)
        f.prog(nor.SLOT+nor.COMMIT,b'DON')
        self.assertEqual(nor.latest(f)[0],0)
        f.prog(nor.SLOT+nor.COMMIT+3,b'E')
        self.assertEqual(nor.latest(f)[0],1)

    def test_manifest_errors_are_fail_closed(self):
        data=b'\xff'*16384
        self.assertEqual(audit.sha(data),audit.EXPECTED['gap'])
        self.assertNotEqual(audit.sha(data[:-1]),audit.EXPECTED['gap'])
        with self.assertRaisesRegex(ValueError,'STOP'):audit.must(False,'example')

    def test_report_is_explicitly_blocked(self):
        example={k:'sample' for k in ('gap_sha','stageg_sha','source_sha','ota_sha')}
        example.update(ota_size=19969,flash_bin_size=0x93000,stock_present=False,stock_ota_same=None)
        report=audit.render(example,52)
        self.assertIn('PERSISTENT WRITABLE FLASH CAPACITY AUTHORISED: ZERO BYTES.', report)
        self.assertIn('Stock loader erase map over gap: NOT PROVEN.',report)
        self.assertIn('256 bytes.',report)
        self.assertNotIn('SAFE TO FLASH',report)

    def test_ota_gate_and_no_hardware_code(self):
        src=(TOOLS/'beta71_stage_h_ownership_audit.py').read_text()
        model=(TOOLS/'beta71_stage_h_nor_model.py').read_text()
        for blocked in ('import mido', 'import serial', 'usb.core', 'subprocess.run', 'socket.'):
            self.assertNotIn(blocked,src+model)
        self.assertIn(audit.FLASH_GATE,src)
        self.assertNotIn('ota_prog(',src+model)
        self.assertNotIn('ota_erase(',src+model)

    def test_outer_package_parser_fails_bad_or_short(self):
        with self.assertRaisesRegex(ValueError,'STOP'):audit.parse_fwsc(b'')
        with self.assertRaisesRegex(ValueError,'STOP'):audit.parse_fwsc(b'\0'*1000)

    def test_stage_e_contract_if_present(self):
        p=ROOT/'hardware/ac791n/project/bb71_project_journal.h'
        if not p.is_file():self.skipTest('Stage E source not installed in temporary test tree')
        h=p.read_text()
        for token in ('#define BB71J_SLOT_SIZE 8192u',
                      '#define BB71J_META_OFF 7936u',
                      '#define BB71J_COMMIT_OFF 8188u'):
            self.assertIn(token,h)

    def test_actual_user_reference_if_present(self):
        fw=audit.FW
        if not fw.is_file():self.skipTest('Mac-built Stage G candidate absent')
        payload=fw.read_bytes()
        self.assertEqual(audit.sha(payload),audit.EXPECTED['stageg'])
        pkg=audit.parse_fwsc(payload)
        self.assertEqual(audit.sha(pkg['ota.bin']),audit.EXPECTED['ota'])
        self.assertEqual(len(pkg['flash.bin']),0x93000)

    def test_source_exact_if_present(self):
        p=audit.SRC
        if not p.is_file():self.skipTest('Generated Stage G source absent')
        self.assertEqual(audit.sha(p.read_bytes()),audit.EXPECTED['src'])
        self.assertEqual(p.read_text().count(audit.FLASH_GATE),1)

if __name__ == '__main__': unittest.main()
