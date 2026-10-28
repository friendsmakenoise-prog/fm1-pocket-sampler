#!/usr/bin/env python3
"""Stage AN: actual JieLi application compilation/link experiment, no firmware flashing.

Relinks FM-1_793 with A removed from .rodata and a guarded XIP pointer into
0x80400 (candidate location); retains the original B/C code and protection.
Explicitly locks BBU manufacturer-VM writes. Linked ELF/BIN are diagnostic
artifacts; this script never creates a .fwsc or runs M-UPGRADE.
"""
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path

PIN_FW = 'df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
PIN_C = 'e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6'
PIN_AUDIO_SHA = '621b3aa4de9beaa4217b85a0bbbebed27ccbe8427cb9483ed658d43536659205'
SOURCE_MEMBER='bboy_beta43.c'
FW_MEMBER='FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc'
SIZE=76800

def sha(b):return hashlib.sha256(b).hexdigest()
def need(a,msg):
    if not a: raise SystemExit('STOP: Stage AN '+msg)
def once(s,a,b,msg):
    need(s.count(a)==1,msg+f' (found {s.count(a)})');return s.replace(a,b,1)

def source_patch(raw):
    s=raw.decode('utf-8')
    # A is always exactly one contiguous u-law array in pinned generated source.
    p=re.compile(r'static const uint8_t BB420_SOURCE_A\[BB_CHOP_BREAK_FRAMES\] = \{.*?\n\};',re.S)
    hits=list(p.finditer(s));need(len(hits)==1,'one exact embedded Sample A declaration')
    s=s[:hits[0].start()]+'/* STAGE AN: Sample A is moved to a standalone, sector-aligned image. */'+s[hits[0].end():]
    old='    {BB420_SOURCE_A, BB_CHOP_BREAK_FRAMES},'
    new='    {(const uint8_t *)FM1_XIP(0x00080400u), BB_CHOP_BREAK_FRAMES},'
    s=once(s,old,new,'Stage AH A-route source')
    old='''_Static_assert(sizeof(BB420_SOURCE_A) / sizeof(BB420_SOURCE_A[0]) == BB_CHOP_BREAK_FRAMES,
               "Beta 4.3.2 source A frame count");'''
    s=once(s,old,'_Static_assert(BB_CHOP_BREAK_FRAMES == 76800u, "Stage AN audio A frame count");','A length assertion')
    # A valid new partition must be present before boot can permit audio from XIP.
    s=once(s,'static const bbah_phrase_ref bbah_rom_phrases[3] __attribute__((used)) = {',
      'static uint8_t bba_a_valid;\nstatic const bbah_phrase_ref bbah_rom_phrases[3] __attribute__((used)) = {',
      'route array introduction')
    s=once(s,'    const bbah_phrase_ref *ref = &bbah_rom_phrases[track < 2u ? track : 2u];',
        '    if (track==0u && !bba_a_valid) return 0xFFu;\n    const bbah_phrase_ref *ref = &bbah_rom_phrases[track < 2u ? track : 2u];',
        'XIP validation gate')
    # Deliberately lock the inherited experimental journal, rather than altering its address.
    s=once(s,'#include "bbu_flash_adapter.c"', '#include "stagean_bbu_disabled.c"',
      'VM project flash adapter')
    # The Stage AM core is linked through an explicit entry, but no device write
    # callback is connected in Stage AN (zero write permissions).
    s=once(s,'#include "bbx_receipt_service.c"',
       '#include "stagean_bba_readonly.c"\n#include "stagean_usb_receipt.c"',
       'USB service integration point')
    need('BB420_SOURCE_A[' not in s,'stale ROM A references')
    need(s.count('FL_RANGE_OK(off, n)')==1,'OTA-only access limit intact')
    return s

