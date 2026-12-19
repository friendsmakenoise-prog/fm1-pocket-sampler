#!/usr/bin/env python3
"""B304: exact B301/B303 PASS -> unapproved FM857 firmware review package.

Creates an OFFLINE candidate only. Uses exact FM854 rollback flash wrapper and
B294 independently checked UFW/SFC/JLFS geometry. Every non-app flash byte and
nonflash member remains byte-identical to the rollback. FM857 is not approved
for hardware until independent B305 audit, Companion tests and owner consent.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import stageaz_fwsc as codec
import beta295_fm856_drum_only_fwsc_candidate_review as b295
import beta294_fm854_fwsc_wrapper_native_dryrun as audit

BUILD=ROOT/'hardware/ac791n/build'
B301_NAME='B301_FAST_DRUM_FM855_OVERLAY_NATIVE_REVIEW_ONLY.zip'
B301_SHA='72c4d4d6590f2c4f58af4775ddb1a368c83e7e6b4acde0fd5629ebad2b1d60c6'
B303_NAME='B303_FAST_DRUM_SILENT_FLASH_QUIET_EMULATOR_EVIDENCE_REVIEW_ONLY.zip'
B303_SHA='b5b79df151cd9bd3433e5abd3e427a04473aab0e0a2a2776b8f76422a6a2ae24'
APP_NAME='B301_FAST32_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin'
APP_SHA='1b9c1fb6d04c81c120b65b4c565903f19b7e5c555c39016c672c3f6b78846ece'
APP_BYTES=185180
VERSION='FM-1_857'
PLACEHOLDER=b'FM-1_994'
FWSC_NAME='FM857_B304_FAST_DRUM_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
ROLLBACK_NAME='FM854_EXACT_ROLLBACK_DO_NOT_FLASH.fwsc'
OUTPUT='B304_FM857_FAST_DRUM_FWSC_CANDIDATE_REVIEW_ONLY.zip'
FLASH_LEN=0x93000
APP=0x4120
APP_SLOT=0x8dfbc
APP_END=APP+APP_SLOT
AREA_END=0x4000+0x8e25b
FIRST_BANK=0x5a000
RAM_FREE=5876

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def need(ok:bool,why:str):
    if not ok:raise ValueError('STOP B304: '+why)

def located(name:str,expected:str,prefix:str)->Path:
    candidates=[BUILD/name,Path.home()/'Downloads'/name]
    candidates+=sorted(BUILD.glob(prefix+'/'+name))
    for p in dict.fromkeys(candidates):
        if (p.is_file() and not p.is_symlink()
            and 0<p.stat().st_size<20_000_000 and sha(p.read_bytes())==expected):
            return p
    raise ValueError('STOP B304: pinned '+name+' absent or SHA wrong')

def evidence():
    b301=located(B301_NAME,B301_SHA,'B301_FAST32_OVERLAY_*')
    b303=located(B303_NAME,B303_SHA,'B286_FM855_DIAG_EMU_*')
    with zipfile.ZipFile(b301) as n, zipfile.ZipFile(b303) as e:
        for tag,z in (('B301',n),('B303',e)):
            names=z.namelist()
            need(z.testzip() is None and len(names)==len(set(names))
                 and not any(x.startswith('/') or '..' in x.split('/') for x in names),
                 tag+' ZIP unsafe/CRC/duplicates')
        r301=json.loads(n.read('receipt.json'))
        r303=json.loads(e.read('receipt.json'))
        app=n.read(APP_NAME)
        need(sha(app)==APP_SHA and len(app)==APP_BYTES and
             app.count(PLACEHOLDER)==2 and VERSION.encode() not in app,
             'B301 native app identity/size')
        need(r301.get('guards_pass') is True and
             r301.get('rebased_app_sha256')==APP_SHA and
             r301.get('all_nine_calls_exclusively_patched') is True and
             r301.get('auto_overlay_rebased') is True and
             r301.get('resonant_fast_overlay_rebased') is True and
             r301.get('original_b288_filter_header_restored') is True and
             r301.get('native_static_free_ram')==RAM_FREE and
             r301.get('remaining_app_to_bank_gap')==FIRST_BANK-APP-APP_BYTES and
             r301.get('flash_approved') is False,
             'B301 native source/filters/bank provenance')
        need(r303.get('guards_pass') is True and
             r303.get('status','').startswith('PASS B303 3/3') and
             r303.get('emulator_cases_passed')==3 and
             r303.get('b301_integrated_app_sha256')==APP_SHA and
             r303.get('b301_native_zip_sha256')==B301_SHA and
             r303.get('b302_pass_evidence_sha256')==
                 '496822172a537d4aaad1c86f20183b5f813b0d26469419f1660806c12d0fa513' and
             r303.get('device_access') is False and
             r303.get('firmware_generated') is False and
             r303.get('flash_approved') is False,
             'B303 complete accepted emulator lifecycle provenance')
        cases=r303.get('cases',[])
        need(len(cases)==3 and
             {c['name'] for c in cases}==
                {'serial_silent_32','cpu1_silent_32','cpu1_silent_then_flash_quiet'},
             'B303 3 original cases missing')
        need(all(c.get('case_pass') is True and c.get('returncode')==0 and
                 not c.get('trace_budget_exhausted') and
                 sha(e.read(c['name']+'.log'))==c.get('log_sha256')
                 for c in cases),
             'B303 emulator source logs changed')
        for c in cases:
            w=c['words']
            if c['name']=='serial_silent_32':
                need(w['seq']==w['ack']==w['joins']==0 and w['started']==0,
                     'B303 serial quiet case unexpected CPU1')
            else:
                need(w['seq']==w['ack']==w['joins']==128 and w['retired']==1 and
                     w['started']==1 and w['first_failure']==0,
                     'B303 CPU1 128-job deadline lifecycle failed')
        flash=[c for c in cases if c['name']=='cpu1_silent_then_flash_quiet'][0]
        need(flash['words']['flash_quiet_result']==1 and
             flash['words']['reason_before_audio_stop']==2 and
             flash['test_flash_quiet_calls']==1,
             'B303 explicit flash quiet test absent')
    return app

def package(app:bytes,inputs:dict):
    # Reject malformed inputs using the documented STOP gate before touching
    # wrapper dictionary fields; negative fixtures must not leak KeyError.
    need(isinstance(app,bytes) and len(app)==APP_BYTES and
         app.count(PLACEHOLDER)==2 and
         APP_BYTES<APP_SLOT and APP+APP_BYTES<FIRST_BANK<APP_END,
         'candidate app geometry/protected bank')
    need(isinstance(inputs,dict) and
         all(k in inputs for k in ('rollback','plain','members','logical')),
         'missing authenticated FM854 wrapper inputs')
    parent=inputs['rollback']
    old=inputs['plain']
    members=inputs['members']
    logical=inputs['logical']
    code=app.replace(PLACEHOLDER,VERSION.encode())
    need(len(code)==APP_BYTES and code.count(VERSION.encode())==2 and
         PLACEHOLDER not in code,'FM857 marker rewrite')
    plain=bytearray(old)
    plain[APP:APP+APP_BYTES]=code
    codec.set_jlfs_crc(plain,0x4020,plain[APP:APP_END])
    codec.set_jlfs_crc(plain,0x4000,plain[0x4020:AREA_END])
    newplain=bytes(plain)
    permitted=set(range(0x4000,0x4004))|set(range(0x4020,0x4024))
    permitted.update(range(APP,APP+APP_BYTES))
    changed=[i for i,(a,b) in enumerate(zip(old,newplain)) if a!=b]
    need(len(changed)>100000 and all(i in permitted for i in changed),
         'decrypted rollback bytes changed outside application/JLFS CRCs')
    need(newplain[:0x4000]==old[:0x4000] and
         newplain[APP+APP_BYTES:]==old[APP+APP_BYTES:] and
         newplain[FIRST_BANK:]==old[FIRST_BANK:] and
         all(newplain[0x4000+32*i:0x4020+32*i]==
             old[0x4000+32*i:0x4020+32*i] for i in range(2,7)),
         'factory drums, DX7, ROM bank, OEM VM or journal bytes changed')
    encoded=codec.encrypt_flash(newplain)
    fwsc=codec.rewrap(parent,logical,encoded,VERSION)
    need(len(fwsc)==len(parent)==699956 and sha(fwsc)!=sha(parent),
         'new outer FWSC size/identity/changes')
    outlogical,outmembers=codec.parse(fwsc,VERSION)
    need(len(outlogical)==len(logical) and len(outmembers)==len(members)==8 and
         outmembers[0]['raw']==encoded and outmembers[0]['length']==FLASH_LEN,
         'FWSC/UFW wrap roundtrip')
    for i in range(1,8):
        need(outmembers[i]['raw']==members[i]['raw'] and
             {k:v for k,v in outmembers[i].items() if k!='raw'}==
             {k:v for k,v in members[i].items() if k!='raw'},
             'protected seven UFW members changed: '+members[i]['name'])
    separate=audit.decode_sfc(encoded)
    need(separate==newplain[0x4000:FLASH_LEN],
         'B294 independent SFC decode mismatch')
    decodedrows,decodedapp=audit.decode_jlfs(separate)
    need(decodedapp[:APP_BYTES]==code and
         decodedapp[APP_BYTES:]==old[APP+APP_BYTES:APP_END] and
         decodedapp.count(VERSION.encode())==2,
         'independent JLFS app code and suffix')
    need(separate[FIRST_BANK-0x4000:]==old[FIRST_BANK:],
         'factory bank and downstream protected sectors changed')
    need(codec.crc(decodedapp)==decodedrows[1]['crc16'],
         'FM857 inner app CRC')
    report={
       'status':'PASS B304 FM857 FAST DRUM REVIEW-ONLY FWSC CREATED - NOT APPROVED',
       'guards_pass':True,'candidate_version':VERSION,
       'candidate_fwsc_sha256':sha(fwsc),
       'candidate_fwsc_bytes':len(fwsc),
       'original_b301_app_sha256':APP_SHA,
       'original_b301_app_bytes':APP_BYTES,
       'relabelled_native_sha256':sha(code),
       'review_input_b301_zip_sha256':B301_SHA,
       'review_input_b303_zip_sha256':B303_SHA,
       'fm854_exact_rollback_sha256':sha(parent),
       'original_app_slot_bytes':APP_SLOT,
       'original_app_suffix_preserved_bytes':APP_SLOT-APP_BYTES,
       'protected_bank_gap_bytes':FIRST_BANK-APP-APP_BYTES,
       'decrypted_flash_changed_positions':len(changed),
       'decrypted_flash_changed_regions_only_app_and_crc':True,
       'seven_nonflash_ufw_members_byte_identical':True,
       'preflash_and_all_original_banks_byte_identical':True,
       'original_app_suffix_byte_identical':True,
       'protected_jlfs_descriptors_byte_identical':True,
       'inner_jlfs_crc_independently_verified':True,
       'outer_ufw_sfc_roundtrip_verified':True,
       'manufacturer_VM_overlaps_experimental_journal':True,
       'current_device_sample_banks_verified':False,
       'onboard_project_save_readback_verified':False,
       'companion_fm857_supported_verified':False,
       'actual_cpu0_cpu1_speedup_measured':False,
       'actual_filter_CPU_cost_fixed':False,
       'hardware_crackle_fixed':False,
       'device_access':False,'firmware_generated':True,
       'flash_approved':False,'hardware_trial_approved':False
    }
    return fwsc,report

def main()->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--preflight-only',action='store_true')
    args=p.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B304_FM857_FWSC_',dir=BUILD))
    receipt={'status':'STOP B304: not started','guards_pass':False,
             'firmware_generated':False,'flash_approved':False,
             'device_access':False}
    artifact=None
    try:
        app=evidence()
        inputs=b295.exact_inputs()  # revalidate B294 original FM854 rollback
        need(sha(inputs['rollback'])==audit.ROLLBACK_SHA,
             'FM854 rollback identity')
        if args.preflight_only:
            receipt={
                'status':'PASS B304 FM857 exact source/wrapper PREFLIGHT ONLY',
                'guards_pass':True,'firmware_generated':False,
                'flash_approved':False,'device_access':False,
                'b301_native_sha256':APP_SHA,
                'b303_emulator_source_sha256':B303_SHA,
                'fm854_rollback_sha256':audit.ROLLBACK_SHA}
        else:
            artifact,receipt=package(app,inputs)
    except (Exception,SystemExit) as e:
        receipt['status']='STOP B304: '+type(e).__name__+': '+str(e)
        receipt['guards_pass']=False
        receipt['firmware_generated']=False
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    (out/'README_DO_NOT_FLASH.txt').write_text(
      'B304 FM857 experimental fast-drum firmware / NOT AUTHORIZED TO FLASH.\n'
      'This package is an offline review candidate, NOT a hardware approval.\n'
      'Keep owner backups. FM854 baseline protected sound banks are retained,\n'
      'but these are NOT verified byte-identical with the current FM856 device.\n'
      'Manufacturer VM intersects experimental journal in fixed flash layout.\n'
      'Do not mistake native/emulator parity for hardware CPU cycle savings,\n'
      'clean manual drum pads or the measured 300us filter performance issue.\n'
      'Independent B305 outer UFW/JLFS byte audit, Companion identity and\n'
      'complete-project tests, exact FWSC SHA and owner approval are required.\n')
    if artifact is not None and receipt.get('guards_pass'):
        (out/FWSC_NAME).write_bytes(artifact)
        (out/ROLLBACK_NAME).write_bytes(inputs['rollback'])
    dest=out/OUTPUT
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for f in sorted(out.iterdir()):
            if f.is_file() and f!=dest:z.write(f,f.name)
    with zipfile.ZipFile(dest) as z:
        need(z.testzip() is None,'output review ZIP CRC')
    print(receipt['status'])
    print('UPLOAD:',dest)
    print('NO DEVICE ACCESS / FWSC CANDIDATE NOT APPROVED / DO NOT FLASH')
    return 0 if receipt.get('guards_pass') else 1

if __name__=='__main__':
    raise SystemExit(main())
