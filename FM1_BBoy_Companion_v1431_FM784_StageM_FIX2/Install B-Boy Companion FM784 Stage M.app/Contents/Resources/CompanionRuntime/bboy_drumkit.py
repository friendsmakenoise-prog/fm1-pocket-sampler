#!/usr/bin/env python3
"""Offline B-Boy 16-sound drum kit editor's pure data and export layer.

No USB, MIDI, flash or firmware-write routines are present. Physical key
positions and the original Beta53 engine-slot mapping are kept separate.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import array
import hashlib
import io
import json
import math
import struct
import sys
import wave
import zipfile
import zlib
import bboy_audio as base

SOUNDS = ('RIM','SHAKER','CONGA','OHH','CHH','CLAP','SNARE','KICK',
          'K SUB','S THICK','CHH LOFI','BONGO','CRASH','RIDE','TRI','THUMBS')
KEYS_TO_SOUNDS = (7,6,4,3,2,5,1,0,8,9,10,11,12,13,14,15)
DEFAULT_RATES = (24000,24000,16000,24000,24000,16000,16000,16000,
                 16000,16000,24000,16000,12000,24000,24000,16000)
RATE_OPTIONS = (12000,16000,24000)
MAX_BANK_BYTES = 200000  # existing firmware's reviewed compressed bank ceiling
MAX_DRUM_SECONDS = 8.0   # editing ceiling, NOT guaranteed on-device when budget exceeded
MAX_INPUT_SECONDS = 120.0
FORMAT = 'BBOY_DRUM_KIT_PREP_V1'

@dataclass
class DrumSound:
    name:str
    rate:int
    pcm:bytes=b''
    def __post_init__(self):
        if self.rate not in RATE_OPTIONS:raise ValueError('Unsupported drum sample rate')
        if len(self.pcm)%2:raise ValueError('Invalid raw PCM length')

class DrumKit:
    def __init__(self):
        self.map=list(KEYS_TO_SOUNDS)
        self.sounds=[DrumSound(n,r) for n,r in zip(SOUNDS,DEFAULT_RATES)]
        self.name='Custom Kit 01'

    def swap_keys(self,key1:int,key2:int)->None:
        self._key(key1);self._key(key2)
        self.map[key1],self.map[key2]=self.map[key2],self.map[key1]
        self.validate()

    @staticmethod
    def _key(key):
        if not isinstance(key,int) or key not in range(16):raise ValueError('Physical key must be 1-16')

    def validate(self):
        if len(self.map)!=16 or sorted(self.map)!=list(range(16)):
            raise ValueError('Drum key map must be a permutation of 0..15')
        if len(self.sounds)!=16:raise ValueError('Exactly 16 drum sounds required')
        for s in self.sounds:
            if s.rate not in RATE_OPTIONS or len(s.pcm)%2:raise ValueError('Invalid sample metadata')
            if len(s.pcm)>2*round(MAX_DRUM_SECONDS*44100):raise ValueError('Drum too long')

    def assign_wav(self,key:int,path:Path,start:float=0.0,duration:float|None=None,normalise:bool=True,fade_ms:int=5)->dict:
        """Replace the SOUND reached by a physical key, not its sequencer lane.

        Uses decoded mono 44.1-kHz 16-bit PCM in memory (<= 8s). Disk export
        converts to the existing 12/16/24-kHz mixed-rate mu-law representation.
        """
        self._key(key)
        info=base.inspect(path)
        if not math.isfinite(start) or start<0 or start>=info.duration:raise ValueError('Invalid start')
        length=min(MAX_DRUM_SECONDS,info.duration-start) if duration is None else float(duration)
        if not math.isfinite(length) or not 0<length<=MAX_DRUM_SECONDS or start+length>info.duration+0.00001:
            raise ValueError('Drum window must be within source and <=8 seconds')
        if fade_ms not in (0,2,5,10,20):raise ValueError('Invalid fade')
        pcm=extract_drum_pcm(info,start,length)
        if len(pcm)<48:raise ValueError('Drum audio too short')
        peak=max(abs(v) for v in pcm)
        if peak<64:raise ValueError('Selected audio is silent')
        scale=min(8.0,30000/peak) if normalise else 1.0
        fade=min(len(pcm)//2,round(fade_ms*44.1))
        vals=[]
        for i,v in enumerate(pcm):
            g=1.0
            if fade and i<fade:g=min(g,i/fade)
            if fade and i>=len(pcm)-fade:g=min(g,(len(pcm)-1-i)/fade)
            vals.append(max(-32768,min(32767,round(v*scale*g))))
        a=array.array('h',vals)
        if sys.byteorder!='little':a.byteswap()
        slot=self.map[key]
        self.sounds[slot].pcm=a.tobytes()
        self.sounds[slot].name=Path(path).stem[:32]
        return {'key':key+1,'sound_slot':slot,'source':Path(path).name,'seconds':len(a)/44100}

    def load_repo_prototype(self,repo_root:Path)->int:
        """Opt-in source WAV loading from user's own checked-out repo."""
        src=Path(repo_root)/'assets/drums/prototype'
        files={
            0:'12_RIM.wav',1:'11_SHAKER.wav',2:'09_CONGA.wav',3:'08_OHH.wav',
            4:'06_CHH_TIGHT.wav',5:'05_CLAP.wav',6:'03_SNARE_DRY.wav',7:'01_KICK_TIGHT.wav',
            8:'02_KICK_SUB.wav',9:'04_SNARE_THICK.wav',10:'07_CHH_LOFI.wav',11:'10_BONGO.wav',
            12:'13_CRASH.wav',13:'14_RIDE.wav',14:'15_TRIANGLE.wav',15:'16_THUMBS.wav'}
        missing=[str(src/name) for name in files.values() if not (src/name).is_file()]
        if missing:raise FileNotFoundError('Prototype drum WAVs missing; select the root of your FM-1 GitHub repository')
        old=self.sounds
        try:
            self.sounds=[DrumSound(n,r) for n,r in zip(SOUNDS,DEFAULT_RATES)]
            for slot,name in files.items():
                key=self.map.index(slot)
                self.assign_wav(key,src/name)
                self.sounds[slot].name=SOUNDS[slot]
        except BaseException:
            self.sounds=old
            raise
        return 16

    def encoded(self,slot:int)->bytes:
        if not 0<=slot<16:raise ValueError('Invalid slot')
        s=self.sounds[slot]
        if not s.pcm:return b''
        # ffmpeg's SoX-style polyphase resampler is used when installed;
        # scipy/ffmpeg are NOT required for the stdlib deterministic path.
        pcm=array.array('h');pcm.frombytes(s.pcm)
        if sys.byteorder!='little':pcm.byteswap()
        return bytes(base.linear_to_ulaw(v) for v in sinc_resample(pcm,44100,s.rate))

    def estimated_bytes(self)->int:
        return sum(round(len(s.pcm)/2*s.rate/44100) for s in self.sounds)

    def export(self,path:Path)->dict:
        self.validate()
        if any(not s.pcm for s in self.sounds):
            raise ValueError('Load all 16 samples first (or use Save Mapping JSON for layout only)')
        encoded=[self.encoded(i) for i in range(16)]
        total=sum(len(b) for b in encoded)
        if total>MAX_BANK_BYTES:
            raise ValueError(f'Drum bank is {total:,} bytes: exceeds {MAX_BANK_BYTES:,}-byte reference limit. Shorten sounds or use lower rates.')
        starts=[];off=0
        for b in encoded:starts.append(off);off+=len(b)
        bank=b''.join(encoded)
        sounds=[{'slot':i,'name':s.name,'rate':s.rate,'length_bytes':len(encoded[i]),
                 'offset_bytes':starts[i],'sha256':hashlib.sha256(encoded[i]).hexdigest(),
                 'duration_seconds':round(len(encoded[i])/s.rate,6)} for i,s in enumerate(self.sounds)]
        manifest={'format':FORMAT,'name':self.name,'keys_to_sounds':list(self.map),
                  'sounds':sounds,'encoding':'G.711 u-law, mono; per-sound variable 12/16/24 kHz',
                  'packed_payload':'drums.ulaw','payload_bytes':total,
                  'payload_sha256':hashlib.sha256(bank).hexdigest(),
                  'flashable':False,'hardware_transfer_enabled':False,
                  'note':'Offline preparation only; NOT a firmware image, NOT yet transferable to FM-1.'}
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        # Full archive contains PCM44.1 edit sources to allow opening, swapping,
        # re-encoding and inspecting unchanged later, as well as native payload.
        temp=path.with_name('.'+path.name+'.tmp')
        try:
            with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                z.writestr('manifest.json',json.dumps(manifest,indent=2)+'\n')
                z.writestr('drums.ulaw',bank)
                for i,s in enumerate(self.sounds):z.writestr(f'source_pcm/{i:02d}.wav',as_wav(s.pcm))
            temp.replace(path)
        finally:temp.unlink(missing_ok=True)
        return manifest

    def open(self,path:Path)->dict:
        path=Path(path)
        with zipfile.ZipFile(path,'r') as z:
            # Fixed-member access only; do not extract to filesystem.
            if z.getinfo('manifest.json').file_size>100_000:raise ValueError('Manifest too large')
            m=json.loads(z.read('manifest.json'))
            if m.get('format')!=FORMAT or m.get('flashable') is not False:raise ValueError('Unknown kit format')
            mapping=m.get('keys_to_sounds')
            if not isinstance(mapping,list) or len(mapping)!=16 or sorted(mapping)!=list(range(16)):
                raise ValueError('Corrupt mapping')
            if len(m.get('sounds',[]))!=16:raise ValueError('Corrupt slot count')
            if z.getinfo('drums.ulaw').file_size>MAX_BANK_BYTES:raise ValueError('Oversized kit')
            bank=z.read('drums.ulaw')
            if len(bank)!=m['payload_bytes'] or hashlib.sha256(bank).hexdigest()!=m['payload_sha256']:
                raise ValueError('Payload checksum mismatch')
            loaded=[];pos=0
            for i,md in enumerate(m['sounds']):
                rate=md['rate'];length=md['length_bytes']
                if md.get('slot')!=i or rate not in RATE_OPTIONS or not isinstance(length,int) or length<=0:
                    raise ValueError('Invalid slot')
                if md['offset_bytes']!=pos or hashlib.sha256(bank[pos:pos+length]).hexdigest()!=md['sha256']:
                    raise ValueError('Corrupt slot payload')
                pos+=length
                member=f'source_pcm/{i:02d}.wav'
                if z.getinfo(member).file_size>2*44100*MAX_DRUM_SECONDS+100:raise ValueError('Oversized PCM')
                with wave.open(io.BytesIO(z.read(member)),'rb') as w:
                    if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,44100):raise ValueError('Wrong source PCM format')
                    raw=w.readframes(w.getnframes())
                if not raw or len(raw)>2*44100*MAX_DRUM_SECONDS:raise ValueError('Bad source length')
                loaded.append(DrumSound(md['name'][:32],rate,raw))
            if pos!=len(bank):raise ValueError('Bank trailing data')
            # Do not partially apply an invalid archive.
            check=DrumKit();check.map=mapping;check.sounds=loaded;check.validate()
            if [check.encoded(i) for i in range(16)]!=[bank[md['offset_bytes']:md['offset_bytes']+md['length_bytes']] for md in m['sounds']]:
                raise ValueError('Source PCM does not recreate recorded bank')
        self.map=list(mapping);self.sounds=loaded;self.name=str(m.get('name','Custom Kit'))[:60]
        return m

    def mapping_json(self,path:Path)->None:
        self.validate()
        data={'format':'BBOY_DRUM_PAD_MAP_V1','keys_to_sounds':self.map,
              'sound_names':[x.name for x in self.sounds],
              'note':'No audio included; not transferable to current hardware firmware.'}
        base._atomic(path,(json.dumps(data,indent=2)+'\n').encode())

    def load_mapping_json(self,path:Path)->None:
        path=Path(path)
        if not path.is_file() or path.stat().st_size>50_000:
            raise ValueError('Invalid mapping file size')
        document=json.loads(path.read_text())
        if document.get('format')!='BBOY_DRUM_PAD_MAP_V1':
            raise ValueError('Unknown drum mapping format')
        mapping=document.get('keys_to_sounds')
        if not isinstance(mapping,list) or len(mapping)!=16 or \
           any(type(x) is not int for x in mapping) or sorted(mapping)!=list(range(16)):
            raise ValueError('Mapping must be a permutation of the existing 16 sounds')
        self.map=list(mapping)
        self.validate()


