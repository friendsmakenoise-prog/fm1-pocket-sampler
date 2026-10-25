"""Experimental *offline-only* variable-length sample bank for future FM-1 firmware.

This is NOT a firmware/USB format currently accepted by any deployed FM-1.
Header = 64 bytes: magic 'BBP1', version, 3 slots, rate, total payload length,
three offset/length/crc32 triples, eight reserved zero bytes, header CRC32.
Positions are relative to the start of the concatenated sample payload.
"""
from __future__ import annotations
import hashlib
import json
import math
import struct
import zlib
from pathlib import Path
import bboy_audio as audio
import bboy_storage as st

MAGIC=b'BBP1'
VERSION=1
HEADER_SIZE=64
NAME='BBoy_Shared_14400_uLaw.bbpool'
HEADER_FMT='<4sHHII'
ENTRY_FMT='<III'


def encode_flexible_selection(info:audio.AudioInfo,start:float,seconds:float,
                              normalise:bool=True,fades_ms:int=8)->tuple[bytes,dict]:
    """Preserve the full marked duration, no silence padding or tempo change."""
    if fades_ms not in (0,4,8,16,32):raise ValueError('Unapproved fade length')
    if not math.isfinite(seconds) or not 0.02<=seconds<=16.0:
        raise ValueError('Flexible excerpt must be 0.02–16 seconds')
    if not math.isfinite(start) or start<0 or start+seconds>info.duration+0.0005:
        raise ValueError('Excerpt outside source audio')
    pcm=audio.extract_region_pcm(info,start,seconds)
    if len(pcm)<1:raise ValueError('No audio in selected region')
    peak=max(abs(x) for x in pcm)
    if peak<64:raise ValueError('No audible source audio in region')
    gain=30000/max(1,peak) if normalise else 1.0
    fade=min(len(pcm)//2,round(fades_ms*st.SAMPLE_RATE/1000))
    buf=bytearray()
    for i,v in enumerate(pcm):
        scaled=max(-32768,min(32767,int(round(v*gain))))
        if fade:
            if i<fade:scaled=round(scaled*i/fade)
            if len(pcm)-i<=fade:scaled=round(scaled*(len(pcm)-i-1)/fade)
        buf.append(audio.linear_to_ulaw(scaled))
    payload=bytes(buf)
    return payload,{'format':'BBOY_FLEXIBLE_SAMPLE_V0_EXPERIMENTAL',
        'source':info.path.name,'start_seconds':start,'selected_seconds':seconds,
        'actual_seconds':len(payload)/st.SAMPLE_RATE,'rate_hz':st.SAMPLE_RATE,
        'encoding':'G.711 mu-law mono','normalised':bool(normalise),'fades_ms':fades_ms,
        'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest(),
        'crc32':f'{zlib.crc32(payload):08x}',
        'firmware_compatible':False,
        'status':'OFFLINE FUTURE FORMAT — DO NOT FLASH OR TRANSFER TO CURRENT FM-1'}


def save_flexible_slot(directory:Path,slot:str,payload:bytes,meta:dict)->Path:
    if slot not in 'ABC' or not payload or len(payload)>st.ROM_BANK_BYTES:
        raise ValueError('Invalid flexible slot')
    if meta.get('sha256')!=hashlib.sha256(payload).hexdigest():raise ValueError('Bad metadata SHA256')
    dest=Path(directory)
    dest.mkdir(parents=True,exist_ok=True)
    path=dest/f'flex_{slot}.ulaw'
    audio._atomic(path,payload)
    audio._atomic(dest/f'flex_{slot}.json',json.dumps({**meta,'slot':slot},indent=2,sort_keys=True).encode()+b'\n')
    return path


def _read_slots(directory:Path)->dict[str,bytes]:
    dest=Path(directory)
    slots={}
    for slot in 'ABC':
        p=dest/f'flex_{slot}.ulaw'
        m=dest/f'flex_{slot}.json'
        if not p.is_file() or not m.is_file():
            raise ValueError(f'Flexible slot {slot} missing. Stage A, B and C before building the pool.')
        blob=p.read_bytes()
        info=json.loads(m.read_text())
        if not blob or len(blob)>st.ROM_BANK_BYTES or info.get('slot')!=slot or \
           info.get('format')!='BBOY_FLEXIBLE_SAMPLE_V0_EXPERIMENTAL' or \
           info.get('sha256')!=hashlib.sha256(blob).hexdigest() or \
           info.get('bytes')!=len(blob):
            raise ValueError('Slot '+slot+' payload or metadata is corrupted')
        slots[slot]=blob
    return slots


def stage_durations(directory:Path)->dict[str,float]:
    blobs=_read_slots(directory)
    return {k:len(v)/st.SAMPLE_RATE for k,v in blobs.items()}


def make_bank(blobs:dict[str,bytes])->tuple[bytes,dict]:
    if set(blobs)!=set('ABC') or any(not isinstance(blobs[x],bytes) or not blobs[x] for x in 'ABC'):
        raise ValueError('Three non-empty A/B/C samples required')
    durations={ch:len(blobs[ch])/st.SAMPLE_RATE for ch in 'ABC'}
    budget=st.compute_budget(durations)
    if not budget.fits:raise ValueError(f'Combined payload exceeds 16-second reference pool by {budget.over_bytes:,} bytes')
    entries=[];offset=0
    for ch in 'ABC':
        payload=blobs[ch]
        entries.append((offset,len(payload),zlib.crc32(payload)&0xffffffff))
        offset+=len(payload)
    header=struct.pack(HEADER_FMT,MAGIC,VERSION,3,st.SAMPLE_RATE,offset)
    header+=b''.join(struct.pack(ENTRY_FMT,*e) for e in entries)
    header+=bytes(8)
    assert len(header)==60
    header+=struct.pack('<I',zlib.crc32(header)&0xffffffff)
    bank=header+b''.join(blobs[ch] for ch in 'ABC')
    manifest={'format':'BBOY_SHARED_BANK_V0_EXPERIMENTAL','firmware_compatible':False,
        'status':'OFFLINE FUTURE BANK — DO NOT FLASH / CURRENT FIRMWARE CANNOT PLAY THIS',
        'container_bytes':len(bank),'header_bytes':64,'sample_payload_bytes':offset,
        'reference_payload_capacity_bytes':st.ROM_BANK_BYTES,'unused_reference_bytes':budget.remaining_bytes,
        'rate_hz':st.SAMPLE_RATE,'encoding':'G.711 mu-law mono',
        'payload_sha256':hashlib.sha256(bank[HEADER_SIZE:]).hexdigest(),
        'container_sha256':hashlib.sha256(bank).hexdigest(),
        'slots':{ch:{'offset':v[0],'frames':v[1],'duration_seconds':v[1]/st.SAMPLE_RATE,
                       'crc32':f'{v[2]:08x}'} for ch,v in zip('ABC',entries)}}
    return bank,manifest


def verify_bank(bank:bytes)->dict[str,bytes]:
    if len(bank)<HEADER_SIZE or bank[:4]!=MAGIC:raise ValueError('Unknown shared-bank header')
    magic,version,num,rate,total=struct.unpack_from(HEADER_FMT,bank,0)
    if version!=VERSION or num!=3 or rate!=st.SAMPLE_RATE or total>st.ROM_BANK_BYTES:
        raise ValueError('Unknown shared-bank format/size')
    if len(bank)!=HEADER_SIZE+total:
        raise ValueError('Shared-bank total length mismatch')
    if bank[52:60]!=bytes(8) or zlib.crc32(bank[:60])&0xffffffff!=struct.unpack_from('<I',bank,60)[0]:
        raise ValueError('Corrupt shared-bank header')
    chunks={};off=0
    for i,ch in enumerate('ABC'):
        start,length,expected=struct.unpack_from(ENTRY_FMT,bank,16+i*12)
        if start!=off or not length or start+length>total:
            raise ValueError('Invalid shared-bank slot boundaries')
        blob=bank[HEADER_SIZE+start:HEADER_SIZE+start+length]
        if zlib.crc32(blob)&0xffffffff!=expected:raise ValueError('Corrupt shared-bank slot '+ch)
        chunks[ch]=blob
        off+=length
    if off!=total:raise ValueError('Unclaimed bytes in shared bank')
    return chunks


def export_bank(directory:Path)->tuple[Path,dict]:
    directory=Path(directory)
    bank,manifest=make_bank(_read_slots(directory))
    assert verify_bank(bank)==_read_slots(directory)
    file=directory/NAME
    audio._atomic(file,bank)
    audio._atomic(directory/'bbpool_manifest.json',json.dumps(manifest,indent=2,sort_keys=True).encode()+b'\n')
    return file,manifest
