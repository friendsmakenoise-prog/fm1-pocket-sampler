from pathlib import Path
import sys,unittest,zlib
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'companion'))
import bboy_onecopy_wire as w

class Wire(unittest.TestCase):
 def make_ack(self,op,nonce,slot,index,status,data=b''):
  b=bytearray(w.PFX+bytes((w.ACK,op,nonce&127,nonce>>7,w.SLOTS.index(slot),index&127,index>>7,status)))
  for x in data:b.extend((x>>4,x&15))
  b.append(w.crc7(b));return bytes(b)
 def test_separate_protocol(self):
  self.assertEqual(w.packet(w.CAPS,'A',1)[:4],b'\x7dBB\x03')
  self.assertNotEqual(w.packet(w.CAPS,'A',1)[:4],b'\x7dBB\x02')
 def test_upload_plan(self):
  audio=bytes(range(256))*300
  plan=w.plan_upload('B',audio,93)
  self.assertEqual(plan['count'],2400)
  self.assertEqual(plan['crc32'],f'{zlib.crc32(audio):08x}')
  self.assertEqual(len(list(plan['data_frames'])),2400)
  self.assertEqual(plan['begin'][4],w.BEGIN)
  self.assertEqual(plan['commit_requires_separate_confirmation'][4],w.COMMIT)
 def test_bad_length(self):
  with self.assertRaises(ValueError):w.plan_upload('A',b'\xff'*100,5)
 def test_reply(self):
  b=self.make_ack(w.DATA,11,'C',500,1)
  self.assertEqual(w.parse_ack(b,op=w.DATA,slot='C',nonce=11,index=500),(1,b''))
  with self.assertRaisesRegex(ValueError,'Stale'):w.parse_ack(b,op=w.DATA,slot='C',nonce=12,index=500)
  with self.assertRaisesRegex(ValueError,'checksum'):w.parse_ack(b[:-1]+b'\0',op=w.DATA,slot='C',nonce=11,index=500)
 def test_read_payload(self):
  blob=bytes(range(32))
  ack=self.make_ack(w.READ,21,'A',55,1,blob)
  self.assertEqual(w.parse_ack(ack,op=w.READ,slot='A',nonce=21,index=55,with_audio=True),(1,blob))
 def test_readback_integrity(self):
  a=bytes(range(256))*300
  self.assertEqual(w.verify_readback(a,a)['bytes'],76800)
  with self.assertRaises(ValueError):w.verify_readback(a,a[:-1]+b'\0')
  with self.assertRaises(ValueError):w.verify_readback(a,a[:300])

if __name__=='__main__':unittest.main()
