#!/usr/bin/env python3
"""B-Boy v0.14.25 sample-only FM-1_773: OFFLINE sample-only FWSC candidate builder, NEVER flashes.

Only replaces three known fixed-length G.711 mu-law ROM assets inside the
pinned and independently-audited Beta 6.9.9 (FM-1_994) firmware package.
No device I/O, no physical VM operation, no altered executable code.
The output is a CANDIDATE requiring a separate, independent byte audit.
"""
from __future__ import annotations
import argparse
import binascii
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import tempfile

BASELINE_SHA='c6bbeb284013c84bfb64686cd41b56525b25f5f6ac67532129c0ccd2a4fb2940'
BASELINE_ID='FM-1_773'
BASELINE_PAYLOAD_SHA='d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4'
FWSC_SIZE=699956
APP_START=0x120
APP_SLOT=0x8DFBC
AREA_LENGTH=0x8E25B
FLASH_START=0x4000
FLASH_END=0x93000
SAMPLE_SIZE=76800
SAMPLE_RATE=14400
OFFSETS={'A':0x48887,'B':0x5B487,'C':0x6E087}
NAMES=('A','B','C')
OUTPUT_NAME='FM1_BBoy_CustomROM_Beta702_CANDIDATE.fwsc'
REPORT_NAME='Beta702_CustomROM_Build_Report.txt'
PREFLIGHT_NAME='Beta702_CustomROM_Preflight.txt'

class SafetyStop(ValueError): pass

def require(ok, why):
    if not ok:raise SafetyStop('STOP: '+why)

def sha(data):return hashlib.sha256(data).hexdigest()

def crc(data):return binascii.crc_hqx(data,0)

def crypt(data,key=0xffff):
    result=bytearray(data)
    for i in range(len(result)):
        result[i]^=key&255
        key=((key<<1)^(0x1021 if key&0x8000 else 0))&0xffff
    return bytes(result)

def sfc(data):
    result=bytearray(data)
    for i in range(0,len(result),32):
        result[i:i+32]=crypt(result[i:i+32],0x980f^(i>>2))
    return bytes(result)

def marker(identity):
    return bytes([(ord(identity[i])+i+1)&255 if i<len(identity) else 0x7d for i in range(20)])

def unwrap(raw):
    require(len(raw)==FWSC_SIZE,'baseline FWSC size incorrect')
    out=bytearray(); id_markers=[]
    for i in range(20):
        off=i*0x30;out+=raw[off:off+0x2f];id_markers.append(raw[off+0x2f])
    out+=raw[0x30*20:]
    require(bytes(id_markers)==marker(BASELINE_ID),'wrong baseline firmware identity marker')
    return out

def wrap(logical):
    require(len(logical)==FWSC_SIZE-20,'logical FWSC changed size')
    out=bytearray();p=0
    for mark in marker(BASELINE_ID):
        out+=logical[p:p+0x2f];out.append(mark);p+=0x2f
    out+=logical[p:]
    require(len(out)==FWSC_SIZE,'outer firmware rewrap changed length')
    return bytes(out)

