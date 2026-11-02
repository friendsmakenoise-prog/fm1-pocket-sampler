#!/usr/bin/env python3
"""BK11M: read back live FM808 A/B/C, and restore *blank* slots under FM810.

Does not invoke firmware updater, nor touch DX7 bank sectors. Backups use the
working on-device BBX2 read protocol and are verified twice before being marked
complete. Manual post-update RESTORE is explicitly opt-in and must pass live
FM810 identity, blank-only device approval and physical HOME+SELECT confirmation.
"""
from __future__ import annotations
import argparse, hashlib, importlib, json, secrets, sys, zlib
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
COMP=ROOT/'companion'
SCRIPT=ROOT/'scripts'
BACKUPS=Path.home()/'Documents/FM1 B-Boy/FM810_Preflash_Backups'
REPO_FW=ROOT/'hardware/ac791n/build/stagebk11l_fm810_nor_candidate/FM1_BBoy_BK11L_FM-1_810_NOR_DX7_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
REPO_REPORT=ROOT/'hardware/ac791n/build/stagebk11l_fm810_nor_candidate/BK11L_FM810_Review_Report.json'
FW810_SHA='7db163dcdb5ea092f8752d262207128d232699374ac2477dc49cd01106d0beca'
FW808_SHA='6e84deedce18bf38284b267631622375202f7dea13ddd812ef4398050c41ad2e'
SLOTS='ABC'
BYTES=76800

class Stop(RuntimeError): pass

def need(c, message):
    if not c:raise Stop(message)
def sha(data):return hashlib.sha256(data).hexdigest()
def safe_bytes(path):
    need(path.is_file() and not path.is_symlink(),'missing or symlinked file: '+str(path))
    return path.read_bytes()
def local_candidate():
    b=safe_bytes(REPO_FW)
    need(sha(b)==FW810_SHA,'FM810 candidate differs from pinned independently verified file')
    r=json.loads(safe_bytes(REPO_REPORT))
    need(r.get('identity')=='FM-1_810' and r.get('fwsc_sha256')==FW810_SHA and
         r.get('parent_fm808_sha256')==FW808_SHA and
         r.get('flash_permission') is False,
         'BK11L package report not the expected reviewed candidate')
    return {'firmware_sha256':FW810_SHA,'firmware_identity':'FM-1_810'}

def make_manifest(blobs:dict[str,bytes],*,identity='FM-1_808'):
    need(identity=='FM-1_808','Backup must originate from installed FM808')
    need(set(blobs)==set(SLOTS),'Backup requires all three physical slots')
    for slot,data in blobs.items():
        need(slot in SLOTS and len(data)==BYTES,'Incomplete slot '+slot)
    return {'stage':'BK11M','kind':'LIVE_PHYSICAL_FM808_ABC_BACKUP',
       'complete':True,'source_firmware_identity':identity,
       'restore_firmware_identity':'FM-1_810','restore_firmware_sha256':FW810_SHA,
       'double_device_readback':True, 'slots':{
          slot:{'filename':slot+'.ulaw','bytes':BYTES,
                'sha256':sha(blobs[slot]),'crc32':f'{zlib.crc32(blobs[slot])&0xffffffff:08x}'}
          for slot in SLOTS}}

def validate_backup(folder:Path):
    need(folder.is_dir() and not folder.is_symlink(),'backup directory missing/symlinked')
    manifest=json.loads(safe_bytes(folder/'BK11M_Backup_Manifest.json'))
    need(manifest.get('stage')=='BK11M' and manifest.get('kind')=='LIVE_PHYSICAL_FM808_ABC_BACKUP'
         and manifest.get('complete') is True and manifest.get('double_device_readback') is True
         and manifest.get('source_firmware_identity')=='FM-1_808' and
         manifest.get('restore_firmware_identity')=='FM-1_810' and
         manifest.get('restore_firmware_sha256')==FW810_SHA,
         'not a complete live FM808 backup intended for pinned FM810')
    rows=manifest.get('slots')
    need(isinstance(rows,dict) and set(rows)==set(SLOTS),'backup requires exact A/B/C manifest')
    blobs={}
    for slot in SLOTS:
        m=rows[slot]
        need(isinstance(m,dict) and m.get('filename')==slot+'.ulaw' and m.get('bytes')==BYTES,
             'unexpected manifest file/size '+slot)
        data=safe_bytes(folder/(slot+'.ulaw'))
        need(len(data)==BYTES and sha(data)==m.get('sha256') and
             f'{zlib.crc32(data)&0xffffffff:08x}'==m.get('crc32'),
             'backed-up sample corruption '+slot)
        blobs[slot]=data
    return blobs

