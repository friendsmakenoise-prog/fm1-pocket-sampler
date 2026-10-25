import hashlib
import io
import json
import tempfile
import unittest
import wave
from pathlib import Path
import zipfile
import math
from bboy_drumkit import DrumKit,KEYS_TO_SOUNDS,DEFAULT_RATES,MAX_BANK_BYTES

class DrumTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  self.root=Path(self.t.name)
  self.wav=self.root/'snap.wav'
  with wave.open(str(self.wav),'wb') as w:
   w.setnchannels(1);w.setsampwidth(2);w.setframerate(44100)
   import struct
   sig=[round(math.sin(i*0.09)*12000) for i in range(2205)]
   w.writeframes(struct.pack('<'+'h'*len(sig),*sig))
 def test_physical_map_exact(self):
  self.assertEqual(tuple(DrumKit().map),KEYS_TO_SOUNDS)
  self.assertEqual(DrumKit().map[:8],[7,6,4,3,2,5,1,0])
 def test_swapping_does_not_change_sound_slots(self):
  k=DrumKit();k.swap_keys(0,1)
  self.assertEqual(k.map[:2],[6,7]);self.assertEqual(k.sounds[7].name,'KICK')
 def test_invalid_mapping(self):
  k=DrumKit();k.map[0]=k.map[1]
  with self.assertRaisesRegex(ValueError,'permutation'):k.validate()
 def test_source_conversion(self):
  k=DrumKit();m=k.assign_wav(0,self.wav)
  self.assertEqual(m['sound_slot'],7)
  self.assertTrue(k.sounds[7].pcm)
  self.assertLess(abs(len(k.encoded(7))-800),5)
 def test_export_requires_all_sounds(self):
  with self.assertRaisesRegex(ValueError,'all 16'):DrumKit().export(self.root/'kit.zip')
 def make_complete(self):
  k=DrumKit()
  for i in range(16):k.assign_wav(i,self.wav)
  return k
 def test_bank_is_self_contained_and_reversible(self):
  k=self.make_complete();k.swap_keys(0,15)
  path=self.root/'kit.bbdrumkit.zip';m=k.export(path)
  self.assertEqual(m['format'],'BBOY_DRUM_KIT_PREP_V1')
  self.assertFalse(m['flashable'])
  self.assertLess(m['payload_bytes'],MAX_BANK_BYTES)
  copy=DrumKit();other=copy.open(path)
  self.assertEqual(copy.map,k.map)
  self.assertEqual([x.pcm for x in copy.sounds],[x.pcm for x in k.sounds])
  self.assertEqual(other['payload_sha256'],m['payload_sha256'])
 def test_corrupt_rejected_and_keeps_original(self):
  k=self.make_complete();path=self.root/'kit.zip';k.export(path)
  with zipfile.ZipFile(path,'r') as z:items={n:z.read(n) for n in z.namelist()}
  data=bytearray(items['drums.ulaw']);data[5]^=1;items['drums.ulaw']=bytes(data)
  bad=self.root/'bad.zip'
  with zipfile.ZipFile(bad,'w') as z:
   for n,d in items.items():z.writestr(n,d)
  clean=DrumKit();old=clean.map.copy()
  with self.assertRaisesRegex(ValueError,'checksum'):clean.open(bad)
  self.assertEqual(clean.map,old)
 def test_export_budget_limit(self):
  k=self.make_complete()
  # 16 * ~8s * 24k is intentionally much too big
  for s in k.sounds:s.pcm=s.pcm*150
  with self.assertRaises(ValueError):k.export(self.root/'too_large.zip')
 def test_mapping_file(self):
  k=DrumKit();k.swap_keys(0,1);out=self.root/'map.json';k.mapping_json(out)
  self.assertEqual(json.loads(out.read_text())['keys_to_sounds'][0],6)
  other=DrumKit();other.load_mapping_json(out)
  self.assertEqual(other.map[0],6)
 def test_invalid_mapping_json_does_not_change_state(self):
  k=DrumKit();p=self.root/'bad.json'
  p.write_text(json.dumps({'format':'BBOY_DRUM_PAD_MAP_V1','keys_to_sounds':[0]*16}))
  old=k.map.copy()
  with self.assertRaisesRegex(ValueError,'permutation'):k.load_mapping_json(p)
  self.assertEqual(k.map,old)

if __name__=='__main__':unittest.main()
