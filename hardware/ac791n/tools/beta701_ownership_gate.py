#!/usr/bin/env python3
"""B-Boy Beta 7.0.1: strictly offline FM-1 VM ownership and stock-restore gate.

Neither USB/MIDI nor any flash write/erase device operation is implemented.
Purpose: separate observed erased flash from actual manufacturer VM ownership,
prove exactly which bytes the FWSC archive does / does not contain, and
exhibit the all-FF retention ambiguity without touching hardware.
"""
from __future__ import annotations
import argparse
import binascii
import hashlib
import os
from pathlib import Path
import re
import struct
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
BUILD=ROOT/'hardware/ac791n/build'
STOCK=ROOT/'hardware/ac791n/reference/FM-1.fwsc'
STOCK_SHA='db1642b2b6fa5c2cccb11ffd13878068bb28601678d3644049f99dc40e7edb8a'
B698_SHA='0a9735e7b3fccfba7b8b866d730f42fe3c06545e8496174838ec5351e2a856e1'
B699_SHA='d26b721bfce0afc13691777df28205ef22d5dec1c89637e857ea853b6240c15a'
OUTER_LEN=699956
FLASH_PACKED_END=0x93000
FLASH_CAP=0x100000
APP_BASE=0x4000
VM=(0x97000,0xED000)
CANDIDATE=(0xA0000,0xDC000)
OTA=(0xE0000,0xE5000)
BTIF=(0xED000,0xEE000)
USR=(0xEE000,0x100000)
KEY_MAC=(0xFF000,0x100000)
FNV_ALL_FF=0x06A34AC5
PAGES=960
PAGE_BYTES=256

class GateError(ValueError):
    pass

def require(ok:bool,message:str):
    if not ok:raise GateError('STOP: '+message)

def sha(b:bytes):return hashlib.sha256(b).hexdigest()

def crc(b:bytes):return binascii.crc_hqx(b,0)

def crypt(raw:bytes,key=0xFFFF):
    out=bytearray(raw)
    for i in range(len(out)):
        out[i]^=key&255
        key=((key<<1)^(0x1021 if key&0x8000 else 0))&0xFFFF
    return bytes(out)

def decrypt_flash_region(data:bytes):
    out=bytearray(data)
    for i in range(0,len(out),32):
        out[i:i+32]=crypt(out[i:i+32],0x980F^(i>>2))
    return bytes(out)

def identity_marker(identity:str):
    require(len(identity)<=20,'identity too long')
    return bytes([(ord(identity[i])+i+1)&255 if i<len(identity) else 0x7D for i in range(20)])

def parse_fwsc(raw:bytes,identity:str|None):
    require(len(raw)==OUTER_LEN,'FWSC package length changed')
    prefix=bytearray();markers=[]
    for i in range(20):
        j=i*0x30
        prefix.extend(raw[j:j+0x2F]);markers.append(raw[j+0x2F])
    logical=bytes(prefix)+raw[20*0x30:]
    if identity is not None:require(bytes(markers)==identity_marker(identity),'product marker '+identity+' incorrect')
    hdr=crypt(logical[:0x40]);hcrc,tcrc,total,count,_,__,chip=struct.unpack('<HHIHHI48s',hdr)
    require(crc(hdr[2:])==hcrc,'FWSC header CRC incorrect')
    require(chip.split(b'\0')[0]==b'AC791N' and count==8,'FWSC target/member count changed')
    directory_end=0x40+count*0x50
    require(crc(logical[0x40:directory_end])==tcrc,'FWSC directory CRC incorrect')
    entries={};intervals=[]
    for i in range(count):
        b=crypt(logical[0x40+i*0x50:0x40+(i+1)*0x50]);typ,idx,dcrc,rsv,off,n,n2,padding,name=struct.unpack('<HHHHIII44s16s',b)
        name=name.split(b'\x00')[0].decode('ascii','strict')
        require(name not in entries and off>=directory_end and off+n<=len(logical),'FWSC entry overflow/overlap/duplicate')
        require(all(off+n<=lo or hi<=off for lo,hi in intervals),'FWSC member overlap')
        intervals.append((off,off+n))
        part=logical[off:off+n]
        if name in ('flash.bin','info.log','ota.bin','tail.bin'):
            require(crc(part)==dcrc,name+' CRC incorrect')
        entries[name]=part
    require('flash.bin' in entries,'no flash.bin')
    flash=entries['flash.bin']
    require(len(flash)==FLASH_PACKED_END,'flash.bin not exactly 0x93000 bytes')
    # The physical 0x93000..0x100000 VM/BTIF/USR is NOT in this package.
    region=decrypt_flash_region(flash[APP_BASE:FLASH_PACKED_END])
    inner=[]
    for i in range(7):
        row=region[i*32:(i+1)*32]
        require(crc(row[2:])==struct.unpack_from('<H',row)[0],'JLFS entry CRC incorrect')
        dcrc,off,n,flags,resv,idx,name=struct.unpack_from('<HIIBBH16s',row,2)
        inner.append((name.split(b'\x00')[0].decode('ascii','strict'),off,n,row))
    require([x[0] for x in inner]==['app_area_head','app.bin','cfg_tool.bin','VM','PRCT','BTIF','USR'],'JLFS directory layout changed')
    app=inner[1]
    require((app[1],app[2])==(0x120,0x8DFBC),'app offset/size changed')
    require((inner[3][1],inner[3][2])==(0x93000,0x56000),'stock VM declaration changed')
    require((inner[5][1],inner[5][2])==(0xE9000,0x1000),'BTIF declaration changed')
    require((inner[6][1],inner[6][2])==(0xEA000,0x12000),'USR declaration changed')
    require(crc(region[app[1]:app[1]+app[2]])==struct.unpack_from('<H',app[3],2)[0],'app CRC invalid')
    return {'entries':entries,'flash':flash,'inner':inner,'region':region,'raw_sha':sha(raw)}

