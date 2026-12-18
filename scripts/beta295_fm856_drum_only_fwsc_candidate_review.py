#!/usr/bin/env python3
"""B295: exact FM854 wrapper + exact B290 native app -> FM856 REVIEW CANDIDATE.

Offline build ONLY. Re-decodes candidate independently, checks every protected
FWSC/UFW/JLFS byte boundary, and writes an explicitly UNAPPROVED firmware into
a review ZIP. No hardware access, upload, firmware installer or automatic flash.
The installed FM855 project/sounds are not read or proved preserved.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import struct
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import stageaz_fwsc as codec
import beta294_fm854_fwsc_wrapper_native_dryrun as audit

BUILD=ROOT/'hardware/ac791n/build'
AUDIT_NAME='B294_FM854_FWSC_WRAPPER_NATIVE_DRYRUN_REVIEW_ONLY.zip'
AUDIT_SHA='c5022d83a20beb7ee03c886c3bdee3464af7d11e1d0897faab5444df706bbf3c'
PARENT_SHA=audit.ROLLBACK_SHA
NATIVE_SHA=audit.APP_SHA
VERSION='FM-1_856'
PLACEHOLDER=b'FM-1_994'
CANDIDATE_NAME='FM856_B295_DRUM_ONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
ROLLBACK_NAME='FM854_EXACT_ROLLBACK_DO_NOT_FLASH.fwsc'
OUTPUT_NAME='B295_FM856_DRUM_ONLY_FWSC_CANDIDATE_REVIEW_ONLY.zip'
APP_PHYSICAL=0x4120
APP_SIZE=0x8dfbc
APP_END=APP_PHYSICAL+APP_SIZE
AREA_END=0x4000+0x8e25b
BANK_START=0x5a000
FLASH_LEN=0x93000

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(ok:bool,message:str):
    if not ok:raise ValueError('STOP B295: '+message)

def locate_audit():
    return audit.open_located(AUDIT_NAME,AUDIT_SHA,('B294_FWSC_DRYRUN_*',))

def exact_inputs():
    with audit.safe_zip(locate_audit()) as z:
        receipt=json.loads(z.read('receipt.json'))
    need(receipt.get('guards_pass') is True and
         receipt.get('candidate_FWSC_constructed') is False and
         receipt.get('flash_approved') is False and
         receipt.get('new_native_prefix_sha256')==NATIVE_SHA and
         receipt.get('rollback_sha256')==PARENT_SHA and
         receipt.get('rollback_version')=='FM-1_854' and
         receipt.get('original_app_slot_bytes')==APP_SIZE and
         receipt.get('new_native_prefix_bytes')==185148 and
         receipt.get('manufacturer_VM_start')==0x93000 and
         receipt.get('experimental_journal_overlaps_manufacturer_VM') is True,
         'owner B294 package structure / VM warning is not accepted')
    native=audit.verify_app() # exact B290 SHA and native receipt
    rollback=audit.open_located(audit.ROLLBACK_NAME,PARENT_SHA).read_bytes()
    need(len(rollback)==699956 and sha(rollback)==PARENT_SHA,
         'exact authenticated FM854 rollback bytes')
    logical,members=codec.parse(rollback,'FM-1_854')
    need(len(members)==8 and members[0]['name']=='flash.bin' and
         members[0]['length']==FLASH_LEN,'FWSC wrapper ownership drift')
    plain=codec.decrypt_flash(members[0]['raw'])
    need(codec.encrypt_flash(plain)==members[0]['raw'],
         'original SFC lossless decrypt/encrypt')
    rows={codec.jlfs(plain,0x4000+i*32)['name']:
          codec.jlfs(plain,0x4000+i*32) for i in range(7)}
    need([codec.jlfs(plain,0x4000+i*32)['name'] for i in range(7)]==
         ['app_area_head','app.bin','cfg_tool.bin','VM','PRCT','BTIF','USR'],
         'JLFS directory sequence changed')
    need(rows['app.bin']['offset']==0x120 and
         rows['app.bin']['length']==APP_SIZE and
         rows['app_area_head']['length']==0x8e25b and
         rows['VM']['offset']==FLASH_LEN and rows['VM']['length']==0x56000,
         'original JLFS app/VM geometry')
    need(codec.crc(plain[APP_PHYSICAL:APP_END])==
         rows['app.bin']['data_crc'] and
         codec.crc(plain[0x4020:AREA_END])==
         rows['app_area_head']['data_crc'],
         'original app and app_area CRC')
    need(plain[APP_PHYSICAL:APP_PHYSICAL+4]==native[:4] and
         native.count(PLACEHOLDER)==2 and
         len(native)==185148 and
         APP_PHYSICAL+len(native)<BANK_START<APP_END,
         'new program entry, identity markers or protected bank bound')
    return {'native':native,'rollback':rollback,'logical':logical,
            'members':members,'plain':plain,'rows':rows}

def relabel(native:bytes)->bytes:
    need(len(native)==185148 and
         native.count(PLACEHOLDER)==2 and
         native.count(VERSION.encode())==0,
         'unexpected B290 app marker count')
    result=native.replace(PLACEHOLDER,VERSION.encode())
    need(len(result)==len(native) and
         result.count(VERSION.encode())==2 and PLACEHOLDER not in result,
         'program firmware identity rewrite refused')
    return result

def make_candidate(inputs:dict)->tuple[bytes,dict]:
    native=inputs['native']
    old=inputs['plain']
    before=inputs['rollback']
    old_members=inputs['members']
    old_logical=inputs['logical']
    original_rows=inputs['rows']
    code=relabel(native)
    plain=bytearray(old)
    plain[APP_PHYSICAL:APP_PHYSICAL+len(code)]=code
    codec.set_jlfs_crc(plain,0x4020,plain[APP_PHYSICAL:APP_END])
    codec.set_jlfs_crc(plain,0x4000,plain[0x4020:AREA_END])
    newplain=bytes(plain)
    # Only 8 JLFS CRC/header bytes and the reviewed 185,148-byte code prefix
    # may differ in the decrypted carried 0x93000 flash member. All samples,
    # ROM banks, config and protected FWSC tails must be byte-identical.
    permitted=set(range(0x4000,0x4004))|set(range(0x4020,0x4024))
    permitted.update(range(APP_PHYSICAL,APP_PHYSICAL+len(code)))
    changes=[i for i,(a,b) in enumerate(zip(old,newplain)) if a!=b]
    need(len(changes)>100000 and all(i in permitted for i in changes),
         'native replacement changed bytes outside app prefix/JLFS CRC')
    need(newplain[APP_PHYSICAL+len(code):]==old[APP_PHYSICAL+len(code):] and
         newplain[BANK_START:]==old[BANK_START:] and
         newplain[:0x4000]==old[:0x4000],
         'original protected A/B/C bank, factory config or preflash changed')
    need(all(newplain[0x4000+32*i:0x4020+32*i]==
             old[0x4000+32*i:0x4020+32*i] for i in range(2,7)),
         'protected JLFS directory row modified')
    enc=codec.encrypt_flash(newplain)
    candidate=codec.rewrap(before,old_logical,enc,VERSION)
    need(len(candidate)==len(before)==699956,'FWSC outer size changed')
    # Independently re-open the generated file with the B294 separate
    # decrypted-SFC/JLFS parser; do not trust only the building codec.
    nextlogical,nextmembers=codec.parse(candidate,VERSION)
    need(len(nextlogical)==len(old_logical) and
         len(nextmembers)==len(old_members)==8,
         'candidate UFW header/entry decoding failed')
    for i in range(1,8):
        need({k:v for k,v in nextmembers[i].items() if k!='raw'}==
             {k:v for k,v in old_members[i].items() if k!='raw'} and
             nextmembers[i]['raw']==old_members[i]['raw'],
             'non-flash UFW member corrupted: '+old_members[i]['name'])
    need(nextmembers[0]['raw']==enc and
         nextmembers[0]['length']==FLASH_LEN,
         'flash member package roundtrip changed')
    separate=audit.decode_sfc(nextmembers[0]['raw'])
    need(separate==newplain[0x4000:FLASH_LEN],
         'independent B294 SFC decoder differs from candidate plaintext')
    decodedrows,decodedapp=audit.decode_jlfs(separate)
    need(decodedapp[:len(code)]==code and
         decodedapp[len(code):]==old[APP_PHYSICAL+len(code):APP_END] and
         decodedapp.count(VERSION.encode())==2 and
         decodedapp.count(PLACEHOLDER)==0,
         'candidate app prefix/suffix/inner product mismatch')
    need(separate[BANK_START-0x4000:]==old[BANK_START:],
         'independent B294 bank/CJ journal protected bytes differ')
    need(all(decodedrows[i]['name']==
             codec.jlfs(newplain,0x4000+i*32)['name'] for i in range(7)),
         'independent JLFS directory mismatch')
    need(codec.crc(decodedapp)==decodedrows[1]['crc16'],
         'independent app CRC')
    need(candidate!=before and sha(candidate)!=PARENT_SHA,
         'new outer candidate did not change')
    report={
        'status':'PASS B295 FM856 REVIEW-ONLY FWSC PACKAGE BUILT & REPARSED - NOT APPROVED',
        'guards_pass':True,'candidate_sha256':sha(candidate),
        'candidate_version':VERSION,'candidate_bytes':len(candidate),
        'exact_fm854_rollback_sha256':PARENT_SHA,
        'raw_b290_native_sha256':sha(native),
        'inner_relabelled_native_sha256':sha(code),
        'native_program_bytes':len(code),
        'original_app_slot_bytes':APP_SIZE,
        'preserved_app_suffix_bytes':APP_SIZE-len(code),
        'native_code_to_first_protected_bank_bytes':BANK_START-APP_PHYSICAL-len(code),
        'original_decrypted_flash_changed_positions':len(changes),
        'allowed_original_regions':['JLFS app-area and app CRC/header bytes',
                  'exact B290 185148-byte app prefix; two FM-1_994 -> FM-1_856 markers'],
        'firmware_is_fm846_source_native_rebuild':True,
        'identical_to_fm854_binary':False,
        'seven_nonflash_ufw_members_byte_identical':True,
        'preflash_byte_identical':True,
        'factory_bank_from_fm854_byte_identical':True,
        'cfg_and_original_app_suffix_byte_identical':True,
        'all_non_app_jlfs_rows_byte_identical':True,
        'new_wrapper_and_inner_jlfs_crc_verified':True,
        'rechecked_with_independent_b294_sfc_jlfs_decoder':True,
        'manufacturer_VM_overlaps_experimental_journal':True,
        'current_device_sample_bank_contents_verified':False,
        'companion_fm856_identity_compatibility_verified':False,
        'onboard_project_backup_verified':False,
        'sound_bank_backup_verified':False,
        'real_hardware_cpu1_timing_proven':False,
        'installed_fm855_idling_reset_fixed':False,
        'automatic_postflash_reactivation_proven':False,
        'no_device_access':True,'device_access':False,
        'firmware_generated':True,
        'flash_approved':False,'hardware_trial_approved':False,
    }
    return candidate,report

def run()->int:
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--preflight-only',action='store_true')
    opt=args.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B295_FM856_REVIEW_',dir=BUILD))
    report={'status':'STOP B295: input not accepted',
            'guards_pass':False,'firmware_generated':False,
            'flash_approved':False,'device_access':False}
    candidate=None
    try:
        inputs=exact_inputs()
        if opt.preflight_only:
            report={'status':'PASS B295 SOURCE/PACKAGE PREFLIGHT ONLY - NO FWSC CREATED',
                 'guards_pass':True,'firmware_generated':False,
                 'flash_approved':False,'device_access':False,
                 'b290_native_sha256':NATIVE_SHA,'b294_sha256':AUDIT_SHA,
                 'rollback_sha256':PARENT_SHA}
        else:
            candidate,report=make_candidate(inputs)
    except Exception as ex:
        report['status']='STOP B295: '+type(ex).__name__+': '+str(ex)
        report['guards_pass']=False
        report['firmware_generated']=False
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    (out/'README_DO_NOT_FLASH.txt').write_text(
        'B295 EXPERIMENTAL FM-1_856 / CPU0 SYNTH + CPU1 DRUM ONLY.\n'
        'REVIEW-ONLY CANDIDATE. DO NOT FLASH THE FWSC INSIDE THIS ZIP.\n'
        'B290 native code is compiled from earlier FM846-source tree and\n'
        'rebased overlays; physical FM855 feature/Companion parity is NOT\n'
        'proved. Current device sound banks and project journal are NOT\n'
        'verified or copied from installed FM855. Manufacturer VM descriptor\n'
        'overlaps the experimental project journal. Preserve all backups,\n'
        'and do not claim a fix for intermittent STOP/idle resets or crackle.\n'
        'Full independent B296 packed-byte audit, real restore compatibility\n'
        'and explicit owner approval of exact FWSC SHA required first.\n')
    dest=out/OUTPUT_NAME
    if candidate is not None and report.get('guards_pass'):
        (out/CANDIDATE_NAME).write_bytes(candidate)
        # Preserve the authenticated rollback as an inert review artifact.
        (out/ROLLBACK_NAME).write_bytes(inputs['rollback'])
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for f in sorted(out.iterdir()):
            if f.is_file() and f!=dest:z.write(f,f.name)
    with zipfile.ZipFile(dest) as z:
        need(z.testzip() is None,'review ZIP integrity')
    print(report['status'])
    print('UPLOAD:',dest)
    print('REVIEW ONLY: DO NOT FLASH; NOT OWNER-APPROVED')
    return 0 if report['guards_pass'] else 1

if __name__=='__main__':raise SystemExit(run())