def parse(logical):
    hd=crypt(logical[:64]);head_crc,table_crc,_,n,_,_,chip=struct.unpack('<HHIHHI48s',hd)
    require(chip.split(b'\0',1)[0]==b'AC791N' and n==8,'unexpected device/table count')
    require(crc(hd[2:])==head_crc,'corrupt FWSC header CRC')
    require(crc(logical[64:64+n*80])==table_crc,'corrupt FWSC table CRC')
    entries={}; intervals=[]
    for i in range(n):
        pos=64+i*80
        row=crypt(logical[pos:pos+80])
        typ,idx,dcrc,reserved,offset,size,size2,extra,name=struct.unpack('<HHHHIII44s16s',row)
        name=name.split(b'\0',1)[0].decode('ascii','strict')
        require(name not in entries and offset>=64+80*n and offset+size<=len(logical),'invalid FWSC entry '+name)
        require(all(offset+size<=lo or hi<=offset for lo,hi in intervals),'overlapping FWSC entry '+name)
        intervals.append((offset,offset+size))
        blob=bytes(logical[offset:offset+size])
        if name in ('flash.bin','info.log','ota.bin','tail.bin'):
            require(crc(blob)==dcrc,'FWSC member CRC '+name)
        entries[name]={'row':row,'row_at':pos,'offset':offset,'size':size,'data':blob}
    require(len(entries)==8 and 'flash.bin' in entries,'unexpected firmware members')
    flash=entries['flash.bin']['data']
    require(len(flash)==FLASH_END,'unexpected flash.bin footprint')
    region=bytearray(sfc(flash[FLASH_START:FLASH_END]))
    jlfs=[]
    for i in range(7):
        at=i*32;row=bytes(region[at:at+32]);rcrc=struct.unpack_from('<H',row)[0]
        require(crc(row[2:])==rcrc,'JLFS directory CRC at '+str(i))
        dcrc,addr,length,flags,resv,idx,name=struct.unpack_from('<HIIBBH16s',row,2)
        jlfs.append((name.split(b'\0',1)[0].decode('ascii'),addr,length,at,dcrc,row))
    require([x[0] for x in jlfs]==['app_area_head','app.bin','cfg_tool.bin','VM','PRCT','BTIF','USR'],'JLFS order/ownership changed')
    require((jlfs[0][2],jlfs[1][1],jlfs[1][2])==(AREA_LENGTH,APP_START,APP_SLOT),'app footprint changed')
    require((jlfs[3][1],jlfs[3][2])==(0x93000,0x56000),'manufacturer VM geometry changed')
    require(crc(region[APP_START:APP_START+APP_SLOT])==jlfs[1][4],'app content CRC invalid')
    require(crc(region[32:AREA_LENGTH])==jlfs[0][4],'app area CRC invalid')
    app=bytes(region[APP_START:APP_START+APP_SLOT])
    require(app[:4]==bytes.fromhex('04818000'),'baseline app entry point changed')
    require(app.count(BASELINE_ID.encode())==2,'baseline firmware identity changed')
    return entries,region,jlfs,app

def read_prepared_bank(directory):
    directory=Path(directory)
    prepared=directory/'ABC_3track_14400_ulaw.bank'
    manifest_path=directory/'bank_manifest.json'
    require(prepared.is_file() and manifest_path.is_file(),'use fixed A/B/C EXPORT BANK from Companion; .bbpool is NOT compatible')
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    data=prepared.read_bytes()
    require(len(data)==SAMPLE_SIZE*3,'bank is not three fixed 76,800-byte clips')
    require(manifest.get('format')=='BBOY_PREP_BANK_V1' and manifest.get('track_order')=='ABC', 'wrong Companion bank format')
    require(manifest.get('rate_hz')==SAMPLE_RATE and manifest.get('bytes')==len(data),'wrong rate or size in manifest')
    require(manifest.get('sha256')==sha(data),'bank manifest checksum mismatch')
    require(manifest.get('flashable') is False,'unrecognised preparation manifest safety state')
    require(set(manifest.get('slots',{}))==set(NAMES),'incorrect A/B/C manifest slots')
    blobs={}
    for i,ch in enumerate(NAMES):
        payload=data[i*SAMPLE_SIZE:(i+1)*SAMPLE_SIZE]
        raw_path=directory/(ch+'.ulaw');meta_path=directory/(ch+'.json')
        require(raw_path.is_file() and meta_path.is_file(),'Companion '+ch+' file/metadata missing')
        meta=json.loads(meta_path.read_text(encoding='utf-8'))
        require(raw_path.read_bytes()==payload,'raw slot '+ch+' does not match prepared bank')
        require(meta.get('format')=='BBOY_SAMPLE_V1' and meta.get('slot')==ch,'wrong Companion '+ch+' sample type')
        require(meta.get('frame_count')==SAMPLE_SIZE and meta.get('sample_rate')==SAMPLE_RATE,'wrong frames/rate in slot '+ch)
        require(meta.get('bytes')==SAMPLE_SIZE and meta.get('sha256')==sha(payload),'sample SHA mismatch '+ch)
        require(manifest['slots'][ch].get('sha256')==sha(payload),'slot SHA mismatches combined bank '+ch)
        require(len(payload)==SAMPLE_SIZE,'unexpected clipped payload '+ch)
        blobs[ch]=payload
    return blobs,manifest

