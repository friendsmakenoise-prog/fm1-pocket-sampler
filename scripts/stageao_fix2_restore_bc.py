#!/usr/bin/env python3
"""Stage AO FIX2 — restore B/C audio to FM-1_794 from pinned FM-1_793.

Offline only: reads two immutable FWSC bundles, writes a *new* review-only FWSC
and independent report. Never contacts the device, enables flash writes, or
changes code/sample-A/VM. Refuses any unexpected Stage AO binary.
"""
from __future__ import annotations
import argparse,binascii,hashlib,json,struct,sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import stageao_readonly_decoder as d
import stageao_package as p

ORIGINAL_AO_SHA='3f12fff75751f8ccb6001d3543fd0392833b1b3f24704382552f54a2bf0f4a9a'
ORIGINAL_793_SHA='df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
COMPILER_B_SHA='ec9e2b47fc571a18572e7f3610fb02a998932f63003081fdc692c8dff20af91a'
COMPILER_C_SHA='eca988e50b53abbcd1864a0ac254fe6f7413c0a4aa855f25e8802296ffa67e14'
FINAL_B_SHA='c3419b81fcf24655e03ddadbec112f6902716ea578549e902d75c34889f04f86'
FINAL_C_SHA='6491178314fc372d14fabef12d4fa45f752fb57ec8f4eb47a3578fdfa2ac66d0'
B_OFFSET=0x29D76;C_OFFSET=0x3C976;SAMPLE_LEN=76800

