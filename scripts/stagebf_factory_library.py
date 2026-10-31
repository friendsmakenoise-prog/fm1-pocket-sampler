#!/usr/bin/env python3
"""Extract original A/B/C sounds from pinned, authentic working FM793 source.

Writes ONLY to a Mac directory. No MIDI, NOR or firmware build operations.
Existing files are never overwritten. Also builds a single-copy three-slot
PROVISIONING FIXTURE, not a firmware image or a device upload.
"""
from __future__ import annotations
import argparse,hashlib,json,struct,zlib,sys
from pathlib import Path
from stagebf_onecopy import REF_SHA,SIZE,SAMPLES,sha,source_arrays,check
ROOT=Path(__file__).resolve().parents[1]

def slot_image(slot:int,audio:bytes)->bytes:
 assert len(audio)==SIZE
 header=bytearray(b'\xff'*1024)
 header[:4]=b'BBF1'
 struct.pack_into('<IIIII',header,4,1,slot,14400,SIZE,zlib.crc32(audio)&0xffffffff)
 struct.pack_into('<I',header,24,zlib.crc32(header[4:24])&0xffffffff)
 return bytes(header)+audio

def make_library(src:Path,destination:Path)->dict:
 raw=src.read_bytes();check(sha(raw)==REF_SHA,'FM793 source mismatch')
 sounds=source_arrays(raw.decode('utf-8'))
 check(not destination.exists(),'refusing overwrite existing factory sound library '+str(destination))
 destination.mkdir(parents=True,exist_ok=False)
 filedata={s+'.ulaw':v for s,v in sounds.items()}
 filedata['ABC_ONECOPY_PROVISIONING_FIXTURE.img']=b''.join(slot_image(i,sounds[s]) for i,s in enumerate('ABC'))
 manifest={'format':'BB-ONECOPY-PREPROVISION-V1','purpose':'DESKTOP-ONLY, NOT FIRMWARE',
  'sound_rate':14400,'sound_bytes_per_slot':SIZE,'slot_region':'0xA0000..0xD8FFF',
  'contents_sha256':{name:sha(v) for name,v in filedata.items()},
  'flash_file_generated':False,
  'warning':'DO NOT FLASH image. No USB write or updater format.'}
 for name,data in filedata.items():
  dest=destination/name
  with dest.open('xb') as f:f.write(data)
 (destination/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 print('Factory sounds staged on Mac:',destination)
 return manifest

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'))
 p.add_argument('--dest',type=Path,default=Path.home()/'Documents/FM1 B-Boy/Sound Library/Factory ABC StageBF')
 a=p.parse_args();root=a.repo.resolve();src=root/'hardware/ac791n/reference/FM793_verified_source.c'
 make_library(src,a.dest.expanduser())
if __name__=='__main__':main()
