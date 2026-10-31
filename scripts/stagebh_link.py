#!/usr/bin/env python3
"""Compose Stage BF one-copy app and Stage BG wire with Stage BH HAL.
Mac JieLi link only. Absolutely no FWSC, no device access, no audio changes.
"""
from __future__ import annotations
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def sha(b):return hashlib.sha256(b).hexdigest()
def check(x,msg):
    if not x:raise RuntimeError('STOP Stage BH: '+msg)

def transform(root:Path):
    sys.path.insert(0,str(root/'scripts'))
    import stagebf_onecopy as bf
    reference=(root/'hardware/ac791n/reference/FM793_verified_source.c').read_text()
    src,originals=bf.transform(reference)
    # A single insertion site, after the existing receipt implementation.
    anchor='#include "stageaz_bbx_receipt_service.c"'
    check(src.count(anchor)==1,'AZ receive service include not unique')
    src=src.replace(anchor,anchor+'\n#include "stagebh_onecopy_hal_service.c"',1)
    anchor='if (!bbx_receipt_service()) {'
    check(src.count(anchor)==1,'working USB dispatch not unique')
    src=src.replace(anchor,'if (!stagebh_usb_service() && !bbx_receipt_service()) {',1)
    check(src.count('#include "stagebe_bbu_flash_adapter.c"')==1,'working FM804 SAVE adapter changed')
    check(src.count('#include "stagebe_project_journal.c"')==1,'working FM804 project journal changed')
    check(src.count('if (boot_recovery_requested())')==1,'recovery button changed')
    check(src.count('fl_plain_window_init(); stagebf_scan_boot_slots();')==1,'plain-XIP scan missing')
    check('STAGEBH_ENABLE_PHYSICAL_WRITES 1' not in src,'write-enable forbidden')
    return src,originals

def run(root:Path,link:bool):
    out=root/'hardware/ac791n/build/stagebh_bridge';out.mkdir(parents=True,exist_ok=True)
    source,originals=transform(root)
    # Stage BF's unchanged JieLi linker consumes this exact generated basename.
    # Stage BH supplies the newly composed BBX2/HAL source at that path.
    path=out/'FM1_805_ONECOPY_LINK_ONLY.c'
    path.write_text(source)
    check(path.is_file() and sha(path.read_bytes())==sha(source.encode()),
          'Stage BH generated source missing or changed before JieLi link')
    project=root/'hardware/ac791n/project'
    expected=['stagebh_onecopy_hal_service.c','stagebg_wire.c','stagebg_wire.h',
        'stagebf_onecopy.c','stagebf_onecopy.h','stagebf_onecopy_runtime.c']
    for name in expected:check((project/name).is_file(),'missing '+name)
    report={'result':'SOURCE COMPOSED - LINK ONLY - DO NOT FLASH',
      'stagebg_protocol':'BBX2 0x03; old BBX1 0x02 remains distinct',
      'flash_write_enabled':False,'nor_erase_and_program_accessible':False,
      'physical_confirmation_enabled':False,
      'firmware_image_generated':False,
      'proposed_onecopy_slots':{'A':'0xA0000..0xB2FFF','B':'0xB3000..0xC5FFF','C':'0xC6000..0xD8FFF'},
      'project_persistence_region':'0x97000..0x9AFFF retained',
      'source_sha256':sha(source.encode()),
      'factory_audio_removed_from_proposed_app':all(v not in source.encode() for v in originals.values()),
      'migration_blockers':['temporary pre-provisioning bridge while factory audio still available',
            'physical device approval and real NOR driver validation',
            'verify user audio retention over M-UPGRADE firmware replacement',
            'verify plain-XIP audio playback before enabling audible swap']}
    if link:
        import stagebf_onecopy as bf
        report.update(firmware_identity_proposed='FM-1_805 (not packaged)')
        bf.link(root,source,out,report)
        check((out/'StageBF_Link_Report.json').is_file(),'link report missing')
        report=json.loads((out/'StageBF_Link_Report.json').read_text())
        check(report['flash_file_generated'] is False,'linked app packaged unexpectedly')
        check(report['linked_app_bytes']<565180,'unusually large linked app')
        app=(out/'FM1_805_LINK_ONLY_DO_NOT_FLASH_APP.bin').read_bytes()
        check(b'STAGEBH-BBX2-ABC-HAL-LINK-ONLY-WRITES-LOCKED' in app,'BH service missing from link')
        check(b'STAGEAZ803-ABC-REHEARSAL' in app and
              b'STAGEBE804-PROJECT0_1-SAVE-97000-9B000' in app,'working ABC receipt or SAVE missing')
        report['result']='LINK SUCCESS - SOURCE BRIDGE ONLY - DO NOT FLASH'
        report['stagebh_hal_marker_present']=True
        report['flash_write_enabled']=False
        report['firmware_image_generated']=False
    (out/'StageBH_Link_Report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=ROOT)
    p.add_argument('--link',action='store_true')
    args=p.parse_args();run(args.repo.resolve(),args.link)
if __name__=='__main__':main()
