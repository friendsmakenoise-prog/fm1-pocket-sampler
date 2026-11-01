#!/usr/bin/env python3
"""BK11C -- offline-only FM808 NOR ownership evidence report.

Only reads local source, known reports and (optionally) a pre-existing raw flash dump.
NEVER opens device/MIDI/USB, invokes flash tools, builds firmware or writes to NOR.
An FF-filled sector does not prove that it is available for a new purpose.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
LINK = 'hardware/ac791n/build/stagebk9_factory_free/StageBK9_Link_Report.json'
PACKAGE = 'hardware/ac791n/build/stagebk9_factory_free/StageBK9_Package_Report.json'
BK11 = 'hardware/ac791n/build/stagebk11_dx7_offline/BK11_Offline_Proof_Report.json'
FRAGMENT = 'hardware/ac791n/project/stagebk9_nor_abc_playback.c'
PROJECT = 'hardware/ac791n/project/stagebe_project_journal.h'
SAMPLES = 'hardware/ac791n/project/stagebf_onecopy.h'
PINNED_SOURCE_SHA='b4cb5c6ece21d9c06d72445de231588f75f0faa411b108f60da95f6ba9a9f607'
PINNED_FRAGMENT_SHA='e4bddeec9421ce2313cffefc696247a97cd2aa00ae744938b1a5b9ddb92c3247'
PINNED_FM808_SHA='6e84deedce18bf38284b267631622375202f7dea13ddd812ef4398050c41ad2e'
PINNED_IMAGE_SHA='4b985477ea94207e822fa6b09a49131cabc3ebac1d3cbf6d66954679d7c5f1d8'
MiB=1048576
SECTOR=4096
# Ranges here are documentation/inspection addresses, NEVER a writable allocation.
REGIONS = (
 ('BOOT_AND_HEADER',0x00000,0x04120,'manufacturer boot/JLFS header; protected'),
 ('APP_BIN',0x04120,0x920DC,'manufacturer JLFS application; protected'),
 ('CFG_AND_APP_TAIL',0x920DC,0x93000,'manufacturer configuration and alignment; protected'),
 ('VM_EARLY',0x93000,0x97000,'manufacturer VM descriptor; ownership not inferred'),
 ('PROJECT_SAVE',0x97000,0x9B000,'BBoy Stage BE project journal; preserve'),
 ('OTHER_PROJECT_AUTOSAVE',0x9B000,0xA0000,'native project/autosave; preserve'),
 ('SAMPLE_A',0xA0000,0xB3000,'FM808 sample A, 19 sectors; preserve'),
 ('SAMPLE_B',0xB3000,0xC6000,'FM808 sample B, 19 sectors; preserve'),
 ('SAMPLE_C',0xC6000,0xD9000,'FM808 sample C, 19 sectors; preserve'),
 ('SAMPLE_TAIL_UNPROVEN',0xD9000,0xDC000,'3-sector sample-tail within VM; NOT approved/allocated'),
 ('VM_REMAINDER',0xDC000,0xE9000,'manufacturer VM descriptor; preserve'),
 ('BTIF',0xE9000,0xEA000,'manufacturer BTIF area; preserve'),
 ('USR',0xEA000,0xFC000,'manufacturer user area; preserve'),
 ('FLASH_TAIL',0xFC000,0x100000,'settings/autosave/reserved; preserve'),
)
class Stop(Exception): pass
def need(ok, reason):
    if not ok: raise Stop(reason)
def sha(data): return hashlib.sha256(data).hexdigest()
def read(root, rel):
    p=root/rel
    need(p.is_file() and not p.is_symlink(), 'missing or symlinked required input: '+rel)
    return p.read_bytes()
def must_contain_exact(raw, parts, source):
    text=raw.decode('utf-8')
    for part in parts:
        need(text.count(part)==1, f'{source}: source anchor missing, repeated or changed: {part}')

def source_evidence(root):
    link=json.loads(read(root,LINK))
    pkg=json.loads(read(root,PACKAGE))
    bk11=json.loads(read(root,BK11))
    fragment=read(root,FRAGMENT)
    project=read(root,PROJECT)
    samples=read(root,SAMPLES)
    src=read(root,'hardware/ac791n/build/stagebk9_factory_free/StageBK9_FM808_FACTORY_FREE_REVIEW_ONLY.c')
    need(sha(src)==PINNED_SOURCE_SHA==link.get('source_sha256')==bk11.get('source_sha256'),
         'FM808 source fingerprint mismatch')
    need(sha(fragment)==PINNED_FRAGMENT_SHA==bk11.get('included_bk9_fragment_sha256'),
         'BK9 playback fragment fingerprint mismatch')
    need(link.get('linked_app_bytes')==339784 and link.get('ram_remaining')==4352,
         'FM808 linked resource audit unexpected; stop')
    need(pkg.get('identity')=='FM-1_808' and pkg.get('candidate_sha256')==PINNED_FM808_SHA,
         'FM808 package identity/hash drift')
    vm=pkg.get('OEM_vm_descriptor_original_and_candidate',{})
    need(vm.get('offset')==0x93000 and vm.get('length')==0x56000,
         'FM808 manufacturer VM bounds differ')
    need(pkg.get('cfg_address_original_and_candidate')=='0x920dc' and
         pkg.get('app_bin_length_original_and_candidate')==581564,
         'FM808 application/CFG geometry drift')
    need(bk11.get('result')=='HOST-ONLY BK11 DX7 DATA / VCED DECODER PARITY PASS' and
         bk11.get('flash_ownership','').startswith('UNPROVEN') and
         bk11.get('mapped_voice_count')==50 and
         bk11.get('proposed_two_sector_layout_only_bytes')==8192 and
         bk11.get('native_decode_parity',{}).get('result')=='PASS' and
         bk11.get('image_sha256')==PINNED_IMAGE_SHA,
         'BK11 bank proof did not match verified layout-only result')
    must_contain_exact(src,['#include "stagebk9_nor_abc_playback.c"',
                            '#include "stagebi_provisioner_service.c"',
                            '#include "stagebe_bbu_flash_adapter.c"'], 'FM808 firmware source')
    must_contain_exact(fragment,['#define BK9_BASE 0x000A0000u',
                                 '#define BK9_STRIDE (19u*4096u)',
                                 '#define BK9_N_SLOTS 3u'], 'FM808 NOR fragment')
    must_contain_exact(project,['#define BBU_BASE 0x00097000u',
                                 '#define BBU_END (BBU_BASE+4u*BBU_SECTOR)'], 'project journal')
    must_contain_exact(samples,['#define BF_BASE 0xA0000u',
                                 '#define BF_SLOTS 3u',
                                 '#define BF_SLOT_BYTES (19u*BF_SECTOR)',
                                 '#define BF_END (BF_BASE+3u*BF_SLOT_BYTES)'], 'sample allocation')
    image=read(root,'hardware/ac791n/build/stagebk11_dx7_offline/'+bk11['outputs']['image'])
    need(len(image)==8192 and sha(image)==PINNED_IMAGE_SHA,
         'existing BK11 8KiB offline fixture changed')
    return {
      'source_and_fragment_pins':'PASS', 'fm808_packaged_sha256':PINNED_FM808_SHA,
      'source_sha256':PINNED_SOURCE_SHA,
      'bk11_image_sha256':PINNED_IMAGE_SHA,
      'known_linked_app_bytes':339784,'known_ram_remaining_bytes':4352,
      'manufacturer_vm_start':'0x93000', 'manufacturer_vm_end_exclusive':'0xE9000',
      'sample_region_start':'0xA0000','sample_region_end_exclusive':'0xD9000',
      'project_region_start':'0x97000','project_region_end_exclusive':'0x9B000',
      'manufacturer_vm_descriptor_contains_sample_tail':True,
    }

def region_scan(dump:bytes):
    need(len(dump)==MiB,'full-flash input must be exactly 1,048,576 bytes of raw physical NOR, not a .fwsc')
    ret=[]
    for name,start,end,note in REGIONS:
        b=dump[start:end]
        occupied=sum(1 for i in range(0,len(b),SECTOR) if any(v!=255 for v in b[i:i+SECTOR]))
        ret.append({'region':name,'start':f'0x{start:05X}','end_exclusive':f'0x{end:05X}',
                    'bytes':end-start,'sectors_observed_non_ff':occupied,
                    'sectors_total':(len(b)+SECTOR-1)//SECTOR,
                    'interpretation':note,'write_permission_granted':False})
    return ret

def make_report(root:Path, fullflash:Path|None):
    evidence=source_evidence(root)
    ranges=[{'region':n,'start':f'0x{lo:05X}','end_exclusive':f'0x{hi:05X}',
             'bytes':hi-lo,'interpretation':comment,'write_permission_granted':False}
            for n,lo,hi,comment in REGIONS]
    need(REGIONS[0][1]==0 and REGIONS[-1][2]==MiB and
         all(REGIONS[i][2]==REGIONS[i+1][1] for i in range(len(REGIONS)-1)),
         'audit map has overlaps or gaps')
    report={'stage':'BK11C','result':'SOURCE MAP VERIFIED; DEVICE NOR OWNERSHIP NOT ESTABLISHED',
            'review_only':True,'device_access':False,'firmware_modified':False,
            'hardware_write_enabled':False, 'nor_candidate_approved':False,
            'evidence':evidence,'source_defined_ranges':ranges,
            '8k_image_placement_in_3_sector_tail':'mathematically fits, NOT authorised',
            'local_dump_analysis':'not requested',
            'decision':'STOP: no DX7 NOR address allocated; do not flash/wipe/program; preserve FM808',
            'what_next':['Confirm manufacturer/Sloop ownership of 0xD9000..0xDBFFF',
                         'Investigate exact update retention, GC and recoverability',
                         'No allocation until ownership and deliberate recovery path established']}
    if fullflash is not None:
        need(fullflash.is_file() and not fullflash.is_symlink(), 'optional pre-existing raw dump missing or symlinked')
        need(fullflash.stat().st_size==MiB, 'optional full-flash file is not an exact 1MiB raw physical dump')
        dump=fullflash.read_bytes()
        report['local_dump_analysis']={'source':'existing operator-supplied raw dump, not read live',
              'sha256':sha(dump),'observed_regions':region_scan(dump),
              'caution':'FF occupancy or apparently unused sectors never prove ownership, update retention, or safe overwrite'}
    return report

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',type=Path,default=ROOT)
    ap.add_argument('--full-flash',type=Path,help='optional EXISTING 1MiB raw full flash dump; never captures a device')
    ap.add_argument('--output',type=Path, help='optional output JSON path; default under ignored hardware/ac791n/build')
    args=ap.parse_args(argv)
    try:
        root=args.repo.resolve()
        report=make_report(root,args.full_flash)
        out=args.output or (root/'hardware/ac791n/build/stagebk11c_storage/BK11C_ReadOnly_Storage_Report.json')
        need(out.suffix.lower()=='.json','output must end .json')
        out.parent.mkdir(parents=True,exist_ok=True)
        need(not out.is_symlink(),'refusing symlinked output file')
        out.write_text(json.dumps(report,indent=2)+'\n')
    except (Stop,OSError,ValueError,KeyError,UnicodeError) as exc:
        print('STOP BK11C:',exc)
        return 1
    print('PASS BK11C: exact FM808 source+fragment, manufacturer VM, A/B/C, SAVE and BK11 fixture verified')
    print('PASS BK11C: read-only NOR map report, optional existing-dump occupancy only')
    print('STOP BK11C: no verified writable DX7 NOR region; no device writes or firmware changes')
    print('REPORT:',out)
    return 0
if __name__=='__main__': raise SystemExit(main())