def load_wire():
    sys.path.insert(0,str(COMP))
    wire=importlib.import_module('bboy_onecopy_wire')
    need(wire.PFX==b'\x7d\x42\x42\x03' and wire.BYTES==BYTES and wire.COUNT==2400
         and (wire.CAPS,wire.READ_BEGIN,wire.READ,wire.READ_END)==(0x20,0x26,0x27,0x28),
         'original BBX2 wire contract changed')
    return wire

def load_live(identity:str):
    need(identity in ('FM-1_808','FM-1_810'),'refuse unsupported firmware identity')
    source=safe_bytes(SCRIPT/'stagebi_provision_test.py').decode('utf-8')
    for token in ('def probe_ports(', 'def readback(', 'def xchg(',
                  'def run(args):','wire.BEGIN','wire.COMMIT',
                  'if args.confirm!=f\'PROVISION {slot}\''):
        need(source.count(token)>=1,'original BBX2 bridge changed: '+token)
    sys.path.insert(0,str(SCRIPT))
    sys.path.insert(0,str(COMP))
    mod=importlib.import_module('stagebi_provision_test')
    need(mod.IDENTITY=='FM-1_805','original Stage BI uploader identity unexpectedly changed')
    mod.IDENTITY=identity
    return mod

def live_read(mod,mido,port,slot):
    with mido.open_input(port) as rx,mido.open_output(port) as tx:
        return mod.readback(rx,tx,mido,slot,secrets.randbelow(16383)+1)

def live_probe(mod,port):
    # Original helper checks named ports and live firmware identity before
    # returning mido; safe read-only identity command.
    return mod.probe_ports(port,port)

def backup(port:str,root:Path=BACKUPS):
    local_candidate()  # refuse preparing a handoff for a swapped FWSC
    load_wire();mod=load_live('FM-1_808');mido=live_probe(mod,port)
    blobs={}
    for slot in SLOTS:
        print('BACKUP: physical FM808 NOR slot',slot,'(first verified read)',flush=True)
        a=live_read(mod,mido,port,slot)
        need(len(a)==BYTES,'physical sample incomplete: '+slot)
        print('VERIFY: physical FM808 NOR slot',slot,'(independent second read)',flush=True)
        b=live_read(mod,mido,port,slot)
        need(a==b and len(b)==BYTES,'two physical reads disagreed: '+slot)
        blobs[slot]=a
    manifest=make_manifest(blobs)
    need(root.exists() and root.is_dir() and not root.is_symlink() or not root.exists(),
         'unsafe parent backup folder')
    root.mkdir(parents=True,exist_ok=True)
    need(not root.is_symlink(),'backup destination is symlinked')
    name=datetime.now(timezone.utc).strftime('FM808_ABC_%Y%m%dT%H%M%S%fZ')
    folder=root/name
    folder.mkdir(mode=0o700,exist_ok=False)
    for slot in SLOTS:
        with (folder/(slot+'.ulaw')).open('xb') as f:f.write(blobs[slot])
    with (folder/'BK11M_Backup_Manifest.json').open('x') as f:
        json.dump(manifest,f,indent=2);f.write('\n')
    validate_backup(folder)
    print('PASS: double physical NOR readback, exact A/B/C backup, hash-verified manifest')
    print('BACKUP DIRECTORY:',folder)
    print('Preserve this directory and make a second copy before any firmware update.')
    return folder

def classify(status:str,data:bytes|None,expected:bytes):
    if status=='present':
        need(data is not None and len(data)==BYTES,'physical readback incomplete')
        need(data==expected,'NONBLANK / DIFFERENT sample; REFUSE overwrite')
        return 'already_matches'
    if status=='missing' and data is None:return 'missing_or_invalid__device_blank_check_required'
    raise Stop('unrecognised device status')