def extract_drum_pcm(info:base.AudioInfo,start:float,duration:float)->list[int]:
    rate=44100;n=round(duration*rate)
    if info.decoder=='ffmpeg':
        import shutil
        ff=shutil.which('ffmpeg')
        raw=base._run([ff,'-hide_banner','-loglevel','error','-ss',f'{start:.9f}',
            '-i',str(info.path),'-map','0:a:0','-vn','-t',f'{duration:.9f}',
            '-ac','1','-ar','44100','-f','s16le','pipe:1'],timeout=60)
        return base._mono_pcm(raw,2,1)[:n]
    if info.decoder!='native WAV':raise ValueError('Convert audio to WAV or install ffmpeg for drum import')
    with wave.open(str(info.path),'rb') as w:
        source_rate=w.getframerate();sw=w.getsampwidth();ch=w.getnchannels()
        off=round(start*source_rate)
        w.setpos(min(off,w.getnframes()))
        raw=base._mono_pcm(w.readframes(min(round((duration+2/source_rate)*source_rate),w.getnframes()-off)),sw,ch)
    return linear_resample(raw,source_rate,rate,n)


def linear_resample(pcm,source_rate:int,rate:int,count:int)->list[int]:
    out=[]
    for j in range(count):
        p=j*source_rate/rate;i=int(p)
        if i>=len(pcm):break
        r=p-i
        out.append(round(pcm[i]*(1-r)+(pcm[i+1] if i+1<len(pcm) else pcm[i])*r))
    return out


