#!/usr/bin/env python3
"""Stage BK3: READ-ONLY exact FM805/BK2 binary, flash-geometry and updater-evidence review.

No device connection, update, firmware build, MIDI command, NOR write or image mutation.
Generates a new JSON evidence report; deliberately cannot approve firmware flashing.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'hardware/ac791n/build/stagebk3_safety'
SOURCE_EXPECTED = 'c46d14ffe29f03809dcf66985c0b3b63149b3cdfda36d396c189b4985b5901f2'
PARENT_EXPECTED = '7c96e06c60ccebb15516a9a7afa3344974ee0635821ed850cc3e3b45b2756111'
APP_EXPECTED = '47a36a683150371334c7210a451eedf75901a25d30e026a77f186e057f122148'
SAMPLE_EXPECTED = '45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
ELF_EXPECTED = '4632e6cf51b97b0d41a8e8d71f478ac99de15c20d3764db0ee79c37eca5d0bae'
APP_BYTES_EXPECTED = 569528
FLASH_FILE_END = 0x93000
VM_BASE, VM_END = 0x93000, 0xE9000
SLOT_A_START, SLOT_A_END = 0xA0000, 0xB3000
SLOT_A_PAYLOAD = 0xA0400
PROJECT_START, PROJECT_END = 0x97000, 0x9B000
MAX_APP = 573372  # 581564 original file length - 8192 Stage BI minimum reserve
MAX_RAM = 98304
MAX_FAST_RAM = 24576

class Stop(RuntimeError):
    pass

def need(condition, message):
    if not condition:
        raise Stop('STOP Stage BK3: ' + message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def sha_file(p):
    return sha(p.read_bytes())

def interval_intersects(a, b):
    return a[0] < b[1] and b[0] < a[1]

def update_scope(flash_length=FLASH_FILE_END, sample=(SLOT_A_START,SLOT_A_END), vm=(VM_BASE,VM_END)):
    """Only establishes package extent, never installer erase policy."""
    need(flash_length == FLASH_FILE_END, 'flash.bin file geometry moved')
    need(sample[0] < sample[1] and vm[0] < vm[1], 'invalid bounds')
    return {
        'package_flash_member_end_exclusive': hex(flash_length),
        'sample_slot_a': [hex(sample[0]), hex(sample[1])],
        'sample_outside_package_member': sample[0] >= flash_length,
        'sample_inside_manufacturer_vm_descriptor': sample[0] >= vm[0] and sample[1] <= vm[1],
        'sample_intersects_flash_member': interval_intersects((0,flash_length),sample),
        'sample_intersects_project_journal': interval_intersects((PROJECT_START,PROJECT_END),sample),
        'updater_erase_scope_proved': False,
        'physical_post_update_sample_preservation_proved': False
    }

def verify_reports(root):
    linkdir = root / 'hardware/ac791n/build/stagebk2_link_review'
    src = json.loads((linkdir/'StageBK2_Source_Report.json').read_text())
    link = json.loads((linkdir/'StageBK2_Link_Report.json').read_text())
    need(src.get('result')=='FM805 SOURCE COMPOSED — REVIEW ONLY — NO FLASH','source report status incorrect')
    need(link.get('result')=='JIELI LINK SUCCESS — REVIEW ONLY — NO FLASH','link report status incorrect')
    need(link.get('parent_source_sha256')==src.get('parent_source_sha256')==PARENT_EXPECTED,'FM805 source parent drift')
    need(link.get('source_sha256')==src.get('source_sha256')==SOURCE_EXPECTED,'BK2 generated source drift')
    need(link.get('linked_app_sha256')==APP_EXPECTED,'BK2 linked binary drift')
    need(link.get('elf_sha256')==ELF_EXPECTED,'BK2 ELF drift')
    for item in (src,link):
        need(item.get('sample_evidence',{}).get('slot_a_sha256')==SAMPLE_EXPECTED,'Sample A identity drift')
        need(item.get('nor_a_xip_playback') is False, 'Unexpected XIP playback enabled')
        need(item.get('flashable_firmware_created') is False,'Unexpected firmware image reported')
        need(item.get('hardware_installation_approved') is False,'Unexpected hardware approval in report')
    need(link.get('original_factory_A_B_C_each_bit_exact_once') is True,'Factory sound integrity missing')
    need(link.get('link_app_bytes')==APP_BYTES_EXPECTED,'BK2 size drift')
    need(link.get('app_max')==MAX_APP,'app reserve gate drift')
    need(link.get('unallocated_app_tail')==581564-APP_BYTES_EXPECTED,'reported app tail inconsistent')
    need(link.get('ram_data_bss')==93952 and link.get('fast_ram')==6132,'RAM usage drift')
    source_path = linkdir/'StageBK2_FM805_A_ONLY_LINK_REVIEW_ONLY.c'
    binary_path = linkdir/'StageBK2_FM805_LINK_ONLY_DO_NOT_FLASH_APP.bin'
    need(source_path.is_file() and binary_path.is_file(),'BK2 source or linked binary missing')
    need(sha_file(source_path)==SOURCE_EXPECTED,'actual source differs from reported SHA')
    need(sha_file(binary_path)==APP_EXPECTED,'actual linked app differs from reported SHA')
    app = binary_path.read_bytes()
    need(len(app)==APP_BYTES_EXPECTED,'actual linked app length differs')
    need(app[:4]==bytes.fromhex('04818000'),'JieLi entry stub drift')
    for marker in (b'STAGEBI805-PROVISION-FIRST-ONLY-ABC-FACTORY-PLAYBACK-RETAINED',
                   b'STAGEAZ803-ABC-REHEARSAL',
                   b'STAGEBE804-PROJECT0_1-SAVE-97000-9B000'):
        need(app.count(marker)==1, 'missing/duplicate legacy service '+str(marker))
    need(APP_BYTES_EXPECTED<=MAX_APP,'App beyond Stage BI minimum reserve')
    need(link['ram_data_bss']<=MAX_RAM and link['fast_ram']<=MAX_FAST_RAM,'RAM limit exceeded')
    return {
        'source_sha256': SOURCE_EXPECTED,
        'linked_app_sha256': APP_EXPECTED,
        'linked_elf_sha256_reported_not_independently_rehashed': ELF_EXPECTED,
        'linked_app_bytes': APP_BYTES_EXPECTED,
        'StageBI_app_file_bytes': 581564,
        'minimum_app_tail_reserve_bytes': 8192,
        'remaining_headroom_above_minimum_reserve_bytes': MAX_APP - APP_BYTES_EXPECTED,
        'total_tail_padding_bytes':581564-APP_BYTES_EXPECTED,
        'ram_data_bss_bytes': link['ram_data_bss'],
        'ram_remaining_to_budget_bytes':MAX_RAM-link['ram_data_bss'],
        'fast_ram_bytes': link['fast_ram'],
        'fast_ram_remaining_to_budget_bytes':MAX_FAST_RAM-link['fast_ram'],
        'source_and_binary_hashes_verified':True,
        'live_NOR_A_playback_enabled':False,
    }

def verify_fwsc(root):
    scripts = str(root/'scripts')
    if scripts not in sys.path:sys.path.insert(0,scripts)
    import stageaz_fwsc as f
    p=root/'hardware/ac791n/build/stagebi_provisioner/FM1_BBoy_StageBI_FM-1_805_PROVISION_REVIEW_ONLY.fwsc'
    need(p.is_file(),'known-installed FM805 review FWSC missing')
    fw=p.read_bytes()
    _, rows = f.parse(fw,'FM-1_805')
    plain = f.decrypt_flash(rows[0]['raw'])
    need(len(rows[0]['raw'])==FLASH_FILE_END,'UFW flash member length changed')
    area = f.jlfs(plain,0x4000)
    app = f.jlfs(plain,0x4020)
    cfg = f.jlfs(plain,0x4040)
    vm = f.jlfs(plain,0x4060)
    need(app['name']=='app.bin' and app['length']==581564 and app['offset']==0x120,'app.bin metadata changed')
    need(cfg['name']=='cfg_tool.bin' and cfg['offset']==0x920dc-0x4000 and cfg['length']==383,'cfg metadata changed')
    need(vm['name']=='VM' and vm['offset']==VM_BASE and vm['length']==VM_END-VM_BASE,'VM descriptor changed')
    need(area['name']=='app_area_head' and area['length']==582235,'area metadata changed')
    need(f.crc(plain[0x4120:0x4120+app['length']])==app['data_crc'],'firmware image app CRC changed')
    need(f.crc(plain[0x4020:0x4000+area['length']])==area['data_crc'],'firmware area CRC changed')
    need(0x4120 + app['length'] <= 0x920dc,'application overlaps cfg')
    return {
        'firmware_filename':p.name,
        'firmware_sha256':sha(fw),
        'firmware_identity':'FM-1_805',
        'flash_member_bytes':len(rows[0]['raw']),
        'app_physical_start':'0x4120',
        'app_physical_end_exclusive':hex(0x4120+app['length']),
        'cfg_physical_start':'0x920dc',
        'manufacturer_VM_range':[hex(vm['offset']),hex(vm['offset']+vm['length'])],
        'JLFS_CRCs_verified':True,
        'updater_erase_policy_is_not_inferred_from_image':True
    }

def verify_audio():
    home = Path.home()/'Documents/FM1 B-Boy/Prepared Samples'
    original=home/'A.ulaw'
    stagebi=home/'StageBI_Readback/FM805_SlotA_45ccea6483b0_NOR_readback.ulaw'
    bj=list((home/'StageBJ_Readback').glob('FM805_SlotA_StageBJ_PostReboot_*.ulaw'))
    need(bool(bj),'no Stage BJ post-reboot readback found')
    newest=max(bj,key=lambda p:p.stat().st_mtime)
    paths=[original,stagebi,newest]
    for p in paths:
        need(p.is_file(),f'missing archived sample {p}')
        need(p.stat().st_size==76800,f'incorrect Sample A size {p}')
        need(sha_file(p)==SAMPLE_EXPECTED,f'incorrect Sample A SHA {p}')
    return {'sample_A_sha256':SAMPLE_EXPECTED,'bytes':76800,
            'prepared_BI_BJ_byte_identical':True,
            'BJ_readback_reference':str(newest),
            'post_firmware_update_readback_proven':False}

def updater_inventory(explicit=None):
    """Metadata only; no executable launch or signature/erase-policy inference."""
    entries=[]
    if explicit:
        p=Path(explicit).expanduser()
        need(p.exists(),'specified updater path does not exist')
        candidates=[p]
    else:
        candidates=[]
        for base in (Path.home()/'Applications',Path('/Applications')):
            if base.is_dir():
                for glob in ('*UPGRADE*','*Upgrade*','*upgrade*'):
                    candidates.extend(base.glob(glob))
    for p in sorted(set(candidates), key=str)[:12]:
        stat=p.stat()
        entries.append({'path':str(p),'kind':'directory/app' if p.is_dir() else 'file',
                        'size_bytes':stat.st_size if p.is_file() else None,
                        'proves_erase_boundary':False})
    return {'local_updater_candidates_metadata_only':entries,
            'actual_updater_erase_scope_proven':False,
            'note':'An updater pathname or FWSC length does NOT establish which flash sectors the updater erases.'}

def run(repo,updater_path=None):
    print('STAGE BK3 — EXACT LINK / FLASH BOUNDARY / UPDATER EVIDENCE; OFFLINE ONLY')
    link=verify_reports(repo)
    print('PASS: actual BK2 source+linked app match pinned SHA256 and FM805 factory services')
    audio=verify_audio()
    print('PASS: prepared A / Stage BI / Stage BJ are still byte-exact identical')
    fw=verify_fwsc(repo)
    print('PASS: FM805 UFW/JLFS integrity + exact physical flash descriptor boundaries')
    scope=update_scope()
    need(scope['sample_outside_package_member'] and scope['sample_inside_manufacturer_vm_descriptor'],
         'unexpected sample geometry')
    need(not scope['sample_intersects_project_journal'],'Slot A/project journal overlap')
    updater=updater_inventory(updater_path)
    print(f"PASS: app headroom {link['remaining_headroom_above_minimum_reserve_bytes']}B, "
          f"RAM headroom {link['ram_remaining_to_budget_bytes']}B")
    print('HARD STOP: Sample A falls INSIDE manufacturer VM descriptor at 0x93000..0xE8FFF')
    print('HARD STOP: update firmware file boundary does not establish vendor erase policy')
    print('HARD STOP: no hardware-proof plain-NOR XIP sample reads or audio timing')
    OUT.mkdir(parents=True,exist_ok=True)
    report={
       'result':'OFFLINE STATIC BINARY / NOR GEOMETRY REVIEW PASSED — HARDWARE FLASH STILL BLOCKED',
       'build_source_and_link':link,
       'sample_evidence':audio,
       'fm805_reference_image':fw,
       'geometry_and_ownership':scope,
       'updater_evidence':updater,
       'known_unknowns':['Manufacturer M-UPGRADE program/erase range for complete update and recovery',
          'Plain-XIP NOR data access and any encryption/mapping outside app image',
          'Audio render/preview/chop latency with flash reads, voice polyphony and FX',
          'Read-only independent post-update sample integrity test and safe rollback'],
       'candidate_fwsc_created':False,
       'hardware_flash_approved':False,
       'NOR_write_or_erase_performed':False,
       'no_hardware_or_MIDI_opened':True,
       'what_to_do_next':'Independently audit updater erase policy and create a safe on-device NOR/XIP read diagnostic before enabling audible A.'
    }
    target=OUT/'StageBK3_Updater_And_Playback_Readiness.json'
    target.write_text(json.dumps(report,indent=2)+'\n')
    print('SAVED REVIEW REPORT:',target)
    print('RESULT: BK3 STATIC PRE-FLIGHT PASS; NO FLASH / NO NOR WRITE / NOT YET PLAYING CUSTOM A')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--audit',action='store_true',help='perform comprehensive local read-only audit')
    p.add_argument('--updater-path',type=Path,help='optional installed M-UPGRADE location; metadata only')
    a=p.parse_args()
    if not a.audit:p.error('Required: --audit')
    try:run(ROOT,a.updater_path)
    except (OSError,ValueError,Stop,ImportError,KeyError) as e:
        raise SystemExit('STOP Stage BK3 (NO FLASH): '+str(e))
if __name__=='__main__':main()
