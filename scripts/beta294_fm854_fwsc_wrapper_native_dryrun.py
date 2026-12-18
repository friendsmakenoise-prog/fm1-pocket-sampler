#!/usr/bin/env python3
"""B294: independently decode exact FM854 rollback FWSC and compare B290 native app.

Read-only native-wrapper geometry and protected-flash inventory, NOT firmware
packaging. No modified .fwsc/.bin output, no device access or identity change.
"""
from __future__ import annotations
import binascii
import hashlib
import json
import struct
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
B293_NAME='B293_FM855_DRUM_ONLY_HARDWARE_TRIAL_PREFLIGHT_REVIEW_ONLY.zip'
B293_SHA='242f2fd78d0af540d6e08354efa36b6596ab9e749c1696f47b3f9edc6681d100'
B290_NAME='B290_DRUM_ONLY_FM855_DIAGNOSTIC_OVERLAY_NATIVE_REVIEW_ONLY.zip'
B290_SHA='e2760aec34fdd1fc9947de5a55a75884bbf06c0f28b6238393e0735569d534fd'
APP_SHA='3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304'
ROLLBACK_NAME='FM854_Beta272_RESONANT_FAST.fwsc'
ROLLBACK_SHA='6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf'
OUTPUT='B294_FM854_FWSC_WRAPPER_NATIVE_DRYRUN_REVIEW_ONLY.zip'
FLASH_START=0x4000
FLASH_END=0x93000
APP_START=0x120
APP_SLOT=0x8dfbc
AREA_LENGTH=0x8e25b
SFC_KEY=0x980f
EXPECTED_VERSION='FM-1_854'
KNOWN_ABC_OFFSETS=(0x45007,0x57c07,0x6a807) # historical, not proven for FM854
SAMPLE_BYTES=76800

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def crc(b:bytes)->int:return binascii.crc_hqx(b,0)
def need(ok:bool,msg:str):
    if not ok:raise ValueError('STOP B294: '+msg)

def lfsr(data:bytes,seed:int)->bytes:
    out=bytearray(len(data))
    for i,v in enumerate(data):
        out[i]=v^(seed&255)
        seed=((seed<<1)^(0x1021 if seed&0x8000 else 0))&0xffff
    return bytes(out)

def open_located(name:str,expected:str,folders:tuple[str,...]=())->Path:
    paths=[BUILD/name,ROOT/'scripts/b276'/name,Path.home()/'Downloads'/name]
    for pattern in folders:paths+=sorted(BUILD.glob(pattern+'/'+name))
    for p in dict.fromkeys(paths):
        if (p.is_file() and not p.is_symlink()
                and 0<p.stat().st_size<25_000_000 and sha(p.read_bytes())==expected):
            return p
    raise ValueError('STOP B294: exact hash-pinned input missing '+name)

def safe_zip(path:Path)->zipfile.ZipFile:
    z=zipfile.ZipFile(path)
    names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names)) and
         not any(n.startswith('/') or '..' in n.split('/') for n in names),
         'ZIP duplicate member, unsafe name or CRC '+path.name)
    return z

def verify_preflight()->dict:
    path=open_located(B293_NAME,B293_SHA,('B293_HARDWARE_PREFLIGHT_*',))
    with safe_zip(path) as z:
        r=json.loads(z.read('receipt.json'))
    need(r.get('guards_pass') is True and
         r.get('firmware_generated') is False and
         r.get('hardware_trial_approved') is False and
         r.get('known_good_rollback_present_on_mac') is True and
         r.get('prerequisites_verified_sha256',{}).get('rollback')==ROLLBACK_SHA and
         r.get('image',{}).get('integrated_app_sha256')==APP_SHA,
         'B293 receipt cannot authorize exact audit')
    return r

def verify_app()->bytes:
    p=open_located(B290_NAME,B290_SHA,('B290_DRUM_NATIVE_REBASE_*',))
    with safe_zip(p) as z:
        r=json.loads(z.read('receipt.json'))
        b=z.read('B290_REBASED_APP_BINARY_REVIEW_ONLY_DO_NOT_FLASH.bin')
    need(r.get('guards_pass') is True and
         r.get('firmware_generated') is False and
         len(b)==185148 and sha(b)==APP_SHA and
         r.get('rebased_app_sha256')==APP_SHA and
         b.count(b'FM-1_994')==2,
         'native B290 input or placeholder identity mismatch')
    return b