def sinc_resample(pcm,source_rate:int,rate:int)->list[int]:
    """Deterministic small-window anti-aliased FIR, reviewed for low drum rates."""
    if not pcm:return []
    n=round(len(pcm)*rate/source_rate)
    radius=12
    cutoff=min(.48,.46*rate/source_rate)
    phases=128
    kernels=[]
    for p in range(phases):
        frac=p/phases
        kernel=[]
        for k in range(-radius+1,radius+1):
            d=k-frac
            sinc=2*cutoff if abs(d)<1e-12 else math.sin(2*math.pi*cutoff*d)/(math.pi*d)
            win=.5+.5*math.cos(math.pi*d/radius) if abs(d)<radius else 0
            kernel.append(sinc*win)
        den=sum(kernel)
        kernels.append([v/den for v in kernel])
    out=[]
    for j in range(n):
        pos=j*source_rate/rate
        mid=int(pos)
        phase=round((pos-mid)*phases)
        if phase>=phases:mid+=1;phase=0
        total=0.
        for k,h in enumerate(kernels[phase]):
            q=mid+k-radius+1
            if 0<=q<len(pcm):total+=pcm[q]*h
        out.append(max(-32768,min(32767,round(total))))
    return out


def as_wav(pcm:bytes)->bytes:
    with io.BytesIO() as b:
        with wave.open(b,'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(44100);w.writeframes(pcm)
        return b.getvalue()


def sample_preview_44k(s:DrumSound)->bytes:
    if not s.pcm:raise ValueError('No sample loaded for this sound')
    return as_wav(s.pcm)
