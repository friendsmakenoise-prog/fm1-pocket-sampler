from __future__ import annotations
import json, sys, wave, tempfile, pathlib, struct, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'companion'))
import bboy_swap_staging as s
checks=[]
def ok(test,n):
 if not test:raise AssertionError(n)
 checks.append(n)
def fail(f,n):
 try:f()
 except (ValueError,Exception) as e:checks.append(n);return
 raise AssertionError('expected rejection: '+n)
with tempfile.TemporaryDirectory() as td:
 root=pathlib.Path(td)/'vault';root.mkdir();src=pathlib.Path(td)/'tone.wav'
 with wave.open(str(src),'wb') as wf:
  wf.setnchannels(1);wf.setsampwidth(2);wf.setframerate(14400)
  wf.writeframes(struct.pack('<'+'h'*1000,*([0]*1000)))
 blob,meta=s.wav_to_ulaw(src)
 ok(len(blob)==76800,'Sample A 76,800 bytes')
 ok(blob==b'\xff'*76800,'Silent WAV encodes to pure G711 silence')
 ok(meta['zero_padded'],'Short WAV zero padded')
 path,info=s.stage_phrase(root,'A',src)
 ok(path.exists() and info['bytes']==76800,'Sample A persisted to vault')
 ok(s.manifest(root)['slots_staged']==['A'],'Manifest shows staged A')
 raw=path.read_bytes()
 ok(s.stage_phrase(root,'B',path)[1]['sha256']==s.sha(raw),'Raw u-law can be reused as B')
 ok(s.manifest(root)['slots_staged']==['A','B'],'Manifest shows A and B')
 plan=s.offline_bbx1_plan(root,'A')
 ok(plan['packets']==2400 and not plan['device_transmission_enabled'],'Original Companion BBX1 produces 2,400 packets offline')
 ok(plan['sha256']==s.sha(raw),'BBX1 plan audio hash matches prepared A')
 ok(s.stage_drum(root,1,src)[1]['pad']==1,'Drum pad 1 staged')
 ok(s.stage_drum(root,16,src)[1]['pad']==16,'Drum pad 16 staged')
 fail(lambda:s.stage_drum(root,0,src),'Invalid drum pad rejected')
 fail(lambda:s.stage_phrase(root,'D',src),'Invalid sample slot rejected')
 fail(lambda:s.stage_phrase(root,'C',pathlib.Path(td)/'missing.wav'),'Missing audio rejected')
 # DX7 bulk synthesised legal format, two banks supply >=50 raw voices.
 raw_data=bytes([0]*4096);msg=bytes.fromhex('f04300092000')+raw_data+b'\x00\xf7'
 ok(len(msg)==4104,'DX7 bulk frame length')
 ok(len(s.parse_dx7_bulk(msg))==32,'32 voice decode')
 syx=pathlib.Path(td)/'voices.syx';syx.write_bytes(msg*2)
 ok(s.stage_syx(root,syx)['voices']==64,'64 DX7 voices staged from 2 banks')
 ok(s.manifest(root)['dx7_50_voice_target_ready_for_mapping'],'50 voice target covered offline')
 fail(lambda:s.parse_dx7_bulk(msg[:-1]),'Truncated DX7 packet rejected')
 corrupt=bytearray(msg);corrupt[6]=7
 fail(lambda:s.parse_dx7_bulk(bytes(corrupt)),'Bad Yamaha checksum rejected')
 bass=pathlib.Path(td)/'bass.json';bass.write_text(json.dumps([{'name':'Acid Bite','detune':0.2}]))
 ok(s.stage_bass(root,bass)['count']==1,'Bass preset archived without changing parameters')
 project=pathlib.Path(td)/'project.bbp';project.write_bytes(b'BBP1\0RECORD')
 ok(s.stage_project_backup(root,project)['hardware_backup_verified'] is False,'Unverified project never grants on-device authority')
 archive,_=s.create_archive(root,pathlib.Path(td)/'my_swap_backups.zip')
 with zipfile.ZipFile(archive) as z:
  ok(z.testzip() is None,'Backup ZIP integrity')
  ok(z.read('phrases/A.ulaw')==raw,'Backup contains real audio bytes')
  ok('fm_syx/'+s.sha(msg*2)[:16]+'.syx' in z.namelist(),'Backup contains original syx bank')
  ok('projects/'+s.sha(project.read_bytes())[:16]+'.bbp' in z.namelist(),'Backup contains project bytes')
 ok(s.manifest(root)['hardware_transfer_enabled'] is False,'No hardware capability')
 ok(s.manifest(root)['on_device_backup_authority'] is False,'No automatic backup authorisation')
 # Mutating one saved audio byte without updating metadata must fail, never silently revalidate.
 path.write_bytes(b'X'+raw[1:])
 fail(lambda:s.manifest(root),'Tampered phrase/metadata pair rejected')
print('STAGE AS COMPANION SWAP STAGING:',len(checks),'TESTS PASS')
for c in checks:print('PASS',c)
