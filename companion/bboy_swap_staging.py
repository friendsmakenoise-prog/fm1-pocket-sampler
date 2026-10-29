"""FM-1 Companion functional local swap vault (Stage AS).

This library stages actual audio, drum-pad WAVs, DX7 32-voice SysEx banks,
monophonic bass JSON and project backups. It deliberately NEVER performs USB,
SysEx sends, flash writes or grants on-device backup/write authority.

Stage a single file with CLI; manifest includes SHA-256 and explicit capability
limits. Make a local complete ZIP backup with create_archive().
"""
from __future__ import annotations
import argparse, binascii, hashlib, json, math, os, shutil, struct, tempfile, wave, zipfile
from pathlib import Path

RATE=14400; FRAMES=76800; SLOTS='ABC'; FORMAT='BBOY-SWAP-STAGING-AS1'

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def check(ok:bool,msg:str):
 if not ok:raise ValueError(msg)
def safe_root(root:Path)->Path:
 root=Path(root).expanduser().resolve()
 check(root.exists() and root.is_dir(),'Vault folder does not exist')
 return root

def put(root:Path,relative:str,blob:bytes):
 root=safe_root(root);out=root/relative
 check(out.resolve().is_relative_to(root),'Unsafe output path')
 out.parent.mkdir(exist_ok=True,parents=True)
 check(not out.is_symlink(),'Refusing to overwrite symlink')
 fd,temp=tempfile.mkstemp(dir=out.parent,prefix='.staging-')
 try:
  with os.fdopen(fd,'wb') as w:
   w.write(blob);w.flush();os.fsync(w.fileno())
  os.replace(temp,out)
 finally:
  if os.path.exists(temp):os.unlink(temp)
 return out

def pcm_wav(src:Path):
 """Read RIFF PCM WAV (8/16/24/32-bit), downmix and return signed 16-bit samples.
 Not a general compressed-file decoder. Does not silently pitch-shift audio.
 """
 with wave.open(str(src),'rb') as f:
  nch=f.getnchannels();sw=f.getsampwidth();rate=f.getframerate();n=f.getnframes()
  check(f.getcomptype()=='NONE' and sw in (1,2,3,4) and 1<=nch<=8,'PCM WAV expected (8/16/24/32 bit)')
  check(8000<=rate<=192000 and n<=rate*60,'WAV sample rate/60-second input limit')
  data=f.readframes(n)
 check(len(data)==n*nch*sw,'Truncated WAV')
 mono=[]
 for i in range(0,len(data),nch*sw):
  accum=0
  for ch in range(nch):
   p=data[i+ch*sw:i+(ch+1)*sw]
   if sw==1:sample=(p[0]-128)<<8
   else:sample=int.from_bytes(p,'little',signed=True)>>(8*(sw-2)) if sw>=2 else 0
   accum+=sample
  mono.append(max(-32768,min(32767,round(accum/nch))))
 return mono,rate

def ulaw_sample(v:int)->int:
 """G.711 μ-law ITU-T compatible 16-bit PCM encoder, zero -> 0xff."""
 v=max(-32768,min(32767,int(v)));sign=0x80 if v<0 else 0
 mag=min(((-v) if v<0 else v),32635)+132
 exponent=max(0,min(7,mag.bit_length()-8))
 mantissa=(mag>>(exponent+3))&15
 return (~(sign | (exponent<<4) | mantissa))&255

def wav_to_ulaw(src:Path,trim=False):
 mono,rate=pcm_wav(src)
 duration=len(mono)/rate
 if duration>FRAMES/RATE+0.001 and not trim:raise ValueError('WAV is longer than 5.33 s; select --trim to shorten intentionally')
 buf=bytearray()
 for i in range(FRAMES):
  pos=i*rate/RATE;idx=int(pos);frac=pos-idx
  if idx>=len(mono):v=0
  elif idx+1>=len(mono):v=mono[idx]
  else:v=int(round(mono[idx]*(1-frac)+mono[idx+1]*frac))
  buf.append(ulaw_sample(v))
 return bytes(buf), {'source_rate_hz':rate,'source_seconds':round(duration,6),'trimmed':duration>FRAMES/RATE+0.001,
                      'zero_padded':duration<FRAMES/RATE-0.001}

def stage_phrase(root:Path,slot:str,source:Path,trim=False):
 check(slot in SLOTS,'Slot must be A, B or C')
 src=Path(source).expanduser();check(src.is_file(),'Source not found')
 if src.suffix.lower()=='.ulaw':
  blob=src.read_bytes();check(len(blob)==FRAMES,'Prepared u-law must be exactly 76,800 bytes')
  info={'format':'prepared G711 u-law','source_seconds':FRAMES/RATE}
 else:
  check(src.suffix.lower()=='.wav','Only PCM WAV and raw 76,800-byte .ulaw currently supported')
  blob,info=wav_to_ulaw(src,trim=trim)
 check(len(blob)==FRAMES,'Incorrect prepared sample size')
 path=put(root,f'phrases/{slot}.ulaw',blob)
 meta={'slot':slot,'sha256':sha(blob),'crc32':f'{binascii.crc32(blob)&0xffffffff:08x}',
       'bytes':len(blob),'codec':'G.711 u-law','rate':RATE,'source_name':src.name,**info}
 put(root,f'phrases/{slot}.json',(json.dumps(meta,indent=2)+'\n').encode())
 return path,meta

