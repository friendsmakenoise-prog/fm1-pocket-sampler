#!/usr/bin/env python3
"""BK11J: add disabled 0x04 DX7 service to audited BK11H FM808 source.

Uses exact FM808 source + BK11H transform; no physical NOR writer and no FWSC.
Optional JieLi link on Mac; existing USB services and OTA chain preserved.
"""
from __future__ import annotations
import argparse,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
P='hardware/ac791n/project/'
M='BK11J-USB04-DX7-WRITES-LOCKED-NO-NOR-ADDRESS'

def source(root:Path)->str:
    sys.path.insert(0,str(root/'scripts'))
    import stagebk11h_nor_reader_integration as h
    original=h.validate_inputs(root)
    linked=h.transform(original)
    a='#include "stagebi_provisioner_service.c"'
    if linked.count(a)!=1:raise ValueError('Stage BI include anchor changed')
    linked=linked.replace(a,a+'\n#include "bk11j_firmware_service.c"',1)
    d='if (!stagebi_usb_service() && !bbx_receipt_service()) {'
    if linked.count(d)!=1:raise ValueError('USB dispatch anchor changed')
    linked=linked.replace(d,'if (!bk11j_usb_service() && !stagebi_usb_service() && !bbx_receipt_service()) {',1)
    if linked.count('bk11h_prepare_before_audio()')!=1:raise ValueError('BK11H audio init changed')
    return linked

def review(root:Path,link=False):
    pro=root/P
    service=(pro/'bk11j_firmware_service.c').read_text()
    core=(pro/'bk11j_wire.c').read_text()
    writer=(pro/'bk11i_bank_write.c').read_text()
    if service.count('bk11j_receive(&bk11j_runtime,0,&permission,frame,')!=1:
        raise ValueError('BK11J firmware must pass NULL flash adapter')
    if core.count('#if defined(BK11I_HOST_SIMULATION) && BK11I_HOST_SIMULATION == 1')!=1:
        raise ValueError('production BK11J write gate changed')
    if '#if !defined(BK11I_HOST_SIMULATION) || BK11I_HOST_SIMULATION != 1' not in writer:
        raise ValueError('BK11I production lock removed')
    if not (pro/'bk11b_bank.c').is_file():raise ValueError('BK11B missing')
    generated=source(root)
    if generated.count('bk11j_usb_service()')!=1:raise ValueError('USB chain not unique')
    if 'BK11J_HOST_SIMULATION' in generated or '-DBK11I_HOST_SIMULATION' in generated:
        raise ValueError('host simulation macro in firmware source')
    out=root/'hardware/ac791n/build/stagebk11j_usb_bridge'
    out.mkdir(parents=True,exist_ok=True)
    dest=out/'BK11J_FM808_DX7_USB_SOURCE_ONLY.c'
    if dest.is_symlink():raise ValueError('output source symlinked')
    dest.write_text(generated)
    print('PASS BK11J: USB 0x04 dispatch integrated, BBX2/OTA unchanged, writes locked')
    print('SOURCE:',dest)
    if link:
        sys.path.insert(0,str(root/'scripts'))
        import stagebk9_factory_free as bk9
        info={};bk9.actual_link(root,out,dest,info)
        if info.get('result')!='JIELI LINK PASS — REVIEW ONLY — NO FLASH':
            raise ValueError('JieLi linker preservation check failed')
        app=(out/'StageBK9_FM808_APP_LINK_ONLY.bin').read_bytes()
        if app.count(M.encode())!=1:raise ValueError('linked 0x04 marker missing')
        if info.get('factory_audio_absent_in_linked_app') is not True:
            raise ValueError('duplicate factory samples linked')
        print('PASS BK11J: real JieLi link, app bytes=',info.get('linked_app_bytes'),
              'RAM remaining=',info.get('ram_remaining'))
        print('This is NOT a flashable application.')
    print('FM808 INSTALLED UNCHANGED. NO NOR ADDRESS OR WRITE PATH. NO FWSC.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--link',action='store_true');p.add_argument('--repo',type=Path,default=ROOT)
    args=p.parse_args()
    try:review(args.repo.resolve(),args.link);return 0
    except Exception as e:print('STOP BK11J:',e);return 1
if __name__=='__main__':raise SystemExit(main())
