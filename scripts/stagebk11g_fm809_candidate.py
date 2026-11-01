#!/usr/bin/env python3
"""BK11G: package the exact BK11F custom-DX7 linked app as an FM809 REVIEW candidate.

THIS DOES NOT TOUCH THE DEVICE OR RUN AN UPDATER.  Do not flash solely because
this package passes.  The original FM808 NOR A/B/C data and standalone SAVE may
be erased by an external firmware updater even though they are not inside .fwsc.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK_REL = Path('hardware/ac791n/build/stagebk11f_custom_rom_link')
BASE_REL = Path('hardware/ac791n/build/stagebk9_factory_free')
CUSTOM_REL = Path('hardware/ac791n/build/stagebk11e_dx7_sysex_import')
OUTPUT_REL = Path('hardware/ac791n/build/stagebk11g_fm809_candidate')
PARENT_NAME = 'FM1_BBoy_StageBK9_FM-1_808_FACTORY_FREE_NOR_ONLY_REVIEW_ONLY.fwsc'
CANDIDATE_NAME = 'FM1_BBoy_BK11G_FM-1_809_CUSTOM32_ROM_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
REPORT_NAME = 'BK11G_FM809_Only_Final_Review_Report.json'
PIN_PARENT = '6e84deedce18bf38284b267631622375202f7dea13ddd812ef4398050c41ad2e'
PIN_LINKED_APP = '232f9f963df6303c17de55115cebf84f76a852bd4ad8e1ac24233c154d743180'
PIN_ELF = 'd5940cfc72e50d30d27fd76e3d2c9dddc05cef8fbbc6ab6d38a0b6a2afa162d1'
PIN_LINKED_SOURCE = '10dd1cba45c18f2c4cd8ebf300afd7fe24c8960e13001020673164c1a822a708'
PIN_LINKED_HEADER = 'd303ab47f2466397661724a8e5b5a91d2d97b68034c2dedbe0c0477553203440'
PIN_CUSTOM = '5bb26f2e8ef14880e20a0728cad175c8e0843e12ca2aabb8279ede889f6c8ce2'
PIN_ORIGINAL = '4b985477ea94207e822fa6b09a49131cabc3ebac1d3cbf6d66954679d7c5f1d8'
PIN_BK9_SOURCE = 'b4cb5c6ece21d9c06d72445de231588f75f0faa411b108f60da95f6ba9a9f607'
PIN_BK9_FRAG = 'e4bddeec9421ce2313cffefc696247a97cd2aa00ae744938b1a5b9ddb92c3247'
PIN_CUSTOM_VCED = '0d7ee5640a7b2442058f149a6355dd04c772d2910b04bf8b6a69abbf974ce21a'
VERSION = 'FM-1_809'
MARK = b'BK11F-CUSTOM-DX7-ROM-REVIEW-ONLY'
CRITICAL_MARKERS = (
    b'STAGEBK9-FM808-FACTORY-FREE-ABC-NOR',
    b'STAGEAZ803-ABC-REHEARSAL',
    b'STAGEBE804-PROJECT0_1-SAVE-97000-9B000',
    b'STAGEBI805-PROVISION-FIRST-ONLY-ABC-FACTORY-PLAYBACK-RETAINED',
    MARK,
)
class Stop(Exception): pass

def require(ok, why):
    if not ok: raise Stop(why)

def sha(data:bytes)->str: return hashlib.sha256(data).hexdigest()

def regular(path:Path):
    require(path.is_file() and not path.is_symlink(), 'missing or symlinked file: '+str(path))
    return path.read_bytes()

def same_exact(actual,expected,what):
    require(actual == expected, f'{what} differs from BK11F independently pinned result')

def source_gate(root:Path):
    folder=root/LINK_REL
    r=json.loads(regular(folder/'BK11F_Custom_ROM_Link_Report.json'))
    require(isinstance(r,dict) and r.get('stage')=='BK11F', 'not BK11F linker report')
    same_exact(r.get('result'),'JIELI LINK PASS — FIRST CUSTOM DX7 ROM — NO FWSC, NO FLASH','JieLi link status')
    must={
       'source_sha256':PIN_BK9_SOURCE,'fragment_sha256':PIN_BK9_FRAG,
       'custom_image_sha256':PIN_CUSTOM,'original_image_sha256':PIN_ORIGINAL,
       'custom_vced_sha256':PIN_CUSTOM_VCED,
       'source_sha256_generated':PIN_LINKED_SOURCE,
       'header_sha256_generated':PIN_LINKED_HEADER,
       'linked_app_sha256':PIN_LINKED_APP,'linked_elf_sha256':PIN_ELF,
       'linked_app_bytes':349560,'ram_remaining':4336,'fast_ram':6132,
       'imported_voice_count':32,'preserved_factory_voice_count':18,
       'firmware_packaged':False,'firmware_flash_permitted':False,
       'nor_read_enabled':False,'nor_write_enabled':False,
       'no_app_geometry_changes':True,'full_custom_8192_bytes_present_in_linked_app':True,
       'custom_names_from_imported_vced':True,'fallback_to_original_rom_voices':True,
    }
    for k,v in must.items():same_exact(r.get(k),v,'BK11F report '+k)
    src=regular(folder/'BK11F_CUSTOM_BANK_SOURCE_ONLY_DO_NOT_FLASH.c')
    hdr=regular(folder/'BK11F_CUSTOM_BANK_ROM_IMAGE_DO_NOT_FLASH.h')
    app=regular(folder/'StageBK9_FM808_APP_LINK_ONLY.bin')
    elf=regular(folder/'StageBK9_FM808_REVIEW_ONLY.elf')
    require(sha(src)==PIN_LINKED_SOURCE and sha(hdr)==PIN_LINKED_HEADER,
            'source/header changed since real JieLi link')
    require(sha(app)==PIN_LINKED_APP and sha(elf)==PIN_ELF,
            'linked app or ELF changed since BK11F review')
    bank=regular(root/CUSTOM_REL/'BK11E_DX7_5bb26f2e8ef1_OFFLINE_DO_NOT_FLASH.bin')
    require(len(bank)==8192 and sha(bank)==PIN_CUSTOM, 'wrong custom 5.syx bank image')
    require(app.count(bank)==1,'custom DX7 8KiB bank absent/duplicated in linked app')
    require(app.count(b'FM-1_994')==2 and app.count(VERSION.encode())==0,
            'unexpected compiler identity count in linked app')
    for marker in CRITICAL_MARKERS:
        require(app.count(marker)==1,'missing/duplicate linked marker '+repr(marker))
    require(b'STAGEBK8-FM807-XIP-ABC-HAL-MATCH' not in app,
            'obsolete BK8 sample router linked')
    require(len(app)==349560 and len(app)%4==0 and app[:4]==bytes.fromhex('04818000'),
            'linked firmware size/alignment/entry changed')
    require(r.get('ram_remaining',0)>=4096 and r.get('app_padding_bytes',0)>=8192,
            'insufficient firmware RAM or app-file reserve')
    return app,r

def make(root:Path,parent:bytes,linked:bytes):
    sys.path.insert(0,str(root/'scripts'))
    import stageaz_fwsc as f
    import stagebe_package as legacy
    require(sha(parent)==PIN_PARENT,'not the proven FM808 firmware wrapper')
    logical,parts=f.parse(parent,'FM-1_808')
    plain=f.decrypt_flash(parts[0]['raw'])
    rows=legacy.section_rows(plain)
    require(rows['area']['length']==legacy.AREA_LEN,'JLFS area length changed')
    require(rows['app']['offset']==legacy.APP-0x4000 and
            rows['app']['length']==legacy.APP_LEN,'app.bin position or size changed')
    require(rows['cfg']['offset']==legacy.CFG-0x4000 and
            rows['cfg']['length']==legacy.CFG_LEN,'configuration file geometry changed')
    require(rows['vm']['offset']==0x93000 and rows['vm']['length']==0x56000,
            'OEM VM descriptor changed')
    oldapp=plain[legacy.APP:legacy.APP+legacy.APP_LEN]
    require(oldapp.count(b'FM-1_808')>=2,'FM808 app identity not found in parent')
    for marker in CRITICAL_MARKERS[:-1]:
        require(oldapp.count(marker)==1,'FM808 parent missing marker '+repr(marker))
    require(oldapp.count(MARK)==0,'custom-bank marker unexpectedly in FM808 parent')
    require(len(linked)<=legacy.APP_LEN-8192,'app reserve insufficient')
    require(linked.count(b'FM-1_994')==2,'linked identity anchors changed')
    for marker in CRITICAL_MARKERS:
        require(linked.count(marker)==1, 'linked app lost critical functionality marker '+repr(marker))
    newapp=linked.replace(b'FM-1_994',VERSION.encode())
    require(newapp.count(VERSION.encode())==2 and b'FM-1_994' not in newapp,
            'FM809 identity replacement not exact')
    padded=newapp+b'\xff'*(legacy.APP_LEN-len(newapp))
    changed=bytearray(plain)
    changed[legacy.APP:legacy.APP+legacy.APP_LEN]=padded
    f.set_jlfs_crc(changed,0x4020,padded)
    f.set_jlfs_crc(changed,0x4000,changed[0x4020:legacy.CFG+legacy.CFG_LEN])
    newrows=legacy.section_rows(changed)
    for k in rows:
        for fld in ('name','offset','length','attr'):
            require(newrows[k][fld]==rows[k][fld],f'JLFS row {k} altered {fld}')
    require(changed[:0x4000]==plain[:0x4000],'bootloader bytes modified')
    require(changed[legacy.CFG:]==plain[legacy.CFG:],
            'CFG, VM descriptor or FM808 flash-tail image modified')
    require(changed[0x4004:0x4020]==plain[0x4004:0x4020] and
            changed[0x4024:legacy.APP]==plain[0x4024:legacy.APP],
            'JLFS changed other than permitted CRCs')
    allowed={0x4000,0x4001,0x4002,0x4003,0x4020,0x4021,0x4022,0x4023}
    for i,(a,b) in enumerate(zip(plain,changed)):
        if a!=b:require(i in allowed or legacy.APP<=i<legacy.CFG,
                        f'change outside app.bin/CRC region: 0x{i:X}')
    require(f.crc(changed[legacy.APP:legacy.APP+legacy.APP_LEN])==newrows['app']['data_crc'],
            'app.bin CRC mismatch')
    require(f.crc(changed[0x4020:legacy.CFG+legacy.CFG_LEN])==newrows['area']['data_crc'],
            'JLFS area CRC mismatch')
    candidate=f.rewrap(parent,logical,f.encrypt_flash(bytes(changed)),VERSION)
    logical_new,parts_new=f.parse(candidate,VERSION)
    assert logical_new is not None
    require(f.decrypt_flash(parts_new[0]['raw'])==bytes(changed),'encrypted FLASH re-read mismatch')
    require([p['raw'] for p in parts_new[1:]]==[p['raw'] for p in parts[1:]],
            'non-FLASH UFW protected members changed')
    report={
        'stage':'BK11G','result':'PASS: FM809 CUSTOM DX7 ROM FWSC CANDIDATE — INDEPENDENT REVIEW REQUIRED',
        'identity':VERSION,'candidate_sha256':sha(candidate),'parent_fm808_sha256':sha(parent),
        'bk11f_linked_app_sha256':sha(linked),'bk11f_linked_app_bytes':len(linked),
        'custom_bank_sha256':PIN_CUSTOM,'custom_voices':32,'original_voices_preserved':18,
        'bank_location':'EMBEDDED APPLICATION ROM ONLY — NOT NOR / NOT HOT SWAPPABLE',
        'firmware_bootloader_unchanged':True,'JLFS_geometry_unchanged':True,
        'manufacturer_cfg_vm_tail_image_unchanged':True,
        'other_ufw_members_byte_identical':True,
        'only_app_bin_and_two_JLFS_CRC_rows_changed_in_plain_flash':True,
        'sample_nor_ranges_not_explicitly_written_by_package':True,
        'external_updater_may_erase_NOR_A_B_C':True,
        'sample_backup_and_FM809_readback_restore_essential_before_install':True,
        'known_good_FM808_must_be_retained_for_recovery':True,
        'desktop_companion_FM809_identity_compatibility_NOT_YET_VERIFIED':True,
        'on_device_audio_transport_SAVE_LOAD_NOT_YET_TESTED':True,
        'live_hotswap':False,'nor_address_allocated':False,'hardware_modified':False,
        'firmware_flashing_approved':False,
        'next_action':'Independent audit + sample backup/recovery verification, then owner-controlled FM809 firmware test',
    }
    return candidate,report

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=ROOT)
    p.add_argument('--package-review-only',action='store_true',
                   help='explicitly generate an FM809 FWSC for independent review, NEVER flash')
    a=p.parse_args(argv)
    try:
        require(a.package_review_only,'specify --package-review-only (does not flash)')
        root=a.repo.resolve()
        linked,link_report=source_gate(root)
        parent=regular(root/BASE_REL/PARENT_NAME)
        candidate,report=make(root,parent,linked)
        output=root/OUTPUT_REL
        require(not output.is_symlink(),'output folder is symlink')
        output.mkdir(parents=True,exist_ok=True)
        fw=output/CANDIDATE_NAME
        rpt=output/REPORT_NAME
        for path in (fw,rpt):require(not path.is_symlink(),'output file is symlink')
        fw.write_bytes(candidate)
        rpt.write_text(json.dumps(report,indent=2)+'\n')
        require(sha(regular(fw))==report['candidate_sha256'],'candidate file failed post-write SHA')
        print('PASS BK11G: exact FM808 -> FM809 custom 32 DX7 bank review candidate')
        print('PASS: real BK11F linked app, unchanged boot/CFG/VM/UFW geometry')
        print('STOP: FWSC IS REVIEW ONLY — DO NOT FLASH — SAMPLE RETENTION NOT GUARANTEED')
        print('REPORT:',rpt)
        print('CANDIDATE:',fw)
        return 0
    except Exception as e:
        print('STOP BK11G:',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