LOCKED='''/* Stage AN: project journal cannot write manufacturer VM.\n * Keep the read path for diagnostics and legacy recall, if valid, but force\n * all erase and program callbacks to return -1. */\nstatic int bbu_hal_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){\n (void)ctx; if(!flash_ok||!dst||!n||!FL_IN(off,n,BBU_BASE,BBU_END))return -1;\n return ota_fread(off,dst,n);\n}\nstatic int bbu_hal_erase(void *ctx,uint32_t off){(void)ctx;(void)off;return -1;}\nstatic int bbu_hal_prog(void *ctx,uint32_t off,const uint8_t *src,uint32_t n){\n (void)ctx;(void)off;(void)src;(void)n;return -1;\n}\nstatic bbu_io bbu_make_io(void){\n bbu_io io;unsigned i;io.ctx=0;io.write_approved=0;\n io.read=bbu_hal_read;io.erase=bbu_hal_erase;io.program=bbu_hal_prog;\n for(i=0;i<32u;i++){io.actual_bank_sha[i]=bb71_bank[i];io.legacy_bank_sha[i]=bb71_bank[i];}\n return io;\n}\nstatic int bbu_device_read(void *ctx,uint8_t *out,size_t cap,size_t *written){\n bbu_io io;(void)ctx;if(!flash_ok||bb430_seq_running||!bb40_audio_idle())return -1;\n io=bbu_make_io();return bbu_load(&io,out,cap,written)==BBU_OK?0:-1;\n}\nstatic int bbu_device_write(void *ctx,const uint8_t *bytes,size_t n){\n (void)ctx;(void)bytes;(void)n;return -1;\n}\n'''
READONLY='''/* Stage AN: real Stage AM core is compiled and linked for inspection.\n * Hardware upload remains LOCKED: no BBA owner or write callback exists.\n * Firmware must not be flashed: candidate XIP A slot is not packaged yet. */\n#include "bba_slot.h"\n#include "bba_bbx1.h"\nstatic bba_flash stagean_flash;\nstatic bba_bbx1 stagean_bbx_state;\nstatic bba_reply stagean_bbx_reply;\nstatic __attribute__((used,noinline)) int stagean_bbx_probe(const uint8_t *p,uint32_t n){\n stagean_flash.owned_by_bboy=0u;stagean_flash.write_authorised=0u;\n return bba_bbx1_receive(&stagean_bbx_state,&stagean_flash,p,n,0u,1,0,0,&stagean_bbx_reply);\n}\n'''

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--repo',required=True,type=Path);ap.add_argument('--bundle',required=True,type=Path);args=ap.parse_args()
 root=args.repo.resolve(); hw=root/'hardware/ac791n'; build=hw/'build';output=build/'stagean_link';output.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(args.bundle) as z:
  need(z.testzip() is None,'input bundle CRC')
  fw=z.read(FW_MEMBER);raw=z.read(SOURCE_MEMBER)
  usb=z.read('bbx_receipt_service.c').decode('utf-8')
 need(sha(fw)==PIN_FW and sha(raw)==PIN_C,'pinned FM-1_793 input SHA')
 main_c=source_patch(raw)
 (output/'bboy_beta43.c').write_text(main_c)
 (output/'stagean_bbu_disabled.c').write_text(LOCKED)
 (output/'stagean_bba_readonly.c').write_text(READONLY)
 need(usb.count(' (void)bbx_receipt_receive(&bbx_ac_rx,p,n,bb_ms(),')==1,
      'legacy BBX USB receiver source signature changed')
 usb=usb.replace(' (void)bbx_receipt_receive(&bbx_ac_rx,p,n,bb_ms(),',
        ' (void)stagean_bbx_probe(p,n);\n (void)bbx_receipt_receive(&bbx_ac_rx,p,n,bb_ms(),',1)
 (output/'stagean_usb_receipt.c').write_text(usb)
 gen=build/'beta43_src';need((gen/'bboy_msfa_core.c').is_file(),'existing JieLi generated core (run historical Beta905 build first)')
 need((hw/'project/bba_slot.c').is_file() and (hw/'project/bba_bbx1.c').is_file(),'Stage AM source absent')
 need((hw/'beta3/app.ld').is_file(),'JieLi linker script missing')
 sys.path.insert(0,str(hw/'tools'))
 import build_beta01 as base
 hal=hw/'.deps/sloop-fm1/firmware/hal';srcdir=hw/'.deps/sloop-fm1/firmware/src'
 need(hal.is_dir() and srcdir.is_dir(),'pinned Sloop HAL missing')
 flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
        '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),
        '-I'+str(gen.relative_to(root)),'-I'+str((hw/'project').relative_to(root)),
        '-I'+str(output.relative_to(root))]
 report=[]
 try:
  base.tc('cc','-c',hw/'.deps/sloop-fm1/firmware/crt0.S','-o',output/'crt0.o')
  base.tc('cc',*flags,'-c',gen/'bboy_msfa_core.c','-o',output/'bboy_msfa_core.o')
  base.tc('cc',*flags,'-c',output/'bboy_beta43.c','-o',output/'bboy_beta43.o')
  base.tc('cc',*flags,'-c',hw/'project/bba_slot.c','-o',output/'bba_slot.o')
  base.tc('cc',*flags,'-c',hw/'project/bba_bbx1.c','-o',output/'bba_bbx1.o')
  elf=output/'StageAN_FM794_LINK_REVIEW_ONLY.elf'
  base.tc('pi32v2/bin/ld','--gc-sections','-T',hw/'beta3/app.ld',
          output/'crt0.o',output/'bboy_beta43.o',output/'bboy_msfa_core.o',
          output/'bba_slot.o',output/'bba_bbx1.o','-o',elf)
  symbols=base.tc('common/bin/objdump','-t',elf)
  for section in ('text','ram_text','data'):
   dest=output/(section+'.bin')
   base.tc('common/bin/objcopy','-O','binary','-j','.'+section,elf,dest)
  image=bytearray((output/'text.bin').read_bytes())
  def sym(name):return base.symval(symbols,name)
  for section,name in [('ram_text','_rt_load'),('data','_data_load')]:
   path=output/(section+'.bin'); part=path.read_bytes() if path.exists() else b''
   if part:
    gap=sym(name)-base.APP_XIP-len(image)
    need(gap>=0,'section overlap '+section)
    image += b'\xff'*gap+part
  image+=b'\xff'*(-len(image)%4)
  (output/'StageAN_FM794_APP_REVIEW_ONLY.bin').write_bytes(image)
  data_bss=sym('_bss_end')-base.RAM_ORIGIN
  fast=sym('_rt_end')-sym('_rt_start')
  # Leave 0x200 bytes for cfg_tool.bin and 16KiB reserve BELOW 0x80000.
  physical_app_start=0x4120
  size_cap=0x7fe00-physical_app_start
  budget=size_cap-16384
  report=['STAGE AN -- ACTUAL JIELI SOURCE LINK (NOT FLASHABLE)',
    'LINK: SUCCESS',f'compiled app bytes: {len(image)}',f'compilation budget: {budget}',
    f'app fit with 16KiB reserve: {len(image)<=budget}',
    f'RAM data+BSS: {data_bss} / 98304',f'fast RAM code: {fast} / 24576',
    f'linked app SHA256: {sha(image)}',f'linked ELF SHA256: {sha(elf.read_bytes())}',
    'UNPACKAGED A SLOT: 0x80000..0x92FFF (NOT CURRENTLY CONSTRUCTED)',
    'USB BBA probe: linked but write locked; sample A boot validation: not wired',
    'NOT A SWAP-FUNCTIONAL BUILD: NO FWSC, NO FLASH, NO DEVICE USB I/O',
    'VERDICT: REVIEW ONLY / further integration needed']
  if len(image)>budget or data_bss>98304 or fast>24576:
   report.append('STOP: SIZE / RESOURCE BUDGET EXCEEDED; DO NOT PACKAGE')
 except BaseException as exc:
  report=['STAGE AN -- JIELI LINK STOPPED','ERROR: '+str(exc),
          'NO FWSC CREATED; NO FLASH / DEVICE I/O; upload this report plus compiler log']
  (output/'StageAN_Link_Report.txt').write_text('\n'.join(report)+'\n')
  raise
 (output/'StageAN_Link_Report.txt').write_text('\n'.join(report)+'\n')
 print('\n'.join(report))
if __name__=='__main__':main()
