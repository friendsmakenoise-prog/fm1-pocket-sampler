from __future__ import annotations
import ctypes, hashlib, importlib.util, json, os, pathlib, plistlib, subprocess, sys, tempfile, types, unittest, zipfile, zlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'companion'))
sys.path.insert(0,str(ROOT/'scripts'))
import bboy_assetproto as proto
import bboy_live_803 as live
import bboy_swap_policy_803 as policy

class NativeDevice:
 def __init__(self,so):
  self.lib=ctypes.CDLL(str(so));self.lib.reset_device()
  self.calls=[];self.idle=True
 def exchange(self,data):
  self.calls.append(bytes(data))
  a=(ctypes.c_uint8 * len(data)).from_buffer_copy(bytes(data))
  out=(ctypes.c_uint8 * 13)()
  assert self.lib.receive_bytes(a,len(data),int(self.idle),out)==1
  return bytes(out)

class FakeRx:
 def __init__(self):self.pending=[]
 def iter_pending(self):
  out,self.pending=self.pending,[]
  return iter(out)
class FakeTx:
 def __init__(self,device,rx):self.device=device;self.rx=rx
 def send(self,msg):self.rx.pending.append(types.SimpleNamespace(type='sysex',data=self.device.exchange(msg.data)))
class FakeMido:
 def Message(self,msgtype,*,data):assert msgtype=='sysex';return types.SimpleNamespace(type=msgtype,data=data)

class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory()
  t=ROOT/'tests/stageBA'
  so=pathlib.Path(cls.temp.name)/'receiver.so'
  cmd=['cc','-std=c11','-O2','-Wall','-Wextra','-shared','-fPIC','-I',str(t),
       str(t/'stageaz_bbx_receipt_core.c'),str(t/'c_receipt_shim.c'),'-o',str(so)]
  subprocess.run(cmd,check=True,capture_output=True)
  cls.so=so
 @classmethod
 def tearDownClass(cls):cls.temp.cleanup()
 def test_three_full_real_c_receipts(self):
  for slot in 'ABC':
   device=NativeDevice(self.so);rx=FakeRx();tx=FakeTx(device,rx)
   data=bytes((i*7+ord(slot))&255 for i in range(proto.SLOT_SIZE))
   plan=proto.plan_slot(slot,data,8191)
   events=[]
   self.assertTrue(live.receipt_sequence(rx,tx,FakeMido(),plan,8191,lambda x,y:events.append((x,y))))
   self.assertEqual(events[-1],(2400,2400))
   self.assertEqual(len(device.calls),2403)
   self.assertEqual({proto.parse_packet(x)[2] for x in device.calls},{slot})
   self.assertNotIn(proto.OP_ACTIVATE,[proto.parse_packet(x)[0] for x in device.calls])
   self.assertEqual(proto.parse_packet(device.calls[-1])[0],proto.OP_VERIFY)
 def test_cross_slot_and_nonce_replies_disallowed(self):
  nonce=331; slot='B'
  d=NativeDevice(self.so);rx=FakeRx();tx=FakeTx(d,rx)
  a=proto.make_packet(proto.OP_CAPS,nonce,slot)
  tx.send(FakeMido().Message('sysex',data=a))
  frame=bytes(next(rx.iter_pending()).data)
  self.assertEqual(live.ack_status(frame,op=proto.OP_CAPS,nonce=nonce,slot='A'),None)
  self.assertEqual(live.ack_status(frame,op=proto.OP_CAPS,nonce=nonce+1,slot=slot),None)
  self.assertEqual(live.ack_status(frame,op=proto.OP_CAPS,nonce=nonce,slot=slot),live.OK)
  corrupt=bytearray(frame);corrupt[-1]^=1
  with self.assertRaises(ValueError):live.ack_status(bytes(corrupt),op=proto.OP_CAPS,nonce=nonce,slot=slot)
 def test_no_destructive_packet_possible(self):
  for op in (proto.OP_ACTIVATE,0x16,0x17,0x18):
   frame=proto.make_packet(proto.OP_ACTIVATE,22,'C')
   with self.assertRaises(ValueError):
    live.exchange(FakeRx(),FakeTx(NativeDevice(self.so),FakeRx()),FakeMido(),frame,op=op,nonce=22,slot='C')
 def test_device_not_idle(self):
  d=NativeDevice(self.so);d.idle=False;rx=FakeRx();tx=FakeTx(d,rx)
  plan=proto.plan_slot('A',bytes([6])*proto.SLOT_SIZE,44)
  with self.assertRaisesRegex(RuntimeError,'status 4'):
   live.receipt_sequence(rx,tx,FakeMido(),plan,44)
  self.assertNotIn(proto.OP_ACTIVATE,[proto.parse_packet(x)[0] for x in d.calls])
 def test_short_or_bad_manifest(self):
  with tempfile.TemporaryDirectory() as td:
   p=pathlib.Path(td)
   (p/'A.ulaw').write_bytes(b'x'*10)
   (p/'A.json').write_text(json.dumps({'slot':'A','sha256':hashlib.sha256(b'x'*10).hexdigest()}))
   with self.assertRaises(ValueError):proto.staged_manifest(p)
 def test_swap_policy(self):
  for s in 'ABC':
   self.assertFalse(policy.plan('phrase',s,choice='Cancel').may_send_destructive_command)
   with self.assertRaises(ValueError):policy.plan('phrase',s,choice='Replace Anyway')
   with self.assertRaises(ValueError):policy.plan('phrase',s,choice='Back Up & Replace',blank_project=True)
   z=policy.plan('phrase',s,choice='Replace Anyway',blank_project=True)
   self.assertFalse(z.may_send_destructive_command)
   z=policy.plan('phrase',s,choice='Back Up & Replace',blank_project=True,complete_companion_backup=True)
   self.assertFalse(z.may_send_destructive_command)
  for i in range(1,17):
   a=policy.plan('drum',str(i))
   self.assertTrue(a.preserve_sequences and a.preserve_pad_note)
   self.assertEqual(a.choice,'No backup prompt')
  for k,t in [('dx7_50','bank50'),('bass_bank','bank')]:
   self.assertFalse(policy.plan(k,t).may_send_destructive_command)
 def test_installer_preserves_original(self):
  import importlib.machinery
  name='stageba_installer'
  path=ROOT/'scripts/install-companion-fm803-v1438.py'
  loader=importlib.machinery.SourceFileLoader(name,str(path));sp=importlib.util.spec_from_loader(name,loader)
  module=importlib.util.module_from_spec(sp);loader.exec_module(module)
  with tempfile.TemporaryDirectory() as td:
   app=pathlib.Path(td)/'original.app';rt=app/'Contents/Resources/CompanionRuntime';rt.mkdir(parents=True)
   fixture=pathlib.Path(td)/'new.app'
   # Use known authentic Stage AD source and a compact main with the exact title.
   fixtures=ROOT/'tests/stageBA/fixtures'
   for name,fixture_name in [('bboy_crate.py','v1437_crate.py.zlib'),
                        ('bboy_assetproto.py','v1437_assetproto.py.zlib'),
                        ('bboy_live_rehearsal.py','v1437_live.py.zlib'),
                        ('bboy_companion.py','v1437_main.py.zlib')]:
    (rt/name).write_bytes(zlib.decompress((fixtures/fixture_name).read_bytes()))
   with (app/'Contents/Info.plist').open('wb') as f:plistlib.dump({'CFBundleIdentifier':'org.example.bboy'},f)
   original=hashlib.sha256((rt/'bboy_crate.py').read_bytes()).hexdigest()
   changed=module.prepare(app)
   self.assertIn(b'FM-1_803',changed['bboy_companion.py'])
   self.assertEqual(module.install(app,changed,fixture),fixture)
   self.assertEqual(original,hashlib.sha256((rt/'bboy_crate.py').read_bytes()).hexdigest())
   self.assertTrue((fixture/'Contents/Resources/CompanionRuntime/bboy_live_803.py').is_file())
   with self.assertRaises(ValueError):module.install(app,changed,fixture)

