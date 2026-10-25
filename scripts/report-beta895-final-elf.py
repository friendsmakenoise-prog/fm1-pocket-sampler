#!/usr/bin/env python3
"""Independent final linked-ELF audit for FM-1_784 Stage M (OFFLINE ONLY).

Never builds firmware, accesses a device, sends MIDI, reads/writes physical
flash, or approves flashing. Requires actual final JieLi ELF and matching FWSC.
"""
from __future__ import annotations
import hashlib
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'hardware/ac791n/build'
TOOLS = ROOT / 'hardware/ac791n/tools'
GEN = BUILD / 'beta43_src'
sys.path.insert(0, str(TOOLS))

ELF = BUILD / 'bboy_beta43.elf'
MAIN = GEN / 'bboy_beta43.c'
SERVICE = GEN / 'bb71g_gap_read.c'
FX = GEN / 'bb71_stage_d.c'
FW = BUILD / 'FM1_BBoy_Beta895_FM-1_784_DIAGNOSTIC_REVIEW_ONLY.fwsc'
BASE_FW = BUILD / 'FM1_BBoy_Beta891_HomeSave_FM-1_783_REVIEW_ONLY.fwsc'
OUT = BUILD / 'Beta895_Final_Linked_ELF_Audit.txt'

EXPECTED = {
 'fm784':'b7b5e4f3f7f9b21365729b8ade053349ec2ba5a5c3acbd35fcd942258fd3a03a',
 'fm783':'7f1f8a5e2127cbbf7b1053b6b8c19345aa26d0bcf6cdad72451b5e5924d320b3',
 'main':'a25ad8f5f3fb9ae559e233949a96ccb080c83956f13e210337693d7f46444a59',
 'service':'76588729b058ffb34976f998df2207c062b410cd1ba748ac04dbb86f8b449218',
 'fx':'cbbe59c1deed6577f6702023cb57b09eb8a06c75d35f54978f78d06cbf028d95',
 'bank':'98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62',
}
SRC_ID = b'FM-1_994'
TARGET_ID = b'FM-1_784'
APP_SLOT = 581564
FREE_TAIL = 16804
BANK_AT = 0x48907
BANK_BYTES = 230400
CAPTION_AT = 0x81A5A
CAPTION_BEFORE = b'MONO 1 NOTE\0'
CAPTION_AFTER = b'CLEAR TRACK\0'
CAPTION_SRC = (b'POLY 6 NOTES\0', b'POLY 2 NOTES\0')
CAPTION_SIZE = 13
PRODUCT_SITES = ((0x81470,b'BETA 4.3.2 '),(0x81F0E,b'IDENTITY '))
RAM_MAX = 98304
FAST_RAM_MAX = 24576
RAM_783 = 95600
FAST_RAM_783 = 2784


def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()

def require(ok:bool,msg:str):
    if not ok:raise ValueError('STOP: '+msg)

def pinned_read(path:Path,key:str)->bytes:
    require(path.is_file(),'missing '+str(path))
    raw=path.read_bytes()
    require(sha(raw)==EXPECTED[key],path.name+' SHA256 mismatch')
    return raw

def join_elf_sections(sections:dict[str,bytes], symbols:str, symval, app_xip:int)->bytes:
    result=bytearray(sections['.text'])
    require(result[:4]==bytes.fromhex('04818000'),'compiled ELF entrypoint changed')
    for name, symbol in (('.ram_text','_rt_load'),('.data','_data_load')):
        data=sections.get(name,b'')
        if not data:continue
        gap=symval(symbols,symbol)-app_xip-len(result)
        require(0<=gap<=APP_SLOT,'unexpected linked ELF section overlap/gap '+name)
        result.extend(b'\xff'*gap)
        result.extend(data)
    result.extend(b'\xff'*(-len(result)%4))
    require(len(result)<=APP_SLOT,'ELF does not fit app slot')
    return bytes(result)

def reconstruct_elf():
    # Exact SDK wrapper inherited from audited FM-1_783; no host objdump guessing.
    import build_beta35 as build
    symbols=build.base.tc('common/bin/objdump','-t',ELF)
    sections={}
    with tempfile.TemporaryDirectory(prefix='bb895_audit_',dir=BUILD) as folder:
        for name in ('.text','.ram_text','.data'):
            dst=Path(folder)/(name[1:]+'.bin')
            build.base.tc('common/bin/objcopy','-O','binary','-j',name,ELF,dst)
            sections[name]=dst.read_bytes() if dst.is_file() else b''
    result=join_elf_sections(sections,symbols,build.base.symval,build.base.APP_XIP)
    ram=build.base.symval(symbols,'_bss_end')-build.base.RAM_ORIGIN
    fast=build.base.symval(symbols,'_rt_end')-build.base.symval(symbols,'_rt_start')
    return result,ram,fast

