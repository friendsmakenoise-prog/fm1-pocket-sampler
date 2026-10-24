#!/usr/bin/env python3
"""Read-only BBP1 FM-1 B-Boy project FX inspector; no USB or flash calls."""
from __future__ import annotations
import sys,struct,zipfile,json,hashlib,zlib
from pathlib import Path
LEGACY_MIX_BYTES=36
EXTENDED_MIX_BYTES=78
LABELS=('filter','compressor','duck','delay_send','crusher')

def inspect_bbp1(blob: bytes):
    if len(blob)<56 or len(blob)>7616 or blob[:4]!=b'BBP1':
        raise ValueError('invalid BBP1 header/length')
    version,hsize,size,gen,crc=struct.unpack_from('<HHIII',blob,4)
    if version!=1 or hsize!=56 or size!=len(blob) or blob[54:56]!=b'\0\0':
        raise ValueError('unsupported BBP1 version/format')
    if zlib.crc32(blob[:16]+b'\0'*4+blob[20:])&0xffffffff!=crc:
        raise ValueError('BBP1 CRC mismatch')
    count=struct.unpack_from('<H',blob,52)[0]
    if count not in (7,8):raise ValueError('not a supported musical-state snapshot')
    off=56;tags=[];mix=None
    for _ in range(count):
        if off+4>len(blob):raise ValueError('truncated section')
        tag,n=struct.unpack_from('<HH',blob,off);off+=4
        if off+n>len(blob) or n==0 or tag in tags:raise ValueError('invalid section framing')
        tags.append(tag)
        if tag==5:mix=blob[off:off+n]
        off+=n
    if off!=len(blob) or tags[:7]!=list(range(1,8)) or mix is None:
        raise ValueError('unexpected BBP1 section ordering')
    if len(mix)==LEGACY_MIX_BYTES:
        return {'generation':gen,'format':'legacy','mixer_fx_bytes':36,'fx_saved':False}
    if len(mix)!=EXTENDED_MIX_BYTES:raise ValueError('unrecognised mixer section length')
    fx=mix[36:];d={}
    signed=lambda bs:[x-256 if x>127 else x for x in bs]
    for i,k in enumerate(LABELS):
        a=6*i;v=list(fx[a:a+6]);d[k]=signed(v) if k=='filter' else v
    d.update(delay_mode=fx[30],feedback=fx[31],crusher_character=fx[32],
             master_compressor=fx[33],duck_source=fx[34],duck_attack=fx[35],
             duck_release=fx[36],compressor_sidechain_mode=fx[37],
             lfo_filter_routing=[signed(fx[38:40]),signed(fx[40:42])])
    if any(abs(x)>100 for x in d['filter']) or any(v>100 for k in LABELS[1:] for v in d[k]) or \
       d['delay_mode']>5 or d['feedback']>78 or d['crusher_character']>100 or \
       d['master_compressor']>100 or d['duck_source']>15 or d['duck_attack']>250 or \
       not 40<=d['duck_release']<=250 or d['compressor_sidechain_mode']>1 or \
       any(abs(x)>100 for row in d['lfo_filter_routing'] for x in row):
        raise ValueError('malformed FX values in project')
    return {'generation':gen,'format':'FM-1_782_fx_complete','mixer_fx_bytes':78,
            'fx_saved':True,'fx':d}

def inspect_project(path):
    path=Path(path)
    if path.suffix=='.bboyproj':
        with zipfile.ZipFile(path) as z:
            if len(z.infolist())>16:raise ValueError('too many project entries')
            if 'song.bbp1' not in z.namelist():raise ValueError('project missing song.bbp1')
            if z.getinfo('song.bbp1').file_size>7616:raise ValueError('oversized project')
            rec=z.read('song.bbp1')
    elif path.suffix=='.bbp1':rec=path.read_bytes()
    else:raise ValueError('expected .bboyproj or .bbp1')
    return inspect_bbp1(rec)
if __name__=='__main__':
    try:print(json.dumps(inspect_project(sys.argv[1]),indent=2))
    except (IndexError,ValueError,OSError,zipfile.BadZipFile) as e:
        raise SystemExit('STOP: '+str(e))
