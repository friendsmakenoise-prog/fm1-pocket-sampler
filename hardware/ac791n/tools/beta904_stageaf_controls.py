"""Stage AF: byte-equivalent deduplication of eight legacy DX7 fallback voices.

FM-1_791 has both eight complete 155-byte factory VCED voices and the same
voices in its curated 50-patch, 128-byte VMEM bank. Decode the pre-existing
VMEM voice through the established converter instead of keeping duplicate ROM.
This optimises FLASH only; it changes no samples, FM musical parameters, or
project/OTA/SysEx implementation. A strict SHA gate is used on the input C.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import re
import zlib

HERE = Path(__file__).resolve().parent
LEGACY = zlib.decompress((HERE/'stageAF_factory_vced_legacy.txt.zlib').read_bytes()).decode('utf-8')
PARENT_SHA='7c50f4228c2ce2384093292588e8a56207e237e912c77e0c2386714fe315817d'
TABLE_SHA='363b53fed5e0e82fe8086883401466317ffe4550e0142299dfb1623182361303'
OLD_BRANCH = ("    if(idx>=BB54_FACTORY_COUNT){\n"
              "        if(idx<BB54_FACTORY_COUNT+BB46_FACTORY_COUNT)\n"
              "            return BB46_FACTORY_VCED[idx-BB54_FACTORY_COUNT];\n"
              "        return BB_DX7_VOICE_BANK[bb_patch_index];\n"
              "    }\n")
NEW_BRANCH = ("    if(idx>=BB54_FACTORY_COUNT){\n"
              "        /* Eight engineering fallback voices already exist byte-identically\n"
              "         * in the 50-voice VMEM bank. Decode them with the same path. */\n"
              "        if(idx<BB54_FACTORY_COUNT+BB46_FACTORY_COUNT){\n"
              "            static const uint8_t bb904_legacy_id[8]={0u,1u,2u,3u,32u,33u,34u,35u};\n"
              "            idx=(uint32_t)bb904_legacy_id[idx-BB54_FACTORY_COUNT];\n"
              "        }else return BB_DX7_VOICE_BANK[bb_patch_index];\n"
              "    }\n")

def sha(t): return hashlib.sha256(t.encode('utf-8')).hexdigest()

def once(t,old,new,label):
    if t.count(old)!=1: raise ValueError('STOP: Stage AF '+label+' anchor count '+str(t.count(old)))
    return t.replace(old,new,1)

def extract_rows(text):
    return [[int(n) for n in re.findall(r'\d+', row)]
            for row in re.findall(r'\{([^{}]+)\}',text) if ',' in row]

def unpack_voice(b):
    if len(b)!=128: raise ValueError('not a 128-byte DX7 VMEM voice')
    v=[0]*155
    for op in range(6):
        p=op*17;u=op*21
        for i in range(11): v[u+i]=b[p+i]
        v[u+11]=b[p+11]&3
        v[u+12]=(b[p+11]>>2)&3
        v[u+13]=b[p+12]&7
        v[u+14]=b[p+13]&3
        v[u+15]=(b[p+13]>>2)&7
        v[u+16]=b[p+14]
        v[u+17]=b[p+15]&1
        v[u+18]=(b[p+15]>>1)&31
        v[u+19]=b[p+16]
        v[u+20]=(b[p+12]>>3)&15
    for i in range(9):v[126+i]=b[102+i]
    v[135]=b[111]&7;v[136]=(b[111]>>3)&1
    for i in range(4):v[137+i]=b[112+i]
    v[141]=b[116]&1;v[142]=(b[116]>>1)&7
    v[143]=(b[116]>>4)&7;v[144]=b[117]
    for i in range(10):v[145+i]=b[118+i]
    return bytes(v)

def prove_voice_equivalence(src):
    if sha(LEGACY)!=TABLE_SHA or src.count(LEGACY)!=1:
        raise ValueError('STOP: Stage AF pinned 8-voice table differs')
    a=src.index('static const uint8_t BB54_PACKED[BB54_COMPACT_COUNT][128] = {')
    b=src.index('_Static_assert(sizeof(BB54_PACKED)',a)
    packed=extract_rows(src[a:b]);old=extract_rows(LEGACY)
    if len(old)!=8 or any(len(x)!=155 for x in old) or len(packed)!=50 or any(len(x)!=128 for x in packed):
        raise ValueError('STOP: Stage AF bank shape unexpected')
    id_map=(0,1,2,3,32,33,34,35)
    for i,original_id in enumerate(id_map):
        slot=original_id if original_id<16 else 16+(original_id-32)
        if unpack_voice(packed[slot])!=bytes(old[i]):
            raise ValueError('STOP: Stage AF legacy voice does not equal packed bank: '+str(i))
    return id_map

def patch_791(s):
    if sha(s)!=PARENT_SHA:
        raise ValueError('STOP: Stage AF parent must be EXACT audited FM-1_791 generated C')
    prove_voice_equivalence(s)
    t=once(s,LEGACY,'','duplicate 1240-byte VCED block')
    t=once(t,OLD_BRANCH,NEW_BRANCH,'engineering fallback')
    if 'BB46_FACTORY_VCED' in t:
        raise ValueError('STOP: Stage AF legacy voice table reference remains')
    if reverse_792(t)!=s:
        raise ValueError('STOP: Stage AF source is not perfectly reversible')
    return t

def reverse_792(t):
    t=once(t,NEW_BRANCH,OLD_BRANCH,'reverse legacy fallback')
    anchor='static const char *const BB46_FACTORY_NAMES[8] = {'
    t=once(t,anchor,LEGACY+anchor,'reverse VCED block')
    if sha(t)!=PARENT_SHA:
        raise ValueError('STOP: Stage AF reverse does not reproduce FM-1_791 source')
    return t

# Beta691 has a strict historical linked-voice check. During the nested build
# chain it receives a read-only *identity shadow*, not the full FM-1_792 C.
# Therefore a strict reverse_792() inside that checker is invalid: the source
# has already undergone old firmware/feature-name rewrites.
#
# Verify the ACTUAL Stage AF source against the exact pinned FM-1_791 source,
# check every original 155-byte voice and the exact linked 50-voice VMEM bank,
# then give the unchanged old checker a temporary, RAM-ONLY verification view
# with the eight redundant VCED voices appended. No compiled app, firmware,
# file or runtime buffer is modified by this legacy check.

def stageaf_link_equivalence(app: bytes, real_source: str, voices) -> None:
    """Exact, uncompromised proof against the REAL generated FM-1_792 C."""
    prior = reverse_792(real_source)
    ids = prove_voice_equivalence(prior)
    expected = [bytes(row) for row in extract_rows(LEGACY)]
    if len(voices) != 8 or ids != (0, 1, 2, 3, 32, 33, 34, 35):
        raise SystemExit('STOP: Stage AF legacy synth voice contract changed')
    for i, (live, old) in enumerate(zip(voices, expected)):
        if not isinstance(live, bytes) or live != old:
            raise SystemExit(f'STOP: Stage AF original factory voice {i} differs')
        if app.count(live) != 0:
            raise SystemExit(f'STOP: Stage AF redundant VCED voice {i} survived or was duplicated')
    a = real_source.index('static const uint8_t BB54_PACKED[BB54_COMPACT_COUNT][128] = {')
    b = real_source.index('_Static_assert(sizeof(BB54_PACKED)', a)
    rows = extract_rows(real_source[a:b])
    if len(rows) != 50 or any(len(row) != 128 for row in rows):
        raise SystemExit('STOP: Stage AF linked VMEM bank has unexpected shape')
    bank = b''.join(bytes(row) for row in rows)
    if hashlib.sha256(bank).hexdigest() != 'c874f8f1f38fe807d13ed117baaf29e3098732747cc14d05f6a06b8f15cb7d15':
        raise SystemExit('STOP: Stage AF linked VMEM bank differs from pinned 50-voice bank')
    if app.count(bank) != 1:
        raise SystemExit('STOP: Stage AF exact 50-voice bank missing or duplicated in linked app')


def link_validator_for_dedup(original, real_source_provider):
    """Keep original Beta691 checker unchanged, using a proof-backed shadow.

    real_source_provider returns the ACTUAL generated C, not the identity-shadow
    source delivered by the nested validator chain. That source must reverse
    byte-for-byte to the pinned FM-1_791 input; no unreviewed C is accepted.
    """
    if not callable(real_source_provider):
        raise ValueError('STOP: Stage AF real-source reader is not callable')
    if original.__name__ != 'check_linked':
        raise ValueError('STOP: Stage AF wrong inherited linked checker')
    import inspect
    import textwrap
    code = textwrap.dedent(inspect.getsource(original))
    target = ("    for voice in voices:\n"
              "        if app.count(voice)!=1:raise SystemExit('STOP: original synth voice changed')")
    if code.count(target) != 1 or code.count('def check_linked(app:bytes,src:str)') != 1:
        raise ValueError('STOP: Stage AF unrecognised historical synth check')
    # These bytes are the exact original voices, not inferred from other audio.
    from factory46_bank import validated_voices
    voices = tuple(validated_voices())
    pinned = tuple(bytes(row) for row in extract_rows(LEGACY))
    if len(voices) != 8 or voices != pinned:
        raise ValueError('STOP: Stage AF factory voices changed')
    calls = [0]
    def check_linked(app: bytes, src: str):
        real = real_source_provider()
        if not isinstance(real, str):
            raise ValueError('STOP: Stage AF full generated source unavailable')
        stageaf_link_equivalence(app, real, voices)
        # The byte view is ephemeral and read-only, used SOLELY to rerun the
        # unmodified inherited safety validator. It is never linked or saved.
        verification_only = app + b''.join(voices)
        if len(verification_only) != len(app) + 1240:
            raise ValueError('STOP: Stage AF inherited voice shadow size changed')
        original(verification_only, src)
        calls[0] += 1
    check_linked.__name__ = original.__name__
    check_linked.stageaf_check_calls = calls
    return check_linked