def verify_compiled(compiled:bytes,app:bytes):
    require(len(app)==APP_SLOT and len(compiled)==APP_SLOT-FREE_TAIL,'unexpected linked app length')
    require(app[len(compiled):]==b'\xff'*FREE_TAIL,'free application tail is not erased')
    require(compiled.count(SRC_ID)==2 and TARGET_ID not in compiled,'compiled identities changed')
    require(app.count(TARGET_ID)==2 and SRC_ID not in app,'packaged firmware identities changed')
    require(sha(app[BANK_AT:BANK_AT+BANK_BYTES])==EXPECTED['bank'],'protected audio sample bank differs')
    require(compiled[CAPTION_AT-len(CAPTION_BEFORE):CAPTION_AT]==CAPTION_BEFORE,
            'compiled pre-caption sentinel changed')
    require(app[CAPTION_AT-len(CAPTION_BEFORE):CAPTION_AT]==CAPTION_BEFORE,
            'packaged pre-caption sentinel changed')
    after=CAPTION_AT+CAPTION_SIZE
    require(compiled[after:after+len(CAPTION_AFTER)]==CAPTION_AFTER and
            app[after:after+len(CAPTION_AFTER)]==CAPTION_AFTER,'caption following marker changed')
    require(compiled[CAPTION_AT:after] in CAPTION_SRC,'unexpected compiled caption')
    require(app[CAPTION_AT:after]==b'\0'*CAPTION_SIZE,'caption suppression mismatch')
    transformed=bytearray(compiled)
    transformed[CAPTION_AT:after]=b'\0'*CAPTION_SIZE
    for site,prefix in PRODUCT_SITES:
        require(compiled[site-len(prefix):site]==prefix and
                app[site-len(prefix):site]==prefix,'identity site prefix changed')
        require(compiled[site:site+8]==SRC_ID and app[site:site+8]==TARGET_ID,
                'incorrect compiled->packaged identity transformation')
        transformed[site:site+8]=TARGET_ID
    # Only legitimate remaining modification is the 230400 byte sample carry.
    require(transformed[:BANK_AT]==app[:BANK_AT],
            'unexpected executable bytes before the sample bank')
    end=BANK_AT+BANK_BYTES
    require(transformed[end:]==app[end:len(compiled)],
            'unexpected executable bytes after the sample bank')
    return True

def check_protected(a,b):
    for name in a[1]:
        require(name in b[1],'outer member disappeared: '+name)
        if name!='flash.bin':
            require(a[1][name]['data']==b[1][name]['data'],'protected outer member changed: '+name)
    require(a[1]['flash.bin']['data'][:0x4000]==b[1]['flash.bin']['data'][:0x4000],
            'boot/config flash prefix differs from FM-1_783')
    for i in range(2,7):
        require(a[3][i][5]==b[3][i][5], 'protected inner JLFS metadata changed')
    require(a[4][0x4873B:0x4873B+BANK_BYTES]==b[4][BANK_AT:BANK_AT+BANK_BYTES],
            'A/B/C bank differs from previous hardware baseline')

def verify_sources(src:bytes,service:bytes,fx:bytes):
    import beta891_home_save_controls as save
    import beta895_fullflash_readonly_controls as ctl
    require(ctl.sha(src.decode())==EXPECTED['main'],'linked source differs from reviewed diagnostic')
    base783=ctl.unpatch_main(src.decode())
    require(save.shadow(base783) is not None,'HOME SAVE source reversal failed')
    require(ctl.sha(service.decode())==EXPECTED['service'],'read-service source differs from review')
    legacy=ctl.unpatch_service(service.decode(),ctl.ORIGINAL_SERVICE_SHA)
    require(ctl.sha(legacy)==ctl.ORIGINAL_SERVICE_SHA,'original Stage G recovery shadow mismatch')
    require(b'#define BBOY_PERFORMANCE_GAP_READ_DISABLED 0' in src,
            'diagnostic is compiled out')
    require(src.count(b'0x000E0000u, 0x000E5000u')==3,
            'OTA-only write gates missing/changed')
    for bad in (b'fl_erase4k_ram',b'fl_prog_ram',b'ota_erase(',b'ota_prog(',b'flash_write(',b'flash_erase('):
        require(bad not in service,'write/erase primitive in read service: '+str(bad))
    for code in (b'p[4]!=0x06u',b'wire[5]=0x46u',b'!recovery_mode',b'ota_fread(off,buf,BB71G_READ_BYTES)'):
        require(code in service,'diagnostic read guard missing: '+str(code))
    require(b'BB71D_MIX_LEN==78u' in fx,'FX project recall format changed')