if __name__=='__main__':unittest.main(verbosity=2)

# Additional independent offline library checks execute as separate unittest class.
class SoundVaultTests(unittest.TestCase):
 def test_one_shot_preset_and_archive_without_device(self):
  import wave
  import bboy_swap_staging as staging
  import bboy_swap_manager as manager
  with tempfile.TemporaryDirectory() as td:
   base=pathlib.Path(td);root=base/'vault';root.mkdir()
   drum=base/'kick.wav'
   with wave.open(str(drum),'wb') as w:
    w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
    w.writeframes((b'\x00\x10\x00\xf0')*500)
   path,meta=staging.stage_drum(root,3,drum)
   self.assertEqual(meta['pad'],3)
   self.assertTrue(path.read_bytes())
   self.assertIn('preserve',meta['note_mapping'])
   bass=base/'bass.json';bass.write_text(json.dumps([{'name':'Deep Bass'}]))
   self.assertEqual(staging.stage_bass(root,bass)['count'],1)
   for variant in (1,2):
    voices=bytearray(4096)
    voices[118]=65+variant
    checksum=(-sum(voices))&127
    syx=base/f'{variant}.syx';syx.write_bytes(bytes.fromhex('f04300092000')+voices+bytes([checksum,0xf7]))
    self.assertEqual(staging.stage_syx(root,syx)['voices'],32)
   bank=manager.build_50_voice_bank(root)
   self.assertEqual((bank['voice_count'],bank['bytes']),(50,6400))
   backup=base/'vault-backup.zip'
   made=manager.archive(root,backup)
   self.assertTrue(made['verified'])
   self.assertFalse(made['hardware_backup_authority'])
   self.assertFalse(manager.manifest(root)['hardware_write_approved'])
