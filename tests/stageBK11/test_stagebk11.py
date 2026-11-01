import importlib.util, pathlib, subprocess, tempfile, unittest, re, hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
SPEC=importlib.util.spec_from_file_location('bk11',ROOT/'scripts/stagebk11_dx7_bank.py')
bk=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(bk)
# Fake source tests verify the parser without reading, changing or linking firmware.
IDS=list(range(50))+[255]*78
BANK=[bytes([i%100]*(118)+list(b'VOICE TEST')) for i in range(50)]
assert all(len(x)==128 for x in BANK)
SRC='''#define BB54_COMPACT_COUNT 50u
#define BB54_FACTORY_COUNT 128u
static const uint8_t *bb54_voice_data(void)\n{
b=BB54_PACKED[bb54_slot_for_index(idx)];
if(bb54_slot_for_index(idx)==BB54_NO_SLOT)idx=0u;
v[u+20u]=(b[p+12u]>>3u)&15u;
v[143]=(b[116]>>4u)&7u;
}
static const uint8_t BB54_ID_TO_SLOT[BB54_FACTORY_COUNT] = {'''+','.join(map(str,IDS))+'''
};
static uint8_t bb54_slot_for_index(
static const uint8_t BB54_PACKED[BB54_COMPACT_COUNT][128] = {\n'''+''.join(' {'+','.join(map(str,b))+'},\n' for b in BANK)+'''\n};
_Static_assert(sizeof(BB54_PACKED)==6400u
'''
class BK11Tests(unittest.TestCase):
 def test_extract_and_decode(self):
  ids,bank=bk.extract(SRC)
  self.assertEqual(ids,bytes(IDS))
  self.assertEqual(bank,b''.join(BANK))
  self.assertEqual(len(bk.decode_vced(bank[:128])),155)
 def test_image_roundtrip(self):
  ids,bank=bk.extract(SRC)
  img=bk.image_for(ids,bank)
  self.assertEqual(len(img),8192)
  self.assertEqual(bk.validate_image(img),(ids,bank))
 def test_image_corrupt_fails(self):
  ids,bank=bk.extract(SRC)
  img=bytearray(bk.image_for(ids,bank));img[500]^=1
  with self.assertRaisesRegex(bk.Stop,'CRC'):bk.validate_image(bytes(img))
 def test_bad_map_fails(self):
  with self.assertRaisesRegex(bk.Stop,'one-to-one'):
   bk.extract(SRC.replace(',49,255',',48,255',1))
 def test_bad_count_fails(self):
  with self.assertRaisesRegex(bk.Stop,'50 compact'):
   bk.extract(SRC.replace(' {'+','.join(map(str,BANK[0]))+'},\n','',1))
 def test_end_to_end_fixture(self):
  with tempfile.TemporaryDirectory() as d:
   folder=pathlib.Path(d)
   src=folder/'BK9_generated.c'
   src.write_text('#include "stagebk9_nor_abc_playback.c"\n'
                  '#include "stagebi_provisioner_service.c"\n'
                  '#include "stagebe_bbu_flash_adapter.c"\n'
                  'bk9_check_slots_before_audio();\n'+SRC)
   out=folder/'out'
   bk.run(src,out,ROOT/'tests/stageBK11/bk11_decode.c',
          expected_source_sha=bk.sha(src.read_bytes()))
   report=__import__('json').loads((out/'BK11_Offline_Proof_Report.json').read_text())
   self.assertEqual(report['mapped_voice_count'],50)
   self.assertEqual(report['native_decode_parity']['result'],'PASS')
   self.assertEqual((out/'BK11_Lean50_NOR_LAYOUT_FIXTURE_DO_NOT_FLASH.bin').stat().st_size,8192)
   self.assertFalse(report['nor_address_allocated'])
 def test_fix1_false_rejection_resolved(self):
  # No marker in main .c: real BK9 includes marker in separate fragment.
  text=('#include "stagebk9_nor_abc_playback.c"\n'
        '#include "stagebi_provisioner_service.c"\n'
        '#include "stagebe_bbu_flash_adapter.c"\n'
        'bk9_check_slots_before_audio();\n'+SRC)
  self.assertNotIn('STAGEBK9-FM808-FACTORY-FREE-ABC-NOR',text)
  bk.validate_fm808_source(text,bk.sha(text.encode()),bk.BK9_FRAGMENT)
 def test_pinned_source_mismatch_is_rejected(self):
  text=('#include "stagebk9_nor_abc_playback.c"\n'
        '#include "stagebi_provisioner_service.c"\n'
        '#include "stagebe_bbu_flash_adapter.c"\n'
        'bk9_check_slots_before_audio();\n'+SRC)
  with self.assertRaisesRegex(bk.Stop,'SHA-256 differs'):
   bk.validate_fm808_source(text,'0'*64,bk.BK9_FRAGMENT)
 def test_pinned_fragment_mismatch_is_rejected(self):
  text=('#include "stagebk9_nor_abc_playback.c"\n'
        '#include "stagebi_provisioner_service.c"\n'
        '#include "stagebe_bbu_flash_adapter.c"\n'
        'bk9_check_slots_before_audio();\n'+SRC)
  with tempfile.TemporaryDirectory() as d:
   frag=pathlib.Path(d)/'stagebk9_nor_abc_playback.c'
   frag.write_bytes(b'tampered')
   with self.assertRaisesRegex(bk.Stop,'fragment SHA-256 differs'):
    bk.validate_fm808_source(text,bk.sha(text.encode()),frag)
 def test_safety_no_device_calls(self):
  s=(ROOT/'scripts/stagebk11_dx7_bank.py').read_text()
  for forbidden in ('mido.open_output(', 'm-flasher', 'M-UPGRADE', 'fl_erase(', 'FL_FAR('):
   self.assertNotIn(forbidden,s)
 def test_native_parity(self):
  ids,bank=bk.extract(SRC)
  self.assertEqual(bk.verify_native(bank,ROOT/'tests/stageBK11/bk11_decode.c')['result'],'PASS')
if __name__=='__main__': unittest.main()