def main():
    from beta71_stage_d_finalize import inspect
    fw=pinned_read(FW,'fm784')
    base=pinned_read(BASE_FW,'fm783')
    src=pinned_read(MAIN,'main')
    svc=pinned_read(SERVICE,'service')
    fx=pinned_read(FX,'fx')
    require(ELF.is_file(),'final linked ELF missing (must run actual JieLi build on Mac)')
    verify_sources(src,svc,fx)
    parent=inspect(base,'FM-1_783')
    candidate=inspect(fw,'FM-1_784')
    check_protected(parent,candidate)
    app=candidate[4]
    for marker in (b'BBOY FULL FLASH READ ONLY 895',b'BBOY GAP READONLY 71 STAGE G',
                   b'BB783 SAVE HOME RAM SNAPSHOT 783',b'BB89 FULL FX PROJECT RECALL 782',
                   b'BBOY USB PROJECT SYNC BETA72',b'BBOY RAM MUSICAL STATE 71 STAGE D',
                   b'BBOY COMPLETE MUSICAL ARP 721',b'BB882 FIVE SECOND TAIL FADE 781'):
        require(app.count(marker)==1,'missing or duplicated linked feature marker '+repr(marker))
    compiled,ram,fast=reconstruct_elf()
    verify_compiled(compiled,app)
    require(0<ram<=RAM_MAX and 0<=fast<=FAST_RAM_MAX,'final linked RAM exceeds capacity')
    require(abs(ram-RAM_783)<=256,'linked RAM changed unexpectedly versus FM-1_783')
    require(abs(fast-FAST_RAM_783)<=256,'linked fast RAM changed unexpectedly versus FM-1_783')
    require(len(app)-len(app.rstrip(b'\xff'))==FREE_TAIL and FREE_TAIL>=16384,
            '16KiB application reserve violated')
    report='\n'.join([
       'FM-1 B-BOY BETA 8.9.5 / FM-1_784 — INDEPENDENT FINAL LINKED ELF AUDIT',
       'OFFLINE ONLY. NO DEVICE ACCESS, BUILD, MIDI, READ/ERASE/WRITE FLASH.',
       'Reviewed diagnostic FWSC SHA256: '+sha(fw),
       'Pinned FM-1_783 SHA256: '+sha(base),
       'Final linked ELF SHA256: '+sha(ELF.read_bytes()),
       'Final raw linked app SHA256: '+sha(compiled),
       'Final raw linked app size: '+str(len(compiled)),
       'Diagnostic main source SHA256: '+sha(src),
       'Diagnostic USB read service SHA256: '+sha(svc),
       'Unchanged FX project Stage D SHA256: '+sha(fx),
       'ELF -> FWSC: 13-byte legacy caption removal + 2 ID strings + pinned sample bank ONLY: PASS',
       'Outer recovery/OTA/USR/BTIF, JLFS VM and boot unchanged from 783: PASS',
       'Both diagnostic + all critical inherited feature markers: PASS',
       'Read-only opcode 0x06 with recovery/idle gate, no new erase/write code: PASS',
       'Application FF tail: %d bytes (16KiB protected + %d bytes spare)'%(FREE_TAIL,FREE_TAIL-16384),
       'Linked static RAM: %d / %d bytes; delta vs 783: %+d'%(ram,RAM_MAX,ram-RAM_783),
       'Linked fast-code RAM: %d / %d bytes; delta vs 783: %+d'%(fast,FAST_RAM_MAX,fast-FAST_RAM_783),
       'USB timing, real runtime operation, stock-loader erase behaviour: NOT TESTED.',
       'Persistent storage ownership/writes: NOT AUTHORISED.',
       'RESULT: STAGE M FINAL ELF AUDIT PASS (OFFLINE ONLY). No automatic install approval.',
    ])+'\n'
    OUT.write_text(report)
    print(report)
    print('UPLOAD:',OUT)

if __name__=='__main__':
    try:main()
    except (ValueError,OSError,AssertionError) as e:raise SystemExit(str(e)) from None
