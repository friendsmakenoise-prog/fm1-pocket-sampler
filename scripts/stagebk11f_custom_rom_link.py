#!/usr/bin/env python3
"""BK11F: source-only, review-only integration of a REAL imported DX7 bank.

This stage NEVER creates firmware packages and NEVER accesses a device/NOR.
It pins FM808, BK9 audio, BK11D's reviewed bridge, and the BK11E image.
A local JieLi link via --link is allowed for size / integration proof only.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_REL = 'hardware/ac791n/build/stagebk11f_custom_rom_link'
E_OUT = 'hardware/ac791n/build/stagebk11e_dx7_sysex_import'
BASE_PIN = '4b985477ea94207e822fa6b09a49131cabc3ebac1d3cbf6d66954679d7c5f1d8'
FIRST_CUSTOM_PIN = '5bb26f2e8ef14880e20a0728cad175c8e0843e12ca2aabb8279ede889f6c8ce2'
MARK = 'BK11F-CUSTOM-DX7-ROM-REVIEW-ONLY'
HEADER = 'BK11F_CUSTOM_BANK_ROM_IMAGE_DO_NOT_FLASH.h'
SOURCE = 'BK11F_CUSTOM_BANK_SOURCE_ONLY_DO_NOT_FLASH.c'
REPORT = 'BK11F_Custom_ROM_Link_Report.json'
LABEL_STOCK = '''bb54_label[i+4u]=(char)((b[118u+i]>=97u && b[118u+i]<=122u)?(b[118u+i]-32u):b[118u+i]);'''
LABEL_NEW = '''bb54_label[i+4u]=(char)((v[145u+i]>=97u && v[145u+i]<=122u)?(v[145u+i]-32u):v[145u+i]);'''
class Stop(Exception): pass

def need(condition:bool,why:str)->None:
    if not condition:raise Stop(why)

def sha(b:bytes)->str:
    return hashlib.sha256(b).hexdigest()

def read_regular(path:Path)->bytes:
    need(path.is_file() and not path.is_symlink(),'missing or symlinked file: '+str(path))
    return path.read_bytes()

def load_previous(root:Path):
    if str(root/'scripts') not in sys.path:sys.path.insert(0,str(root/'scripts'))
    import stagebk11d_rom_bridge_review as d
    import stagebk11e_dx7_sysex_import as e
    need(d.PIN_SOURCE=='b4cb5c6ece21d9c06d72445de231588f75f0faa411b108f60da95f6ba9a9f607',
         'BK11D changed its audited FM808 source pin')
    need(e.PIN_BASE==BASE_PIN and d.PIN_IMAGE==BASE_PIN,'BK11 base bank contract changed')
    need(d.MARK=='BK11D-ROM-BANK-DX7-READONLY-REVIEW','BK11D marker contract changed')
    return d,e

def validate_custom(root:Path, r:dict, image:bytes, baseline:bytes, e)->tuple[bytes,bytes,str]:
    need(isinstance(r,dict) and r.get('stage')=='BK11E','not a BK11E report')
    need(r.get('mode')=='CUSTOM DX7 SYX OFFLINE IMPORT', 'demo bank is not a custom import')
    need(r.get('result')=='PASS: YAMAHA DX7 SYSEX IMPORT AND NATIVE PARITY — OFFLINE ONLY',
         'BK11E report did not pass native parity')
    for k,v in [('newly_imported_voices_strictly_validated',True),
                ('firmware_modified',False),('firmware_flash_permitted',False),
                ('nor_address_allocated',False),('device_access',False),
                ('physical_nor_ownership_established',False),('bytes',8192),
                ('imported_voice_slots',32),('unchanged_stock_slots',18),
                ('different_from_original_voice_slots',32)]:
        need(r.get(k)==v,'BK11E report contract drift at '+k)
    need(sha(image)==r.get('image_sha256')==FIRST_CUSTOM_PIN,
         'custom bank image SHA does not match FIRST reviewed 5.syx import')
    need(sha(baseline)==BASE_PIN==r.get('baseline_bk11_sha256'),
         'baseline bank changed')
    ids, packed=e.validate_image(image)
    ids0, packed0=e.validate_image(baseline,base_pin=True)
    need(ids==ids0 and sha(ids)==r.get('id_map_sha256'),'preset ID map changed')
    need(packed[32*128:]==packed0[32*128:], 'original 18 voices were not preserved')
    need(sha(packed)==r.get('bank_sha256'),'packed bank SHA changed')
    changed=[i for i in range(50) if packed[128*i:128*(i+1)]!=packed0[128*i:128*(i+1)]]
    need(changed==list(range(32)),'custom import changed unexpected compact voice slots')
    ids_changed=[i+1 for i,slot in enumerate(ids) if slot in changed]
    need(ids_changed==r.get('changed_preset_ids'),'report preset IDs differ from image changes')
    need(isinstance(r.get('inputs'),list) and len(r['inputs'])==1 and
         r['inputs'][0].get('sha256')=='c14dd377752e3da5215dfaf3518101da107d79ad06baa640bdf422b56ddd853f',
         'not the verified sanitized 5.syx input')
    vced=b''.join(e.decode(packed[128*slot:128*(slot+1)]) for slot in ids if slot!=255)
    need(len(vced)==7750,'decoded DX7 bank length changed')
    # Native C parser independently validates the full original/custom image,
    # including SHA, CRC, canonical map, and exact 155B voice decode parity.
    actual=e.native_compare(image,vced)
    need(actual==r.get('native_c_vced_sha256'),'BK11E native VCED hash changed')
    # Verify custom voice label data will be present, not stale factory names.
    need(packed[118:128]!=packed0[118:128], 'first patch name did not change')
    return ids,packed,actual

def transform_firmware(original:str,d)->str:
    generated=d.transform(original)
    need(generated.count(LABEL_STOCK)==1,
         'old firmware label anchor missing/duplicate; do not silently retain factory patch names')
    generated=generated.replace(LABEL_STOCK,LABEL_NEW,1)
    oldheader='#include "BK11D_ROM_BANK_TEST_IMAGE_DO_NOT_FLASH.h"'
    need(generated.count(oldheader)==1,'old BK11D test image include count changed')
    generated=generated.replace(oldheader,'#include "'+HEADER+'"',1)
    oldmark='"'+d.MARK+'"'
    need(generated.count(oldmark)==1,'original BK11D source marker changed')
    generated=generated.replace(oldmark,'"'+MARK+'"',1)
    need(generated.count(LABEL_NEW)==1 and generated.count(MARK)==1,'BK11F integration contract invalid')
    need('bk11d_prepare_before_audio();' in generated and
         'bk11b_bank_decode(&bk11d_bank, (unsigned)idx+1u, v)' in generated,
         'reviewed BK11D audio startup/voice selection missing')
    return generated

def image_header(img:bytes,e)->str:
    e.validate_image(img)
    need(len(img)==8192 and sha(img)==FIRST_CUSTOM_PIN,'image is not pinned custom 5.syx bank')
    lines=[
      '/* BK11F imported DX7 custom bank, IMMUTABLE APP ROM TEST ONLY.',
      ' * No physical NOR address exists; never upload/flash this data file. */',
      '#ifndef BK11F_CUSTOM_ROM_FIXTURE_H',
      '#define BK11F_CUSTOM_ROM_FIXTURE_H',
      'static const uint8_t bk11d_image[8192] = {',
    ]
    for i in range(0,len(img),16):
        lines.append('    '+','.join(str(x) for x in img[i:i+16])+',')
    lines.extend(['};','#endif',''])
    return '\n'.join(lines)

def prepare(root:Path,report_file:Path,link:bool=False)->dict:
    d,e=load_previous(root)
    orig,baseline=d.check_sources(root)  # Exact FM808 + sample router + namespace check.
    require_rel=(root/E_OUT).resolve()
    need(report_file.is_file() and not report_file.is_symlink(),'missing BK11E report '+str(report_file))
    need(report_file.resolve().parent==require_rel,
         'BK11E report must be inside exact generated output folder')
    report_json=json.loads(read_regular(report_file))
    if isinstance(report_json,list):
        need(len(report_json)==1,'expected one BK11E result')
        report_json=report_json[0]
    need(isinstance(report_json,dict),'BK11E report format unexpected')
    img_path=root/E_OUT/('BK11E_DX7_'+FIRST_CUSTOM_PIN[:12]+'_OFFLINE_DO_NOT_FLASH.bin')
    reported_output=report_json.get('output_image')
    need(isinstance(reported_output,str) and Path(reported_output).name==img_path.name,
         'BK11E report points to a different image filename')
    image=read_regular(img_path)
    ids,packed,vced_sha=validate_custom(root,report_json,image,baseline,e)
    src=transform_firmware(orig,d)
    header=image_header(image,e)
    out=root/OUT_REL
    need(not out.is_symlink(),'refusing symlinked output directory')
    out.mkdir(parents=True,exist_ok=True)
    path_source=out/SOURCE;path_header=out/HEADER
    for p,blob in ((path_source,src.encode()),(path_header,header.encode())):
        need(not p.is_symlink(),'refuse symlinked output '+str(p))
        p.write_bytes(blob)
    result={
      'stage':'BK11F','result':'SOURCE-ONLY FIRST CUSTOM DX7 ROM BRIDGE PREPARED',
      'baseline_firmware':'FM808 known-good, unchanged',
      'source_sha256':d.PIN_SOURCE,'fragment_sha256':d.PIN_FRAGMENT,
      'custom_image_sha256':sha(image),'original_image_sha256':sha(baseline),
      'custom_vced_sha256':vced_sha,'imported_voice_count':32,'preserved_factory_voice_count':18,
      'changed_preset_ids':report_json['changed_preset_ids'],
      'source_sha256_generated':sha(path_source.read_bytes()),
      'header_sha256_generated':sha(path_header.read_bytes()),
      'custom_names_from_imported_vced':True,
      'fallback_to_original_rom_voices':True,
      'physical_nor_address':None,'nor_ownership_established':False,
      'nor_read_enabled':False,'nor_write_enabled':False,
      'device_access':False,'hardware_modified':False,
      'firmware_packaged':False,'firmware_flash_permitted':False,
      'no_app_geometry_changes':True,
      'warning':'This is a temporary ROM duplicate for compile/link PROOF, not a sample or patch hot-swap design.'
    }
    if link:
        # Reuse actual pinned FM808 JieLi link path. Never package FWSC.
        import stagebk9_factory_free as bk9
        need(bk9.NEW=='FM-1_808' and bk9.MARK==b'STAGEBK9-FM808-FACTORY-FREE-ABC-NOR',
             'FM808 linker import changed')
        linked={}
        bk9.actual_link(root,out,path_source,linked)
        need(linked.get('result')=='JIELI LINK PASS — REVIEW ONLY — NO FLASH',
             'native JieLi link failed')
        app=read_regular(out/'StageBK9_FM808_APP_LINK_ONLY.bin')
        need(app.count(image)==1,'full 8192-byte CUSTOM bank missing/duplicate in real linked app')
        need(app.count(MARK.encode())==1,'BK11F review identity marker not preserved')
        need(linked.get('ram_remaining',0)>=4000,'RAM remaining unexpectedly below 4KiB safety gate')
        result.update(result='JIELI LINK PASS — FIRST CUSTOM DX7 ROM — NO FWSC, NO FLASH',
            **{k:v for k,v in linked.items() if k in (
              'linked_app_bytes','app_padding_bytes','ram_data_bss','ram_remaining',
              'fast_ram','linked_app_sha256','linked_elf_sha256')})
        result['full_custom_8192_bytes_present_in_linked_app']=True
    report_path=out/REPORT
    need(not report_path.is_symlink(),'refuse symlinked output report')
    report_path.write_text(json.dumps(result,indent=2)+'\n')
    print('PASS BK11F:',result['result'])
    print('PASS: custom 32 + preserved 18, 50 native C decodes; imported preset NAMES routed from VCED')
    print('NO FWSC / NO FLASH / NO HARDWARE / NO NOR ADDRESS')
    print('REPORT:',report_path)
    return result

def main(argv=None)->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=ROOT)
    p.add_argument('--report',type=Path,required=True,
                   help='actual BK11E report JSON inside hardware/ac791n/build/stagebk11e_dx7_sysex_import')
    p.add_argument('--link',action='store_true',help='opt-in real JieLi link only; never package firmware')
    args=p.parse_args(argv)
    try:
        prepare(args.repo.resolve(),args.report.absolute(),args.link)
        return 0
    except Exception as exc:  # Includes BK11D/BK11E fail-closed Stop classes.
        print('STOP BK11F:',exc)
        return 1
if __name__=='__main__':raise SystemExit(main())