def identify(raw:bytes)->tuple[str,bytes]:
    need(691000<=len(raw)<=1_000_000 and len(raw)>=960,'outer FWSC size')
    marks=[raw[47+i*48] for i in range(20)]
    version=''.join(chr((b-i-1)&255) for i,b in enumerate(marks) if b!=0x7d)
    need(version==EXPECTED_VERSION,'rollback outer identity is '+repr(version))
    logical=b''.join(raw[i*48:i*48+47] for i in range(20))+raw[960:]
    need(len(logical)==len(raw)-20,'outer interleaving length')
    return version,logical

def unwrap_ufw(raw:bytes)->tuple[str,dict,bytes]:
    version,logical=identify(raw)
    header=lfsr(logical[:64],0xffff)
    need(len(header)==64 and crc(header[2:])==struct.unpack_from('<H',header,0)[0],
         'UFW header CRC')
    count=struct.unpack_from('<H',header,8)[0]
    need(count==8 and header[16:22]==b'AC791N','UFW AC791N chip or 8 entries')
    table=logical[64:64+count*80]
    need(crc(table)==struct.unpack_from('<H',header,2)[0],
         'UFW entry table CRC')
    entries={}
    spans=[]
    for i in range(count):
        row=lfsr(table[i*80:(i+1)*80],0xffff)
        typ,idx,checksum,reserved,at,length,claimed=struct.unpack_from('<HHHHIII',row)
        name=row[64:80].split(b'\0',1)[0].decode('ascii','strict')
        need(idx==i and name and name not in entries and
             at>=64+80*count and at+length<=len(logical),
             'UFW entry identity/bounds '+str(i))
        need(all(at+length<=a or b<=at for a,b in spans),
             'overlapping UFW entries')
        spans.append((at,at+length))
        payload=logical[at:at+length]
        if name in ('flash.bin','ota.bin','tail.bin'):
            need(crc(payload)==checksum,'UFW data CRC '+name)
        entries[name]={'type':typ,'offset':at,'bytes':length,
                       'sha256':sha(payload),'data':payload}
    need(len(entries)==8 and 'flash.bin' in entries and
         entries['flash.bin']['bytes']==FLASH_END,
         'UFW expected eight members / flash extent')
    return version,entries,logical

def decode_sfc(flash:bytes)->bytes:
    need(len(flash)==FLASH_END,'SFC encrypted flash extent')
    region=bytearray()
    data=flash[FLASH_START:FLASH_END]
    need(len(data)%32==0,'SFC block alignment')
    for off in range(0,len(data),32):
        region.extend(lfsr(data[off:off+32],SFC_KEY^(off>>2)))
    return bytes(region)

def decode_jlfs(region:bytes)->tuple[list[dict],bytes]:
    directory=[]
    for i in range(7):
        raw=region[32*i:32*(i+1)]
        need(len(raw)==32 and crc(raw[2:])==struct.unpack_from('<H',raw,0)[0],
             'JLFS directory header CRC '+str(i))
        checksum,offset,length,flags,reserved,idx,name=struct.unpack_from('<HIIBBH16s',raw,2)
        directory.append(dict(name=name.split(b'\0',1)[0].decode('ascii','strict'),
                              crc16=checksum,offset=offset,length=length))
    need([e['name'] for e in directory]==[
         'app_area_head','app.bin','cfg_tool.bin','VM','PRCT','BTIF','USR'],
         'JLFS entries/order/owner geometry')
    app=directory[1];top=directory[0]
    need(app['offset']==APP_START and app['length']==APP_SLOT and
         top['length']==AREA_LENGTH,'app_area / app.bin ownership drift')
    need(APP_START+APP_SLOT<=len(region),'app slot outside flash.bin')
    payload=region[APP_START:APP_START+APP_SLOT]
    need(crc(payload)==app['crc16'] and
         crc(region[32:AREA_LENGTH])==top['crc16'],
         'JLFS app/area content CRC')
    cfg=directory[2]
    need(cfg['offset']+cfg['length']<=len(region) and
         crc(region[cfg['offset']:cfg['offset']+cfg['length']])==cfg['crc16'],
         'JLFS config content CRC')
    vm=directory[3]
    need(vm['offset']==0x93000 and vm['length']==0x56000,
         'manufacturer VM descriptor changed')
    return directory,payload

