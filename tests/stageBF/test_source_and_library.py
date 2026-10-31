from __future__ import annotations
import hashlib,importlib.util,json,struct,sys,tempfile,unittest,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
# FM804 predecessor tooling exists from the already installed Stage BE package.
import stagebf_onecopy as m
import stagebf_factory_library as lib

class SingleCopySource(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.ref=ROOT/'hardware/ac791n/reference/FM793_verified_source.c'
  if not cls.ref.is_file():raise unittest.SkipTest('FM793 authenticated reference not present; extract previously installed Stage AZ assets')
  cls.src=cls.ref.read_text()
  cls.sounds=m.source_arrays(cls.src)

 def test_strict_reference(self):
  self.assertEqual(m.sha(self.src.encode()),m.REF_SHA)
  self.assertEqual([len(self.sounds[c]) for c in 'ABC'],[76800]*3)

 def test_link_source_excludes_all_factory_sounds(self):
  from stagebe_build import transform as preserved_save
  newer,sounds=m.transform(self.src,base_transform=preserved_save)
  self.assertLess(len(newer),len(self.src)-600000)
  for key in 'ABC':
   self.assertNotIn('static const uint8_t BB420_SOURCE_'+key,newer)
   self.assertIn('FM1_XIP(0x'+format(m.SAMPLES[key],'X')+'u)',newer)
  self.assertIn('stagebf_slot_ready',newer)
  self.assertIn('stagebf_scan_boot_slots()',newer)
  self.assertIn('stagebe_bbu_flash_adapter.c',newer)
  self.assertIn('stagebe_project_journal.c',newer)
  self.assertIn('stageaz_bbx_receipt_service.c',newer)
  self.assertNotIn('stagebf_sample_a.c',newer)
  self.assertEqual(sounds,self.sounds)

 def test_factory_library_once(self):
  with tempfile.TemporaryDirectory() as td:
   dest=Path(td)/'factory'
   manifest=lib.make_library(self.ref,dest)
   image=(dest/'ABC_ONECOPY_PROVISIONING_FIXTURE.img').read_bytes()
   self.assertEqual(len(image),3*19*4096)
   self.assertEqual(manifest['format'],'BB-ONECOPY-PREPROVISION-V1')
   self.assertFalse(manifest['flash_file_generated'])
   for i,key in enumerate('ABC'):
    blob=image[i*19*4096:(i+1)*19*4096]
    self.assertEqual(blob[:4],b'BBF1')
    self.assertEqual(struct.unpack_from('<IIII',blob,4),(1,i,14400,76800))
    self.assertEqual(struct.unpack_from('<I',blob,20)[0],zlib.crc32(self.sounds[key]))
    self.assertEqual(struct.unpack_from('<I',blob,24)[0],zlib.crc32(blob[4:24]))
    self.assertEqual(blob[1024:],self.sounds[key])
    self.assertEqual((dest/(key+'.ulaw')).read_bytes(),self.sounds[key])
   with self.assertRaisesRegex(ValueError,'overwrit'):
    lib.make_library(self.ref,dest)

if __name__=='__main__':unittest.main()
