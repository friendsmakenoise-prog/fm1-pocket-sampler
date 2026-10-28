#!/usr/bin/env python3
"""FM-1_791 / Stage AC: REAL read-only USB BBX1 receipt build.
Existing Stage W 790 source/OTA/project safety gates are inherited unchanged.
Build only. NO USB sender, NO physical installation, NO sample NOR allocation.
"""
from __future__ import annotations
import hashlib,shutil,zipfile
from pathlib import Path
import build_beta902_stagew as stagew
import beta902_stagew_controls as w
import beta903_stageac_controls as ac
import build_beta721_musical_sync as musical

ROOT=Path(__file__).resolve().parents[3]
PRJ=ROOT/'hardware/ac791n/project'
BUILD=ROOT/'hardware/ac791n/build'
FW=BUILD/'FM1_BBoy_Beta903_FM-1_791_BBX1_RX_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta903_FM791_BBX1_Receiver_Build_Report.txt'
BUNDLE=BUILD/'Beta903_FM791_BBX1_Receiver_Review_Bundle.zip'
CORE=('bbx_receipt_core.h','bbx_receipt_core.c','bbx_receipt_service.c')

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,msg):
 if not ok:raise RuntimeError('STOP: Stage AC '+msg)

def build():
 # A new candidate is never allowed to replace the installed FM790 artifact.
 for file in CORE:require((PRJ/file).is_file(),'required receiver source absent: '+file)
 old_promote,old_demote,old_product=w.promote,w.demote,w.PRODUCT
 old_regen=musical.regen
 original={k:getattr(stagew,k) for k in ('FW','REPORT','BUNDLE')}
 def patch(s):return ac.patch_790(old_promote(s))
 def shadow(s):return old_demote(ac.reverse_790(s))
 def with_core():
  out=old_regen()
  gen=musical.GENERATED
  for name in CORE:
   shutil.copyfile(PRJ/name,gen/name)
   out[name]=sha(gen/name)
  return out
 try:
  w.promote=patch;w.demote=shadow;w.PRODUCT=ac.PRODUCT
  musical.regen=with_core
  stagew.FW=FW;stagew.REPORT=REPORT;stagew.BUNDLE=BUNDLE
  # Stage W re-runs all inherited Stage V/Lean50 safety gates, exact
  # binary hashes, memory limits, FM bank/sample bank and boot checks.
  stagew.build()
  require(FW.is_file() and BUNDLE.is_file(),'incomplete JieLi build')
  gen=musical.GENERATED
  src=(gen/'bboy_beta43.c').read_text()
  require(src.count(ac.INSERT)==1 and src.count(ac.DISPATCH_NEW)==1 and
          src.count(ac.DISPATCH)==1,
          'BBX1 wrapper missing or inherited 7.2.1 dispatch altered')
  require(src.count(w.LEGACY_FLASH_GATE)==1 and w.STAGEU_FLASH_GATE not in src,
          'OTA-only gate changed')
  for term in ('bbx_receipt_receive(', 'BBX_R_LOCKED', 'ota_frame_done();'):
   require(term in (gen/'bbx_receipt_service.c').read_text() or
           term in (gen/'bbx_receipt_core.c').read_text(),
           'receipt-only safeguard missing: '+term)
  for forbidden in ('fl_prog_ram(', 'fl_erase4k_ram(', 'bbu_prog_ram(',
                    'syscfg_write(', 'ota_prog(', 'sample_switch('):
   require(all(forbidden not in (gen/name).read_text() for name in CORE),
           'sample receiver contains flash write or sample switch: '+forbidden)
  for filename in CORE:require((gen/filename).read_bytes()==(PRJ/filename).read_bytes(),
                               'receiver source changed during compile')
  from beta71_stage_d_finalize import inspect
  _,_,_,_,app=inspect(FW.read_bytes(),ac.PRODUCT)
  tail=len(app)-len(app.rstrip(b'\xff'))
  require(tail>=16384,'application violates 16KiB reserve')
  require(app.count(ac.PRODUCT.encode())==2 and ac.MARKER.encode() in app,
          'FM791 identity or linked BBX1 marker absent')
  rep=REPORT.read_text()
  REPORT.write_text('\n'.join([
    'FM-1_791 STAGE AC — BBX1 RECEIVE-ONLY USB HANDSHAKE (REVIEW)',
    'No sample NOR writes. No sample playback switching. ACTIVATE always LOCKED.',
    'FM790 project NOR journal and OTA updater unchanged.',
    'USB MIDI frame receiver reused, packet CRC and order/timeout checks added.',
    'Product: '+ac.PRODUCT,'Firmware SHA256: '+sha(FW),
    'Remaining app tail: '+str(tail)+' bytes; reserve 16384 bytes.',
    'No device flashing approved until independent linked ELF/resource review.',
    '',rep]))
  elf=BUILD/'bboy_beta43.elf'
  require(elf.is_file() and elf.read_bytes()[:4]==b'\x7fELF','missing linked ELF')
  # Stage W already generated the archive; replace metadata, add source & ELF.
  temp=BUNDLE.with_suffix('.repack.tmp')
  with zipfile.ZipFile(BUNDLE) as zin,zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as zout:
   seen=set()
   for info in zin.infolist():
    require(info.filename not in seen,'duplicate archive entry')
    seen.add(info.filename)
    if info.filename==REPORT.name:blob=REPORT.read_bytes()
    else:blob=zin.read(info.filename)
    zout.writestr(info,blob)
   for f in CORE:
    require(f not in seen,'duplicate receiver source entry: '+f)
    zout.writestr(f,(gen/f).read_bytes())
   for f in ('beta903_stageac_controls.py','build_beta903_stageac.py'):
    require(f not in seen,'duplicate Stage AC build script: '+f)
    zout.writestr(f,(ROOT/'hardware/ac791n/tools'/f).read_bytes())
  temp.replace(BUNDLE)
  with zipfile.ZipFile(BUNDLE) as z:
   require(z.testzip() is None and z.read(FW.name)==FW.read_bytes() and
           z.read('bboy_beta43.elf')==elf.read_bytes(),
           'final Stage AC bundle proof failed')
  print('STAGE AC / FM-1_791 RECEIPT-ONLY LINK PASS')
  print('NO SAMPLE FLASH WRITES. NO INSTALL APPROVAL. Upload:',BUNDLE)
 finally:
  w.promote,w.demote,w.PRODUCT=old_promote,old_demote,old_product
  musical.regen=old_regen
  for name,v in original.items():setattr(stagew,name,v)

if __name__=='__main__':build()
