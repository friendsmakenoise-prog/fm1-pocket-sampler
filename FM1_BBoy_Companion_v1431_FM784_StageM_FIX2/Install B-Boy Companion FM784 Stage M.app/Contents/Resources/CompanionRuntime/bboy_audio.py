#!/usr/bin/env python3
"""B-Boy FM-1 companion: read-only source decode and offline sample preparation.

FM-1 playback format is 76,800 mono samples at 14,400 Hz, 8-bit G.711 µ-law.
This module never opens MIDI devices, writes firmware or accesses hardware flash.
"""
from __future__ import annotations
import array
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
import zlib

RATE = 14400
FRAMES = 76800
WINDOW_SECONDS = FRAMES/RATE
SILENCE = 0xFF
SLOTS = "ABC"
MAX_SOURCE_BYTES = 1_000_000_000
MAX_SECONDS = 6*3600
MAX_FIT_SECONDS = 16.0  # Max source excerpt for pitch-preserving off-device compression


def ffmpeg_binary(name:str)->str|None:
    """Find Homebrew FFmpeg even if Finder launches the app with a short PATH."""
    found=shutil.which(name)
    if found:return found
    if name not in ('ffmpeg','ffprobe'):return None
    for folder in ('/opt/homebrew/bin','/usr/local/bin','/opt/local/bin'):
        candidate=Path(folder)/name
        if candidate.is_file() and os.access(candidate,os.X_OK):return str(candidate)
    return None

@dataclass(frozen=True)
class AudioInfo:
    path: Path
    duration: float
    channels: int
    sample_rate: int
    decoder: str


def _run(args: list[str], timeout: int = 60) -> bytes:
    p=subprocess.run(args, capture_output=True,timeout=timeout,check=False)
    if p.returncode:
        raise ValueError(f"Decoder failed ({p.returncode}): "+p.stderr.decode('utf-8','replace')[-1200:])
    return p.stdout


def _native_info(path:Path)->AudioInfo:
    with wave.open(str(path),'rb') as w:
        ch,sw,rate,count,comp=w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype()
    if comp!='NONE' or ch not in (1,2) or sw not in (2,3) or not 8000<=rate<=192000 or count==0:
        raise ValueError('Requires uncompressed 16/24-bit mono/stereo PCM WAV')
    return AudioInfo(path,count/rate,ch,rate,'native WAV')


def inspect(path: Path)->AudioInfo:
    path=Path(path).expanduser().resolve()
    if not path.is_file() or path.stat().st_size<44 or path.stat().st_size>MAX_SOURCE_BYTES:
        raise ValueError('Audio file missing/empty or exceeds 1 GB limit')
    if path.suffix.lower() in ('.wav','.wave'):
        try:
            info=_native_info(path)
            if info.duration>MAX_SECONDS:raise ValueError('Source over six hours')
            return info
        except (wave.Error,ValueError,EOFError):
            pass
    probe=ffmpeg_binary('ffprobe')
    if probe:
        raw=_run([probe,'-v','error','-select_streams','a:0',
             '-show_entries','stream=sample_rate,channels,duration:format=duration',
             '-of','json',str(path)],timeout=15)
        d=json.loads(raw)
        streams=d.get('streams') or []
        if not streams:raise ValueError('No readable audio stream')
        s=streams[0];duration=float(s.get('duration') or d.get('format',{}).get('duration') or 0)
        if not 0<duration<=MAX_SECONDS:raise ValueError('Invalid audio duration (max six hours)')
        return AudioInfo(path,duration,int(s.get('channels') or 1),int(s.get('sample_rate') or RATE),'ffmpeg')
    if sys.platform=='darwin' and shutil.which('afinfo') and shutil.which('afconvert'):
        # Apple afinfo writes part of its metadata to stderr on some versions;
        # use a separate capture to combine both channels for recognition.
        proc=subprocess.run(['afinfo',str(path)],capture_output=True,text=True,timeout=15)
        full=proc.stdout+'\n'+proc.stderr
        m=re.search(r'estimated duration:\s*([\d.]+)\s*sec',full,re.I)
        if not m:
            m=re.search(r'(?:duration|length)\s*:\s*([\d.]+)\s*sec',full,re.I)
        if not m:raise ValueError('Cannot determine duration with afinfo; install ffmpeg')
        duration=float(m.group(1))
        if not 0<duration<=MAX_SECONDS:raise ValueError('Invalid audio duration')
        sr=re.search(r'(\d+)\s*Hz',full,re.I)
        ch=re.search(r'(\d+)\s*ch',full,re.I)
        return AudioInfo(path,duration,int(ch.group(1)) if ch else 1,int(sr.group(1)) if sr else RATE,'afconvert')
    raise ValueError('For MP3/AIFF/etc., install ffmpeg (brew install ffmpeg). PCM WAV works without it.')


