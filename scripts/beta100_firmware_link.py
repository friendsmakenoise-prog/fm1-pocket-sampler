#!/usr/bin/env python3
"""Beta 1.0.0 / future FM-1_811: A/B/C occupied sample swap + DX7 NOR.
EXACT BK11K parent, source/link only. NEVER packages firmware or sends MIDI.
"""
from __future__ import annotations
import argparse,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PARENT_SHA='e56759b37b9c6b076ad5655c0687419186671ba3f58ae985dd186023baa752e6'

def need(cond,msg):
    if not cond:raise RuntimeError('STOP Beta 1.0.0: '+msg)

def transform(original:str)->str:
    need(hashlib.sha256(original.encode()).hexdigest()==PARENT_SHA,
         'BK11K pinned FM808 physical source changed; stop')
    a='#include "stagebi_provisioner_service.c"'
    need(original.count(a)==1,'Stage BI service include has changed')
    replacement=('/* B-Boy Beta 1.0.0: preserve Stage BI module exactly; route to guarded swap service. */\n'
                 '#define stagebi_usb_service beta100_legacy_blank_service\n'
                 '#include "stagebi_provisioner_service.c"\n'
                 '#undef stagebi_usb_service\n'
                 '#include "beta100_abc_swap_service.c"')
    out=original.replace(a,replacement,1)
    need(out.count('stagebi_usb_service() && !bbx_receipt_service()')==1,
         'BBX2/BBX1/OTA dispatch changed')
    need(out.count('bk11j_usb_service()')==1,'DX7 0x04 dispatch changed')
    need(out.count('bk11k_boot_mount();')==1,'DX7 NOR boot reader changed')
    need('BB420_SOURCE_' not in out,'factory A/B/C samples reintroduced')
    return out

def load_bk11k_parent(root:Path)->str:
    """Regenerate BK11K using its own audited source transform, then SHA-gate."""
    import stagebk11k_physical_link as physical
    physical.build(root,False)  # Generates source only. NO link, FWSC or MIDI.
    path=root/'hardware/ac791n/build/stagebk11k_physical_link/BK11K_FM808_PHYSICAL_DX7_SOURCE_ONLY.c'
    need(path.is_file() and not path.is_symlink(),
         'canonical BK11K generated source missing or symlinked')
    raw=path.read_bytes()
    need(hashlib.sha256(raw).hexdigest()==PARENT_SHA,
         'BK11K pinned FM808 physical source changed; stop')
    return raw.decode('utf-8')

def build(root:Path,link:bool):
    sys.path.insert(0,str(root/'scripts'))
    # Use the canonical BK11K builder byte-for-byte.  Reimplementing its
    # source transform here changed only a C comment yet broke the pinned SHA.
    # Keep the *original* exact-source fingerprint gate in transform().
    source=load_bk11k_parent(root)
    src=transform(source)
    project=root/'hardware/ac791n/project'
    for name in ('beta100_abc_swap_service.c','beta100_abc_policy.c','beta100_abc_policy.h',
                 'stagebi_provisioner_service.c','stagebg_wire.c','stagebf_onecopy.c',
                 'bk11k_firmware_service.c'):
        f=project/name
        need(f.is_file() and not f.is_symlink(),'required source missing: '+name)
    service=(project/'beta100_abc_swap_service.c').read_text()
    need('bk9_slot_ready[slot]=0u' in service and
         'B100_BEGIN_REPLACE_ANYWAY' in service and
         'beta100_backed_up_on_wire[slot]' in service,
         'sample playback invalidation/permission gate missing')
    out=root/'hardware/ac791n/build/beta100_sample_swap'
    need(not out.is_symlink(),'output directory is a symlink')
    out.mkdir(parents=True,exist_ok=True)
    dst=out/'BBOY_Beta_1_0_0_FM811_SOURCE_ONLY.c'
    need(not dst.is_symlink(),'output source is a symlink')
    dst.write_text(src)
    print('PASS BETA 1.0.0: occupied A/B/C replacement source assembled with DX7 bank service')
    if link:
        import stagebk9_factory_free as bk9
        data={};bk9.actual_link(root,out,dst,data)
        need(data.get('result')=='JIELI LINK PASS — REVIEW ONLY — NO FLASH',
             'actual JieLi link failed')
        app=(out/'StageBK9_FM808_APP_LINK_ONLY.bin').read_bytes()
        need(data.get('factory_audio_absent_in_linked_app') is True,
             'permanent sample audio unexpectedly returned')
        need(data.get('ram_remaining',0)>=3072,'RAM headroom below 3 KiB')
        print('PASS BETA 1.0.0: real JieLi link; app bytes',data['linked_app_bytes'],
              '| RAM left',data['ram_remaining'])
    print('SOURCE / LINK ONLY — NOT FM-1_811 FWSC. FM808 stays installed.')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--link',action='store_true');ap.add_argument('--repo',type=Path,default=ROOT)
    args=ap.parse_args()
    try:build(args.repo.resolve(),args.link);return 0
    except Exception as e:print('STOP BETA 1.0.0:',e);return 1
if __name__=='__main__':raise SystemExit(main())
