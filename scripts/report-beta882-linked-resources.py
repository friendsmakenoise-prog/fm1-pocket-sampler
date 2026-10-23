#!/usr/bin/env python3
"""Read-only FM-1_781 final-link ELF and FWSC byte-integrity audit (FIX 5).

For the proven project build path:
  994 raw linker image -> exact 2/6-note caption fix + hide caption
  -> firmware identity repack at two pinned sites -> 230400-byte A/B/C carry
  -> signed/CRC-checked AC791N FWSC.

NO building, modifying images, uploading, flashing, device connections, or
physical flash reads/writes. Fail closed on unexpected byte modifications.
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
ELF=BUILD/'bboy_beta43.elf'  # FINAL ELF -- NEVER bboy_beta35.elf
IMAGE=BUILD/'bboy_beta43.bin'
SOURCE=BUILD/'beta43_src/bboy_beta43.c'
FWSC=BUILD/'FM1_BBoy_Beta882_TailTune_FM-1_781_REVIEW_ONLY.fwsc'
OUT=BUILD/'Beta882_Linked_Resources_VERIFIED.txt'
EXPECTED_FW='22c8f89f1c23d1e4a87028b8a6a1e127828e3a2e4ddfdd06f8d771d11199e55b'
EXPECTED_SOURCE='610b515305939ccfb39df7004e9e9a8a07d9bb89ab8811ed624f61e467f02e2f'
EXPECTED_BANK='98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62'
COMPILER_ID=b'FM-1_994'
FWSC_ID=b'FM-1_781'
APP_SLOT=581564
BANK_OFFSET=0x484bb
BANK_BYTES=230400
CAPTION_OFFSET=0x81612
CAPTION_PREVIOUS=b'MONO 1 NOTE\x00'
CAPTION_FOLLOWING=b'CLEAR TRACK\x00'
EXPECTED_APP_FREE=17908
OLD_CAPTION=b'POLY 2 NOTES\x00'
NEW_CAPTION=b'POLY 6 NOTES\x00'
SIX_NOTE=b'FM 6 NOTES\x00'
IDENTITIES=((0x81024,b'BETA 4.3.2 '),(0x81ac6,b'IDENTITY '))
BASELINE_780_RAM=95552
BASELINE_780_FAST=2784

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def require(ok:bool,msg:str):
    if not ok:raise ValueError('STOP: '+msg)

def first_diff(a:bytes,b:bytes,offset:int=0)->str:
    for i,(x,y) in enumerate(zip(a,b)):
        if x!=y:return f'offset 0x{offset+i:05X}: linked 0x{x:02X}, packaged 0x{y:02X}'
    if len(a)!=len(b):return f'length mismatch at 0x{offset+min(len(a),len(b)):05X}'
    return 'unknown'

def compare_linked_to_fwsc(raw:bytes,app:bytes)->dict:
    """Prove byte identity outside 13-byte caption, two IDs and pinned bank.

    All location values are independently pinned to uploaded FM-1_781 image,
    and the full bank's SHA-256 is checked independently in main().
    """
    require(len(app)==APP_SLOT,'unexpected application slot length')
    require(0<len(raw)<=len(app),'invalid linked application length')
    require(len(raw)==len(app.rstrip(b'\xff')),
            'compiled .bin size does not agree with final FM-1_781 used bytes')
    require(BANK_OFFSET+BANK_BYTES<=len(raw),'ROM bank exceeds compiled app')
    require(raw.count(COMPILER_ID)==2 and raw.count(FWSC_ID)==0,
            'compiled image has unexpected identity string count')
    require(app.count(FWSC_ID)==2 and app.count(COMPILER_ID)==0,
            'packaged image has unexpected identity string count')
    require(raw.count(SIX_NOTE)==1,'original 6-note FM page marker missing/ambiguous')
    olds=raw.count(OLD_CAPTION);news=raw.count(NEW_CAPTION)
    require((olds,news) in ((1,0),(0,1)),'linked old FM caption unexpected or duplicated')
    caption_at=raw.index(OLD_CAPTION if olds else NEW_CAPTION)
    require(caption_at==CAPTION_OFFSET,
            'final ELF caption location unexpected: linked 0x%05X, pinned 0x%05X' %
            (caption_at,CAPTION_OFFSET))
    # Previous FIX4 accidentally used the immediately preceding NUL terminator
    # as the start of the suppressed caption. The 781 firmware has a 14-byte
    # apparent zero run: 1 byte belongs to MONO 1 NOTE, and ONLY the following
    # 13 bytes belong to POLY 2/6 NOTES. Pin both neighbouring intact strings.
    start=caption_at-len(CAPTION_PREVIOUS)
    after=caption_at+len(NEW_CAPTION)
    require(start>=0 and raw[start:caption_at]==CAPTION_PREVIOUS and
            app[start:caption_at]==CAPTION_PREVIOUS,
            'caption predecessor/terminator differs between final ELF and FWSC')
    require(raw[after:after+len(CAPTION_FOLLOWING)]==CAPTION_FOLLOWING and
            app[after:after+len(CAPTION_FOLLOWING)]==CAPTION_FOLLOWING,
            'caption successor differs between final ELF and FWSC')
    require(app[CAPTION_OFFSET:CAPTION_OFFSET+len(NEW_CAPTION)]==b'\x00'*len(NEW_CAPTION),
            'historical caption not suppressed in packaged FWSC')
    out=bytearray(raw)
    out[CAPTION_OFFSET:CAPTION_OFFSET+len(NEW_CAPTION)]=b'\x00'*len(NEW_CAPTION)
    sites=[]
    for pos,label in IDENTITIES:
        require(pos>=len(label) and pos+8<=len(raw),'identity site outside app')
        require(out[pos-len(label):pos]==label and app[pos-len(label):pos]==label,
                'identity prefix changed at 0x%05X'%pos)
        require(out[pos:pos+8]==COMPILER_ID and app[pos:pos+8]==FWSC_ID,
                'unexpected identity relabelling at 0x%05X'%pos)
        require(not BANK_OFFSET<=pos<BANK_OFFSET+BANK_BYTES,
                'identity overlaps sample region')
        out[pos:pos+8]=FWSC_ID
        sites.append('0x%05X'%pos)
    require(bytes(out).count(FWSC_ID)==2 and COMPILER_ID not in out,
            'identity postlink replay did not result in exactly two target identities')
    require(out[:BANK_OFFSET]==app[:BANK_OFFSET],
            'compiled/FWSC bytes differ before bank: '+first_diff(out[:BANK_OFFSET],app[:BANK_OFFSET]))
    end=BANK_OFFSET+BANK_BYTES
    require(out[end:]==app[end:len(raw)],
            'compiled/FWSC bytes differ after bank: '+first_diff(out[end:],app[end:len(raw)],end))
    require(app[len(raw):]==b'\xff'*(len(app)-len(raw)),
            'non-FF bytes found beyond final compiled app')
    return {'caption_site':'0x%05X'%caption_at,'identity_sites':sites,
            'old_caption_seen':olds==1,'compiled_bytes':len(raw)}

def join_elf_sections(sections:dict, symbols:str, symval, app_xip:int)->bytes:
    """Reconstruct the linker output exactly as build_beta35.build_app().

    Uses the actual final ELF rather than a potentially stale, separately
    generated bboy_beta43.bin in the build directory. Read-only in-memory join.
    """
    text=sections.get('.text',b'')
    require(text.startswith(bytes.fromhex('04818000')), 'ELF .text entry stub invalid')
    result=bytearray(text)
    for name,loadsym in (('.ram_text','_rt_load'),('.data','_data_load')):
        data=sections.get(name,b'')
        if not data:continue
        at=symval(symbols,loadsym)
        gap=at-app_xip-len(result)
        require(gap>=0,'ELF '+name+' overlaps compiled image')
        result+=b'\xff'*gap+data
    result+=b'\xff'*(-len(result)%4)
    require(0<len(result)<=APP_SLOT,'reconstructed ELF application exceeds fixed slot')
    return bytes(result)


def reconstruct_final_elf():
    """Read final ELF sections with the inherited pinned JieLi toolchain.

    Temporary extracted sections are created ONLY in the existing build folder
    for compatibility with Docker-relative tool paths, and removed at exit.
    No firmware/source/build outputs are overwritten.
    """
    import build_beta35 as build
    symbols=build.base.tc('common/bin/objdump','-t',ELF)
    sections={}
    with tempfile.TemporaryDirectory(prefix='bb882_elf_audit_',dir=BUILD) as scratch:
        for name in ('.text','.ram_text','.data'):
            destination=Path(scratch)/(name[1:]+'.bin')
            build.base.tc('common/bin/objcopy','-O','binary','-j',name,ELF,destination)
            sections[name]=destination.read_bytes() if destination.exists() else b''
    compiled=join_elf_sections(sections,symbols,build.base.symval,build.base.APP_XIP)
    ram=build.base.symval(symbols,'_bss_end')-build.base.RAM_ORIGIN
    fast=build.base.symval(symbols,'_rt_end')-build.base.symval(symbols,'_rt_start')
    return compiled,ram,fast


def main():
    for path in (FWSC,SOURCE,ELF):
        require(path.is_file(),'missing final build artifact '+str(path))
    fw=FWSC.read_bytes();src=SOURCE.read_bytes()
    require(sha(fw)==EXPECTED_FW,'FM-1_781 firmware SHA-256 mismatch')
    require(sha(src)==EXPECTED_SOURCE,'FM-1_781 source SHA-256 mismatch')
    from beta71_stage_d_finalize import inspect
    _,members,_,jlfs,app=inspect(fw,FWSC_ID.decode())
    require(len(app)==APP_SLOT and app.count(FWSC_ID)==2,'app identity or slot invalid')
    for token in (b'BB882 FIVE SECOND TAIL FADE 781',b'BB881 WET OUTPUT DECLICK 780',
                  b'BB87 DUAL COMP 773',b'BB77 SHARED FX1 ULAW DELAY 762'):
        require(app.count(token)==1,'missing/duplicate DSP audit marker '+str(token))
    bank=app[BANK_OFFSET:BANK_OFFSET+BANK_BYTES]
    require(sha(bank)==EXPECTED_BANK,'custom sample bank not byte-identical')
    for token in (b'#define BB77_RING 2560u',b'bb77_tail=220500u;',
                  b'if(next>78)next=78;',b'if(bb74_feedback>78u)',
                  b'if(!bb77_frame_send && bb77_tail<16384u)'):
        require(src.count(token)==1,'expected source control missing/duplicate: '+str(token))
    require(b'bb78_output_mix' not in src,'Beat Repeat audio engine unexpectedly returned')
    image,ram,fast=reconstruct_final_elf()
    # Must pass the complete byte-for-byte comparison against the decoded,
    # SHA-pinned final firmware, outside exactly the authorised post-link edits.
    v=compare_linked_to_fwsc(image,app)
    cached_sha=sha(IMAGE.read_bytes()) if IMAGE.is_file() else 'not present'
    cached_status=('MATCH' if IMAGE.is_file() and IMAGE.read_bytes()==image else
                   'STALE / NOT FINAL ELF' if IMAGE.is_file() else 'NOT PRESENT')
    require(0<ram<=96*1024,'final linked data+bss exceeds 96 KiB bound')
    require(0<=fast<=0x6000,'final linked fast code exceeds 24 KiB bound')
    require(abs(ram-BASELINE_780_RAM)<=128,'unexpected RAM change from FM-1_780')
    require(abs(fast-BASELINE_780_FAST)<=128,'unexpected fast code change from FM-1_780')
    tail=len(app)-len(app.rstrip(b'\xff'))
    require(tail==EXPECTED_APP_FREE,'FM-1_781 reserve differs from audited image')
    require(tail>=16384,'16 KiB application reserve not retained')
    lines=[
        'FM-1 B-BOY BETA 8.8.2 / FM-1_781 — FINAL LINKED RESOURCE AUDIT',
        'READ-ONLY: no builds, no firmware changes, no device actions.',
        'Final ELF: hardware/ac791n/build/bboy_beta43.elf',
        'Final ELF SHA256: '+sha(ELF.read_bytes()),
        'Freshly reconstructed final-ELF app SHA256: '+sha(image),
        'Cached bboy_beta43.bin: '+cached_status+', SHA256 '+cached_sha,
        'Raw linked app bytes: '+str(len(image)),
        'FM-1_781 FWSC SHA256: '+sha(fw),
        'Generated source SHA256: '+sha(src),
        'AC791N, two firmware identity records: PASS',
        'A/B/C 230400-byte sample bank SHA256: PASS',
        'Historical caption suppression at '+v['caption_site']+' (13 bytes; neighbouring labels preserved): PASS',
        'Pinned FM-1_994 -> FM-1_781 identity sites: '+', '.join(v['identity_sites'])+': PASS',
        'Fresh final ELF byte comparison outside bank/caption/identities: PASS',
        'Application free tail: %d bytes (16KiB protected reserve + %d spare)'%(tail,tail-16384),
        'FINAL LINKED RAM data+bss: %d / 98304 bytes'%ram,
        'FINAL LINKED fast-code RAM: %d / 24576 bytes'%fast,
        'RAM change versus audited FM-1_780: %+d bytes'%(ram-BASELINE_780_RAM),
        'Fast-code RAM change versus FM-1_780: %+d bytes'%(fast-BASELINE_780_FAST),
        'FM-1_781 boot and protected outer firmware sections separately audited.',
        'Hardware CPU load, timing, live USB and audible behaviour are not certified.',
        'RESULT: FINAL LINKED FM-1_781 RESOURCE AUDIT PASS',
    ]
    OUT.write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
    print('UPLOAD:',OUT)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,AssertionError) as exc:raise SystemExit(str(exc)) from None
