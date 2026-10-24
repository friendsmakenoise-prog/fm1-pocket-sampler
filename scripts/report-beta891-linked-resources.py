#!/usr/bin/env python3
"""Independent read-only FM-1_783 final ELF vs packaged FWSC resource audit.

Never flashes hardware or modifies firmware. Reconstructs linked app from final
JieLi ELF, verifies all packaging changes using exact offsets identified in the
SHA-pinned uploaded review firmware, and measures final linked RAM usage.
"""
from __future__ import annotations
import hashlib
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
ELF=BUILD/'bboy_beta43.elf'
CACHE=BUILD/'bboy_beta43.bin'
MAIN=BUILD/'beta43_src/bboy_beta43.c'
CTRL=TOOLS/'beta891_home_save_controls.py'
INCLUDE=BUILD/'beta43_src/bb71_stage_d.c'
FWSC=BUILD/'FM1_BBoy_Beta891_HomeSave_FM-1_783_REVIEW_ONLY.fwsc'
OUT=BUILD/'Beta891_Linked_Resources_FINAL.txt'
EXPECTED_FIRMWARE='7f1f8a5e2127cbbf7b1053b6b8c19345aa26d0bcf6cdad72451b5e5924d320b3'
EXPECTED_MAIN='c978a47a2a76aa5ab465be2b121aa3d275461388c27d47c30b884e627b9c546c'
EXPECTED_FX='cbbe59c1deed6577f6702023cb57b09eb8a06c75d35f54978f78d06cbf028d95'
EXPECTED_BANK='98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62'
SRC_ID=b'FM-1_994';FW_ID=b'FM-1_783'
APP_SLOT=581564
BANK_AT=0x4873b
BANK_SIZE=230400
CAPTION_AT=0x8188e
CAPTION_BEFORE=b'MONO 1 NOTE\x00'
CAPTION_AFTER=b'CLEAR TRACK\x00'
OLD_CAPTION=b'POLY 2 NOTES\x00'
NEW_CAPTION=b'POLY 6 NOTES\x00'
PRODUCT_SITES=((0x812a4,b'BETA 4.3.2 '),(0x81d42,b'IDENTITY '))
TAIL=17268
BASE_RAM=95600
BASE_FAST=2784

def sha(x):return hashlib.sha256(x).hexdigest()
def require(ok,message):
    if not ok:raise ValueError('STOP: '+message)
def diff(a,b,base=0):
    for i,(v,w) in enumerate(zip(a,b)):
        if v!=w:return f'first difference 0x{base+i:05X}: linked 0x{v:02X}, FWSC 0x{w:02X}'
    return f'lengths {len(a)} / {len(b)}'