def stage_drum(root:Path,pad:int,source:Path):
 check(isinstance(pad,int) and 1<=pad<=16,'Drum pad must be 1–16')
 src=Path(source).expanduser();check(src.is_file() and src.suffix.lower()=='.wav','Drum sample must be PCM WAV')
 mono,rate=pcm_wav(src)
 check(len(mono)>0,'Empty WAV')
 path=put(root,f'drums/pad_{pad:02}.wav',src.read_bytes())
 meta={'pad':pad,'source_name':src.name,'sha256':sha(path.read_bytes()),'rate':rate,
       'frames':len(mono),'note_mapping':'preserve existing FM-1 pad/SEQ; hardware upload not available'}
 put(root,f'drums/pad_{pad:02}.json',(json.dumps(meta,indent=2)+'\n').encode())
 return path,meta

def parse_dx7_bulk(raw:bytes):
 """Split authentic Yamaha DX7 32-voice bulk SysEx, 4104 bytes each.
 This is an archive/parser; firmware voice mapping is NOT yet implemented.
 """
 check(len(raw)>0 and len(raw)%4104==0,'DX7 bulk .syx requires complete 4104-byte messages')
 voices=[]
 for start in range(0,len(raw),4104):
  msg=raw[start:start+4104]
  check(msg[:6]==bytes.fromhex('f04300092000') and msg[-1]==0xf7,'Not Yamaha DX7 32-voice bulk SysEx')
  data=msg[6:6+4096];check(all(b<128 for b in data),'DX7 voice payload must be 7-bit')
  check(((sum(data)+msg[-2])&127)==0,'DX7 SysEx checksum incorrect')
  voices.extend([data[i:i+128] for i in range(0,4096,128)])
 return voices

def stage_syx(root:Path,src:Path):
 src=Path(src).expanduser();check(src.is_file() and src.suffix.lower()=='.syx','Expected .syx file')
 raw=src.read_bytes();voices=parse_dx7_bulk(raw)
 folder=safe_root(root)/'fm_syx';folder.mkdir(exist_ok=True)
 # Immutable source retained. Multiple uploaded banks get deterministic names.
 dest=f'{sha(raw)[:16]}.syx';put(root,'fm_syx/'+dest,raw)
 return {'file':dest,'sha256':sha(raw),'voices':len(voices),'voice_hashes':[sha(v) for v in voices]}

def stage_bass(root:Path,src:Path):
 src=Path(src).expanduser();check(src.is_file() and src.suffix.lower()=='.json','Expected bass preset .json')
 raw=src.read_bytes();data=json.loads(raw)
 check(isinstance(data,list) and len(data)<=128 and all(isinstance(p,dict) and isinstance(p.get('name'),str) and 0<len(p['name'])<=80 for p in data),
       'Bass preset JSON must be a list of up to 128 objects, each with a name')
 dest=f'{sha(raw)[:16]}.json';put(root,'bass/'+dest,raw)
 return {'file':dest,'count':len(data),'sha256':sha(raw),'encoding':'source JSON preserved; hardware conversion pending'}

def stage_project_backup(root:Path,src:Path):
 src=Path(src).expanduser();check(src.is_file(),'Project file missing')
 raw=src.read_bytes();check(len(raw)<=50_000_000,'Project backup exceeds 50 MB')
 name=f'{sha(raw)[:16]}{src.suffix.lower() or ".bin"}'
 put(root,'projects/'+name,raw)
 return {'file':name,'bytes':len(raw),'sha256':sha(raw),'hardware_backup_verified':False}

def offline_bbx1_plan(root:Path,slot:str,nonce:int=1):
 """Run the existing Stage AD BBX1 packet generator; NEVER connect to MIDI."""
 import bboy_assetproto as protocol
 check(slot in SLOTS,'Unexpected slot')
 p=safe_root(root)/f'phrases/{slot}.ulaw'
 check(p.is_file() and not p.is_symlink(),'Prepared phrase missing')
 raw=p.read_bytes();check(len(raw)==FRAMES,'Bad phrase length')
 plan=protocol.plan_slot(slot,raw,nonce=nonce)
 check(plan['chunks']==2400 and plan['sha256']==sha(raw),'BBX1 transfer plan mismatch')
 return {'slot':slot,'packets':plan['chunks'],'crc32':plan['crc32'],
  'sha256':plan['sha256'],'begin_wire_bytes':len(plan['begin_packet']),
  'total_data_wire_bytes':sum(len(x) for x in plan['packets']),
  'device_transmission_enabled':False}

