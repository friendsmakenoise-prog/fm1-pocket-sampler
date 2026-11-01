#!/usr/bin/env python3
"""FM-1 BK10: explicit sample-safe upgrade bridge FM807 -> FM808.

Offline asset and firmware checks, optional FM807 read-only live preflight,
FM808 read-only slot inspection and blank-only RESTORE through the *existing*
Stage BI BBX2 provisioner. This NEVER starts M-UPGRADE / flashes firmware.
All live uploads require explicit operator confirmation and physical HOME+SELECT
per slot. A failed or interrupted upload STOPs without an automatic retry.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,pathlib,secrets,sys,zlib
from datetime import datetime,timezone
ROOT=pathlib.Path(__file__).resolve().parents[1]
KIT=ROOT/'hardware/ac791n/build/stagebk10_samplesafe'
ASSETS=KIT/'assets'
MANIFEST=ASSETS/'BK10_Manifest.json'
PARENT=ROOT/'scripts/stagebi_provision_test.py'
SERVICE=ROOT/'hardware/ac791n/project/stagebi_provisioner_service.c'
FW=ROOT/'hardware/ac791n/build/stagebk9_factory_free/FM1_BBoy_StageBK9_FM-1_808_FACTORY_FREE_NOR_ONLY_REVIEW_ONLY.fwsc'
FWSHA='6e84deedce18bf38284b267631622375202f7dea13ddd812ef4398050c41ad2e'
PKG=ROOT/'hardware/ac791n/build/stagebk9_factory_free/StageBK9_Package_Report.json'
READOUT=pathlib.Path.home()/'Documents/FM1 B-Boy/Prepared Samples/StageBK10_Update_Reports'
VERIFIED={
 'current':{
  'A':'45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6',
  'B':'8cb6ffd03943146c625b38e38922c40f6e022ce86e669a74bc2cae23bbd8b2ba',
  'C':'484c12a6cc8955b2029eeaa68dfdbee35ed117e3796e7c9f1d977a9295cf572d'},
 'musical':{
  'A':'45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6',
  'B':'5a31df512f2eb42c872e1b1ff1f56ab0260a9e9bb543a01e9447681453bdd134',
  'C':'a2f9407af719bd21e7107421b03ff032059803e72bcfd3e473bea6e316db6399'}
}
class Stop(Exception): pass
def need(ok,msg):
 if not ok:raise Stop(msg)
def sha(data):return hashlib.sha256(data).hexdigest()
def checked(path):
 need(path.is_file() and not path.is_symlink(),'Missing or symlinked file: '+str(path))
 return path.read_bytes()
def asset_path(bank,slot):
 need(bank in VERIFIED and slot in 'ABC','Unknown asset selection')
 return ASSETS/bank/(slot+'.ulaw')
def audit_assets(bank='current',firmware=True):
 need(not ASSETS.is_symlink(),'Symlink asset folder refused')
 manifest=json.loads(checked(MANIFEST))
 need(manifest['firmware']['identity']=='FM-1_808' and manifest['firmware']['sha256']==FWSHA,
      'Kit manifest firmware pin differs')
 need(manifest['device_defaults']=='current','Kit manifest default selection changed')
 for key in VERIFIED:
  for slot in 'ABC':
   p=asset_path(key,slot)
   data=checked(p)
   expected=VERIFIED[key][slot]
   need(len(data)==76800 and sha(data)==expected,
        f'{key}/{slot} must be exact 76,800-byte authenticated sample')
   entry=manifest['banks'][key][slot]
   need(entry['sha256']==expected and entry['bytes']==76800 and
        entry['crc32']==f'{zlib.crc32(data)&0xffffffff:08x}',
        f'Manifest disagrees with audio for {key}/{slot}')
 if firmware:
  f=checked(FW)
  need(sha(f)==FWSHA,'FM808 local firmware differs from independently audited candidate')
  meta=json.loads(checked(PKG))
  need(meta.get('identity')=='FM-1_808' and meta.get('candidate_sha256')==FWSHA and
       meta.get('factory_audio_all_three_absent') is True,
       'FM808 package report differs from audit')
 src=checked(PARENT).decode('utf-8')
 for anchor in ("IDENTITY='FM-1_805'", 'def run(args):',
  'status,_=xchg(rx,tx,mido,wire.BEGIN',
  'status,_=xchg(rx,tx,mido,wire.COMMIT',
  'rb=readback(rx,tx,mido,slot,secrets.randbelow(16384))',
  'if args.confirm!=f\'PROVISION {slot}\''):
  need(src.count(anchor)==1,'Original provisioner changed: '+anchor)
 service=checked(SERVICE).decode('utf-8')
 for anchor in ('static int stagebi_slot_virgin(uint8_t slot)',
   'permission.new_project=stagebi_slot_virgin(frame[7]);',
   'permission.device_confirmed=(bb430_page==BB430_PAGE_HOME)',
   'permission.idle=flash_ok&&!bb430_seq_running'):
  need(service.count(anchor)==1,'Device blank-only/physical-confirmation gate changed: '+anchor)
 print(f'PASS: six exact source samples, confirmed current vs musical sets; bank={bank}')
 if firmware:print('PASS: exact independently audited FM808 candidate and package report')
 print('PASS: original device-confirmed, blank-only Stage BI uploader shape retained')
 return {s:checked(asset_path(bank,s)) for s in 'ABC'}

def load_original(identity):
 need(identity in ('FM-1_807','FM-1_808'),'Unsupported firmware identity')
 spec=importlib.util.spec_from_file_location('_bk10_stagebi',PARENT)
 need(spec is not None and spec.loader is not None,'Cannot import Stage BI uploader')
 mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 need(mod.IDENTITY=='FM-1_805','Original uploader identity drift')
 mod.IDENTITY=identity
 return mod

def probe(mod,port,slot):
 """Read-only BBX2 session. 'missing' strictly only for READ_BEGIN MISSING."""
 import bboy_onecopy_wire as wire
 mido=mod.probe_ports(port,port)  # Verifies live identity BEFORE MIDI operations.
 with mido.open_input(port) as rx,mido.open_output(port) as tx:
  nonce=secrets.randbelow(16384)
  status,_=mod.xchg(rx,tx,mido,wire.CAPS,slot,nonce)
  need(status==wire.STATUSES['ok'],'BBX2 CAPS refused')
  try:
   data=mod.readback(rx,tx,mido,slot,secrets.randbelow(16384))
  except RuntimeError as e:
   # stagebi_provision_test.xchg identifies a specific READ_BEGIN status.
   # No data was modified, and READ_BEGIN MISSING never creates a session.
   if str(e).startswith('STOP device MISSING at op 26 chunk 0.'):
    return 'missing',None
   raise
  need(len(data)==76800,'Incomplete physical readback')
  return 'present',data

def plan(status,physical,expected):
 """No mutation decision. Any unknown or valid-but-different data is a hard STOP."""
 if status=='missing' and physical is None:return 'provision_blank_only'
 if status=='present' and physical is not None:
  need(sha(physical)==sha(expected) and physical==expected,
       'SLOT CONTAINS DIFFERENT VALID AUDIO; never overwrite automatically')
  return 'already_matches'
 raise Stop('Unrecognised readback result; no write permitted')

def record(obj,kind):
 need(not READOUT.is_symlink(),'Output folder is symlink; refusing report')
 READOUT.mkdir(parents=True,exist_ok=True)
 t=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
 path=READOUT/f'BK10_{kind}_{t}.json'
 with path.open('x') as f:json.dump(obj,f,indent=2);f.write('\n')
 print('REPORT:',path)
 return path

def live_preflight(bank,port,slots):
 need(bank=='current', 'FM807 preflight expects the actual last played/current set')
 audio=audit_assets(bank)
 mod=load_original('FM-1_807')
 result={'stage':'BK10','operation':'READ_ONLY_FM807_PREFLIGHT','identity':'FM-1_807',
         'firmware_update_performed':False,'sample_writes_performed':False,'slots':{}}
 for slot in slots:
  print('READ-ONLY: checking live FM807 slot '+slot,flush=True)
  status,data=probe(mod,port,slot)
  need(plan(status,data,audio[slot])=='already_matches',
       f'FM807 slot {slot} missing; do not update before verifying sample')
  result['slots'][slot]={'result':'PASS byte-exact physical readback','sha256':sha(data)}
  print('PASS: FM807 '+slot+' exact',flush=True)
 record(result,'FM807_Preflight')

def do_upload(mod,port,slot,blob):
 """Only invoked after explicit top-level confirmation and physical missing state.
 Stage BI source independently rechecks virgin sectors and physical HOME+SELECT.
 """
 name=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
 need(not READOUT.is_symlink(),'Report folder symlink blocked')
 READOUT.mkdir(parents=True,exist_ok=True)
 path=READOUT/f'FM808_{slot}_Restored_{name}.ulaw'
 args=argparse.Namespace(slot=slot,audio=asset_path(do_upload.bank,slot),
     dry_run=False,confirm=f'PROVISION {slot}',midi_in=port,midi_out=port,readback_file=path)
 mod.run(args)
 read=checked(path)
 need(read==blob,'Device physical readback mismatches staged audio!')
 return path

def postcheck(bank,port,slots,restore=False,confirm=''):
 if restore:
  need(confirm==f'RESTORE {slots} TO FM808',
      f'Physical NOR uploads require --confirm "RESTORE {slots} TO FM808"')
 audio=audit_assets(bank)
 mod=load_original('FM-1_808')
 if restore:need(not READOUT.is_symlink(),'Report output symlink blocked')
 report={'stage':'BK10','operation':'FM808_RESTORE' if restore else 'READ_ONLY_FM808_CHECK',
         'identity':'FM-1_808','set':bank,'firmware_update_performed':False,
         'restored':[],'unchanged':[],'slots':{}}
 for slot in slots:
  print('READ-ONLY: checking live FM808 slot '+slot,flush=True)
  status,data=probe(mod,port,slot)
  action=plan(status,data,audio[slot])
  if action=='already_matches':
   print(f'PASS: {slot} already has the correct sound; not touching NOR',flush=True)
   report['unchanged'].append(slot)
   report['slots'][slot]={'result':'already matches','sha256':sha(audio[slot])}
   continue
  need(action=='provision_blank_only','Unexpected slot action')
  if not restore:
   print(f'MISSING: {slot}; no write sent. Use explicit --restore after checking firmware.',flush=True)
   report['slots'][slot]={'result':'MISSING (no writes performed)'}
   continue
  print(f'MISSING: {slot}. Device must independently prove all 19 sectors BLANK.',flush=True)
  print(f'UPLOAD {slot} will erase/program NOR only if blank and after HOME+SELECT physical confirmation.',flush=True)
  print('If LOCKED/error/interruption occurs: STOP and DO NOT RETRY.',flush=True)
  # Do not automatically run a second destructive transfer after one fails.
  do_upload.bank=bank
  try:readpath=do_upload(mod,port,slot,audio[slot])
  except (Exception,KeyboardInterrupt) as err:
   report['slots'][slot]={'result':'STOP: upload incomplete or unverified',
                           'reason':str(err)[:350], 'DO_NOT_RETRY':True}
   record(report,'STOP')
   raise
  report['restored'].append(slot)
  report['slots'][slot]={'result':'PASS: uploaded and physically read back exactly',
                         'sha256':sha(audio[slot]),'readback_file':str(readpath)}
  record(report,'Progress')  # Non-destructive audit trail after every committed slot.
 record(report,'Complete' if restore else 'FM808_Inspect')
 if restore:
  print('RESTORE FINISHED: power-cycle FM808 to activate NOR playback, then LISTEN to A/B/C.',flush=True)
 return report

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__)
 g=p.add_mutually_exclusive_group(required=True)
 g.add_argument('--check',action='store_true')
 g.add_argument('--preflight',action='store_true')
 g.add_argument('--inspect',action='store_true')
 g.add_argument('--restore',action='store_true')
 p.add_argument('--set',choices=('current','musical'),default='current')
 p.add_argument('--slots',default='ABC',help='A, B, C, AB, BC, AC or ABC')
 p.add_argument('--port',default='Felucca')
 p.add_argument('--confirm',default='')
 a=p.parse_args(argv)
 try:
  need(bool(a.port.strip()),'Explicit port required')
  need(a.slots and all(s in 'ABC' for s in a.slots) and
       len(set(a.slots))==len(a.slots) and ''.join(sorted(a.slots))==a.slots,
       'Slots must be unique and in ABC order')
  if a.check:audit_assets(a.set)
  elif a.preflight:live_preflight(a.set,a.port,a.slots)
  elif a.inspect:postcheck(a.set,a.port,a.slots)
  else:postcheck(a.set,a.port,a.slots,True,a.confirm)
  return 0
 except (Stop,RuntimeError,OSError,ValueError,ImportError) as err:
  print('STOP BK10:',err,file=sys.stderr)
  return 1
if __name__=='__main__':sys.exit(main())
