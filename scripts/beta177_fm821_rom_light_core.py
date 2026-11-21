"""B177 FM821 ROM-light prototype: PURE SOURCE TRANSFORM, no device/flash.

Exact B176 native-linked source + 16 per-pad SHA checks are required.
Original factory u-law samples are NOT committed to GitHub. The owner can
archive them offline as a .bbdk from their original audited B176 artifact.
A missing/invalid BBD1 falls back to 16 quiet 2-frame voices (u-law 127=0).
No RAM/NOR, firmware packaging, project, audio renderer or layout change.
"""
from __future__ import annotations
import hashlib
import re
from dataclasses import dataclass

PARENT_B176_SHA='b3203dd6533f37059a6b08455bc0a308867ce9346312125c568c6abdc3d2e8e5'
SYMBOLS=(
 'BB_DRUM_RIM','BB_DRUM_SHAKER','BB_DRUM_CONGA','BB_DRUM_OHH',
 'BB_DRUM_CHH','BB_DRUM_CLAP','BB_DRUM_SNARE','BB_DRUM_KICK',
 'BB_DRUM_KICK_SUB','BB_DRUM_SNARE_THICK','BB_DRUM_CHH_LOFI',
 'BB_DRUM_BONGO','BB_DRUM_CRASH','BB_DRUM_RIDE','BB_DRUM_TRIANGLE','BB_DRUM_THUMBS')
LENGTHS=(6563,9617,5740,16080,1611,9622,5274,5122,
         16832,7946,7658,10393,49879,21286,7619,7256)
RATES=(24000,24000,16000,24000,24000,16000,16000,16000,
       16000,16000,24000,16000,12000,24000,24000,16000)
KEY_TO_VOICE=(7,6,4,3,2,5,1,0,8,9,10,11,12,13,14,15)
SAMPLE_SHA=(
 'd1bbe58e5e235bdda595a443fb18a44a83e85209002afc5a5f4dd5a61f82e0ec',
 'debf9d8f1b8097916e43e7255a89dd9046294db6ceb6152b4c75352b352d15d5',
 '4f8cf1169efcf2d5d1b442a4b3973eb3e1b29387735a5de1e1ac1f46e0ef4943',
 '728b47105f6ad158a81f3b170f4d7910bd9802f6f8c4d6e6102af2b2f3593eae',
 'a4384df3378f72abac893ccdb5370653d459117ca69a4ec998cc1443bb4f657d',
 'ca12b960930bc5a4635521bebf41e6d03686902d422eeca9e82e472f69872768',
 '1fe0b33011f2957f819c8fb9e00daa1f0b876dbd23cef631a5a644934fdd6e8c',
 '50e48bf1dbdea022ed2e5deab662a03cc24e011cbdc51aad62eac43509970c1d',
 '628d51e216fb76b8f4b3672830208e206f38fc491227ea8e72bf37e63882cfe5',
 '2f220e473716b929644868b67e1efc4fdd890c8247466a90eab3fa2414ee40fc',
 'f44f785b7fbed6bdfb17fbdd87437200d63b64e4aa44ca2516197759b07e427d',
 'd5eff84994b36355af788891d9717b48696866a50cdbb87a33b4fa7995e43c8a',
 'b213142f87f6f14ccb63b2a44d3e68c98d7772db2ec013438ef52fc36d3fb81e',
 'c292fc8861172ea18e5d04dfa69ac6fc987c51847f3ff90d86a0d622ef906039',
 '3178e086e48863774b006a9cf23864f9e3076bfbe4568288d725cda98727cccf',
 '6662b4c07e612c939cd051bfcd04f06b0e351ab4192e13731d94a4ba9eb4ad70')
assert len(SYMBOLS)==len(LENGTHS)==len(RATES)==len(SAMPLE_SHA)==16
assert sum(LENGTHS)==188498

