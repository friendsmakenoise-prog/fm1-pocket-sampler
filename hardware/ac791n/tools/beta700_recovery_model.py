"""OFFLINE model of future persistent sample transactions. NEVER drives hardware.

Journal model: two independent 4KiB metadata sectors; append-only immutable
sector-aligned sample blobs; copy-on-write metadata selection by CRC and
SHA-256; simulated interrupted writes. Not a firmware storage ABI.
"""
from __future__ import annotations
import dataclasses, hashlib, json, struct, zlib
REGION=0x3c000  # 240KiB (0xA0000..0xDC000)
SECTOR=4096
TOTAL=REGION//SECTOR
CATALOG_SECTORS=2
DATA_SECTORS=TOTAL-CATALOG_SECTORS
MAGIC=b'BBOYTXN1'
FORMAT='BBOY_OFFLINE_JOURNAL_MODEL_V1'
class StorageError(ValueError):pass


def sectors_for(n):
    if not isinstance(n,int) or n<0:raise StorageError('Invalid sample length')
    return (n+SECTOR-1)//SECTOR


def plan_lengths(sizes):
    if set(sizes)!=set('ABC'):raise StorageError('Exactly three clip lengths required')
    counts={c:sectors_for(sizes[c]) for c in 'ABC'}
    used=sum(counts.values())
    return {'format':FORMAT,'physical_bytes':REGION,'journal_bytes':CATALOG_SECTORS*SECTOR,
        'remaining_payload_sector_capacity_bytes':DATA_SECTORS*SECTOR,
        'clips':counts,'data_sectors':used,'remaining_sectors':max(0,DATA_SECTORS-used),
        'over_sectors':max(0,used-DATA_SECTORS),'fits_empty':used<=DATA_SECTORS,
        'write_authorised_bytes':0}


def encode_manifest(generation,allocations):
    if not isinstance(generation,int) or generation<1:raise StorageError('Bad generation')
    # Only deterministic ASCII numeric manifest and bounded addresses; never an executable format.
    if set(allocations)!=set('ABC'):raise StorageError('Bad allocation keys')
    used=set()
    for ch,rec in allocations.items():
        if not isinstance(rec,dict) or set(rec)!=set(('sector','count','nbytes','sha256')):
            raise StorageError('Malformed clip descriptor')
        start,count,nbytes,digest=rec['sector'],rec['count'],rec['nbytes'],rec['sha256']
        if type(start)!=int or type(count)!=int or type(nbytes)!=int or start<2 or count<0 or start+count>TOTAL:
            raise StorageError('Clip sector out of range')
        if nbytes<0 or sectors_for(nbytes)!=count or not isinstance(digest,str) or len(digest)!=64 or any(x not in '0123456789abcdef' for x in digest):
            raise StorageError('Bad length or SHA digest')
        cells=set(range(start,start+count))
        if cells & used:raise StorageError('Overlapping sample blobs')
        used|=cells
    content=json.dumps({'generation':generation,'clips':allocations},sort_keys=True,separators=(',',':')).encode('ascii')
    if len(content)>SECTOR-16:raise StorageError('Manifest too large')
    record=MAGIC+struct.pack('<II',len(content),zlib.crc32(content))+content
    return record + b'\xff'*(SECTOR-len(record))


def decode_manifest(buf):
    if len(buf)!=SECTOR or buf[:8]!=MAGIC:return None
    n,check=struct.unpack('<II',buf[8:16])
    if n<=0 or n>SECTOR-16 or buf[16+n:]!=b'\xff'*(SECTOR-16-n):return None
    raw=buf[16:16+n]
    if zlib.crc32(raw)!=check:return None
    try:
        data=json.loads(raw.decode('ascii'))
        if set(data)!=set(('generation','clips')):return None
        if encode_manifest(data['generation'],data['clips'])!=buf:return None
        return data
    except (UnicodeError,ValueError,KeyError,TypeError,OverflowError):return None


def program(flash,off,payload,limit=None):
    """Simulate NOR 1->0 ONLY; not connected to or callable from device."""
    if off<0 or off+len(payload)>len(flash):raise StorageError('Program outside simulated region')
    if limit is not None:payload=payload[:limit]
    for i,v in enumerate(payload):
        if v|flash[off+i]!=flash[off+i]:raise StorageError('NOR cannot program 0->1 without erase')
    for i,v in enumerate(payload):flash[off+i]&=v


def erase_sector(flash,number):
    if not isinstance(number,int) or not 0<=number<TOTAL:raise StorageError('Bad sector')
    flash[number*SECTOR:(number+1)*SECTOR]=b'\xff'*SECTOR


def recover(flash):
    """Accept valid manifests only if every referenced payload SHA matches."""
    candidates=[]
    for slot in (0,1):
        doc=decode_manifest(bytes(flash[slot*SECTOR:(slot+1)*SECTOR]))
        if doc is None:continue
        valid=True
        for rec in doc['clips'].values():
            start=rec['sector']*SECTOR
            if hashlib.sha256(flash[start:start+rec['nbytes']]).hexdigest()!=rec['sha256']:
                valid=False;break
        if valid:candidates.append((doc['generation'],slot,doc))
    if not candidates:return None
    candidates.sort(reverse=True)
    if len(candidates)>1 and candidates[0][0]==candidates[1][0]:return None
    return candidates[0][1:]


def safety_demo():
    """One representative power-loss journey; destructive actions in bytearray only."""
    flash=bytearray(b'\xff'*REGION)
    zero=hashlib.sha256(b'').hexdigest()
    empty={x:{'sector':2,'count':0,'nbytes':0,'sha256':zero} for x in 'ABC'}
    m=encode_manifest(1,empty)
    program(flash,0,m)
    if recover(flash)[1]['generation']!=1:raise StorageError('Initial recovery failed')
    sound=bytes((i*29+17)%256 for i in range(8000))
    program(flash,3*SECTOR,sound,limit=2800) # interruption during payload
    if recover(flash)[1]['generation']!=1:raise StorageError('Old generation lost on data interruption')
    # Retry at fresh, unused sectors (cannot overwrite interrupted pages).
    program(flash,6*SECTOR,sound)
    revised={**empty,'A':{'sector':6,'count':2,'nbytes':len(sound),'sha256':hashlib.sha256(sound).hexdigest()}}
    nextmeta=encode_manifest(2,revised)
    program(flash,SECTOR,nextmeta,limit=70) # interruption before catalog complete
    if recover(flash)[1]['generation']!=1:raise StorageError('Old generation lost on catalog interruption')
    # Only with valid alternate complete sector we could promote new generation.
    erase_sector(flash,1)
    program(flash,SECTOR,nextmeta)
    if recover(flash)[1]['generation']!=2:raise StorageError('New generation not recovered')
    flash[6*SECTOR]^=1  # corrupted payload -> reject new, fall back to previous
    if recover(flash)[1]['generation']!=1:raise StorageError('Corrupt new payload not rejected')
    return ['PASS: old catalog recovered after interrupted data page','PASS: torn catalog rejected',
            'PASS: valid new catalog selected after full commit',
            'PASS: damaged sample payload rejected using SHA256','PASS: no live hardware interface; zero device writes']
