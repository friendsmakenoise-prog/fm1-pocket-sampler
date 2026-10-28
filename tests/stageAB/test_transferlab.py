import sys,unittest,tempfile,json,hashlib,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'companion'))
import bboy_transferlab as lab
import bboy_assetproto as proto
class Tests(unittest.TestCase):
 def data(self):return bytes(((i*37)^i//17)&255 for i in range(proto.SLOT_SIZE))
 def test_whole_2400_chunk_reconstruction_and_crc(self):
  with tempfile.TemporaryDirectory() as d:
   folder=pathlib.Path(d);data=self.data()
   (folder/'A.ulaw').write_bytes(data)
   (folder/'A.json').write_text(json.dumps(dict(slot='A',sha256=hashlib.sha256(data).hexdigest())))
   r=lab.rehearse(folder)
   self.assertEqual((r.size,r.frames,r.sha256),(76800,2400,hashlib.sha256(data).hexdigest()))
   self.assertGreater(r.wire_bytes,140000)
 def test_reorder_and_corruption_do_not_activate(self):
  data=self.data();p=proto.plan_slot('A',data,nonce=4);r=lab.Receiver()
  r.accept(p['begin_packet'])
  with self.assertRaises(ValueError):r.accept(p['packets'][1]);self.assertFalse(r.activated)
  bad=bytearray(p['packets'][0]);bad[-1]^=1
  with self.assertRaises(ValueError):r.accept(bytes(bad));self.assertFalse(r.activated)
  r.accept(p['packets'][0]);r.accept(p['packets'][1]);
  with self.assertRaises(ValueError):r.accept(p['packets'][1])
  with self.assertRaises(ValueError):r.accept(p['activate_packet'])
  with self.assertRaises(ValueError):r.accept(p['verify_packet'])
  self.assertFalse(r.activated)
 def test_corrupt_payload_fails_hash_and_crc_even_with_valid_wire_checksum(self):
  data=self.data();p=proto.plan_slot('A',data,nonce=9);r=lab.Receiver()
  r.accept(p['begin_packet'])
  chunks=list(p['packets']);op,n,s,i,raw=proto.parse_packet(chunks[23]);bad=bytes([raw[0]^2])+raw[1:];chunks[23]=proto.make_packet(op,n,s,i,bad)
  for packet in chunks:r.accept(packet)
  with self.assertRaises(ValueError):r.accept(p['verify_packet'])
  self.assertFalse(r.activated)
 def test_abort_and_stale_nonce(self):
  data=self.data();p=proto.plan_slot('A',data,nonce=42);r=lab.Receiver()
  r.accept(p['begin_packet']);r.accept(p['abort_packet'])
  with self.assertRaises(ValueError):r.accept(p['packets'][0])
  self.assertFalse(r.activated)
 def test_stageAA_device_capability_still_locked(self):
  import bboy_devicelink as dl
  with self.assertRaises(RuntimeError):proto.assert_firmware_support('FM-1_790',True)
  self.assertFalse(dl.DeviceCapabilities('FM-1_790',True,'u-law',3,230400,16,1048576,0x97000,0xED000,0,False).sample_upload_enabled)
if __name__=='__main__':unittest.main()