ARRAY=re.compile(r'(?m)^static const uint8_t (?P<name>BB_DRUM_[A-Z_]+)\[(?P<length>\d+)\] = \{\n(?P<body>[\s\S]*?)^\};\n_Static_assert\(sizeof\((?P=name)\) / sizeof\((?P=name)\[0\]\) == (?P<assertlen>\d+)u, "[^"]+ frame count"\);\n')
LENGTH_TABLE=re.compile(r'(?m)^static uint32_t BB_SAMPLE_LENGTH\[BB_SAMPLE_PAD_COUNT\] = \{\n(?P<body>[\s\S]*?)^\};')
RATE_TABLE=re.compile(r'(?m)^static const uint32_t BB53_DRUM_RATE\[BB_SAMPLE_PAD_COUNT\] = \{\n(?P<body>[\s\S]*?)^\};')
POINTER_TABLE=re.compile(r'(?m)^static const uint8_t \*BB_SAMPLE_DATA\[BB_SAMPLE_PAD_COUNT\] = \{\n(?P<body>[\s\S]*?)^\};')
MARK='B177-SILENT-FALLBACK-NO-FACTORY-ROM-REVIEW-ONLY'
SILENT_C=('/* '+MARK+'; BBD1 read-only mount unchanged. NO FLASH. */\n'
          'static const uint8_t bb177_silent_sample[2] = {127u,127u};\n'+
          ''.join('#define '+name+' bb177_silent_sample\n' for name in SYMBOLS))

@dataclass(frozen=True)
class SourceAudit:
    bytes_rom:int
    pad_count:int
    sample_hashes:tuple[str,...]

class Stop(ValueError):pass

def need(ok,why):
    if not ok:raise Stop('STOP B177 ROM-light source: '+why)

def nums(src):
    return tuple(int(n) for n in re.findall(r'\b(\d+)u?\b',src))

def scan(src,native_pin=True):
    if native_pin:
        need(hashlib.sha256(src.encode()).hexdigest()==PARENT_B176_SHA,
             'original native B176 source SHA mismatch')
    blocks=list(ARRAY.finditer(src))
    need(len(blocks)==16,'expected 16 complete ROM sample definitions')
    need(tuple(m.group('name') for m in blocks)==SYMBOLS,
         'drum voice order changed')
    for i,m in enumerate(blocks):
        values=nums(m.group('body'))
        need(int(m.group('length'))==int(m.group('assertlen'))==LENGTHS[i] and
             len(values)==LENGTHS[i] and all(0<=v<=255 for v in values),
             'ROM length/byte drift: '+SYMBOLS[i])
        need(hashlib.sha256(bytes(values)).hexdigest()==SAMPLE_SHA[i],
             'original drum SHA differs: '+SYMBOLS[i])
    def one(rx,label):
        matches=list(rx.finditer(src))
        need(len(matches)==1,'missing/duplicate '+label)
        return matches[0]
    need(nums(one(LENGTH_TABLE,'length table').group('body'))==LENGTHS,
         'original 16 drum lengths altered')
    need(nums(one(RATE_TABLE,'sample rates').group('body'))==RATES,
         'original drum rates altered')
    need(tuple(re.findall(r'BB_DRUM_[A-Z_]+',
               one(POINTER_TABLE,'voice pointers').group('body')))==SYMBOLS,
         'original drum pointer order changed')
    need(src.count('b126_capture_rom();')==1 and
         src.count('b124_drum_boot_mount();')==1,
         'startup BBD1 mount or ROM table capture lost')
    need('BB420_ULAW_DECODE[256] = {' in src and
         nums(src.split('BB420_ULAW_DECODE[256] = {',1)[1].split('};',1)[0])[127]==0,
         'neutral u-law value 127 does not decode to exact zero')
    need(MARK not in src,'unexpected existing ROM-light rewrite')
    return SourceAudit(sum(LENGTHS),16,SAMPLE_SHA)

def transform(parent,native_pin=True):
    scan(parent,native_pin=native_pin)
    pieces=[]
    for i,m in enumerate(ARRAY.finditer(parent)):
        pieces.append((m.start(),m.end(),SILENT_C if i==0 else ''))
    m=LENGTH_TABLE.search(parent)
    pieces.append((m.start(),m.end(),
        'static uint32_t BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT] = {\n'+
        '    2u,\n'*16+'};'))
    output=parent
    for begin,end,replacement in sorted(pieces,reverse=True):
        output=output[:begin]+replacement+output[end:]
    need(output.count(MARK)==1 and
         output.count('static const uint8_t bb177_silent_sample[2]')==1,
         'non-unique two-frame fallback')
    need(not ARRAY.search(output) and
         nums(LENGTH_TABLE.search(output).group('body'))==(2,)*16,
         'ROM still embedded or out-of-bounds silent fallback lengths')
    return output

def restore(candidate,parent,native_pin=True):
    need(transform(parent,native_pin=native_pin)==candidate,
         'candidate is not exactly the approved reversible ROM-light edit')
    return parent
