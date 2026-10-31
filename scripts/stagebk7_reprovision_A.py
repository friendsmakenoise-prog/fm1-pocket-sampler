#!/usr/bin/env python3
"""Stage BK7 — FM806 one-time A reprovision with the original Stage BI writer.

No new firmware, device flash, nor USB access in --check. --restore explicitly
calls the original Stage BI, proven initial-only BBX2 transaction, adjusting
its identity guard to FM-1_806 for this exact experimental firmware. The
on-device 19-sector blank gate still determines whether any NOR erase begins.

NEVER retry automatically after an interrupted write. No erase/restore
commands are exposed directly; the original authenticated BBX2 flow is used.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zlib

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL=ROOT/'scripts/stagebi_provision_test.py'
SERVICE=ROOT/'hardware/ac791n/project/stagebi_provisioner_service.c'
BK5=ROOT/'hardware/ac791n/build/stagebk5_first_audio/FM1_BBoy_StageBK5_FM-1_806_A_ONLY_XIP_FIRST_AUDIO_REVIEW_ONLY.fwsc'
SOUND=Path.home()/'Documents/FM1 B-Boy/Prepared Samples/A.ulaw'
BI_READ=Path.home()/'Documents/FM1 B-Boy/Prepared Samples/StageBI_Readback/FM805_SlotA_45ccea6483b0_NOR_readback.ulaw'
OUT=Path.home()/'Documents/FM1 B-Boy/Prepared Samples/StageBK7_Reprovision'
EXPECTED_AUDIO='45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
EXPECTED_FW='a30f4dd1fe02ff52904797ffa88f1842215e38fd475535689d17ab8c72ccf7a6'
CURRENT_ID='FM-1_806'

class BK7Stop(Exception):pass

def stop(message):raise BK7Stop(message)
def hash_file(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(65536),b''):h.update(block)
    return h.hexdigest()

def read_checked(path):
    if path.is_symlink() or not path.is_file():stop('Missing/symlinked file: '+str(path))
    return path.read_bytes()

def check_source():
    a=read_checked(SOUND)
    b=read_checked(BI_READ)
    if len(a)!=76800 or hashlib.sha256(a).hexdigest()!=EXPECTED_AUDIO or a!=b:
        stop('A.ulaw / previously proven physical Stage BI readback not byte-exact pinned sample')
    c=zlib.crc32(a)&0xffffffff
    if c!=0xD807B786:stop('Pinned Sample A CRC32 mismatch')
    if BK5.is_symlink() or not BK5.is_file() or hash_file(BK5)!=EXPECTED_FW:
        stop('Exact audited FM-1_806 firmware not present/verified in expected BK5 build output')
    script=read_checked(ORIGINAL).decode('utf-8')
    # Pins the tested Stage BI implementation shape, prevents blindly enabling
    # a different or modified upload tool. Extra code requires a fresh review.
    must=["IDENTITY='FM-1_805'",'def run(args):','def probe_ports(inp,out):',
          'def readback(rx,tx,mido,slot,nonce):',"if args.confirm!=f'PROVISION {slot}'",
          'status,_=xchg(rx,tx,mido,wire.BEGIN',
          'status,_=xchg(rx,tx,mido,wire.COMMIT',
          'rb=readback(rx,tx,mido,slot,secrets.randbelow(16384))',
          'result=wire.verify_readback(blob,rb)',
          "input('Hold HOME + SELECT on FM-1, then press ENTER to begin. Release after BEGIN ACK. ')"]
    for anchor in must:
        if script.count(anchor)!=1:stop('Original Stage BI uploader unexpected structure: '+anchor)
    svc=read_checked(SERVICE).decode('utf-8')
    for anchor in ('static int stagebi_slot_virgin(uint8_t slot)',
                   'permission.new_project=stagebi_slot_virgin(frame[7]);',
                   'static int stagebi_hal_read(',
                   'static int stagebi_hal_erase(',
                   'static int stagebi_hal_prog('):
        if svc.count(anchor)!=1:stop('Original on-device Stage BI source differs: '+anchor)
    # Verify linked experimental build preserved the same on-device service
    # using previously authenticated post-link report.
    report=ROOT/'hardware/ac791n/build/stagebk5_first_audio/StageBK5_Link_Report.json'
    doc=json.loads(read_checked(report))
    if doc.get('BBX2')!='FM805 original initial provisioning retained' or doc.get('identity_planned')!='FM-1_806':
        stop('BK5 linked firmware report does not assert preserved initial BBX2 service')
    print('PASS: exact FM806 package SHA256',EXPECTED_FW)
    print('PASS: prepared A and Stage BI physical readback equal (76800 bytes); CRC32 %08x'%c)
    print('PASS: original uploader enforces HOME+SELECT, blank slot, commit-last and exact readback')
    print('PASS: BK5 kept original FM805 BBX2 service; runtime identity will be pinned to FM-1_806')
    print('NOTE: BK6 MISSING does NOT prove slot is fully blank; locked BEGIN means STOP, do not retry')
    print('NO MIDI OR DEVICE OPERATIONS DURING THIS CHECK')
    return a

def load_stagebi():
    # Only after the source checks pass. Import itself does not open MIDI.
    spec=importlib.util.spec_from_file_location('_bk7_verified_stagebi',ORIGINAL)
    if spec is None or spec.loader is None:stop('Cannot load Stage BI provisioning code')
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    if m.IDENTITY!='FM-1_805' or not callable(m.run):stop('Unexpected Stage BI original API')
    m.IDENTITY=CURRENT_ID
    return m

def store_report(data):
    if OUT.is_symlink():stop('Output directory is symlinked')
    OUT.mkdir(parents=True,exist_ok=True)
    t=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    p=OUT/('BK7_Reprovision_'+t+'.json')
    with p.open('x',encoding='utf-8') as f:json.dump(data,f,indent=2);f.write('\n')
    print('REPORT:',p)

def restore(port,confirm):
    if confirm!='RESTORE A ON FM806':stop('Explicit --confirm "RESTORE A ON FM806" is required; no USB opened')
    check_source()
    print('EXPERIMENTAL USER-APPROVED SAMPLE A REPROVISION. NO FIRMWARE FLASH.')
    print('Device checks whole 19-sector slot is FF BEFORE allowing first erase.')
    print('If LOCKED or MISSING, do NOT retry: partial sample or other NOR data may remain.')
    print('Once uploaded and read back, POWER CYCLE FM806 to rerun its boot-time XIP validator.')
    if not port:stop('--port required; no device opened')
    original=load_stagebi()
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    readback=OUT/('FM806_A_BK7_Physical_Readback_'+stamp+'.ulaw')
    if OUT.is_symlink():stop('Output directory is symlinked')
    OUT.mkdir(parents=True,exist_ok=True)
    if readback.exists():stop('Output already exists: '+str(readback))
    args=argparse.Namespace(slot='A',audio=SOUND,dry_run=False,confirm='PROVISION A',
                            midi_in=port,midi_out=port,readback_file=readback)
    try:
        original.run(args)
    except Exception as e:
        store_report({'stage':'BK7','result':'STOP','reason':str(e),
                      'device_identity_expected':CURRENT_ID,
                      'warning':'If BEGIN accepted or upload interrupted, DO NOT retry. No automatic erase/restore.',
                      'time_utc':datetime.now(timezone.utc).isoformat()})
        raise BK7Stop(str(e)) from e
    audio=read_checked(readback)
    if len(audio)!=76800 or hashlib.sha256(audio).hexdigest()!=EXPECTED_AUDIO:
        stop('Physical NOR readback after upload did not match prepared A; stop')
    store_report({'stage':'BK7','result':'PASS: AFTER-UPLOAD PHYSICAL NOR READBACK EXACT',
                  'device_identity':CURRENT_ID,'slot':'A','bytes':len(audio),
                  'sha256':EXPECTED_AUDIO,'readback_path':str(readback),
                  'next':'Power cycle device (do not flash); then listen to A and compare B/C.',
                  'no_firmware_flash':True,
                  'time_utc':datetime.now(timezone.utc).isoformat()})
    print('PASS: SAMPLE A COMMITTED AND READBACK EXACT. Power cycle FM806 now, then listen to A.')

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    group=ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--check',action='store_true',help='offline only; no MIDI')
    group.add_argument('--restore',action='store_true',help='user-authorized initial provision; may erase/write Slot A only')
    ap.add_argument('--port',default='Felucca')
    ap.add_argument('--confirm',default='')
    opts=ap.parse_args(argv)
    try:
        if opts.check:check_source()
        else:restore(opts.port,opts.confirm)
    except (BK7Stop,ValueError,OSError,RuntimeError) as exc:
        print('STOP STAGE BK7:',exc,file=sys.stderr)
        return 1
    return 0
if __name__=='__main__':sys.exit(main())