def convert_to_native_cache(info:AudioInfo, folder:Path)->AudioInfo:
    """Use macOS built-in CoreAudio decoder when ffmpeg isn't installed."""
    if info.decoder!='afconvert':return info
    dst=Path(folder)/'decoded_source.wav'
    _run(['afconvert','-f','WAVE','-d',f'LEI16@{RATE}','-c','1',str(info.path),str(dst)],timeout=180)
    return _native_info(dst)


def _mono_pcm(source:bytes, width:int, channels:int)->list[int]:
    stride=width*channels
    if len(source)%stride:raise ValueError('Truncated PCM data')
    if width==2:
        values=array.array('h');values.frombytes(source)
        if sys.byteorder!='little':values.byteswap()
    elif width==3:
        values=[]
        for i in range(0,len(source),3):
            v=source[i]|source[i+1]<<8|source[i+2]<<16
            if v&0x800000:v-=0x1000000
            values.append(v>>8)
    else:raise ValueError('PCM must be 16 or 24-bit')
    if channels==1:return list(values)
    return [(int(values[i])+int(values[i+1]))//2 for i in range(0,len(values),2)]


def _extract_wav(info:AudioInfo, start:float, samples:int)->list[int]:
    with wave.open(str(info.path),'rb') as w:
        rate=w.getframerate();ch=w.getnchannels();sw=w.getsampwidth();count=w.getnframes()
        origin=int(start*rate)
        frac0=start*rate-origin
        w.setpos(min(origin,count))
        need=min(count-origin,math.ceil((samples-1)*rate/RATE+frac0)+2)
        data=w.readframes(max(0,need))
    raw=_mono_pcm(data,sw,ch)
    if not raw:return []
    out=[]
    for j in range(samples):
        p=frac0+j*rate/RATE
        i=int(p)
        if i>=len(raw):break
        if i==len(raw)-1:out.append(raw[i])
        else:out.append(round(raw[i]*(1-(p-i))+raw[i+1]*(p-i)))
    return out


def _decode_s16(raw:bytes)->list[int]:
    if len(raw)%2:raise ValueError('Decoder emitted truncated 16-bit PCM')
    pcm=array.array('h');pcm.frombytes(raw)
    if sys.byteorder!='little':pcm.byteswap()
    return list(pcm)


def extract_region_pcm(info:AudioInfo,start:float,seconds:float)->list[int]:
    """Raw excerpt for source waveform display; never time-stretched here."""
    if not all(math.isfinite(x) for x in (start,seconds)) or start<0 or seconds<=0:
        raise ValueError('Invalid source region')
    if start>=info.duration:raise ValueError('Selection begins beyond end of audio')
    if seconds>MAX_FIT_SECONDS+0.001:raise ValueError('Source region exceeds 16 seconds')
    frames=min(round(seconds*RATE),round(max(0,info.duration-start)*RATE))
    if info.decoder=='ffmpeg':
        ff=ffmpeg_binary('ffmpeg')
        if not ff:raise ValueError('FFmpeg decoder unavailable')
        raw=_run([ff,'-hide_banner','-loglevel','error','-ss',f'{start:.9f}',
                '-t',f'{seconds:.9f}','-i',str(info.path),'-map','0:a:0',
                '-vn','-ac','1','-ar',str(RATE),'-f','s16le','pipe:1'],timeout=70)
        return _decode_s16(raw)[:frames]
    if info.decoder=='native WAV':return _extract_wav(info,start,frames)
    raise ValueError('afconvert source must first be decoded to native WAV cache')


def extract_pcm(info:AudioInfo,start:float)->list[int]:
    """Normal unchanged 5.333-second trim path."""
    return extract_region_pcm(info,start,WINDOW_SECONDS)


def time_fit_pcm(info:AudioInfo,start:float,source_seconds:float)->list[int]:
    """Compress a longer source phrase into exactly 5.333 seconds, keeping pitch.

    All processing is OFFLINE on the Mac via FFmpeg atempo, never on the FM-1.
    A near-empty/short filter result is rejected rather than exported as a
    misleading 'successful' musical phrase; small tail differences are padded.
    """
    if not all(math.isfinite(v) for v in (start,source_seconds)) or start<0 or \
       source_seconds<=WINDOW_SECONDS+0.000001 or source_seconds>MAX_FIT_SECONDS+0.000001:
        raise ValueError('Time-fit requires a source region >5.333 and <=16 seconds')
    if start+source_seconds>info.duration+0.001:
        raise ValueError('Entire time-fit region must be inside the recording')
    ff=ffmpeg_binary('ffmpeg')
    if not ff:
        raise ValueError('Pitch-preserving time-fit requires FFmpeg on your Mac. Install using: brew install ffmpeg')
    tempo=source_seconds/WINDOW_SECONDS  # e.g. 8s source -> 1.5x tempo, same pitch
    # `apad` only bridges sub-second rounding at the tail. Do not mask gross
    # time-fit failures by filling a half-empty sample with silence.
    raw=_run([ff,'-hide_banner','-loglevel','error','-nostdin',
              '-ss',f'{start:.9f}','-t',f'{source_seconds:.9f}',
              '-i',str(info.path),'-map','0:a:0','-vn',
              '-af',f'atempo={tempo:.10f},aresample={RATE}',
              '-ac','1','-ar',str(RATE),'-f','s16le','pipe:1'],timeout=90)
    pcm=_decode_s16(raw)
    if len(pcm)<int(FRAMES*.96) or len(pcm)>int(FRAMES*1.06):
        raise ValueError(f'Time-fit produced {len(pcm)} frames instead of about {FRAMES}; export cancelled')
    return (pcm[:FRAMES]+[0]*max(0,FRAMES-len(pcm)))


def _overview_wav(info:AudioInfo, columns:int)->list[float]:
    with wave.open(str(info.path),'rb') as w:
        count=w.getnframes();ch=w.getnchannels();sw=w.getsampwidth()
        peaks=[0.0]*columns
        chunk=32768
        at=0
        while at<count:
            samples=_mono_pcm(w.readframes(min(chunk,count-at)),sw,ch)
            if not samples:break
            for i in range(0,len(samples),4):
                # 4-frame stride prevents Python-only scanning from dragging on huge WAVs.
                bucket=min(columns-1,(at+i)*columns//count)
                p=abs(samples[i])/32768.0
                if p>peaks[bucket]:peaks[bucket]=p
            at+=len(samples)
    return peaks


def waveform_peaks(info:AudioInfo,columns:int=960)->list[float]:
    if not 80<=columns<=4000:raise ValueError('Invalid waveform resolution')
    if info.decoder=='ffmpeg':
        ff=ffmpeg_binary('ffmpeg')
        # Decode full-band 14.4 kHz peak amplitudes but stream them through a
        # bounded 64KB buffer. Downsampling to e.g. 400 Hz would low-pass away
        # percussion and make the overview misleadingly flat.
        args=[ff,'-hide_banner','-loglevel','error','-i',str(info.path),
              '-map','0:a:0','-vn','-ac','1','-ar',str(RATE),'-f','s16le','pipe:1']
        proc=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        peaks=[0.0]*columns
        estimated=max(1,int(info.duration*RATE))
        n=0
        try:
            while True:
                block=proc.stdout.read(65536)
                if not block:break
                if len(block)%2:raise ValueError('Truncated decoded waveform')
                pcm=array.array('h');pcm.frombytes(block)
                if sys.byteorder!='little':pcm.byteswap()
                for val in pcm:
                    col=min(columns-1,n*columns//estimated)
                    v=abs(int(val))/32768.0
                    if v>peaks[col]:peaks[col]=v
                    n+=1
            if proc.wait(timeout=20)!=0 or not n:raise ValueError('Failed to decode waveform')
        finally:
            if proc.poll() is None:proc.kill()
            proc.stdout.close()
        return peaks
    if info.decoder=='native WAV':return _overview_wav(info,columns)
    raise ValueError('Convert afconvert source before drawing waveform')


def linear_to_ulaw(value:int)->int:
    x=int(value);sign=0x80 if x<0 else 0
    if x<0:x=-x
    if x>32635:x=32635
    x+=0x84;exponent=7;mask=0x4000
    while exponent>0 and not(x&mask):exponent-=1;mask>>=1
    mantissa=(x>>(exponent+3))&15
    return (~(sign|(exponent<<4)|mantissa))&255


def ulaw_to_linear(code:int)->int:
    u=(~int(code))&255
    x=(((u&15)<<3)+0x84)<<((u>>4)&7)
    x-=0x84
    return -x if u&0x80 else x


def encode_selection(info:AudioInfo,start:float,normalise:bool=True,fades_ms:int=8,
                     source_seconds:float|None=None)->tuple[bytes,dict]:
    """Produce original B-Boy format, optionally shortening source with pitch kept.

    source_seconds is the amount of SOURCE audio selected; the resulting FM-1
    sample is ALWAYS 5.333 seconds and 76,800 u-law bytes, including any pad.
    """
    if fades_ms not in (0,4,8,16,32):raise ValueError('Unsupported fade time')
    source_seconds=WINDOW_SECONDS if source_seconds is None else float(source_seconds)
    if not math.isfinite(source_seconds) or source_seconds<0.02 or source_seconds>MAX_FIT_SECONDS+0.000001:
        raise ValueError('Selected source length must be 0.02 to 16 seconds')
    time_fit=source_seconds>WINDOW_SECONDS+0.000001
    samples=time_fit_pcm(info,start,source_seconds) if time_fit else extract_region_pcm(info,start,source_seconds)
    if not samples:raise ValueError('Selection contains no audio')
    if len(samples)>FRAMES:raise ValueError('Selection exceeds FM-1 capacity')
    peak=max(abs(v) for v in samples)
    if peak<64:raise ValueError('Selection is silent or near-silent')
    scale=30000/max(1,peak) if normalise else 1.0
    fades=min(len(samples)//2,round(fades_ms*RATE/1000))
    coded=bytearray()
    for i,value in enumerate(samples):
        v=max(-32768,min(32767,round(value*scale)))
        if fades:
            if i<fades:v=round(v*i/fades)
            if len(samples)-i<=fades:v=round(v*(len(samples)-i-1)/fades)
        coded.append(linear_to_ulaw(v))
    coded.extend(bytes((SILENCE,))*(FRAMES-len(coded)))
    data=bytes(coded)
    meta={
        'format':'BBOY_SAMPLE_V1','device_format':'G.711 U-LAW / MONO / 14400 Hz',
        'source':info.path.name,'selected_start_seconds':round(start,6),
        'selected_window_seconds':round(WINDOW_SECONDS,6),
        'selected_end_seconds':round(start+source_seconds,6),
        'source_selection_seconds':round(source_seconds,6),
        'pitch_preserving_time_fit':bool(time_fit),
        'tempo_factor':round(source_seconds/WINDOW_SECONDS,6) if time_fit else 1.0,
        'time_fit_processor':'FFmpeg atempo' if time_fit else 'none',
        'captured_seconds':round(len(samples)/RATE,6),
        'silence_padding_seconds':round((FRAMES-len(samples))/RATE,6),
        'sample_rate':RATE,'frame_count':FRAMES,'bytes':len(data),
        'normalised':bool(normalise),'fades_ms':fades_ms,
        'peak_before_normalise':int(peak),
        'sha256':hashlib.sha256(data).hexdigest(),'crc32':f'{zlib.crc32(data):08x}',
        'NOTE':'Offline sample data only. Never flash .ulaw or .bank files.'}
    return data,meta


def preview_wav_bytes(coded:bytes)->bytes:
    if len(coded)!=FRAMES:raise ValueError('Sample must be exactly 76,800 bytes')
    pcm=array.array('h',(ulaw_to_linear(i) for i in coded))
    if sys.byteorder!='little':pcm.byteswap()
    with tempfile.TemporaryFile() as f:
        with wave.open(f,'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE)
            w.writeframes(pcm.tobytes())
        f.seek(0)
        return f.read()


def _atomic(path:Path,data:bytes)->None:
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name('.'+path.name+'.tmp')
    try:
        tmp.write_bytes(data)
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def save_slot(directory:Path,slot:str,coded:bytes,metadata:dict,with_preview:bool=True)->dict:
    if slot not in SLOTS:raise ValueError('Only A, B or C may be selected; reserve banks unverified')
    if len(coded)!=FRAMES:raise ValueError('Wrong sample payload length')
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    md=dict(metadata);md['slot']=slot
    if md.get('sha256')!=hashlib.sha256(coded).hexdigest():raise ValueError('Metadata does not match audio payload')
    _atomic(directory/f'{slot}.ulaw',coded)
    _atomic(directory/f'{slot}.json',(json.dumps(md,indent=2,sort_keys=True)+'\n').encode())
    if with_preview:_atomic(directory/f'{slot}_preview.wav',preview_wav_bytes(coded))
    return md


def build_bank(directory:Path)->dict:
    directory=Path(directory)
    payload=[];slots={}
    for slot in SLOTS:
        raw=(directory/f'{slot}.ulaw').read_bytes()
        md=json.loads((directory/f'{slot}.json').read_text())
        if len(raw)!=FRAMES or hashlib.sha256(raw).hexdigest()!=md.get('sha256') or md.get('slot')!=slot:
            raise ValueError('Slot '+slot+' missing or corrupted; bank not built')
        payload.append(raw);slots[slot]={k:v for k,v in md.items() if k not in ('NOTE',)}
    combined=b''.join(payload)
    manifest={'format':'BBOY_PREP_BANK_V1','track_order':'ABC','rate_hz':RATE,
      'format_details':'G.711 u-law, 76800 bytes per slot',
      'bytes':len(combined),'sha256':hashlib.sha256(combined).hexdigest(),
      'slots':slots,'flashable':False,
      'NOTE':'Offline prepared bank; importing over USB will require audited new firmware.'}
    _atomic(directory/'ABC_3track_14400_ulaw.bank',combined)
    _atomic(directory/'bank_manifest.json',(json.dumps(manifest,indent=2)+'\n').encode())
    return manifest
