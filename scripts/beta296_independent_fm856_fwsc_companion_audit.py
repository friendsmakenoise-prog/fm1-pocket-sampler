#!/usr/bin/env python3
"""B296 independent read-only B295 FM856 firmware + Web Companion audit.

Decodes pinned B295 FWSC using a NEW standalone UFW/JLFS/SFC implementation.
Cross-checks exact B290 app SHA, every modified flash region, rollback,
and FM856/855 Companion node tests. Produces ONLY a review ZIP/receipt/logs.
Never creates or flashes firmware, never opens a device.
"""
from __future__ import annotations
import argparse
import binascii
import hashlib
import json
import shutil
import struct
import subprocess
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
B295='B295_FM856_DRUM_ONLY_FWSC_CANDIDATE_REVIEW_ONLY.zip'
B295_SHA='384cb46efeb810c3d30d0d8dd946d0f8a666e2b9f8a01a5349c3517e76548f71'
NEW_NAME='FM856_B295_DRUM_ONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
NEW_SHA='178024628fdf28d327d434feff31654a76fd7c38181e103614e7b95f9980d4dc'
OLD_NAME='FM854_EXACT_ROLLBACK_DO_NOT_FLASH.fwsc'
OLD_SHA='6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf'
NATIVE_SHA='3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304'
RELABEL_SHA='d95f88bbb5bd6679f4818861a86f6038bb0550c48b80cb2617f39616d8fd92a1'
OUTPUT='B296_FM856_INDEPENDENT_FWSC_COMPANION_AUDIT_REVIEW_ONLY.zip'
APP_ADDR=0x4120
APP_BYTES=185148
APP_SLOT=0x8dfbc
APP_END=APP_ADDR+APP_SLOT
AREA_END=0x4000+0x8e25b
FLASH_BYTES=0x93000
BANK_ADDR=0x5a000
EXPECTED_CHANGES=172738
WEB_TESTS=(
 'web/tests/fm856-candidate-readiness.test.mjs',
 'web/tests/fm855-owner-trial.test.mjs',
 'web/tests/protocol.test.mjs',
 'web/tests/gate-stretch.test.mjs',
)

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def crc(b:bytes)->int:return binascii.crc_hqx(b,0)
def need(ok:bool,why:str):
    if not ok:raise ValueError('STOP B296: '+why)

def located(explicit:Path|None=None)->Path:
    if explicit is not None:
        paths=[explicit]
    else:
        paths=[BUILD/B295,Path.home()/'Downloads'/B295]
        paths.extend(sorted(BUILD.glob('B295_FM856_REVIEW_*/'+B295)))
    for p in dict.fromkeys(paths):
        if (p.is_file() and not p.is_symlink() and
                0<p.stat().st_size<5_000_000 and sha(p.read_bytes())==B295_SHA):
            return p
    raise ValueError('STOP B296: uploaded exact B295 review ZIP missing or SHA changed')

def decode_xor(data:bytes,key:int)->bytes:
    out=bytearray(len(data))
    for i,v in enumerate(data):
        out[i]=v^(key&255)
        key=((key<<1)^(0x1021 if key&0x8000 else 0))&0xffff
    return bytes(out)