def read_current(mod,mido,port,slot):
    wire=load_wire()
    # READ_BEGIN MISSING means no valid BF slot. It does NOT establish that the
    # region is erased; device independently checks virgin bytes before BEGIN.
    with mido.open_input(port) as rx,mido.open_output(port) as tx:
        nonce=secrets.randbelow(16383)+1
        try:
            data=mod.readback(rx,tx,mido,slot,nonce)
            return 'present',data
        except RuntimeError as exc:
            if str(exc).startswith('STOP device MISSING at op 26 chunk 0.'):
                return 'missing',None
            raise

def post_update(port:str,folder:Path,restore:bool=False,confirm:str=''):
    local_candidate();blobs=validate_backup(folder)
    if restore:need(confirm=='RESTORE ABC TO FM810',
        'requires --confirm "RESTORE ABC TO FM810"; no writes sent')
    load_wire();mod=load_live('FM-1_810');mido=live_probe(mod,port)
    print('PASS: connected firmware FM-1_810 and verified all backed-up source files')
    for slot in SLOTS:
        state,data=read_current(mod,mido,port,slot)
        action=classify(state,data,blobs[slot])
        if action=='already_matches':
            print('PASS',slot,'byte-exact already present — no NOR write')
            continue
        if not restore:
            print('MISSING/INVALID',slot,'— no writes. Device blank state NOT established.')
            continue
        # Read-only MISSING is not adequate consent: device Stage BI service
        # must *independently* find all 19 sectors FF and HOME+SELECT held.
        # No retry after errors or interrupted writes.
        print('RESTORE',slot,': only if COMPLETELY BLANK and with physical HOME+SELECT.')
        output=folder/('FM810_Restored_'+slot+'.ulaw')
        need(not output.exists() and not output.is_symlink(),
             'physical readback file already exists '+str(output))
        args=argparse.Namespace(slot=slot,audio=folder/(slot+'.ulaw'),
            dry_run=False,confirm='PROVISION '+slot,
            midi_in=port,midi_out=port,readback_file=output)
        mod.run(args)  # requires live identity check, physical chord, BBX2 CRC and full readback
        need(safe_bytes(output)==blobs[slot],
             'post-restore physical readback mismatch; DO NOT REPEAT write')
        print('PASS',slot,'restored and read back byte-exact')
    print('COMPLETE:', 'blank-only post-update restore' if restore else 'read-only post-update inspection')
    print('After physical update/power cycle, test playback and project SAVE/LOAD.')

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    modes=ap.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check-candidate',action='store_true',help='offline FWSC identity/hash check')
    modes.add_argument('--backup',action='store_true',help='double live FM808 A/B/C read-only backup')
    modes.add_argument('--check-backup',action='store_true',help='offline validate saved A/B/C files')
    modes.add_argument('--inspect-after',action='store_true',help='FM810 read-only A/B/C comparison')
    modes.add_argument('--restore-blank',action='store_true',help='FM810 blank-only A/B/C restore; destructive NOR operation')
    ap.add_argument('--backup-dir',type=Path,help='existing exact backup directory for check/inspect/restore')
    ap.add_argument('--port',default='Felucca',help='exact CoreMIDI device port name')
    ap.add_argument('--confirm',default='',help='exact RESTORE ABC TO FM810 consent for restore only')
    a=ap.parse_args(argv)
    try:
        need(bool(a.port.strip()),'blank port refused')
        if a.check_candidate: print('PASS: pinned FM810 .fwsc',local_candidate())
        elif a.backup:
            need(a.backup_dir is None,'--backup-dir is an existing snapshot, not a backup destination')
            backup(a.port)
        else:
            need(a.backup_dir is not None,'--backup-dir required for check/inspect/restore')
            if a.check_backup:
                validate_backup(a.backup_dir);print('PASS: exact complete FM808 A/B/C snapshot')
            else:post_update(a.port,a.backup_dir,a.restore_blank,a.confirm)
        return 0
    except (Stop,ValueError,RuntimeError,OSError,ImportError,EOFError,KeyboardInterrupt) as e:
        print('STOP BK11M:',e,file=sys.stderr)
        print('No automatic retry. Existing FM808 and your backups must be preserved.',file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