def read_pinned(path:Path,pin:str,ident:str|None):
    require(path.is_file(),'required file missing: '+str(path))
    data=path.read_bytes()
    require(sha(data)==pin,'pinned SHA-256 mismatch: '+path.name)
    return parse_fwsc(data,ident)

PAGE_RE=re.compile(r'^(?P<slot>[012]) (?P<page>\d{3}) 0x(?P<addr>[A-F0-9]{5}) (?P<ff>\d{1,3}) (?P<zero>\d{1,3}) 0x(?P<fnv>[A-F0-9]{8})$')

def parse_page_survey(text:str):
    require('Pages completed: 960/960 = 245760/245760 bytes' in text,'incomplete page survey')
    require('All checked bytes FF: YES' in text,'survey does not report all FF')
    require('Authorised persistent sample capacity: 0 bytes' in text,'nonzero reported writable capacity')
    require('GET_CAPS: JEDEC=1, flash=1048576, VM=0x97000..0xED000, writable=0' in text,'unexpected device capabilities')
    require('PAGE DETAILS (counts/fingerprints only, not raw data)' in text,'page detail section missing')
    section=text.split('PAGE DETAILS (counts/fingerprints only, not raw data)',1)[1].split('FINAL:',1)[0]
    rows=[]
    for line in section.splitlines():
        m=PAGE_RE.fullmatch(line.strip())
        if m:
            d=m.groupdict()
            rows.append(tuple(int(d[x],16 if x in ('addr','fnv') else 10) for x in ('slot','page','addr','ff','zero','fnv')))
    require(len(rows)==PAGES,'wrong page row count')
    for ix,row in enumerate(rows):
        slot,page,addr,ff,zero,fnv=row
        require((slot,page,addr)==(ix//320,ix%320,CANDIDATE[0]+ix*PAGE_BYTES),'page sequence or address changed')
        require((ff,zero,fnv)==(256,0,FNV_ALL_FF),'page is not verified all FF')
    return tuple(rows)

def verify_positive_control(text:str):
    require('RESULT: POSITIVE FLASH READ CONTROLS MATCH 2/2' in text,'controls incomplete')
    for line in ('0 0x04000 1 1 0x2BA4315E 0x2BA4315E MATCH',
                 '1 0x05000 0 0 0xF52991C0 0xF52991C0 MATCH'):
        require(line in text,'control mismatch or absent')
    require(B699_SHA in text,'positive controls not pinned to Beta699 package')

def all_ff_retention_ambiguity(before:bytes,after:bytes):
    # Two different update actions have the identical readback for erased data.
    require(before==after==bytes([255])*len(before),'simulation requires erased data')
    preserved=before
    erased=bytes([255])*len(before)
    require(preserved==after and erased==after,'both update models must explain observations')
    # For a non-FF sentinel, only the preservation hypothesis retains it.
    occupied=bytes([0xA5])+before[1:]
    return {'same_observed_result':True,'occupied_would_differ':occupied!=bytes([255])*len(occupied)}

def verify(inputs:dict):
    stock=read_pinned(inputs['stock'],STOCK_SHA,None)
    older=read_pinned(inputs['beta698'],B698_SHA,'FM-1_993')
    current=read_pinned(inputs['beta699'],B699_SHA,'FM-1_994')
    expect_names=list(stock['entries'])
    require(list(older['entries'])==expect_names and list(current['entries'])==expect_names,'outer member order differs from stock')
    protect=[name for name in expect_names if name!='flash.bin']
    require(len(protect)==7,'expected exactly seven protected files')
    for name in protect:
        require(stock['entries'][name]==older['entries'][name]==current['entries'][name],'outer protected member changed: '+name)
    require(stock['flash'][:APP_BASE]==older['flash'][:APP_BASE]==current['flash'][:APP_BASE],'boot/config header changed')
    for i in range(3,7):
        require(stock['inner'][i][3]==older['inner'][i][3]==current['inner'][i][3],'VM/PRCT/BTIF/USR directory changed')
    # Strictly pre- and post- all-FF check: this cannot prove any non-FF data would survive.
    before=parse_page_survey(inputs['scan_before'].read_text(encoding='utf8'))
    after=parse_page_survey(inputs['scan_after'].read_text(encoding='utf8'))
    require(before==after,'all 960 page rows differ before and after')
    verify_positive_control(inputs['controls'].read_text(encoding='utf8'))
    ambiguity=all_ff_retention_ambiguity(bytes([255])*4096,bytes([255])*4096)
    require(ambiguity['same_observed_result'] and ambiguity['occupied_would_differ'],'retention ambiguity simulation failed')
    require(FLASH_PACKED_END<CANDIDATE[0]<CANDIDATE[1]<=VM[1] and VM[0]<=CANDIDATE[0],'candidate not within VM / outside FWSC flash.bin')
    require(OTA[0]>=CANDIDATE[1] and BTIF[0]>=CANDIDATE[1] and USR[0]>=CANDIDATE[1],'candidate overlaps excluded neighbor')
    return {'stock':stock,'older':older,'current':current,'protected':protect,'rows':len(before),'ambiguity':ambiguity}

def render(result:dict):
    head='B-BOY BETA 7.0.1 — STOCK VM OWNERSHIP & RESTORE GATE'
    body=[head,'='*len(head),'OFFLINE-ONLY: no MIDI, no USB, no device reads/writes, no firmware produced.',
          'VERIFIED INPUTS: pinned official stock V15 + Beta698 + Beta699 FWSC.',
          f'Stock SHA256: {STOCK_SHA}',f'Before SHA256: {B698_SHA}',f'After SHA256: {B699_SHA}',
          'PASS: FWSC outer CRCs and JLFS directory/application CRCs validated.',
          'PASS: stock boot/config head preserved; protected outer files 7/7 unchanged.',
          'PASS: manufacturer stock VM/BTIF/USR reservation declarations preserved.',
          'PASS: both physical surveys 960/960 pages; 245760/245760 bytes report FF.',
          'PASS: 2/2 read positive controls from programmed firmware match package.',
          '', 'ARCHIVE FOOTPRINT / PHYSICAL ADDRESS BOUNDARIES',
          'FWSC flash.bin covers 0x00000..0x93000 (0x93000 bytes).',
          'Candidate 0xA0000..0xDC000 (240 KiB) is NOT INCLUDED in FWSC flash.bin.',
          'Manufacturer VM is declared 0x97000..0xED000 (344 KiB).',
          'The candidate lies ENTIRELY INSIDE manufacturer VM reservation.',
          'Actual update/erase effects are NOT inferable from package coverage alone.',
          'The stock OTA staging 0xE0000..0xE5000 overlaps VM but not candidate.',
          'Protected USR/BTIF/key_mac and OTA remain excluded from proposed samples.',
          '', 'CRITICAL LOGICAL CONTROL: PRE/POST ALL-FF IS AMBIGUOUS',
          'Scenario A: firmware update preserves erased sector -> FF before and after.',
          'Scenario B: firmware update ERASES sector -> FF before and after.',
          'Both match the observed physical reports. Therefore no occupied data-retention',
          'claim can be made and the prior wording "retention proven" is too strong.',
          'A physically PROGRAMMED, independently owned non-FF sentinel would',
          'distinguish the scenarios, but no candidate VM write is authorised.',
          '', 'OWNERSHIP GATE (separate results, not a composite PASS)',
          'Physical flash read validity: PASS (positive controls).',
          'Physical candidate currently erased: PASS (960-page surveys).',
          'FWSC restore package includes a live VM backup: NO.',
          'Manufacturer VM allocation/ownership granted to B-Boy: NOT ESTABLISHED.',
          'Update/recovery preserves programmed candidate data: NOT ESTABLISHED.',
          'Stock restore preserves B-Boy samples: NOT ESTABLISHED.',
          'Actual physical erase/program/rollback safety: NOT ESTABLISHED.',
          'PERSISTENT WRITABLE SAMPLE CAPACITY AUTHORISED: 0 BYTES.',
          '', 'RESULT: OFFLINE ARCHIVE/OBSERVATION VERIFICATION PASS; VM OWNERSHIP GATE BLOCKED.']
    restore=[
      'B-BOY BETA 7.0.1 — OFFLINE STOCK RETURN / DATA RECOVERY CONTRACT',
      '===================================================================',
      'STATUS: DESIGN-ONLY; NO DEVICE WRITE/TRIAL IS PERMITTED BY THIS FILE.',
      'Pinned stock V15 verified; known-good Beta699 package pinned.',
      '', 'REHEARSAL: what an FWSC file can restore',
      '* Firmware application and protected packaged assets can be restored from FWSC.',
      '* A complete current VM dump is NOT present in either FWSC flash.bin.',
      '* Existing user presets/projects/settings/metadata cannot be reconstructed',
      '  from an all-FF candidate survey or from a packaged firmware image.',
      '* An erased-only baseline cannot prove samples survive a reinstall/update.',
      '', 'REQUIRED BEFORE ANY FUTURE WRITE EXPERIMENT',
      '1. Establish genuine ownership (vendor specification or full audited',
      '   replacement VM namespace with explicit stock-compatibility limits).',
      '2. External, verified backups of all users samples and Companion projects.',
      '3. A documented backup/restore path for stock device settings, presets',
      '   and projects; do not claim these are captured by current read-only scans.',
      '4. Recovery images and procedures that independently preserve UBOOT,',
      '   BTIF, USR, key_mac and stock update/recovery routes.',
      '5. Fully simulated atomic commit and readback protocol, including erase',
      '   sector wear, interruptions, partial metadata and non-FF recoverability.',
      '6. Deliberate independent risk approval before any separately isolated',
      '   hardware write trial (not supplied by this package).',
      '', 'RESTORE GATE: BLOCKED; zero persistent sample storage authorised.'
    ]
    pre=[
       'B-BOY BETA 7.0.1 — OFFLINE FORENSIC PREFLIGHT',
       '=============================================',
       'PASS: pinned stock V15, Beta698 and Beta699 signatures/content validated',
       'PASS: outer package files and boot assets preserved',
       'PASS: manufacturer VM, OTA, BTIF, USR layout accounted for',
       'PASS: full 960-page scans agree as all FF; 2/2 positive controls matched',
       'PASS: ambiguous all-FF retention scenario explicitly modelled',
       'PASS: no hardware I/O; no firmware output; no FLASH write routines',
       'SAFE RESULT: static forensics and restore-gap report produced',
       'IMPORTANT RESULT: not permission to erase/program candidate VM sectors'
    ]
    return {'Beta701_Ownership_Gate.txt':'\n'.join(body)+'\n',
            'Beta701_Stock_Restore_Contract.txt':'\n'.join(restore)+'\n',
            'Beta701_Preflight.txt':'\n'.join(pre)+'\n'}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,default=STOCK)
    parser.add_argument('--beta698',type=Path,default=BUILD/'FM1_BBoy_Hardware_Beta698.fwsc')
    parser.add_argument('--beta699',type=Path,default=BUILD/'FM1_BBoy_Hardware_Beta699.fwsc')
    parser.add_argument('--scan-before',type=Path,default=BUILD/'Beta698_Full_960_Pages.txt')
    parser.add_argument('--scan-after',type=Path,default=BUILD/'Beta700_After_Upgrade_960_Pages.txt')
    parser.add_argument('--controls',type=Path,default=BUILD/'Beta699_Physical_Read_Control.txt')
    parser.add_argument('--out',type=Path,default=BUILD)
    args=parser.parse_args(argv)
    inputs={'stock':args.stock,'beta698':args.beta698,'beta699':args.beta699,
            'scan_before':args.scan_before,'scan_after':args.scan_after,'controls':args.controls}
    try:
        result=verify(inputs)
        outputs=render(result)
        args.out.mkdir(parents=True,exist_ok=True)
        for name,content in outputs.items():
            dest=args.out/name
            temp=dest.with_suffix(dest.suffix+'.tmp')
            temp.write_text(content,encoding='utf8');os.replace(temp,dest)
        print('PASS: offline archive comparison and storage observations verified.')
        print('BLOCKED: manufacturer VM ownership, recovery and writes remain unauthorised.')
        for name in outputs:print('REPORT:',args.out/name)
        return 0
    except (OSError,UnicodeError,GateError,struct.error) as exc:
        print('REJECT:',str(exc),file=sys.stderr)
        return 1

if __name__=='__main__':raise SystemExit(main())