def read_fwsc(raw:bytes,version:str)->dict:
    need(len(raw)==699956,'outer FWSC size')
    markers=[raw[48*i+47] for i in range(20)]
    inner=''.join(chr((b-i-1)&255) for i,b in enumerate(markers) if b!=0x7d)
    need(inner==version,'outer product mismatch '+inner)
    logical=b''.join(raw[48*i:48*i+47] for i in range(20))+raw[960:]
    need(len(logical)==699936,'interleaved logical size')
    head=decode_xor(logical[:64],0xffff)
    need(crc(head[2:])==struct.unpack_from('<H',head)[0],'UFW header CRC')
    total,count=struct.unpack_from('<IH',head,4)
    need(total==len(logical) and count==8 and head[16:22]==b'AC791N',
         'UFW target/count/length')
    table=logical[64:64+count*80]
    need(crc(table)==struct.unpack_from('<H',head,2)[0],'UFW table CRC')
    members={}
    locations=[]
    for i in range(count):
        row=decode_xor(table[i*80:(i+1)*80],0xffff)
        kind,idx,expected,reserved,offset,length,claimed=struct.unpack_from('<HHHHIII',row)
        name=row[64:80].split(b'\0')[0].decode('ascii','strict')
        need(idx==i and name and name not in members and
             offset>=64+count*80 and offset+length<=len(logical),
             'UFW row identity/size '+str(i))
        need(all(offset+length<=a or b<=offset for a,b in locations),
             'UFW overlapping payload '+name)
        locations.append((offset,offset+length))
        data=logical[offset:offset+length]
        if name in ('flash.bin','ota.bin','tail.bin'):
            need(crc(data)==expected,'UFW member CRC '+name)
        members[name]={'data':data,'offset':offset,'size':length,'kind':kind,
                       'expected_crc16':expected,'sha256':sha(data)}
    expected_names=['flash.bin','info.log','USR','isd_config.ini','ota.bin',
                    'script.ver','blimit.bin','tail.bin']
    need(list(members)==expected_names,'UFW exact member names/order')
    need(members['flash.bin']['size']==FLASH_BYTES and
         members['flash.bin']['offset']==0x400,'UFW flash size/location')
    return {'version':version,'logical':logical,'members':members}

def read_sfc(flash:bytes)->bytes:
    need(len(flash)==FLASH_BYTES,'SFC flash size')
    out=bytearray(flash)
    for at in range(0x4000,FLASH_BYTES,32):
        out[at:at+32]=decode_xor(flash[at:at+32],
                                 0x980f^((at-0x4000)>>2))
    return bytes(out)

def jlfs(plain:bytes)->dict:
    rows={}
    for i in range(7):
        row=plain[0x4000+32*i:0x4020+32*i]
        need(len(row)==32 and crc(row[2:])==struct.unpack_from('<H',row)[0],
             'JLFS row header CRC '+str(i))
        data_crc,offset,length=struct.unpack_from('<HII',row,2)
        name=row[16:32].split(b'\0')[0].decode('ascii','strict')
        need(name not in rows,'JLFS duplicate name')
        rows[name]={'offset':offset,'length':length,
                    'data_crc':data_crc,'row':row}
    need(list(rows)==['app_area_head','app.bin','cfg_tool.bin',
                       'VM','PRCT','BTIF','USR'],
         'JLFS exact seven descriptors')
    need(rows['app.bin']['offset']==0x120 and
         rows['app.bin']['length']==APP_SLOT and
         rows['app_area_head']['length']==0x8e25b and
         rows['VM']['offset']==0x93000 and
         rows['VM']['length']==0x56000,
         'JLFS app, VM geometry')
    need(crc(plain[APP_ADDR:APP_END])==rows['app.bin']['data_crc'],
         'JLFS app payload CRC')
    need(crc(plain[0x4020:AREA_END])==rows['app_area_head']['data_crc'],
         'JLFS app-area CRC')
    cfg=rows['cfg_tool.bin']
    need(crc(plain[0x4000+cfg['offset']:
                   0x4000+cfg['offset']+cfg['length']])==cfg['data_crc'],
         'JLFS config CRC')
    return rows

