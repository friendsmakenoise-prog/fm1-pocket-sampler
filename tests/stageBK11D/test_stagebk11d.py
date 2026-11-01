"""BK11D source-and-native read-only bridge tests; no firmware upload and no NOR operations."""
import hashlib,importlib.util,pathlib,shutil,subprocess,tempfile,unittest,sys
ROOT=next((p for p in pathlib.Path(__file__).resolve().parents if (p/'scripts/stagebk11d_rom_bridge_review.py').is_file()),None)
if ROOT is None:raise RuntimeError('BK11D scripts not found')
spec=importlib.util.spec_from_file_location('bk11d',ROOT/'scripts/stagebk11d_rom_bridge_review.py')
bk=importlib.util.module_from_spec(spec);spec.loader.exec_module(bk)
BASE='''#include "stagebk9_nor_abc_playback.c"
#include "stagebe_bbu_flash_adapter.c"
#include "stagebi_provisioner_service.c"
#define BB54_COMPACT_COUNT 50u
static const uint8_t BB54_PACKED[BB54_COMPACT_COUNT][128] = {0};
_Static_assert(sizeof(BB54_PACKED)==6400u,"FM1 Lean50 VMEM bank length");
static const uint8_t *bb54_voice_data(void){
    b=BB54_PACKED[bb54_slot_for_index(idx)];
    for(op=0u;op<6u;op++){
        p=op*17u;u=op*21u;
    }
    for(i=0u;i<10u;i++)v[145u+i]=b[118u+i];
    /* Human-friendly 001..128 label, same preset throughout note lifetime. */
    return 0;
}
void fm1_cstart(void){
    bk9_check_slots_before_audio();
    bb_audio_init();
}
'''
class BK11DTests(unittest.TestCase):
 def test_source_transform_safe_anchors(self):
  t=bk.transform(BASE)
  self.assertEqual(t.count('bk11d_prepare_before_audio();'),1)
  self.assertEqual(t.count('bk11b_bank_decode(&bk11d_bank, (unsigned)idx+1u, v)'),1)
  self.assertEqual(t.count('b=BB54_PACKED[bb54_slot_for_index(idx)];'),1)
  self.assertEqual(t.count('bk9_check_slots_before_audio();'),1)
  self.assertLess(t.index('bk9_check_slots_before_audio();'),t.index('bk11d_prepare_before_audio();'))
  self.assertLess(t.index('bk11d_prepare_before_audio();'),t.index('bb_audio_init();'))
  self.assertIn('if(!bk11d_bank.valid ||',t)
  self.assertIn('for(i=0u;i<10u;i++)v[145u+i]=b[118u+i];\n    }',t)
 def test_exact_one_source_anchor_is_required(self):
  with self.assertRaisesRegex(bk.Stop,'critical FM808 source anchor'):
   bk.transform(BASE.replace('stagebe_bbu_flash_adapter.c','deleted_project_save.c'))
 def test_no_duplicate_patch_to_tampered_source(self):
  t=bk.transform(BASE)
  with self.assertRaises(bk.Stop):bk.transform(t)
 def test_unchanged_critical_source_components(self):
  t=bk.transform(BASE)
  for a in ('#include "stagebk9_nor_abc_playback.c"',
            '#include "stagebe_bbu_flash_adapter.c"',
            '#include "stagebi_provisioner_service.c"'):
   self.assertEqual(t.count(a),1)
 def test_pinned_actual_repo_source_and_bank(self):
  src=ROOT/bk.SRC_REL
  if not src.exists():self.skipTest('FM808 generated source requires real Mac build')
  s,image=bk.check_sources(ROOT)
  t=bk.transform(s)
  self.assertGreater(len(t),len(s))
  self.assertEqual(hashlib.sha256(image).hexdigest(),bk.PIN_IMAGE)
 def test_image_header_is_immutable_no_nor_pointer(self):
  # Crafted image exercises C literal generator independently of real fixture.
  blob=bytes([0]*8192)
  pin=bk.PIN_IMAGE
  try:
   bk.PIN_IMAGE=hashlib.sha256(blob).hexdigest()
   h=bk.image_header(blob)
   self.assertIn('static const uint8_t bk11d_image[8192]',h)
   self.assertNotIn('0xD9000',h)
   self.assertEqual(h.count(',')>=8192,True)
  finally:bk.PIN_IMAGE=pin
 def test_wrong_image_hash_rejected(self):
  with self.assertRaisesRegex(bk.Stop,'wrong length/hash'):
   bk.image_header(bytes(8192))
 def test_cli_does_not_auto_link(self):
  s=(ROOT/'scripts/stagebk11d_rom_bridge_review.py').read_text()
  self.assertIn("parser.add_argument('--link',action='store_true'",s)
  self.assertIn("if link:",s)
  self.assertIn("'firmware_packaged':False",s)
  self.assertNotIn('mido.open_',s)
  self.assertNotIn('upload_firmware(',s)
 def test_native_real_bank_and_bad_crc_fallback(self):
  cc=shutil.which('cc')
  real=ROOT/bk.IMG_REL
  cfile=ROOT/bk.BMOD
  if not cc:self.skipTest('cc unavailable')
  if not real.exists() or not cfile.exists():self.skipTest('real BK11 fixture / BK11B parser not installed')
  image=real.read_bytes()
  self.assertEqual(hashlib.sha256(image).hexdigest(),bk.PIN_IMAGE)
  expected_vced=(ROOT/'hardware/ac791n/build/stagebk11_dx7_offline/BK11_Lean50_Decoded_7750.bin')
  if not expected_vced.exists():self.skipTest('BK11 decoded proof output not installed')
  with tempfile.TemporaryDirectory(prefix='bk11d_native_') as d:
   d=pathlib.Path(d)
   f=d/'native.c';exe=d/'native';img=d/'image.h'
   img.write_text(bk.image_header(image))
   f.write_text('''#include <stdio.h>\n#include <stdint.h>\n#include <string.h>\n#include "bk11b_bank.h"\n#include "image.h"\nint main(void){\n bk11b_bank b={0}; uint8_t out[155],bad[8192];\n if(bk11b_bank_validate(bk11d_image,8192,&b))return 10;\n for(int id=1;id<=128;id++){\n  if(b.id_map[id-1]==255)continue;\n  if(bk11b_bank_decode(&b,id,out))return 11;\n  if(fwrite(out,1,155,stdout)!=155)return 12;\n }\n memcpy(bad,bk11d_image,8192);bad[200]^=1;\n if(!bk11b_bank_validate(bad,8192,&b))return 13;\n if(b.valid)return 14;\n if(bk11b_bank_decode(&b,1,out)==0)return 15;\n return 0;\n}\n''')
   p=subprocess.run([cc,'-std=c11','-Os','-Wall','-Werror','-I',str(cfile.parent),'-I',str(d),str(f),str(cfile),'-o',str(exe)],capture_output=True,text=True)
   self.assertEqual(p.returncode,0,p.stderr)
   p=subprocess.run([str(exe)],capture_output=True)
   self.assertEqual(p.returncode,0,p.stderr)
   self.assertEqual(p.stdout,expected_vced.read_bytes())
if __name__=='__main__':unittest.main()