def update_row(region,row_at,data_crc):
    row=bytearray(region[row_at:row_at+32]);struct.pack_into('<H',row,2,data_crc)
    struct.pack_into('<H',row,0,crc(row[2:]))
    region[row_at:row_at+32]=row

def modify_fwsc(raw, samples):
    require(sha(raw)==BASELINE_SHA,'baseline must be exact independently audited Beta699')
    require(set(samples)==set(NAMES),'exactly A/B/C required')
    for ch in NAMES:require(len(samples[ch])==SAMPLE_SIZE,'wrong sample bytes '+ch)
    logical=unwrap(raw)
    old_entries,region,jlfs,app=parse(logical)
    old_payload=b''.join(app[OFFSETS[ch]:OFFSETS[ch]+SAMPLE_SIZE] for ch in NAMES)
    require(sha(old_payload)==BASELINE_PAYLOAD_SHA,'source ROM bank does not match pinned known-good samples')
    require(all(OFFSETS[c]+SAMPLE_SIZE<=len(app) for c in NAMES),'sample address outside app slot')
    ranges=sorted((OFFSETS[c],OFFSETS[c]+SAMPLE_SIZE) for c in NAMES)
    require(all(x[1]<=y[0] for x,y in zip(ranges,ranges[1:])),'ROM sample ranges overlap')
    before=bytes(region)
    for ch in NAMES:
        addr=APP_START+OFFSETS[ch]
        region[addr:addr+SAMPLE_SIZE]=samples[ch]
    # Only app sample bytes change; app and JLFS app-area checksums are recomputed.
    update_row(region,32,crc(region[APP_START:APP_START+APP_SLOT]))
    update_row(region,0,crc(region[32:AREA_LENGTH]))
    allowed=bytearray(len(region))
    allowed[:64]=b'\x01'*64
    for ch in NAMES:
        a=APP_START+OFFSETS[ch];allowed[a:a+SAMPLE_SIZE]=b'\x01'*SAMPLE_SIZE
    require(all(a==b or allow for a,b,allow in zip(before,region,allowed)),'modification outside allowed sample/CRC bytes')
    flash_entry=old_entries['flash.bin']
    newflash=bytearray(flash_entry['data'])
    newflash[FLASH_START:FLASH_END]=sfc(region)
    pos=flash_entry['offset'];logical[pos:pos+len(newflash)]=newflash
    row=bytearray(flash_entry['row'])
    struct.pack_into('<H',row,4,crc(newflash))
    logical[flash_entry['row_at']:flash_entry['row_at']+80]=crypt(row)
    hdr=bytearray(crypt(logical[:64]))
    struct.pack_into('<H',hdr,2,crc(logical[64:64+8*80]))
    struct.pack_into('<H',hdr,0,crc(hdr[2:]))
    logical[:64]=crypt(hdr)
    fwsc=wrap(bytes(logical))
    # Reparse output independently of mutable construction state.
    next_entries,next_reg,next_jlfs,next_app=parse(unwrap(fwsc))
    require(next_entries.keys()==old_entries.keys(),'outer FWSC member list changed')
    for name in old_entries:
        if name!='flash.bin':require(next_entries[name]['data']==old_entries[name]['data'],'protected outer '+name+' changed')
    require(next_entries['flash.bin']['data'][:FLASH_START]==old_entries['flash.bin']['data'][:FLASH_START],'UBOOT/config changed')
    for i in range(2,len(jlfs)):
        require(next_jlfs[i][5]==jlfs[i][5],'protected JLFS '+jlfs[i][0]+' metadata changed')
    require(next_app.count(BASELINE_ID.encode())==2,'app identity unexpectedly modified')
    for ch in NAMES:require(next_app[OFFSETS[ch]:OFFSETS[ch]+SAMPLE_SIZE]==samples[ch],'sample readback mismatch '+ch)
    require(all(a==b or allowed[i] for i,(a,b) in enumerate(zip(next_reg,before))),'unexpected decrypted flash differences')
    return fwsc,{'baseline_sha256':BASELINE_SHA,'candidate_sha256':sha(fwsc),
                 'new_bank_sha256':sha(b''.join(samples[c] for c in NAMES)),
                 'old_bank_sha256':BASELINE_PAYLOAD_SHA,
                 'samples':{ch:{'sha256':sha(samples[ch]),'bytes':SAMPLE_SIZE,'app_offset':f'0x{OFFSETS[ch]:X}'} for ch in NAMES}}

