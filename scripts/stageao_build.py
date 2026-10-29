#!/usr/bin/env python3
"""Stage AO: rebuild the verified Stage AN link with startup XIP validation.
Never alters the repository's protected original builder or writes to device.
"""
from __future__ import annotations
import argparse,hashlib,sys
from pathlib import Path

def stop(c,msg):
 if not c:raise SystemExit('STOP: Stage AO '+msg)
def rep(s,a,b,msg):stop(s.count(a)==1,msg);return s.replace(a,b,1)

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--repo',type=Path,required=True);a=ap.parse_args()
 root=a.repo.resolve();hw=root/'hardware/ac791n';out=hw/'build/stageao_link';out.mkdir(parents=True,exist_ok=True)
 stagean=hw/'build/stagean_link';src=(stagean/'bboy_beta43.c').read_text()
 stop((stagean/'StageAN_Link_Report.txt').is_file(),'Stage AN linked output missing')
 stop('LINK: SUCCESS' in (stagean/'StageAN_Link_Report.txt').read_text(),'Stage AN did not pass')
 stop('linked app SHA256: b41a15030f2582eb121412c10feb60d954dbd9e22ee780ca344ae57dcc60df0c' in (stagean/'StageAN_Link_Report.txt').read_text(),
  'Stage AN report not the pinned FM-1_794 experimental source parent')
 stop(src.count('static uint8_t bba_a_valid;')==1 and src.count('FM1_XIP(0x00080400u)')==1,'pinned Stage AN routing missing')
 # This is intentionally read-only; serial-flash writes remain globally blocked outside OTA.
 code='''
/* Stage AO: validate prepared A after normal SFC is available.
 * Read as CPU XIP (decrypted by hardware), never via raw SPI bytes.
 * Header/CRC are checked before the router can expose audio. */
#include "bba_slot.h"
static int stageao_xip_read(void *ctx, uint32_t off, uint8_t *dst, uint32_t n)
{
    uint32_t i;const volatile uint8_t *p;
    (void)ctx;
    if (!dst || !n || !FL_IN(off,n,BBA_SLOT_A,BBA_SLOT_END)) return -1;
    p=(const volatile uint8_t*)FL_XIP(off);
    for(i=0;i<n;i++) dst[i]=p[i];
    return 0;
}
static void stageao_validate_boot(void)
{
    bba_flash io={0};
    io.read=stageao_xip_read;
    io.owned_by_bboy=1u;
    io.write_authorised=0u;
    bba_a_valid=(bba_validate(&io,0,0)==BBA_OK)?1u:0u;
}
'''
 src=rep(src,'static uint8_t bba_a_valid;','static uint8_t bba_a_valid;'+code,'boot validator declaration')
 src=rep(src,'flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;',
   'flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;\n    if(flash_ok)stageao_validate_boot();',
   'flash initialization anchor')
 # Historical source-link identity is FM-1_994; packaging promotes to FM-1_794.
 # Do not pre-relabel to 793: that change was made only by the prior wrapper.
 (out/'bboy_beta43.c').write_text(src)
 import shutil
 for name in ('stagean_bbu_disabled.c','stagean_bba_readonly.c','stagean_usb_receipt.c'):
  shutil.copyfile(stagean/name,out/name)
 sys.path.insert(0,str(hw/'tools'))
 import build_beta01 as base
 gen=hw/'build/beta43_src';hal=hw/'.deps/sloop-fm1/firmware/hal';srcdir=hw/'.deps/sloop-fm1/firmware/src'
 flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
  '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),
  '-I'+str(gen.relative_to(root)),'-I'+str((hw/'project').relative_to(root)),
  '-I'+str(out.relative_to(root))]
 try:
  base.tc('cc','-c',hw/'.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
  for p,name in [(gen/'bboy_msfa_core.c','bboy_msfa_core'),(out/'bboy_beta43.c','bboy_beta43'),
                 (hw/'project/bba_slot.c','bba_slot'),(hw/'project/bba_bbx1.c','bba_bbx1')]:
   base.tc('cc',*flags,'-c',p,'-o',out/(name+'.o'))
  elf=out/'StageAO_FM794_LINK_REVIEW_ONLY.elf'
  base.tc('pi32v2/bin/ld','--gc-sections','-T',hw/'beta3/app.ld',
   out/'crt0.o',out/'bboy_beta43.o',out/'bboy_msfa_core.o',out/'bba_slot.o',out/'bba_bbx1.o','-o',elf)
  syms=base.tc('common/bin/objdump','-t',elf)
  for section in ('text','ram_text','data'):
   base.tc('common/bin/objcopy','-O','binary','-j','.'+section,elf,out/(section+'.bin'))
  image=bytearray((out/'text.bin').read_bytes())
  for section,name in [('ram_text','_rt_load'),('data','_data_load')]:
   blob=(out/(section+'.bin')).read_bytes() if (out/(section+'.bin')).exists() else b''
   if blob:
    gap=base.symval(syms,name)-base.APP_XIP-len(image)
    stop(gap>=0,'overlapping link section '+section)
    image+=b'\xff'*gap+blob
  image+=b'\xff'*(-len(image)%4)
  ram=base.symval(syms,'_bss_end')-base.RAM_ORIGIN
  rt=base.symval(syms,'_rt_end')-base.symval(syms,'_rt_start')
  stop(image[:4]==bytes.fromhex('04818000'),'unexpected entry stub')
  stop(len(image)<=0x80000-0x4120-16384,'link exceeds partition/cfg 16KiB reserve')
  stop(ram<=98304 and rt<=24576,'RAM limits')
  stop(image.count(b'FM-1_994')==2 and b'FM-1_793' not in image,
       'linked compiler identity must be exactly two FM-1_994 captions (legacy packager promotes post-link)')
  output=out/'StageAO_FM794_APP_REVIEW_ONLY.bin';output.write_bytes(image)
  report=(f'STAGE AO -- JIELI BUILD\nRESULT: SUCCESS (LINK ONLY)\n'
          f'Application: {len(image)} bytes\nRAM data+BSS: {ram}/98304\nFast RAM: {rt}/24576\n'
          f'App SHA256: {hashlib.sha256(image).hexdigest()}\n'
          'Sample A boot validation: linked\nBBX1 NOR upload: DISABLED\n'
          'OEM VM project writes: DISABLED\nFLASH APPROVAL: NO\n')
  (out/'StageAO_Link_Report.txt').write_text(report)
  print(report)
 except BaseException as e:
  (out/'StageAO_Link_Report.txt').write_text('STOP: '+str(e)+'\n')
  raise
if __name__=='__main__':main()
