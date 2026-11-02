#!/usr/bin/env python3
"""Integrate NOR-ready DX7 selector into the EXACT FM808 source, ROM fallback.

A real JieLi SOURCE+LINK integration; NOT a ready-to-flash FM809, no NOR
allocation and no bank writes. This compiles production-path decision code,
not another custom-ROM fixture; existing FM808 voices remain in app ROM.
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT_REL='hardware/ac791n/build/stagebk11h_nor_reader'
SOURCE_REL='hardware/ac791n/build/stagebk9_factory_free/StageBK9_FM808_FACTORY_FREE_REVIEW_ONLY.c'
FRAGMENT_REL='hardware/ac791n/project/stagebk9_nor_abc_playback.c'
MODULE_REL='hardware/ac791n/project/bk11h_nor_bank.c'
BASE_MODULE_REL='hardware/ac791n/project/bk11b_bank.c'
PIN_SOURCE='b4cb5c6ece21d9c06d72445de231588f75f0faa411b108f60da95f6ba9a9f607'
PIN_FRAGMENT='e4bddeec9421ce2313cffefc696247a97cd2aa00ae744938b1a5b9ddb92c3247'
PIN_BK11B='69e6559cf6a1f1d72e74f23c65f5c67e389372c725559494864dae9b767b7a2d'
MARKER='BK11H-NOR-DX7-SELECTOR-NO-ADDRESS-NO-WRITES'
SOURCE_NAME='BK11H_FM808_NOR_SELECTOR_SOURCE_ONLY.c'
class Stop(RuntimeError):pass
def need(ok,msg):
    if not ok:raise Stop(msg)
def sha(data):return hashlib.sha256(data).hexdigest()
def input_bytes(root,rel):
    p=root/rel
    need(p.is_file() and not p.is_symlink(),'missing/symlinked input: '+rel)
    return p.read_bytes()
def replace1(s,a,b,name):
    need(s.count(a)==1,f'{name}: expected exactly one anchor, got {s.count(a)}')
    return s.replace(a,b,1)
def transform(s):
    for anchor in ('#include "stagebk9_nor_abc_playback.c"',
                   '#include "stagebi_provisioner_service.c"',
                   '#include "stagebe_bbu_flash_adapter.c"',
                   'bk9_check_slots_before_audio();',
                   '#define BB54_COMPACT_COUNT 50u'):
        need(s.count(anchor)==1,'FM808 critical component changed: '+anchor)
    declaration='_Static_assert(sizeof(BB54_PACKED)==6400u,"FM1 Lean50 VMEM bank length");'
    add='''
/* BK11H: NOR-facing DX7 bank selector. No new physical address or writes.
 * Existing compact ROM voices remain active until certified NOR mount. */
#include "bk11b_bank.c"
#include "bk11h_nor_bank.c"
static const char bk11h_marker[] __attribute__((used)) =
    "BK11H-NOR-DX7-SELECTOR-NO-ADDRESS-NO-WRITES";
'''
    s=replace1(s,declaration,declaration+add,'read-only bank modules')
    # Avoid work in the audio ISR, and preserve exactly the old decoder fallback.
    begin='''    b=BB54_PACKED[bb54_slot_for_index(idx)];
    for(op=0u;op<6u;op++){'''
    new='''    b=BB54_PACKED[bb54_slot_for_index(idx)];
    /* Bank selection was validated before audio init. Nothing mounts here. */
    if(!bk11h_decode_voice((unsigned)idx+1u,v)){
    for(op=0u;op<6u;op++){'''
    s=replace1(s,begin,new,'DX7 source decoder branch')
    end='''    for(i=0u;i<10u;i++)v[145u+i]=b[118u+i];
    /* Human-friendly 001..128 label'''
    newend='''    for(i=0u;i<10u;i++)v[145u+i]=b[118u+i];
    }
    /* Human-friendly 001..128 label'''
    s=replace1(s,end,newend,'stock decoder fallback closure')
    oldlabel='bb54_label[i+4u]=(char)((b[118u+i]>=97u && b[118u+i]<=122u)?(b[118u+i]-32u):b[118u+i]);'
    newlabel='bb54_label[i+4u]=(char)((v[145u+i]>=97u && v[145u+i]<=122u)?(v[145u+i]-32u):v[145u+i]);'
    s=replace1(s,oldlabel,newlabel,'custom patch name follows selected voice')
    bootpat=r'(?m)^    bb_audio_init\(\);[ \t]*$'
    need(len(re.findall(bootpat,s))==1,'exact startup audio initialization anchor changed')
    s=re.sub(bootpat,'    bk11h_prepare_before_audio(); /* fail-closed until NOR ownership certified */\n    bb_audio_init();',s,count=1)
    need(s.count(MARKER)==1,'missing integration marker')
    return s

def validate_inputs(root):
    raw=input_bytes(root,SOURCE_REL)
    need(sha(raw)==PIN_SOURCE,'FM808 source not exact audited build')
    need(sha(input_bytes(root,FRAGMENT_REL))==PIN_FRAGMENT,'FM808 NOR A/B/C playback changed')
    module=input_bytes(root,MODULE_REL).decode()
    base=input_bytes(root,BASE_MODULE_REL)
    need(sha(base)==PIN_BK11B,'BK11B native decoder differs from compiler-collision FIX2')
    for rel in ('hardware/ac791n/project/bk11h_nor_bank.h',
                'hardware/ac791n/project/bk11b_bank.h'):
        input_bytes(root,rel)
    for s in ('#define BK11H_STORAGE_OWNERSHIP_APPROVED 0u',
              '#define BK11H_PHYSICAL_BANK_BASE 0u',
              'void bk11h_prepare_before_audio(void)',
              'bk11b_bank_validate(image,bytes,&candidate)',
              'int bk11h_mount_nor(const bk11h_readonly_nor *flash)',
              '#error "BK11H: no NOR address may be assigned'):
        need(module.count(s)==1,'BK11H physical safety gate changed: '+s)
    for forbidden in ('fl_erase','fl_write','fl_prog','FL_FAR(fl_write',
                      'FM1_XIP(', '0xD9000u'):
        need(forbidden not in module,'unexpected NOR HAL or assumed bank address: '+forbidden)
    return raw.decode('utf-8')

def run(root,link=False):
    orig=validate_inputs(root)
    out=root/OUT_REL
    need(not out.is_symlink(),'symlinked build output prohibited')
    out.mkdir(parents=True,exist_ok=True)
    dest=out/SOURCE_NAME
    need(not dest.is_symlink(),'refusing symlinked generated source')
    src=transform(orig)
    dest.write_text(src)
    result={'stage':'BK11H','result':'SOURCE INTEGRATED — NOR-READY SELECTOR, FALLBACK TO FM808',
        'baseline':'FM808 pinned hardware source','fm808_source_sha256':PIN_SOURCE,
        'generated_source_sha256':sha(dest.read_bytes()),
        'bank_format':'BK11 8192-byte XIP image, CRC32/SHA256/map validated',
        'bank_backend':'BK11B C parser + BK11H single active immutable bank selector',
        'custom_patch_names_follow_selected_VCED':True,
        'stock_50_rom_patches_retained_as_fallback':True,
        'nor_address_allocated':False,'nor_ownership_approved':False,
        'physical_nor_read_enabled':False,'physical_nor_write_enabled':False,
        'hot_swap_enabled':False,'fwsc_packaged':False,'device_modified':False,
        'firmware_flash_approved':False,
        'next_gate':'Certify standalone 8KiB NOR region and update retention, then connect physical XIP and guarded bank provisioning'}
    if link:
        sys.path.insert(0,str(root/'scripts'))
        import stagebk9_factory_free as bk9
        need(bk9.NEW=='FM-1_808' and bk9.MARK==b'STAGEBK9-FM808-FACTORY-FREE-ABC-NOR',
             'known-good FM808 build contract changed')
        info={}
        bk9.actual_link(root,out,dest,info)
        need(info.get('result')=='JIELI LINK PASS — REVIEW ONLY — NO FLASH',
             'JieLi link did not pass all FM808 preservation gates')
        app=input_bytes(root,OUT_REL+'/StageBK9_FM808_APP_LINK_ONLY.bin')
        need(app.count(MARKER.encode())==1,'BK11H marker absent from linked app')
        need(info['ram_remaining']>=4000,'RAM safety margin under 4KiB')
        need(info.get('factory_audio_absent_in_linked_app') is True,
             'unexpected embedded sample audio')
        result.update(result='JIELI LINK PASS — NOR SELECTOR INTEGRATED — NO FWSC',
                      **{k:info[k] for k in ('linked_app_bytes','app_padding_bytes',
                             'ram_data_bss','ram_remaining','fast_ram','linked_app_sha256')})
    report=out/'BK11H_Integration_Status.json'
    report.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS BK11H:',result['result'])
    print('NO NOR WRITE / NO NOR ADDRESS / NO FLASH / FM808 UNCHANGED')
    print('STATUS:',report)
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',type=Path,default=ROOT)
    ap.add_argument('--link',action='store_true',help='optional real JieLi link; no FWSC package')
    args=ap.parse_args()
    try:run(args.repo.resolve(),args.link)
    except Exception as ex:
        print('STOP BK11H:',ex)
        return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
