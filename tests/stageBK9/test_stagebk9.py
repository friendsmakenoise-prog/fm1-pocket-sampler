import importlib.util,pathlib,shutil,subprocess,tempfile,unittest,re
THIS=pathlib.Path(__file__).resolve()
ROOT=next((p for p in (THIS.parents[1],THIS.parents[2])
           if (p/'scripts/stagebk9_factory_free.py').is_file()),None)
if ROOT is None:raise RuntimeError('BK9 tests cannot locate package/repository script')
SCRIPT=ROOT/'scripts/stagebk9_factory_free.py'
FRAGMENT=ROOT/'project/stagebk9_nor_abc_playback.c'
if not FRAGMENT.is_file():FRAGMENT=ROOT/'hardware/ac791n/project/stagebk9_nor_abc_playback.c'
PACK=ROOT/'scripts/stagebk9_factory_free_package.py'
NATIVE=THIS.parent/'bk9_nor_native.c'
SPEC=importlib.util.spec_from_file_location('stagebk9_factory_free',SCRIPT)
bk=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(bk)
S=FRAGMENT.read_text()
def fake_bk8_source():
    a=''.join('1,' for _ in range(76800))
    arrays=''.join(f'static const uint8_t BB420_SOURCE_{k}[BB_CHOP_BREAK_FRAMES] = {{\n{a}\n}};\n'
                    for k in 'ABC')
    asserts=''.join(f'_Static_assert(sizeof(BB420_SOURCE_{k}) / sizeof(BB420_SOURCE_{k}[0]) == BB_CHOP_BREAK_FRAMES,\n'
                    f'               "Beta 4.3.2 source {k} frame count");\n' for k in 'ABC')
    return '''#include "stagebi_provisioner_service.c"
#include "stagebe_bbu_flash_adapter.c"
#define BB_CHOP_BREAK_FRAMES 76800u
'''+arrays+'''typedef struct { const uint8_t *bytes; uint32_t frames; } bbah_phrase_ref;
#include "stagebk8_nor_abc_playback.c"
static const bbah_phrase_ref bbah_rom_phrases[3] __attribute__((used)) = {
    {BB420_SOURCE_A, BB_CHOP_BREAK_FRAMES},
    {BB420_SOURCE_B, BB_CHOP_BREAK_FRAMES},
    {BB420_SOURCE_C, BB_CHOP_BREAK_FRAMES}
};
static inline uint8_t bbah_phrase_code(uint32_t track, uint32_t idx)
{
    const bbah_phrase_ref *ref = &bbah_rom_phrases[track < 2u ? track : 2u];
    if (track < BK8_N_SLOTS && bk8_slot_ready[track] && idx < BK8_SIZE)
        return ((const volatile uint8_t *)(uintptr_t)FM1_XIP(BK8_BASE + track*BK8_STRIDE + BK8_HEADER))[idx];
    return idx < ref->frames ? ref->bytes[idx] : 0xFFu;
}
'''+asserts+'''void fm1_cstart(void){
if (boot_recovery_requested())
        recovery_loop();
if (flash_ok) { fl_plain_window_init(); bk8_check_slots_before_audio(); }
bb_audio_init();
}
'''
class BK9Tests(unittest.TestCase):
 def test_removes_three_arrays_and_registry(self):
  t=bk.transform(fake_bk8_source(),S)
  self.assertNotIn('BB420_SOURCE_',t)
  self.assertNotIn('bbah_rom_phrases',t)
  self.assertNotIn('bbah_phrase_ref',t)
  self.assertEqual(t.count('stagebk9_nor_abc_playback.c'),1)
 def test_source_was_reduced(self):
  t=fake_bk8_source();out=bk.transform(t,S)
  self.assertGreater(len(t)-len(out),230400)
 def test_silent_empty_slot(self):
  t=bk.transform(fake_bk8_source(),S)
  self.assertIn('return 0xFFu; /* missing/invalid NOR is SILENT */',t)
  self.assertNotIn('ref->bytes',t)
 def test_boot_order(self):
  t=bk.transform(fake_bk8_source(),S).split('void fm1_cstart(void)',1)[1]
  self.assertLess(t.index('if (boot_recovery_requested())'),t.index('bk9_check_slots_before_audio()'))
  self.assertLess(t.index('bk9_check_slots_before_audio()'),t.index('bb_audio_init();'))
 def test_slots_config(self):
  for x in ('#define BK9_BASE 0x000A0000u','#define BK9_STRIDE (19u*4096u)',
            '#define BK9_HEADER 1024u','#define BK9_SIZE 76800u'):
   self.assertIn(x,S)
 def test_no_audio_time_hal(self):
  t=bk.transform(fake_bk8_source(),S)
  read=t.split('static inline uint8_t bbah_phrase_code(',1)[1].split('void fm1_cstart',1)[0]
  self.assertNotIn('fl_read_ram(',read)
  self.assertNotIn('irq_save(',read)
 def test_no_hardcoded_a_crc(self):
  self.assertNotIn('BK9_CRC_A',S)
  self.assertIn('expected=bk9_read32(h+20)',S)
 def test_invalid_parent_fails(self):
  with self.assertRaisesRegex(RuntimeError,'BK8 parent'):
   bk.transform(fake_bk8_source().replace('stagebk8_nor_abc_playback.c','gone.c'),S)
 def test_array_missing_fails(self):
  with self.assertRaisesRegex(RuntimeError,'source declaration'):
   bk.transform(fake_bk8_source().replace('static const uint8_t BB420_SOURCE_B','static uint8_t BB420_SOURCE_B'),S)
 def test_registry_missing_fails(self):
  with self.assertRaisesRegex(RuntimeError,'sample routing table'):
   bk.transform(fake_bk8_source().replace('bbah_rom_phrases[3]','bad_registry[3]'),S)
 def test_factory_fallback_missing_fails(self):
  with self.assertRaisesRegex(RuntimeError,'fallback'):
   bk.transform(fake_bk8_source().replace('return idx < ref->frames ? ref->bytes[idx] : 0xFFu;',
                         'return 0xFFu;'),S)
 def test_save_missing_fails(self):
  with self.assertRaisesRegex(RuntimeError,'SAVE/LOAD'):
   bk.transform(fake_bk8_source().replace('stagebe_bbu_flash_adapter.c','broken.c'),S)
 def test_source_only_no_hardware_ops(self):
  raw=SCRIPT.read_text()+PACK.read_text()
  for x in ('mido.open_output(', 'mido.open_input(', 'm-flasher firmware', '--wipe-settings',
            'subprocess.run(', 'os.system('):self.assertNotIn(x,raw)
 def test_packager_never_restores_original_audio(self):
  s=PACK.read_text()
  self.assertNotIn('carry_original_audio(',s)
  self.assertIn('linked.count(payload)==0',s)
  self.assertIn('app+=b\'\\xff\'*(legacy.APP_LEN-len(app))',s)
 def test_checks_unchanged_flash_geometry(self):
  s=PACK.read_text()
  for x in ('new[:0x4000]==old[:0x4000]', 'new[legacy.CFG:]==old[legacy.CFG:]',
            'protected UFW member changed', '0x93000', 'repartitioned_sample_pool'):
   self.assertIn(x,s)
 def test_native_exact_fragment(self):
  cc=shutil.which('cc')
  if not cc:self.skipTest('No native C compiler')
  with tempfile.TemporaryDirectory() as d:
   out=pathlib.Path(d)/'bk9_native'
   p=subprocess.run([cc,'-std=c11','-O2','-Wall','-Werror','-I',str(FRAGMENT.parent),
                    str(NATIVE),'-o',str(out)],capture_output=True,text=True)
   self.assertEqual(p.returncode,0,p.stderr)
   p=subprocess.run([str(out)],capture_output=True,text=True)
   self.assertEqual(p.returncode,0,p.stderr)
   self.assertIn('PASS: 16 native BK9',p.stdout)
if __name__=='__main__':unittest.main()