def compare_compiled_to_fwsc(compiled:bytes,app:bytes):
    require(len(app)==APP_SLOT and len(compiled)==APP_SLOT-TAIL,
            'wrong final application image dimensions')
    require(app[len(compiled):]==b'\xff'*TAIL,'unexpected non-FF app tail bytes')
    require(compiled.count(SRC_ID)==2 and compiled.count(FW_ID)==0,
            'raw ELF compiler identities incorrect')
    require(app.count(FW_ID)==2 and app.count(SRC_ID)==0,
            'FWSC identity records incorrect')
    require(BANK_AT+BANK_SIZE<=len(compiled),'bank spans past linked app')
    require(sha(app[BANK_AT:BANK_AT+BANK_SIZE])==EXPECTED_BANK,
            'not the pinned custom three-track sample bank')
    require(compiled.count(b'FM 6 NOTES\x00')==1,
            'compiled FM voice-count caption unexpectedly changed')
    candidate=OLD_CAPTION if compiled.count(OLD_CAPTION)==1 else NEW_CAPTION
    require(compiled.count(candidate)==1 and compiled.find(candidate)==CAPTION_AT,
            'linked caption not uniquely at pinned FM-1_783 site')
    require(compiled[CAPTION_AT-len(CAPTION_BEFORE):CAPTION_AT]==CAPTION_BEFORE and
            app[CAPTION_AT-len(CAPTION_BEFORE):CAPTION_AT]==CAPTION_BEFORE,
            'preceding caption or terminating zero differs')
    following=CAPTION_AT+len(NEW_CAPTION)
    require(compiled[following:following+len(CAPTION_AFTER)]==CAPTION_AFTER and
            app[following:following+len(CAPTION_AFTER)]==CAPTION_AFTER,
            'following caption differs')
    require(app[CAPTION_AT:following]==b'\x00'*len(NEW_CAPTION),
            'linked caption not suppressed correctly in FWSC')
    transformed=bytearray(compiled)
    transformed[CAPTION_AT:following]=b'\0'*len(NEW_CAPTION)
    for site,prefix in PRODUCT_SITES:
        require(transformed[site-len(prefix):site]==prefix and
                app[site-len(prefix):site]==prefix,
                'firmware identity prefix incorrect at 0x%X'%site)
        require(transformed[site:site+8]==SRC_ID and app[site:site+8]==FW_ID,
                'identity transformation incorrect at 0x%X'%site)
        transformed[site:site+8]=FW_ID
        require(not BANK_AT<=site<BANK_AT+BANK_SIZE,'identity in bank area')
    require(transformed[:BANK_AT]==app[:BANK_AT],
            'unexpected FWSC change before sample bank: '+diff(transformed[:BANK_AT],app[:BANK_AT]))
    bank_end=BANK_AT+BANK_SIZE
    require(transformed[bank_end:]==app[bank_end:len(compiled)],
            'unexpected FWSC change after sample bank: '+diff(transformed[bank_end:],app[bank_end:len(compiled)],bank_end))
    return True

def join_elf_sections(sections,symbols,symval,app_xip):
    result=bytearray(sections['.text'])
    require(result[:4]==bytes.fromhex('04818000'),'ELF entry stub is unexpected')
    for name,loadsymbol in (('.ram_text','_rt_load'),('.data','_data_load')):
        data=sections.get(name,b'')
        if not data:continue
        gap=symval(symbols,loadsymbol)-app_xip-len(result)
        require(gap>=0,'ELF section '+name+' overlaps earlier section')
        result.extend(b'\xff'*gap)
        result.extend(data)
    result.extend(b'\xff'*(-len(result)%4))
    require(0<len(result)<=APP_SLOT,'linked ELF app exceeds reserved application slot')
    return bytes(result)

def reconstruct_final_elf():
    # Use JieLi tools from the original pinned builder, not host objdump.
    import build_beta35 as build
    symbols=build.base.tc('common/bin/objdump','-t',ELF)
    sections={}
    with tempfile.TemporaryDirectory(prefix='bb89_readonly_',dir=BUILD) as folder:
        for name in ('.text','.ram_text','.data'):
            out=Path(folder)/(name[1:]+'.bin')
            build.base.tc('common/bin/objcopy','-O','binary','-j',name,ELF,out)
            sections[name]=out.read_bytes() if out.exists() else b''
    compiled=join_elf_sections(sections,symbols,build.base.symval,build.base.APP_XIP)
    ram=build.base.symval(symbols,'_bss_end')-build.base.RAM_ORIGIN
    fast=build.base.symval(symbols,'_rt_end')-build.base.symval(symbols,'_rt_start')
    return compiled,ram,fast

