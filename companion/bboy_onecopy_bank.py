"""Stage AU: OFFLINE one-copy A/B/C bank composer for FM-1 Companion.

A/B/C contain exactly one 76,800-byte audio payload each, plus one small
transaction header. This never opens MIDI, never writes flash, and never
claims device-backup authority. Each slot can be replaced independently in
this local *image*; live writes need a separately audited implementation.
"""
from __future__ import annotations
import argparse,binascii,hashlib,json,struct,tempfile,os,sys
from pathlib import Path

AUDIO=76800;HEAD=1024;SECTOR=4096;SLOT=19*SECTOR
BASE={'B':0x5a000,'C':0x6d000,'A':0x80000}
POOL_BASE=0x5a000;POOL_END=0x93000;MAGIC=0x31414d42

def sha(x):return hashlib.sha256(x).hexdigest()
def ensure(ok,msg):
 if not ok:raise ValueError('Stage AU STOP: '+msg)

def slot(blob:bytes)->bytes:
 ensure(len(blob)==AUDIO,'audio must be 76,800 bytes')
 header=struct.pack('<IIIII',MAGIC,1,AUDIO,binascii.crc32(blob)&0xffffffff,14400)
 return header + b'\xff'*(HEAD-len(header)) + blob + b'\xff'*(SLOT-HEAD-len(blob))

def verify(data:bytes):
 ensure(len(data)==SLOT,'19-sector slot length incorrect')
 mag,ver,n,crc,rate=struct.unpack_from('<IIIII',data,0)
 ensure((mag,ver,n,rate)==(MAGIC,1,AUDIO,14400),'slot header invalid')
 ensure(data[20:HEAD]==b'\xff'*(HEAD-20),'unexpected header gap contents')
 ensure(data[HEAD+AUDIO:]==b'\xff'*(SLOT-HEAD-AUDIO),'unexpected trailing sector contents')
 audio=data[HEAD:HEAD+AUDIO]
 ensure(binascii.crc32(audio)&0xffffffff==crc,'payload CRC mismatch')
 return {'audio_sha256':sha(audio),'payload_crc32':f'{crc:08x}','bytes':n}

def pack(sounds:dict[str,bytes])->tuple[bytes,dict]:
 ensure(set(sounds)==set('ABC'),'all three prepared samples required')
 image=bytearray(b'\xff'*(POOL_END-POOL_BASE));details={}
 for name,offset in BASE.items():
  data=slot(sounds[name]);start=offset-POOL_BASE
  ensure(start%SECTOR==0 and start+SLOT<=len(image),'sector geometry invalid')
  image[start:start+SLOT]=data
  details[name]={'physical_base':hex(offset),'audio_base':hex(offset+HEAD),**verify(data)}
 ensure(len(image)==57*SECTOR,'expected 57-sector one-copy bank')
 return bytes(image),{'format':'FM1-ONECOPY-AU1','device_writes_enabled':False,
                       'source_audio_versions_on_device':1,'slots':details,
                       'image_sha256':sha(image),'image_size':len(image),
                       'hardware_installation_approved':False}

def unpack(image:bytes)->dict[str,bytes]:
 ensure(len(image)==POOL_END-POOL_BASE,'bank image length invalid')
 result={}
 for name,offset in BASE.items():
  start=offset-POOL_BASE;data=image[start:start+SLOT]
  verify(data);result[name]=data[HEAD:HEAD+AUDIO]
 return result

def from_vault(vault:Path,output:Path):
 vault=Path(vault).expanduser().resolve();output=Path(output).expanduser().resolve()
 ensure(vault.is_dir(),'vault directory unavailable')
 ensure(not output.is_relative_to(vault),'output must be outside vault folder')
 ensure(output.parent.is_dir() and not output.is_symlink(),'output parent unavailable or symlink')
 sys.path.insert(0,str(Path(__file__).resolve().parent))
 import bboy_swap_staging as st
 st.manifest(vault) # validates metadata and CRC for prepared audio
 sounds={}
 for name in 'ABC':
  path=vault/'phrases'/f'{name}.ulaw'
  ensure(path.is_file() and not path.is_symlink(),'slot '+name+' not staged')
  sounds[name]=path.read_bytes()
 image,report=pack(sounds)
 ensure(unpack(image)==sounds,'independent roundtrip mismatch')
 fd,tmp=tempfile.mkstemp(prefix='.fm1-au-',dir=output.parent)
 try:
  with os.fdopen(fd,'wb') as f:
   f.write(image);f.flush();os.fsync(f.fileno())
  os.replace(tmp,output)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)
 report['output']=str(output)
 return report

def main():
 p=argparse.ArgumentParser(description='Build OFFLINE one-copy A/B/C bank. NO USB/FLASH.')
 p.add_argument('vault',type=Path);p.add_argument('output_image',type=Path)
 a=p.parse_args();print(json.dumps(from_vault(a.vault,a.output_image),indent=2))
if __name__=='__main__':main()