def audit_bytes(package:Path)->dict:
    need(package.is_file() and sha(package.read_bytes())==B295_SHA,
         'B295 outer ZIP SHA drift')
    with zipfile.ZipFile(package) as z:
        names=z.namelist()
        need(z.testzip() is None and
             len(names)==len(set(names)) and
             set(names)=={NEW_NAME,OLD_NAME,'receipt.json','README_DO_NOT_FLASH.txt'},
             'B295 archive CRC/allowlist')
        need(all(not n.startswith('/') and '..' not in n.split('/') for n in names),
             'unsafe ZIP path')
        receipt=json.loads(z.read('receipt.json'))
        new=z.read(NEW_NAME);old=z.read(OLD_NAME)
        need(receipt.get('guards_pass') is True and
             receipt.get('flash_approved') is False and
             receipt.get('hardware_trial_approved') is False and
             receipt.get('candidate_sha256')==NEW_SHA and
             receipt.get('exact_fm854_rollback_sha256')==OLD_SHA and
             receipt.get('native_program_bytes')==APP_BYTES and
             receipt.get('inner_relabelled_native_sha256')==RELABEL_SHA and
             receipt.get('firmware_generated') is True,
             'B295 receipt not the pinned unapproved candidate')
        need(sha(new)==NEW_SHA and sha(old)==OLD_SHA,'FWSC content SHA')
        need(b'DO NOT FLASH' in z.read('README_DO_NOT_FLASH.txt'),
             'candidate safety warning missing')
    original=read_fwsc(old,'FM-1_854')
    candidate=read_fwsc(new,'FM-1_856')
    for name in original['members']:
        if name!='flash.bin':
            need(original['members'][name]['data']==
                 candidate['members'][name]['data'],
                 'nonflash UFW member changed '+name)
    need(original['logical'][144:0x400]==candidate['logical'][144:0x400] and
         original['logical'][0x93400:]==candidate['logical'][0x93400:],
         'protected UFW table region/outer tail drift')
    oldraw=original['members']['flash.bin']['data']
    newraw=candidate['members']['flash.bin']['data']
    a,b=read_sfc(oldraw),read_sfc(newraw)
    rowsA,rowsB=jlfs(a),jlfs(b)
    need(a[:0x4000]==b[:0x4000],'boot/preflash changed')
    need(all(rowsA[name]['row']==rowsB[name]['row']
             for name in ('cfg_tool.bin','VM','PRCT','BTIF','USR')),
         'protected JLFS metadata changed')
    need(a[APP_ADDR+APP_BYTES:APP_END]==b[APP_ADDR+APP_BYTES:APP_END],
         'original app suffix changed')
    need(a[BANK_ADDR:]==b[BANK_ADDR:],
         'factory bank and all downstream flash changed')
    need(b[APP_ADDR:APP_ADDR+4]==bytes.fromhex('04818000'),
         'native boot header changed')
    modified=b[APP_ADDR:APP_ADDR+APP_BYTES]
    need(sha(modified)==RELABEL_SHA and
         modified.count(b'FM-1_856')==2 and
         modified.count(b'FM-1_994')==0,
         'relabelled native code SHA and two exact identity markers')
    native=modified.replace(b'FM-1_856',b'FM-1_994')
    need(len(native)==APP_BYTES and sha(native)==NATIVE_SHA and
         native.count(b'FM-1_994')==2,
         'independent FM856 -> B290 source image SHA mismatch')
    changes=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
    need(len(changes)==EXPECTED_CHANGES,
         'decrypted flash changed-byte count drift')
    need(all(0x4000<=i<0x4004 or 0x4020<=i<0x4024 or
             APP_ADDR<=i<APP_ADDR+APP_BYTES for i in changes),
         'disallowed original flash modification')
    need(BANK_ADDR-APP_ADDR-APP_BYTES==166820 and
         APP_SLOT-APP_BYTES==396416 and
         rowsB['VM']['offset']<=0xa0000<0xa4000<
         rowsB['VM']['offset']+rowsB['VM']['length'],
         'protected bank gap or OEM VM/journal overlap')
    return {
       'result':'PASS B296 INDEPENDENT FM856 FWSC PACKAGE BYTE AUDIT',
       'uploaded_zip_sha256':B295_SHA,
       'candidate_fwsc_sha256':sha(new),
       'rollback_fm854_sha256':sha(old),
       'relabelled_native_sha256':sha(modified),
       'original_b290_native_sha256':sha(native),
       'candidate_fwsc_bytes':len(new),
       'AC791N_UFW_CRC_and_outer_identity':True,
       'JLFS_app_area_cfg_CRC':True,
       'seven_nonflash_UFW_members_byte_identical':True,
       'protected_JLFS_rows_preserved':True,
       'protected_boot_and_factory_bank_byte_identical':True,
       'original_app_suffix_byte_identical':True,
       'flash_changed_positions':len(changes),
       'flash_changed_positions_only_expected':True,
       'app_slot_free_bytes':APP_SLOT-APP_BYTES,
       'bank_gap_bytes':BANK_ADDR-APP_ADDR-APP_BYTES,
       'manufacturer_VM_overlaps_experimental_project_journal':True,
       'live_device_storage_read_back':False,
       'hardware_1ms_5ms_audio_deadlines_proven':False,
       'idle_reset_fixed':False,'device_access':False,
       'flash_approved':False,
    }