def stop(ok,msg):
    if not ok:raise ValueError('STOP: Stage AO FIX2 '+msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()

def parse_as(raw,version):
    saved=d.FW_VERSION
    try:
        d.FW_VERSION=version
        return d.parse_ufw(raw)
    finally:d.FW_VERSION=saved

def restore(candidate,reference,compiled):
    stop(sha(candidate)==ORIGINAL_AO_SHA,'unexpected FM-1_794 input checksum; never rebase silently')
    stop(sha(reference)==ORIGINAL_793_SHA,'Beta905 reference checksum mismatch')
    _,logical,new_entries=parse_as(candidate,'FM-1_794')
    _,_,old_entries=parse_as(reference,'FM-1_793')
    new_area=bytearray(d.decrypt_app_area(new_entries[0]['raw']))
    old_area=d.decrypt_app_area(old_entries[0]['raw'])
    row_app=d.jlfs_entry(new_area,0x4020);row_top=d.jlfs_entry(new_area,0x4000)
    old_app_row=d.jlfs_entry(old_area,0x4020)
    stop(row_app['name']=='app.bin' and row_app['offset']==0x120,'new app location not pinned')
    stop(old_app_row['name']=='app.bin' and old_app_row['offset']==0x120,'source app location changed')
    new_start=0x4120;new_end=new_start+row_app['length'];old_start=0x4120
    top_end=0x4000+row_top['length']
    stop(new_end<0x80000 and top_end<=0x80000-16384,'app or cfg touches A partition/reserve')
    stop(p.crc(new_area[new_start:new_end])==row_app['data_crc'],'candidate app CRC mismatch')
    stop(p.crc(new_area[0x4020:top_end])==row_top['data_crc'],'candidate app-area CRC mismatch')
    stop(struct.unpack_from('<IIIII',new_area,0x80000)[:3]==(0x31414D42,1,SAMPLE_LEN),'Sample A slot header changed')
    a_audio=new_area[0x80400:0x93000]
    stop(sha(a_audio)==p.PIN_A_SHA,'Sample A sample contents differ')
    stop((binascii.crc32(a_audio)&0xffffffff)==struct.unpack_from('<I',new_area,0x8000C)[0], 'Sample A audio checksum mismatch')
    stop(len(compiled)>C_OFFSET+SAMPLE_LEN,'reference compiler bank truncated')
    previous=bytes(new_area)
    positions={}
    old_app=old_area[0x4120:0x4120+old_app_row['length']]
    for channel,offset,old_hash,new_hash in (
        ('B',B_OFFSET,COMPILER_B_SHA,FINAL_B_SHA),
        ('C',C_OFFSET,COMPILER_C_SHA,FINAL_C_SHA),
    ):
        orig=compiled[offset:offset+SAMPLE_LEN]
        restored=old_app[offset:offset+SAMPLE_LEN]
        stop(sha(orig)==old_hash,f'compiled {channel} sample not pinned')
        stop(sha(restored)==new_hash,f'final FM-1_793 {channel} sample not pinned')
        app=bytes(new_area[new_start:new_end]);idx=app.find(orig)
        stop(idx>=0 and app.find(orig,idx+1)<0,f'{channel} compiler sample missing or repeated in linked app')
        positions[channel]=idx
        new_area[new_start+idx:new_start+idx+SAMPLE_LEN]=restored
    stop(positions['C']==positions['B']+SAMPLE_LEN,'B and C no longer adjacent')
    # Recalculate only the two JLFS CRC-bearing rows whose covered data changed.
    p.row_update(new_area,0x4020,data_crc=p.crc(new_area[new_start:new_end]))
    p.row_update(new_area,0x4000,data_crc=p.crc(new_area[0x4020:top_end]))
    modified=bytes(new_area)
    windows=((0x4000,0x4040),(new_start+positions['B'],new_start+positions['C']+SAMPLE_LEN))
    strange=[i for i,(a,b) in enumerate(zip(previous,modified)) if a!=b and not any(lo<=i<hi for lo,hi in windows)]
    stop(not strange,'unexplained bytes changed outside B/C and CRC rows')
    stop(modified[0x80000:0x93000]==previous[0x80000:0x93000],'Sample A storage changed')
    stop(modified[:0x4000]==previous[:0x4000],'boot region changed')
    enc=p.encode_flash(modified)
    out=p.rewrap(candidate,logical,enc)
    _,_,entries=parse_as(out,'FM-1_794')
    final=d.decrypt_app_area(entries[0]['raw'])
    stop(final==modified,'SFC encoding/decoding mismatch')
    stop([e['raw'] for e in entries[1:]]==[e['raw'] for e in new_entries[1:]],'protected UFW members changed')
    stop(final[:0x4000]==previous[:0x4000],'firmware boot changed')
    stop(final[0x80000:0x93000]==previous[0x80000:0x93000],'Sample A partition changed')
    stop(p.crc(final[new_start:new_end])==d.jlfs_entry(final,0x4020)['data_crc'],'new app CRC mismatch')
    stop(p.crc(final[0x4020:top_end])==d.jlfs_entry(final,0x4000)['data_crc'],'new app area CRC mismatch')
    for channel,offset,pin in [('B',B_OFFSET,FINAL_B_SHA),('C',C_OFFSET,FINAL_C_SHA)]:
        start=new_start+positions[channel]
        stop(sha(final[start:start+SAMPLE_LEN])==pin,f'final {channel} sample mismatch')
    return out,{
        'result':'PASS — Samples B/C restored to exact FM-1_793 package audio',
        'original_ao_sha256':sha(candidate),'corrected_ao_sha256':sha(out),
        'reference_fwsc_sha256':sha(reference),
        'sample_a_sha256':sha(final[0x80400:0x93000]),
        'sample_b_sha256':FINAL_B_SHA,'sample_c_sha256':FINAL_C_SHA,
        'sample_b_app_offset':hex(positions['B']),'sample_c_app_offset':hex(positions['C']),
        'linked_app_size':row_app['length'],
        'changed_outside_bc_and_jlfs_crc_rows':len(strange),
        'protected_members_and_boot_identical':True,
        'on_device_writes':'NONE','hardware_flash_approval':'NO',
        'notes':'Review only. Actual device boot, playback routing, OEM VM write-lock, and updater preservation are NOT established by this offline audit.',
    }

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--candidate',type=Path,required=True)
    ap.add_argument('--bundle',type=Path,required=True);ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--report',type=Path,required=True);args=ap.parse_args()
    for x in (args.candidate,args.bundle):stop(x.is_file(),'input missing: '+str(x))
    with zipfile.ZipFile(args.bundle) as z:
        stop(z.testzip() is None,'Beta905 ZIP integrity failed')
        src=z.read('FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc')
        compiled=z.read('bboy_beta43.bin')
    result,report=restore(args.candidate.read_bytes(),src,compiled)
    stop(args.out.resolve()!=args.candidate.resolve(),'never overwrite original reviewed candidate')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_bytes(result)
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(report,indent=2)+'\n')
    print('STAGE AO FIX2: REVIEW PACKAGE AUDIO RESTORATION PASS')
    print(json.dumps(report,indent=2))
    print('DO NOT FLASH: this is not a hardware-validated update')
if __name__=='__main__':main()
