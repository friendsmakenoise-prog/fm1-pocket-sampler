import importlib.util, pathlib, shutil, subprocess, tempfile, unittest, sys, hashlib, zlib
THIS=pathlib.Path(__file__).resolve()
ROOT=next((p for p in (THIS.parents[1],THIS.parents[2])
           if (p/'scripts/stagebk8_abc_first_audio.py').is_file()),None)
if ROOT is None:raise RuntimeError('BK8 test cannot locate scripts in zip or installed repo')
SCRIPT=ROOT/'scripts/stagebk8_abc_first_audio.py'
FRAGMENT=ROOT/'project/stagebk8_nor_abc_playback.c'
if not FRAGMENT.is_file():FRAGMENT=ROOT/'hardware/ac791n/project/stagebk8_nor_abc_playback.c'
PROVISION=ROOT/'scripts/stagebk8_provision.py'
NATIVE=THIS.parent/'bk8_nor_native.c'
SPEC=importlib.util.spec_from_file_location('stagebk8_abc_first_audio',SCRIPT)
bk=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(bk)
S=FRAGMENT.read_text()
FIX='''
#include "stageaz_bbx_receipt_service.c"
#include "stagebi_provisioner_service.c"
#include "stagebe_bbu_flash_adapter.c"
if (!stagebi_usb_service() && !bbx_receipt_service()) { }
static const uint8_t BB420_SOURCE_A[BB_CHOP_BREAK_FRAMES] = {1};
static const uint8_t BB420_SOURCE_B[BB_CHOP_BREAK_FRAMES] = {2};
static const uint8_t BB420_SOURCE_C[BB_CHOP_BREAK_FRAMES] = {3};
typedef struct { const uint8_t *bytes; uint32_t frames; } bbah_phrase_ref;
static const bbah_phrase_ref bbah_rom_phrases[3] __attribute__((used)) = {
 {BB420_SOURCE_A,BB_CHOP_BREAK_FRAMES},
 {BB420_SOURCE_B,BB_CHOP_BREAK_FRAMES},
 {BB420_SOURCE_C,BB_CHOP_BREAK_FRAMES}
};
static inline uint8_t bbah_phrase_code(uint32_t track, uint32_t idx) {
const bbah_phrase_ref *ref = &bbah_rom_phrases[track < 2u ? track : 2u];
return idx < ref->frames ? ref->bytes[idx] : 0xFFu;
}
void fm1_cstart(void)
{
if (boot_recovery_requested())
        recovery_loop();
bb_audio_init();
}
'''
class BK8Tests(unittest.TestCase):
    def test_transform(self):
        s=bk.transform(FIX,S)
        self.assertEqual(s.count('stagebk8_nor_abc_playback.c'),1)
        self.assertEqual(s.count('bk8_check_slots_before_audio();'),1)
        self.assertIn('track < BK8_N_SLOTS && bk8_slot_ready[track]',s)
    def test_recovery_first_and_audio_after(self):
        s=bk.transform(FIX,S)
        x=s.split('void fm1_cstart(void)',1)[1]
        self.assertLess(x.index('if (boot_recovery_requested())'),x.index('bk8_check_slots_before_audio()'))
        self.assertLess(x.index('bk8_check_slots_before_audio()'),x.index('bb_audio_init();'))
    def test_comment_with_audio_init_doesnt_fool_gate(self):
        s=FIX.replace('if (boot_recovery_requested())','/* old bb_audio_init(); comment */\nif (boot_recovery_requested())')
        self.assertIn('bk8_check_slots_before_audio()',bk.transform(s,S))
    def test_extra_audio_init_fails(self):
        with self.assertRaisesRegex(RuntimeError,'audio init'):
            bk.transform(FIX.replace('if (boot_recovery_requested())',
                                     'bb_audio_init();\nif (boot_recovery_requested())'),S)
    def test_bbx2_missing_fail(self):
        with self.assertRaises(RuntimeError):bk.transform(FIX.replace('stagebi_usb_service()','changed()'),S)
    def test_save_missing_fail(self):
        with self.assertRaises(RuntimeError):bk.transform(FIX.replace('stagebe_bbu_flash_adapter.c','invalid.c'),S)
    def test_duplicate_reader_fails(self):
        with self.assertRaises(RuntimeError):bk.transform(FIX+'\nreturn idx < ref->frames ? ref->bytes[idx] : 0xFFu;',S)
    def test_factory_banks_all_kept(self):
        s=bk.transform(FIX,S)
        for k in 'ABC':self.assertIn(f'BB420_SOURCE_{k}[BB_CHOP_BREAK_FRAMES]',s)
    def test_one_shared_sample_reader(self):
        s=bk.transform(FIX,S)
        self.assertEqual(s.count('BK8_BASE + track*BK8_STRIDE + BK8_HEADER'),1)
    def test_header_crc_and_data_crc(self):
        self.assertIn('bk8_crc32_xip(h+4,20u)',S)
        self.assertIn('crc=bk8_crc32_xip(audio,BK8_SIZE)',S)
    def test_pin_a_not_b_c(self):
        self.assertIn('if(slot==0u && expected!=BK8_CRC_A)',S)
        self.assertNotIn('slot==1u && expected!=',S)
        self.assertNotIn('slot==2u && expected!=',S)
    def test_three_slot_spacing(self):
        self.assertIn('#define BK8_STRIDE (19u*4096u)',S)
        self.assertIn('#define BK8_BASE 0x000A0000u',S)
        self.assertIn('#define BK8_SIZE 76800u',S)
    def test_no_audio_time_flash_hal(self):
        s=bk.transform(FIX,S)
        route=s.split('static inline uint8_t bbah_phrase_code(',1)[1].split('static inline int32_t',1)[0] if 'static inline int32_t' in s else s.split('static inline uint8_t bbah_phrase_code(',1)[1].split('void fm1_cstart',1)[0]
        self.assertNotIn('fl_read_ram',route)
        self.assertNotIn('irq_save(',route)
        self.assertNotIn('fl_plain_window_init(',route)
    def test_no_new_writes_in_nor_fragment(self):
        for bad in ('fl_prog_ram','fl_erase4k_ram','stagebi_hal_prog(', 'ota_erase(', 'fl_write('):
            self.assertNotIn(bad,S)
    def test_no_host_device_io_in_builder(self):
        for bad in ('mido.open_input','mido.open_output','--wipe-settings','m-flasher firmware'):
            self.assertNotIn(bad,SCRIPT.read_text())
    def test_expected_ids(self):
        self.assertEqual(bk.NEW,'FM-1_807')
        self.assertEqual(bk.A_CRC,0xD807B786)
    def test_provision_source_op_guard(self):
        q=PROVISION.read_text()
        self.assertIn('module.IDENTITY=IDENTITY',q)
        self.assertIn('run_provision(slot,audio,port,confirm)',q)
        self.assertIn('readback_file=dst',q)
    def test_demo_valid_distinct_audio(self):
        spec=importlib.util.spec_from_file_location('stagebk8_provision',PROVISION)
        p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
        b=p.make_demo_bytes('B');c=p.make_demo_bytes('C')
        self.assertEqual((len(b),len(c)),(76800,76800))
        self.assertNotEqual(hashlib.sha256(b).hexdigest(),hashlib.sha256(c).hexdigest())
        self.assertTrue(any(x!=255 for x in b))
        self.assertTrue(any(x!=255 for x in c))
    def test_native_c_exact_fragment(self):
        cc=shutil.which('cc')
        if not cc:self.skipTest('No host C compiler')
        with tempfile.TemporaryDirectory() as d:
            executable=pathlib.Path(d)/'bk8_test'
            cmd=[cc,'-std=c11','-O2','-Wall','-Werror','-I',str(FRAGMENT.parent),str(NATIVE),'-o',str(executable)]
            res=subprocess.run(cmd,text=True,capture_output=True)
            self.assertEqual(res.returncode,0,res.stderr)
            run=subprocess.run([str(executable)],text=True,capture_output=True)
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertIn('PASS: 15 native',run.stdout)
if __name__=='__main__':unittest.main()
