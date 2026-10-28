#!/usr/bin/env python3
"""Pinned Beta905 -> Stage AM source and slot seed. Offline, no device I/O.
This emits integration SOURCE and a ROM sample A seed, NOT a flashable FWSC.
"""
import argparse,hashlib,json,struct,sys,zipfile,binascii
from pathlib import Path
BASE_SHA='df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
BANK_SHA='98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62'
SRC_SHA='e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6'
# NB SRC_SHA matches the ORIGINAL review source, not a linked output post-modification.
L=76800; SLOT=0x13000; HEADER=1024; FIRST=0x80000; END=0x93000

def sha(b):return hashlib.sha256(b).hexdigest()
def require(x,m):
 if not x:raise ValueError('STOP: '+m)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--bundle',type=Path,required=True);ap.add_argument('--outdir',type=Path,required=True);a=ap.parse_args()
 with zipfile.ZipFile(a.bundle) as z:
  require(z.testzip() is None,'review ZIP CRC'); names=z.namelist();require(len(names)==len(set(names)),'duplicate files');
  original=z.read('FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc')
  require(sha(original)==BASE_SHA,'pinned FWSC mismatch')
  raw=z.read('bboy_beta43.c');require(sha(raw)==SRC_SHA,'pinned main C source mismatch')
  source=raw.decode('utf-8')
 # Independent packaged app parser from previously audited Stage AJ script, imported only from our own source.
 scripts=Path(__file__).resolve().parent
 sys.path.insert(0,str(scripts))
 import stageam_pinned_decoder as dec
 _,_,entries=dec.parse_ufw(original)
 flash=next(e['raw'] for e in entries if e['name']=='flash.bin')
 area=dec.decrypt_app_area(flash)
 appoff=0x4120
 sample=area[appoff+0x17176:appoff+0x17176+L]
 bank=b''.join(area[appoff+i:appoff+i+L] for i in [0x17176,0x29d76,0x3c976])
 require(sha(bank)==BANK_SHA,'independent final package sample SHA mismatch')
 require(len(sample)==L,'sample A truncated')
 # Header records BMA1/version/length/CRC/samplerate, followed by 1004 erased bytes.
 header=struct.pack('<IIIII',0x31414d42,1,L,binascii.crc32(sample),14400)+bytes([255])*1004
 image=header+sample
 require(len(image)==SLOT,'sector image wrong length')
 out=a.outdir;out.mkdir(parents=True,exist_ok=True)
 (out/'StageAM_SeedA_OFFLINE_NOT_TO_FLASH.bin').write_bytes(image)
 # Source change: remove ONLY A ROM data. It is intentionally not yet a link-ready
 # firmware: the linker / JLFS ownership work must be implemented before enabling A XIP.
 import re
 pat=r'static const uint8_t BB420_SOURCE_A\[BB_CHOP_BREAK_FRAMES\] = \{.*?\n\};'
 m=list(re.finditer(pat,source,re.S))
 require(len(m)==1,'exactly one sample A array expected')
 outsrc=source[:m[0].start()]+'/* STAGE AM: Sample A moves to an owned NOR slot in the new filesystem. */\n'+source[m[0].end():]
 # Save as a DIFF-PLANNING copy, not build-ready: old route/static assertions still reference A.
 (out/'StageAM_NoA_Source_DRAFT_NOT_LINKABLE.c').write_text(outsrc)
 manifest={'source_fwsc_sha256':sha(original),'source_c_sha256':sha(raw),
 'sample_a_sha256':sha(sample),'slot_seed_sha256':sha(image),
 'slot_base':'0x80000','slot_end_exclusive':'0x93000','header_bytes':HEADER,
 'audio_bytes':L,'metadata_version':1,'codec':'8bit G711 u-law','sample_rate_hz':14400,
 'firmware_status':'NOT COMPILED; NOT SAFE TO FLASH',
 'pending':'JieLi relink, new JLFS app-area CRC boundary, physical XIP routing, BBX1 service wiring, hardware readback and recovery'}
 (out/'StageAM_Source_Manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 print('PASS: pinned source and sample extracted, Sample A one-copy 19-sector seed generated')
 print('STAGE AM STATUS: transaction core host-verified only; no flashable FM-1 firmware created')
 print('OUTPUT:',out)
if __name__=='__main__':main()
