#!/usr/bin/env python3
"""BK11D read-only ROM-bank proof for FM808, no NOR allocation or flasher.

Does NOT package a firmware image. Source-only by default. Optional --link
uses the identical pinned FM808 JieLi linker and stock flash geometry.
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SRC_REL='hardware/ac791n/build/stagebk9_factory_free/StageBK9_FM808_FACTORY_FREE_REVIEW_ONLY.c'
IMG_REL='hardware/ac791n/build/stagebk11_dx7_offline/BK11_Lean50_NOR_LAYOUT_FIXTURE_DO_NOT_FLASH.bin'
FRAG_REL='hardware/ac791n/project/stagebk9_nor_abc_playback.c'
BMOD='hardware/ac791n/project/bk11b_bank.c'
BHDR='hardware/ac791n/project/bk11b_bank.h'
OUT_REL='hardware/ac791n/build/stagebk11d_rom_bridge'
PIN_SOURCE='b4cb5c6ece21d9c06d72445de231588f75f0faa411b108f60da95f6ba9a9f607'
PIN_FRAGMENT='e4bddeec9421ce2313cffefc696247a97cd2aa00ae744938b1a5b9ddb92c3247'
PIN_IMAGE='4b985477ea94207e822fa6b09a49131cabc3ebac1d3cbf6d66954679d7c5f1d8'
MARK='BK11D-ROM-BANK-DX7-READONLY-REVIEW'
NEW_HEADER='BK11D_ROM_BANK_TEST_IMAGE_DO_NOT_FLASH.h'
NEW_SOURCE='BK11D_FM808_ROM_BANK_SOURCE_ONLY_DO_NOT_FLASH.c'
class Stop(Exception): pass
def need(cond, msg):
    if not cond:raise Stop(msg)
def sha(data:bytes):return hashlib.sha256(data).hexdigest()
def pathbytes(root, relative):
    p=root/relative
    need(p.is_file() and not p.is_symlink(),f'missing/symlinked input {relative}')
    return p.read_bytes()
def replace1(src: str, a: str, b: str, why: str):
    need(src.count(a)==1, f'{why}: expected one exact anchor, found {src.count(a)}')
    return src.replace(a,b,1)
def transform(src:str)->str:
    """Change only VCED reconstruction, leave all rest of FM808 source unchanged."""
    for line in ('#include "stagebk9_nor_abc_playback.c"',
                 '#include "stagebe_bbu_flash_adapter.c"',
                 '#include "stagebi_provisioner_service.c"',
                 '#define BB54_COMPACT_COUNT 50u',
                 'bk9_check_slots_before_audio();'):
        need(src.count(line)==1,'critical FM808 source anchor changed '+line)
    declaration='_Static_assert(sizeof(BB54_PACKED)==6400u,"FM1 Lean50 VMEM bank length");'
    inject='''
/* BK11D source-only ROM-bank bridge: test input is immutable app const data.
 * The on-device NOR address remains UNALLOCATED. No writes or HAL accesses.
 * Keep original 50 voices for a failure-safe proof, not as a final two-copy bank.
 */
#include "bk11b_bank.c"
#include "BK11D_ROM_BANK_TEST_IMAGE_DO_NOT_FLASH.h"
static const char bk11d_marker[] __attribute__((used)) =
    "BK11D-ROM-BANK-DX7-READONLY-REVIEW";
static bk11b_bank bk11d_bank;
static void bk11d_prepare_before_audio(void)
{
    (void)bk11b_bank_validate(bk11d_image, sizeof(bk11d_image), &bk11d_bank);
}
'''
    src=replace1(src,declaration,declaration+inject,'bank decoder insertion')
    begin='''    b=BB54_PACKED[bb54_slot_for_index(idx)];
    for(op=0u;op<6u;op++){'''
    replacement='''    b=BB54_PACKED[bb54_slot_for_index(idx)];
    /* If the authenticated external-format bank is present, decode it.
     * Otherwise retain FM808's exact working compact-voice decoder. */
    if(!bk11d_bank.valid ||
       bk11b_bank_decode(&bk11d_bank, (unsigned)idx+1u, v)!=0){
    for(op=0u;op<6u;op++){'''
    src=replace1(src,begin,replacement,'voice decoder bridge')
    after='''    for(i=0u;i<10u;i++)v[145u+i]=b[118u+i];
    /* Human-friendly 001..128 label'''
    repl='''    for(i=0u;i<10u;i++)v[145u+i]=b[118u+i];
    }
    /* Human-friendly 001..128 label'''
    src=replace1(src,after,repl,'decoder fallback closure')
    # The exact boot line resides after BK9 checked XIP sample slots and before bb_audio_init.
    # Anchor the function-call line. A separate, deeply indented OTA
    # restart call also exists; never insert the integrity gate there.
    boot_pattern=r'(?m)^    bb_audio_init\(\);[ \t]*$'
    need(len(re.findall(boot_pattern,src))==1,
         'single startup-only bb_audio_init() line not found')
    src=re.sub(boot_pattern,
       '    bk11d_prepare_before_audio(); /* immutable app-bank integrity gate */\n    bb_audio_init();',
       src,count=1)
    need(src.count(MARK)==1, 'review-only source identity marker missing/duplicate')
    return src

def image_header(img:bytes)->str:
    need(len(img)==8192 and sha(img)==PIN_IMAGE,'BK11 image has wrong length/hash')
    # The BK11B parser does full CRC, SHA, map, and FF padding validation at boot.
    lines=['/* Generated from BK11 authenticated fixture. NO NOR ADDRESS. DO NOT FLASH. */',
           '#ifndef BK11D_ROM_BANK_TEST_IMAGE_H','#define BK11D_ROM_BANK_TEST_IMAGE_H',
           'static const uint8_t bk11d_image[8192] = {']
    for i in range(0,len(img),16):
        lines.append('    '+','.join(str(x) for x in img[i:i+16])+',')
    lines.extend(['};','#endif',''])
    return '\n'.join(lines)

def check_sources(root:Path):
    source=pathbytes(root,SRC_REL)
    need(sha(source)==PIN_SOURCE,'FM808 generated source SHA mismatch; STOP rather than patch unknown build')
    need(sha(pathbytes(root,FRAG_REL))==PIN_FRAGMENT,'FM808 sample playback fragment SHA mismatch')
    image=pathbytes(root,IMG_REL)
    need(len(image)==8192 and sha(image)==PIN_IMAGE,'BK11 test bank image differs from independent report')
    for p in (BMOD,BHDR):
        _=pathbytes(root,p)
    module=pathbytes(root,BMOD).decode('utf-8')
    # BK11B is source-included in a single firmware TU; never collide with Stage BG le32.
    for old in ('le32','crc32_bytes','rr','k256','sha256_block','sha256_bytes'):
        need(re.search(r'\b'+old+r'\b',module) is None, 'BK11B private helper not namespaced: '+old)
    for mark in ('int bk11b_bank_validate(', 'int bk11b_bank_decode(',
                 'bk11b_sha256_bytes(map,128u+6400u,digest);', 'for(i=6592u;i<BK11B_IMAGE_BYTES;i++)'):
        need(module.count(mark)==1,'BK11B reader source contract changed '+mark)
    return source.decode('utf-8'),image

def prepare(root:Path, link:bool=False)->dict:
    src,image=check_sources(root)
    out=root/OUT_REL
    out.mkdir(parents=True,exist_ok=True)
    raw=transform(src)
    hdr=image_header(image)
    dest=out/NEW_SOURCE; destination_header=out/NEW_HEADER
    # Reproducible, source-only generated test inputs, never replace FM808 source.
    dest.write_text(raw,encoding='utf-8')
    destination_header.write_text(hdr,encoding='utf-8')
    report={
        'stage':'BK11D','result':'SOURCE-ONLY ROM-BANK INTEGRATION PREPARED',
        'source_parent':'FM808 exact pinned BK9 build','source_sha256':PIN_SOURCE,
        'fragment_sha256':PIN_FRAGMENT,'bank_image_sha256':PIN_IMAGE,
        'generated_source_sha256':sha(dest.read_bytes()),
        'generated_header_sha256':sha(destination_header.read_bytes()),
        'source_integrated_using':'BK11B validated 8KiB ROM test image; fall back to FM808 ROM voices on failure',
        'physical_nor_bank_address':None,'nor_ownership_established':False,
        'device_access':False,'hardware_modified':False,'nor_writes':False,
        'firmware_packaged':False,'firmware_flashing_approved':False,
        'original_fm808_build_source_modified':False,
        'NOTE':'Temporary ROM fixture duplicates voices intentionally for source/link proof only; no user-slot NOR allocation.'
    }
    if link:
        # Reuse strict FM808 known-good linker gates and report, only compile/link.
        sys.path.insert(0,str(root/'scripts'))
        import stagebk9_factory_free as bk9
        assert (bk9.NEW=='FM-1_808') and bk9.MARK==b'STAGEBK9-FM808-FACTORY-FREE-ABC-NOR'
        linked={}
        bk9.actual_link(root,out,dest,linked)
        need(linked.get('result')=='JIELI LINK PASS — REVIEW ONLY — NO FLASH',
             'JieLi linker did not return expected successful review-only result')
        app=pathbytes(root,str((out/'StageBK9_FM808_APP_LINK_ONLY.bin').relative_to(root)))
        need(app.count(MARK.encode())==1,'BK11D review marker missing in actual linked app')
        need(app.count(b'BK11')>=1,'BK11 test-bank image not linked')
        report.update(result='JIELI LINK PASS — NO FWSC, NO FLASH',
                      **{k:v for k,v in linked.items() if k in ('linked_app_bytes','app_padding_bytes',
                         'ram_data_bss','ram_remaining','fast_ram','linked_app_sha256','linked_elf_sha256')})
    report_file=out/'BK11D_ROM_Bank_Review_Report.json'
    report_file.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('PASS BK11D:',report['result'])
    print('PASS: pinned FM808, BK9 sample router, BK11 bank fixture and BK11B parser')
    print('PASS: source-only bridge with ROM fallback; no NOR addresses, writes or firmware package')
    print('REPORT:',report_file)
    return report

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=ROOT)
    parser.add_argument('--link',action='store_true',help='optional native JieLi review-only link; no firmware package')
    args=parser.parse_args(argv)
    try:
        prepare(args.repo.resolve(),args.link)
        return 0
    except (Stop,RuntimeError,ValueError,KeyError,OSError,AssertionError) as exc:
        print('STOP BK11D:',exc)
        return 1
if __name__=='__main__':raise SystemExit(main())
