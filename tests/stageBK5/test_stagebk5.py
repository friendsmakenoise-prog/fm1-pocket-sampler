import importlib.util, pathlib, unittest
TEST_FILE=pathlib.Path(__file__).resolve()
# In the ZIP: root/tests/test_stagebk5.py. In the installed repository:
# root/tests/stageBK5/test_stagebk5.py. Never construct root/tests/scripts.
CANDIDATES=(TEST_FILE.parents[1], TEST_FILE.parents[2])
HERE=next((root for root in CANDIDATES
           if (root/'scripts/stagebk5_first_audio.py').is_file()), None)
if HERE is None:
    raise RuntimeError('STOP: Cannot locate installed or packaged BK5 builder')
SOURCE=HERE/'scripts/stagebk5_first_audio.py'
PROJECT=HERE/'project/stagebk5_nor_a_playback.c'
if not PROJECT.is_file():
    PROJECT=HERE/'hardware/ac791n/project/stagebk5_nor_a_playback.c'
if not PROJECT.is_file():
    raise RuntimeError('STOP: Missing installed BK5 NOR fragment')
SPEC=importlib.util.spec_from_file_location('stagebk5_first_audio',SOURCE)
bk=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(bk)
FRAG=PROJECT.read_text()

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

class StageBK5(unittest.TestCase):
    def test_source_transform_happy_path(self):
        a=bk.transform(FIX,FRAG)
        self.assertEqual(a.count('stagebk5_nor_a_playback.c'),1)
        self.assertEqual(a.count('bk5_a_ready=bk5_a_validate_at_boot()'),1)
        self.assertEqual(a.count('return ((const volatile uint8_t *)(uintptr_t)FM1_XIP'),1)
    def test_early_audio_init_comment_is_not_the_real_call(self):
        # The FM793/FM805 source mentions this text in an earlier comment.
        altered=FIX.replace('if (boot_recovery_requested())',
                            '/* before bb_audio_init(); in a much earlier comment */\n'
                            'if (boot_recovery_requested())')
        built=bk.transform(altered,FRAG)
        self.assertIn('bk5_a_ready=bk5_a_validate_at_boot()',built)

    def test_real_audio_init_must_follow_boot_validation(self):
        # Actual code with an audio init before recovery is unsafe.
        bad=FIX.replace('if (boot_recovery_requested())',
                        'bb_audio_init();\nif (boot_recovery_requested())')
        with self.assertRaisesRegex(RuntimeError,'audio init'):
            bk.transform(bad,FRAG)

    def test_keeps_all_original_samples(self):
        a=bk.transform(FIX,FRAG)
        for s in 'ABC':self.assertIn('BB420_SOURCE_'+s+'[BB_CHOP_BREAK_FRAMES]',a)
    def test_boot_before_audio(self):
        a=bk.transform(FIX,FRAG)
        self.assertLess(a.index('bk5_a_validate_at_boot()'),a.index('bb_audio_init();'))
    def test_recovery_before_flash_window(self):
        a=bk.transform(FIX,FRAG)
        self.assertLess(a.index('if (boot_recovery_requested())'),a.index('fl_plain_window_init();'))
    def test_B_C_never_direct_from_nor(self):
        a=bk.transform(FIX,FRAG)
        self.assertIn('track==0u && bk5_a_ready',a)
        self.assertNotIn('track==1u && bk5_a_ready',a)
    def test_missing_BBX2_rejected(self):
        with self.assertRaises(RuntimeError):bk.transform(FIX.replace('stagebi_usb_service()','wrong()'),FRAG)
    def test_missing_save_load_rejected(self):
        with self.assertRaises(RuntimeError):bk.transform(FIX.replace('stagebe_bbu_flash_adapter.c','other.c'),FRAG)
    def test_duplicate_reader_rejected(self):
        with self.assertRaises(RuntimeError):bk.transform(FIX+"\nreturn idx < ref->frames ? ref->bytes[idx] : 0xFFu;",FRAG)
    def test_missing_factory_source_rejected(self):
        with self.assertRaises(RuntimeError):bk.transform(FIX.replace('BB420_SOURCE_B[BB_CHOP_BREAK_FRAMES]','BB420_BROKEN_B'),FRAG)
    def test_sample_pin(self):
        self.assertEqual(bk.SAMPLE_SHA,'45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6')
        self.assertEqual(bk.A_CRC,0xd807b786)
    def test_crc_validation_before_ready(self):
        self.assertIn('bk5_crc32_xip(audio,BK5_A_SIZE)',FRAG)
        self.assertIn('return (uint8_t)(crc==BK5_A_PIN_CRC)',FRAG)
    def test_raw_hal_proof(self):
        self.assertIn('FL_FAR(fl_read_ram)',FRAG)
        self.assertIn('FM1_XIP(flash_off)',FRAG)
        self.assertIn('bk5_raw_xip_match(BK5_A_LAST)',FRAG)
    def test_no_write_nor_in_new_c(self):
        for bad in ('fl_prog_ram','fl_erase4k_ram','ota_erase','ota_write','stagebi_hal_prog('):
            self.assertNotIn(bad,FRAG)
    def test_no_host_hardware_access_in_builder(self):
        source=SOURCE.read_text()
        for bad in ('mido.open_input','mido.open_output','subprocess.run(["m-flasher"','import serial'):
            self.assertNotIn(bad,source)
    def test_missing_flash_data_contract_rejected(self):
        with self.assertRaises(RuntimeError):bk.transform(FIX,FRAG.replace('fl_plain_window_init','missing_plain_boot'))
if __name__=='__main__':unittest.main()