def atomic_write(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.b702_',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def main(argv=None):
    ap=argparse.ArgumentParser(description='Offline candidate ONLY; never flashes a device.')
    ap.add_argument('--samples',required=True,type=Path,help='Companion fixed A/B/C bank folder (NOT .bbpool)')
    ap.add_argument('--baseline',required=True,type=Path,help='Pinned actual Beta699 FWSC')
    ap.add_argument('--outdir',required=True,type=Path)
    args=ap.parse_args(argv)
    require(args.baseline.is_file(),'baseline Beta699 FWSC not found')
    sample_blobs,bank_meta=read_prepared_bank(args.samples)
    fwsc,record=modify_fwsc(args.baseline.read_bytes(),sample_blobs)
    require(record['candidate_sha256']!=BASELINE_SHA,'selected samples are identical to baseline; nothing to build')
    outdir=args.outdir.expanduser()
    report=['B-BOY BETA 7.0.2 — CUSTOM FIXED ROM BANK (AUDIT CANDIDATE)', '='*75,
            'NO USB/MIDI, NO LIVE FLASH I/O. NO VM WRITE AUTHORISATION.',
            'Firmware identity remains FM-1_994 (sample data changes only).',
            'Candidate FWSC SHA256: '+record['candidate_sha256'],
            'Pinned Beta699 SHA256: '+record['baseline_sha256'],
            'Original ROM bank SHA256: '+record['old_bank_sha256'],
            'New ROM bank SHA256: '+record['new_bank_sha256'],
            'New bank source: '+str(args.samples.expanduser()),
            'Audio codec: G.711 u-law mono, 14400 Hz, fixed 76800 bytes x 3 (5.333s each)',
            'Three ROM slots replaced; NO other app/code bytes altered.',
            'JLFS app and area checksums; outer flash.bin CRC and header/table checksums regenerated.',
            'Manufacturer VM/BTIF/USR, original recovery/boot and OTA protected.',
            'Companion flexible .bbpool intentionally rejected: firmware does not implement it.',
            'STOP: DO NOT FLASH UNTIL INDEPENDENT BINARY AUDIT OF EXACT CANDIDATE.',
            'NOTE: firmware update remains separate from future live sample upload.',
            '', 'ROM SLOTS:']
    report.extend(f"{ch} @ {record['samples'][ch]['app_offset']}: {record['samples'][ch]['bytes']} bytes, SHA256 {record['samples'][ch]['sha256']}" for ch in NAMES)
    preflight=['B-BOY BETA 7.0.2 — ROM-ONLY OFFLINE BUILDER SELF-CHECK',
               'PASS: exact pinned independently audited Beta699 input',
               'PASS: Companion combined fixed A/B/C bank and all per-slot SHA256 validated',
               'PASS: protected boot/outer/JLFS and untouched executable app bytes byte-identical',
               'PASS: outer FWSC header/table/file and inner JLFS CRC checks',
               'PASS: three ROM sample payloads verified from re-parsed output',
               'PASS: no change to manufacturer VM allocation or flash write permissions',
               'RESULT: BUILDER SELF-CHECK PASS; NOT AN INDEPENDENT BINARY AUDIT',
               'DO NOT FLASH until a separate independent audit approves exact output.']
    atomic_write(outdir/OUTPUT_NAME,fwsc)
    atomic_write(outdir/REPORT_NAME,('\n'.join(report)+'\n').encode())
    atomic_write(outdir/PREFLIGHT_NAME,('\n'.join(preflight)+'\n').encode())
    print('CANDIDATE ONLY:',outdir/OUTPUT_NAME)
    print('SHA256:',record['candidate_sha256'])
    print('UPLOAD CANDIDATE + REPORT + PREFLIGHT FOR INDEPENDENT AUDIT. DO NOT FLASH.')
    return 0

if __name__=='__main__':
    try:raise SystemExit(main())
    except (SafetyStop,ValueError,OSError,json.JSONDecodeError) as e:raise SystemExit(str(e))
