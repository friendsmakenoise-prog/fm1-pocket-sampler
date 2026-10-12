"""B-Boy Beta 6.9.2 sample-only post-link replacement.

No patches to application machine instructions, voice tables, boot or recovery.
The pre-existing, fully verified app builds first; then three exact-sized ROM
sample arrays are substituted at individually verified byte positions. This
module contains no flash writer and is also host-testable without JieLi tools.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

OLD_ID=b'FM-1_988'
NEW_ID=b'FM-1_989'
SLOT=76800
NAME='ABC_3track_14400_ulaw.bank'
FORMAT='BBOY_PREP_BANK_V1'
EXPECTED_BANK_SHA256='56f27a50497163f78d599dc46afe6688e5664bc9fb89db2aa6e697ab8e1cb99f'
EXPECTED_PAYLOAD_SHA256={
    'A':'3c1ef9cb0344e294b2c756ed7a797e6504ff55da5996e30dc02638b9a141c932',
    'B':'3689eeac2e01b072b95918ecf7de8db85a65ff8bf135f9199abf7cdcdc7bc958',
    'C':'9d6cba1f3b7bf3e7b296bd259acc207870a4948c9f64e01d5f8f6d7dff0dbc59',
}


def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()


def read_prepared(path:Path)->tuple[dict,dict[str,bytes]]:
    path=Path(path)
    m=json.loads((path/'manifest.json').read_text())
    if m.get('format')!=FORMAT or m.get('track_order')!='ABC' or m.get('frames_per_track')!=SLOT or \
       m.get('output_rate_hz')!=14400 or m.get('encoding')!='ITU-T G.711 mu-law 8-bit':
        raise ValueError('STOP: unknown/custom sample-bank geometry')
    if m.get('firmware')!='NOT A FIRMWARE FILE — DO NOT FLASH':
        raise ValueError('STOP: incorrect bank preparation identity')
    original=m['tracks'];data={}
    for ch in 'ABC':
        piece=(path/(ch+'.ulaw')).read_bytes()
        if len(piece)!=SLOT or sha(piece)!=m['tracks'][ch]['payload_sha256'] or \
           sha(piece)!=EXPECTED_PAYLOAD_SHA256[ch]:
            raise ValueError('STOP: sample '+ch+' size or pinned digest differs')
        data[ch]=piece
    combo=b''.join(data[x] for x in 'ABC')
    bank=(path/NAME).read_bytes()
    if bank!=combo or sha(bank)!=m['total_payload_sha256'] or sha(bank)!=EXPECTED_BANK_SHA256:
        raise ValueError('STOP: combined bank does not match A/B/C and pinned digest')
    if not all(original[ch].get('used_seconds',0)>0 for ch in 'ABC'):
        raise ValueError('STOP: track contains no active duration')
    return m,data


def replace(app:bytes,original:dict[str,bytes],replacement:dict[str,bytes])->tuple[bytes,dict[str,int]]:
    if app.count(OLD_ID)!=2 or NEW_ID in app:
        raise ValueError('STOP: baseline firmware product identity missing/ambiguous')
    if len(original)!=3 or len(replacement)!=3 or set(original)!=set('ABC') or set(replacement)!=set('ABC'):
        raise ValueError('STOP: track labels must be exactly A/B/C')
    locations={}
    spans=[]
    for ch in 'ABC':
        old=original[ch];new=replacement[ch]
        if len(old)!=SLOT or len(new)!=SLOT or old==new:
            raise ValueError('STOP: track '+ch+' size or change invalid')
        if app.count(old)!=1 or app.count(new)!=0:
            raise ValueError('STOP: original track '+ch+' absent/duplicated or new bank already present')
        pos=app.find(old)
        if pos<0:raise ValueError('STOP: track '+ch+' missing')
        spans.append((pos,pos+SLOT,ch))
        locations[ch]=pos
    spans.sort()
    if any(spans[i][1]>spans[i+1][0] for i in range(2)):
        raise ValueError('STOP: overlapping original source arrays')
    edited=bytearray(app)
    for pos,end,ch in spans:
        edited[pos:end]=replacement[ch]
    # Two existing build identity records, exactly the same length. No change to
    # inherited Beta691 feature marker strings; those mark unchanged features.
    edited=bytes(edited).replace(OLD_ID,NEW_ID)
    if len(edited)!=len(app) or edited.count(NEW_ID)!=2 or OLD_ID in edited:
        raise ValueError('STOP: post-link product promotion incorrect')
    # Outside explicitly verified 3 payload spans and the two product-ID bytes,
    # *every* application byte must be bit-identical to the inherited binary.
    allowed=bytearray(len(app))
    for start,end,_ in spans:allowed[start:end]=b'\x01'*(end-start)
    identity_positions=[];offset=0
    while (at:=app.find(OLD_ID,offset))!=-1:
        if any(allowed[at:at+len(OLD_ID)]):raise ValueError('STOP: identity overlaps sample payload')
        allowed[at:at+len(OLD_ID)]=b'\x01'*len(OLD_ID)
        identity_positions.append(at);offset=at+len(OLD_ID)
    if len(identity_positions)!=2:raise ValueError('STOP: nonunique identity byte locations')
    if any(a!=b and not ok for a,b,ok in zip(app,edited,allowed)):
        raise ValueError('STOP: unexpected code/feature/application byte modified')
    for start,end,ch in spans:
        if edited[start:end]!=replacement[ch] or edited.count(replacement[ch])!=1:
            raise ValueError('STOP: custom sample payload not unique/complete '+ch)
        if edited.count(original[ch]):raise ValueError('STOP: old source audio survived '+ch)
    return edited,locations