def inventory()->dict:
    verify_preflight()
    candidate=verify_app()
    baseline=open_located(ROLLBACK_NAME,ROLLBACK_SHA)
    raw=baseline.read_bytes()
    version,entries,logical=unwrap_ufw(raw)
    region=decode_sfc(entries['flash.bin']['data'])
    directory,original=decode_jlfs(region)
    need(len(candidate)<APP_SLOT and
         APP_START+len(candidate)<APP_START+APP_SLOT,
         'new native app will not fit fixed JLFS app slot')
    need(original[:4]==bytes.fromhex('04818000'),'FM854 original native app boot header')
    # Analyse only: do not emit an FWSC or write patched code to disk.
    changed_positions=sum(x!=y for x,y in zip(original,candidate))
    need(changed_positions>0,'no native executable difference to audit')
    legacy_earliest=min(KNOWN_ABC_OFFSETS)
    need(len(candidate)<legacy_earliest,'B290 prefix would reach historic ROM bank')
    old_suffix=original[len(candidate):]
    vm=directory[3]
    journal=(0xa0000,0xa4000)
    vm_span=(vm['offset'],vm['offset']+vm['length'])
    journal_overlaps_vm=(vm_span[0]<journal[1] and journal[0]<vm_span[1])
    # This identifies a REVIEW HOLD, not approval or proof of hardware ownership.
    return {
        'status':'PASS B294 EXACT FM854 PACKAGE STRUCTURE / DRYRUN GEOMETRY - REVIEW ONLY',
        'guards_pass':True,
        'rollback_sha256':sha(raw),'rollback_version':version,
        'rollback_bytes':len(raw),'ufw_logical_bytes':len(logical),
        'ufw_members':[{k:v for k,v in e.items() if k!='data'}|{'name':name}
                       for name,e in entries.items()],
        'sfc_start':FLASH_START,'sfc_end_exclusive':FLASH_END,
        'jlfs_directory':directory,
        'original_app_slot_bytes':len(original),
        'original_app_slot_sha256':sha(original),
        'new_native_prefix_bytes':len(candidate),
        'new_native_prefix_sha256':sha(candidate),
        'program_prefix_versus_rollback_changed_bytes':changed_positions,
        'untouched_suffix_bytes_if_future_prefix_replacement':len(old_suffix),
        'untouched_suffix_sha256':sha(old_suffix),
        'historical_ABC_offsets_not_FM854_authenticated':list(KNOWN_ABC_OFFSETS),
        'legacy_ABC_first_offset':legacy_earliest,
        'legacy_ABC_gap_after_native_prefix':legacy_earliest-len(candidate),
        'manufacturer_VM_start':vm_span[0],
        'manufacturer_VM_end_exclusive':vm_span[1],
        'experimental_journal_range':[journal[0],journal[1]],
        'experimental_journal_overlaps_manufacturer_VM':journal_overlaps_vm,
        'source_identity_placeholder':'FM-1_994',
        'candidate_identity_selected':False,
        'candidate_FWSC_constructed':False,
        'candidate_FWSC_crc_rebuilt':False,
        'existing_samples_preserved_on_hardware_proven':False,
        'known_good_rollback_read_only':True,
        'raw_flash_storage_ownership_proven':False,
        'on_device_NOR_readback_verified':False,
        'project_backup_verified':False,
        'new_compatible_firmware_approved':False,
        'flash_approved':False,'firmware_generated':False,'device_access':False,
    }

def run()->int:
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B294_FWSC_DRYRUN_',dir=BUILD))
    result={'status':'STOP B294: not executed','guards_pass':False,
            'flash_approved':False,'firmware_generated':False,'device_access':False}
    try:result=inventory()
    except Exception as e:
        result['status']='STOP B294: '+type(e).__name__+': '+str(e)
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    (out/'READ_ONLY_GATE.txt').write_text(
      'B294 explicitly does not emit a firmware package or patch app bytes.\n'
      'FM854 baseline source, protected NOR/JLFS geometry, true earliest A/B/C\n'
      'sample offsets, manufacturer VM/journal ownership and installed content\n'
      'must be independently settled before a candidate builder is enabled.\n'
      'No install / no flash. Preserve Companion projects and sounds.\n')
    dest=out/OUTPUT
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if p!=dest:z.write(p,p.name)
    with zipfile.ZipFile(dest) as z:need(z.testzip() is None,'output ZIP CRC')
    print(result['status'])
    print('UPLOAD:',dest)
    print('NO FWSC GENERATED / NO DEVICE ACCESS / DO NOT FLASH')
    return 0 if result['guards_pass'] else 1

if __name__=='__main__':
    raise SystemExit(run())