def manifest(root:Path):
 root=safe_root(root)
 files={};voice_total=0
 for folder in ['phrases','drums','fm_syx','bass','projects']:
  for p in sorted((root/folder).glob('*')) if (root/folder).is_dir() else []:
   check(p.is_file() and not p.is_symlink(),'Symlink/foreign item in vault')
   rel=p.relative_to(root).as_posix();blob=p.read_bytes()
   files[rel]={'sha256':sha(blob),'bytes':len(blob)}
   if folder=='fm_syx' and p.suffix.lower()=='.syx':voice_total+=len(parse_dx7_bulk(blob))
 for slot in SLOTS:
  name=f'phrases/{slot}.ulaw';meta=f'phrases/{slot}.json'
  if name in files or meta in files:
   check(name in files and meta in files,'Incomplete audio and metadata pair: '+slot)
   sample=(root/name).read_bytes();m=json.loads((root/meta).read_text())
   check(len(sample)==FRAMES and m.get('sha256')==sha(sample) and m.get('slot')==slot and
         m.get('crc32')==f'{binascii.crc32(sample)&0xffffffff:08x}',
         'Corrupted phrase audio or mismatched metadata: '+slot)
 for pad in range(1,17):
  name=f'drums/pad_{pad:02}.wav';meta=f'drums/pad_{pad:02}.json'
  if name in files or meta in files:
   check(name in files and meta in files,'Incomplete drum audio/metadata pair: '+str(pad))
   m=json.loads((root/meta).read_text());check(m.get('pad')==pad and m.get('sha256')==files[name]['sha256'],
     'Corrupted drum file/metadata: '+str(pad))
 return {'format':FORMAT,'files':files,'slots_staged':[x for x in SLOTS if f'phrases/{x}.ulaw' in files],
         'drum_pads_staged':sorted(int(p[10:12]) for p in files if p.startswith('drums/pad_') and p.endswith('.wav')),
         'dx7_voices_available':voice_total,'dx7_50_voice_target_ready_for_mapping':voice_total>=50,
         'hardware_transfer_enabled':False,'on_device_backup_authority':False,
         'target':'Companion asset staging; firmware bridge remains unapproved',
         'warning':'Do not flash, erase or send BBX1 ACTIVATE using this bundle.'}

def create_archive(root:Path, dest:Path):
 root=safe_root(root);dest=Path(dest).expanduser().resolve()
 check(not dest.is_relative_to(root),'Archive output must be outside vault')
 m=manifest(root);content=(json.dumps(m,indent=2,sort_keys=True)+'\n').encode()
 put(root,'swap_manifest.json',content)
 allfiles=[p for p in sorted(root.rglob('*')) if p.is_file()]
 check(all(not p.is_symlink() for p in allfiles),'Symlinks forbidden')
 with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED) as zipout:
  for p in allfiles:zipout.write(p,p.relative_to(root).as_posix())
 return dest,m

def cli():
 p=argparse.ArgumentParser(description='Offline B-Boy Companion swaps (NO MIDI/device access)')
 p.add_argument('--vault',type=Path,default=Path.home()/'Documents/B-Boy Swap Vault')
 subs=p.add_subparsers(dest='action',required=True)
 s=subs.add_parser('phrase');s.add_argument('slot',choices=list(SLOTS));s.add_argument('file',type=Path);s.add_argument('--trim',action='store_true')
 s=subs.add_parser('drum');s.add_argument('pad',type=int);s.add_argument('file',type=Path)
 for name in ('syx','bass','project'):
  s=subs.add_parser(name);s.add_argument('file',type=Path)
 s=subs.add_parser('plan');s.add_argument('slot',choices=list(SLOTS))
 subs.add_parser('status')
 s=subs.add_parser('backup');s.add_argument('output_zip',type=Path)
 a=p.parse_args();a.vault.mkdir(parents=True,exist_ok=True)
 if a.action=='phrase':_,res=stage_phrase(a.vault,a.slot,a.file,a.trim)
 elif a.action=='drum':_,res=stage_drum(a.vault,a.pad,a.file)
 elif a.action=='syx':res=stage_syx(a.vault,a.file)
 elif a.action=='bass':res=stage_bass(a.vault,a.file)
 elif a.action=='project':res=stage_project_backup(a.vault,a.file)
 elif a.action=='plan':res=offline_bbx1_plan(a.vault,a.slot)
 elif a.action=='backup':_,res=create_archive(a.vault,a.output_zip)
 else:res=manifest(a.vault)
 print(json.dumps(res,indent=2))
if __name__=='__main__':cli()
