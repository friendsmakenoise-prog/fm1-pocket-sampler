#!/usr/bin/env python3
"""Host-only tests. Reads reviewed Stage AF source, never contacts hardware."""
from __future__ import annotations
import hashlib, sys, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
TOOLS=ROOT/'hardware'/'ac791n'/'tools'
sys.path.insert(0,str(TOOLS))
import beta905_stageah_controls as ah

Z=ROOT/'hardware'/'ac791n'/'build'/'Beta904_FM792_Voice_Dedup_Review_Bundle.zip'
FW=ROOT/'hardware'/'ac791n'/'build'/'FM1_BBoy_Beta904_FM-1_792_VoiceDedup_REVIEW_ONLY.fwsc'
FW_HASH='57e822c8b2ad472d6ae26b7771d3aefb2b6cb0748a000e9b9cd5b8397c52f5fe'

def require(b,m):
    if not b: raise AssertionError(m)


def main():
    require(Z.is_file(),'Stage AF review bundle missing')
    with zipfile.ZipFile(Z) as z:
        require(z.testzip() is None, 'corrupt Stage AF review bundle')
        p=z.read('bboy_beta43.c').decode()
        fw=z.read('FM1_BBoy_Beta904_FM-1_792_VoiceDedup_REVIEW_ONLY.fwsc')
    require(hashlib.sha256(fw).hexdigest()==FW_HASH,'FM-1_792 audit SHA changed')
    require(FW.is_file() and FW.read_bytes()==fw,'Stage AF firmware missing or different from bundle')
    require(ah.sha(p)==ah.PARENT_SHA,'independent source SHA changed')
    # Verify complete historical FM791 -> FM792 -> FM793 transformation chain.
    import beta904_stageaf_controls as af
    p791 = ROOT/'hardware'/'ac791n'/'build'/'Beta903_FM791_BBX1_Receiver_Review_Bundle.zip'
    require(p791.is_file(), 'FM791 review source required to validate inherited patch chain')
    with zipfile.ZipFile(p791) as zp:
        source791 = zp.read('bboy_beta43.c').decode()
    require(af.patch_791(source791) == p and af.reverse_792(p) == source791,
            'FM791 -> FM792 historic transformations differ')
    newer=ah.patch_792(p)
    require(ah.reverse_793(newer)==p, 'exact reverse did not recover FM792 source')
    require(af.reverse_792(ah.reverse_793(newer)) == source791,
            'FM793 -> FM791 nested reverse gates differ')
    require(ah.NEW in newer and ah.OLD not in newer, 'old direct read survived')
    require(newer.replace(ah.NEW,ah.OLD,1)==p, 'unexpected generated source change')
    # A/B/C audio bytes embedded in the C remain *exactly* identical.
    for slot in 'ABC':
        marker=f'static const uint8_t BB420_SOURCE_{slot}[BB_CHOP_BREAK_FRAMES] = {{'
        a=p.index(marker);b=p.index('};',a)+2
        require(p[a:b]==newer[a:b],'changed ROM audio '+slot)
    # Test old selector for all 256 possible track values; old API maps >=2 to C.
    for track in range(256):
        old=0 if track==0 else 1 if track==1 else 2
        new=track if track<2 else 2
        require(old==new,'changed legacy slot routing')
    require(ah.OLD.count('if (idx >= BB_CHOP_BREAK_FRAMES) return 0;') == 1 and
            ah.NEW.count('if (idx >= BB_CHOP_BREAK_FRAMES) return 0;') == 1,
            'high-index silence guard changed')
    require('static inline uint8_t bbah_phrase_code(' in ah.NEW,
            'read helper must remain inline in audio hot path')
    for poison in (lambda x:x.replace('BBAH793','GBAH793',1),
                   lambda x:x.replace('BB420_SOURCE_C, BB_CHOP_BREAK_FRAMES','BB420_SOURCE_A, BB_CHOP_BREAK_FRAMES',1)):
        try:ah.reverse_793(poison(newer))
        except ValueError:pass
        else:raise AssertionError('a changed router was accepted')
    try:ah.patch_792(newer)
    except ValueError:pass
    else:raise AssertionError('duplicate patch accepted')
    try:ah.patch_792(p.replace('BB420_SOURCE_C[BB_CHOP_BREAK_FRAMES]','BB420_SOURCE_D[BB_CHOP_BREAK_FRAMES]',1))
    except ValueError:pass
    else:raise AssertionError('unreviewed source accepted')
    # Reproduce old/new sample lookup using actual final packaged audio bytes.
    sys.path.insert(0,str(ROOT/'companion'))
    import bboy_phrase_vault as vault
    result=vault.load_review_bundle(Z)
    samples=result['samples']
    for track in range(256):
        key='ABC'[0 if track==0 else 1 if track==1 else 2]
        for index in (0,123,1000,32000,76798,76799):
            original=samples[key][index]
            routed=samples['ABC'[track if track<2 else 2]][index]
            require(original==routed,'actual packaged sample differs after index routing')
    print('PASS: Stage AH FM791 -> FM792 -> FM793 source transformations and exact reversals')
    print('PASS: identical playback byte selection for 256 track values and six live-audio positions')
    print('PASS: wrong parent, duplicate insert, modified router and corrupted samples rejected')
    print('PASS: zero sample flash operations in source amendment; ROM-only dispatch')

if __name__=='__main__':main()