def negative_controls(package:Path)->dict:
    with zipfile.ZipFile(package) as z:raw=z.read(NEW_NAME)
    rejected=[]
    for label,offset in [('outer_identity',47),('UFW_header',0),
                          ('flash_payload',0x500)]:
        corrupt=bytearray(raw);corrupt[offset]^=0x01
        try:read_fwsc(bytes(corrupt),'FM-1_856')
        except (ValueError,UnicodeError):
            rejected.append(label)
    need(len(rejected)==3,'mutation control accepted corrupted firmware')
    return {'negative_mutations_rejected':rejected}

def companion_tests(out:Path)->dict:
    node=shutil.which('node')
    need(bool(node),'Node.js unavailable for Web Companion host tests')
    cmd=[node,'--test',*WEB_TESTS]
    proc=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=180)
    (out/'companion_node_tests.log').write_text(proc.stdout+'\n'+proc.stderr)
    need(proc.returncode==0,'Web Companion FM856/FM855 protocol regression failed; see log')
    return {'companion_host_test_command':' '.join(cmd),
            'companion_host_test_returncode':proc.returncode,
            'companion_host_log_sha256':sha((proc.stdout+'\n'+proc.stderr).encode()),
            'companion_host_tests_passed':True,
            'physical_companion_restore_proven':False}

def run()->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--package',type=Path,default=None,
                   help='explicit B295 ZIP path; exact SHA mandatory')
    p.add_argument('--package-only',action='store_true',
                   help='independent binary audit without Node.js host checks')
    args=p.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B296_FM856_AUDIT_',dir=BUILD))
    result={'status':'STOP B296: not run','guards_pass':False,
            'flash_approved':False,'device_access':False,
            'firmware_generated':False}
    try:
        package=located(args.package)
        checks=audit_bytes(package)
        checks.update(negative_controls(package))
        checks.update(companion_tests(out) if not args.package_only else
                      {'companion_host_tests_passed':False,
                       'companion_host_tests_skipped':True})
        result.update(checks)
        result['status']=('PASS B296 INDEPENDENT FM856 FWSC'
                          +(' PACKAGE-ONLY' if args.package_only else
                            ' AND COMPANION HOST')
                          +' REVIEW - NO FLASH')
        result['guards_pass']=True
    except Exception as exc:
        result['status']='STOP B296: '+type(exc).__name__+': '+str(exc)
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    (out/'READ_ONLY.txt').write_text(
       'B296 independently decodes and audits the pinned B295 candidate.\n'
       'NO firmware files are created or copied by B296. DO NOT FLASH.\n'
       'Offline binary integrity and Node.js unit tests cannot verify current\n'
       'hardware sounds/projects, physical CPU1 audio timing, post-SAVE PLAY,\n'
       'idle/wake reset or Companion Web MIDI restore. Owner approval of one\n'
       'exact candidate firmware SHA and complete user backups is pending.\n')
    dest=out/OUTPUT
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.is_file() and f!=dest:z.write(f,f.name)
    with zipfile.ZipFile(dest) as z:need(z.testzip() is None,'B296 output ZIP CRC')
    print(result['status'])
    print('UPLOAD:',dest)
    print('REVIEW ONLY / NO FWSC GENERATED / DO NOT FLASH')
    return 0 if result['guards_pass'] else 1

if __name__=='__main__':
    raise SystemExit(run())