def main():
    for p in (ELF,MAIN,INCLUDE,FWSC,CTRL):
        require(p.is_file(),'missing final build artifact '+str(p))
    fw=FWSC.read_bytes();src=MAIN.read_bytes();fx=INCLUDE.read_bytes()
    require(sha(fw)==EXPECTED_FIRMWARE,'unexpected FM-1_783 firmware SHA256')
    require(sha(src)==EXPECTED_MAIN,'main FM-1_783 source altered')
    require(sha(fx)==EXPECTED_FX,'FX Stage D source altered')
    import beta891_home_save_controls as save_ctrl
    require(save_ctrl.sha(src.decode('utf-8'))==save_ctrl.TARGET_SHA and save_ctrl.TARGET_SHA==EXPECTED_MAIN,
            'SAVE patch source fingerprint mismatch')
    require(save_ctrl.sha(save_ctrl.shadow(src.decode('utf-8')))==save_ctrl.PARENT_SHA,
            'SAVE patch not reversible to exact FM-1_782 main source')
    from beta71_stage_d_finalize import inspect
    logical,outer,region,jlfs,app=inspect(fw,FW_ID.decode())
    require(len(app)==APP_SLOT and app.count(FW_ID)==2,'bad app slot or firmware identities')
    for marker in (b'BB783 SAVE HOME RAM SNAPSHOT 783',b'BB89 FULL FX PROJECT RECALL 782',b'BB882 FIVE SECOND TAIL FADE 781',
                   b'BB881 WET OUTPUT DECLICK 780',b'BB87 DUAL COMP 773',
                   b'BBOY RAM MUSICAL STATE 71 STAGE D',b'BBOY COMPLETE MUSICAL ARP 721'):
        require(app.count(marker)==1,'missing or duplicate linked marker: '+str(marker))
    require(b'#define BB71D_MIX_LEGACY_LEN' in fx and b'BB71D_MIX_LEN==78u' in fx,
            'FX project format source changed')
    compiled,ram,fast=reconstruct_final_elf()
    compare_compiled_to_fwsc(compiled,app)
    cache_status=('MATCH' if CACHE.is_file() and CACHE.read_bytes()==compiled else
                  'STALE / NOT FINAL ELF' if CACHE.is_file() else 'NOT PRESENT')
    require(0<ram<=98304 and 0<=fast<=24576,'final ELF RAM/fast code limits exceeded')
    require(abs(ram-BASE_RAM)<=128,'unexpected RAM delta relative to FM-1_782')
    require(abs(fast-BASE_FAST)<=128,'unexpected fast-RAM delta relative to FM-1_782')
    actual_tail=len(app)-len(app.rstrip(b'\xff'))
    require(actual_tail==TAIL and actual_tail>=16384,'16KiB app reserve violated')
    lines=[
        'FM-1 B-BOY BETA 8.9.1 / FM-1_783 — FINAL LINKED-ELF RESOURCE AUDIT',
        'READ ONLY: no firmware rebuild, USB, device connection or flash writes.',
        'Final ELF: '+str(ELF.relative_to(ROOT)),
        'Final ELF SHA256: '+sha(ELF.read_bytes()),
        'Reconstructed linked app SHA256: '+sha(compiled),
        'Cached bboy_beta43.bin: '+cache_status,
        'Raw linked app bytes: '+str(len(compiled)),
        'FWSC SHA256: '+sha(fw),
        'Main source SHA256: '+sha(src),
        'FX Stage D source SHA256: '+sha(fx),
        'FM-1_783 HOME SAVE source changes: exact and reversible',
        'Compiled -> packaged image changes ONLY: 13-byte historical caption, two product IDs, pinned 230400-byte A/B/C bank: PASS',
        'Historical caption start: 0x%X (preceding and following labels intact)'%CAPTION_AT,
        'FWSC identity positions: '+', '.join('0x%X'%s for s,_ in PRODUCT_SITES),
        'Sample bank: 230400 bytes, SHA256 '+EXPECTED_BANK,
        'All inherited DSP/project markers and new HOME SAVE marker: PASS',
        'SAVE button source transform and exact FM-1_782 reverse shadow: PASS',
        f'Application free tail: {actual_tail} bytes (16 KiB reserve + {actual_tail-16384} spare)',
        f'FINAL LINKED RAM data+bss: {ram} / 98304 bytes',
        f'FINAL LINKED fast-code RAM: {fast} / 24576 bytes',
        f'Static RAM change versus audited FM-1_782: {ram-BASE_RAM:+d} bytes',
        f'Fast-code change versus audited FM-1_782: {fast-BASE_FAST:+d} bytes',
        'NOTE: Companion firmware allowlist is not updated; DO NOT project-sync yet.',
        'NOT TESTED: hardware CPU/timing, USB transfers, physical playback, save/recall runtime.',
        'RESULT: FM-1_783 FINAL LINKED RESOURCE AUDIT PASS',
    ]
    OUT.write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
    print('UPLOAD:',OUT)

if __name__=='__main__':
    try:main()
    except (ValueError,OSError,AssertionError) as exc:raise SystemExit(str(exc)) from None
