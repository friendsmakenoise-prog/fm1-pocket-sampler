#!/usr/bin/env python3
"""Stage AH regression: exact one-layout FM786 historical carry exception.

This host fixture substitutes a synthetic historic carry for isolation tests;
production still invokes the UNMODIFIED real beta871 carry after CRC/SHA gates.
The independent original-image/source tests run in the same Stage AH suite.
"""
from __future__ import annotations
import hashlib, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'hardware'/'ac791n'/'tools'))
import beta898_stagep_carry as stagep
import beta905_stageah_controls as audio_router
import stageah_stagep_relocation_gate as stageah
import stageah_exact_relocation_gate as exact

SIZE=230400
REF_OFF=0x48887
SOURCE_ID='FM-1_775'
OLD_BANK_SHA=stagep.LEGACY_SHA
REF_SHA=hashlib.sha256(b'known reference').hexdigest()
REF_BANK_SHA='known-destination-bank'
FAKE_BANK=hashlib.shake_256(b"stageah-synthetic-bank").digest(SIZE)
SIGNATURE=FAKE_BANK[:64]
ORIGINAL_SAMPLE_A=0x17176
APP=bytearray(b'\xff'*581564)
APP[ORIGINAL_SAMPLE_A:ORIGINAL_SAMPLE_A+SIZE]=FAKE_BANK
APP=bytes(APP)

def need(ok,why):
    if not ok:raise ValueError('STOP: mock historic carry: '+why)

def parse(compiled,identity):
    need(identity==SOURCE_ID and compiled==b'fm775-prebank','wrong compiled identity')
    return None,None,None,APP

def move_bank(compiled,reference,signature):
    # The literal anchor is intentionally IDENTICAL to the historical
    # original so bytecode/source anchoring is exercised.
    offset=APP.find(signature)
    need(abs(offset-REF_OFF)<=4096,'ROM bank moved unexpectedly far relative to 773')
    out=compiled+b' reviewed audio'
    return out,{'bank_offset':offset,'bank_sha':REF_BANK_SHA,
                'final_fw_sha':hashlib.sha256(out).hexdigest()}


def refuses(fn,label):
    try:fn()
    except (RuntimeError,ValueError):return
    raise AssertionError('expected safe STOP: '+label)


def main():
    need(stagep.LIMIT==65536 and stagep.HISTORIC==4096,'historical contract changed')
    need(stageah.DISTANCE==202513 and stageah.EXPECTED_A==0x17176,'bad exact relocation')
    # The original fallback independently fails even on a good simulated bank.
    assert abs(ORIGINAL_SAMPLE_A-REF_OFF)>65536
    ref=b'known reference'
    # Authenticate source string as the real FM-1_793 router source.
    import zipfile
    bundle=ROOT/'hardware/ac791n/build/Beta904_FM792_Voice_Dedup_Review_Bundle.zip'
    with zipfile.ZipFile(bundle) as z: source=audio_router.patch_792(z.read('bboy_beta43.c').decode())
    assert hashlib.sha256(source.encode()).hexdigest()==stageah.SOURCE_SHA
    parent=ROOT/'hardware/ac791n/build/FM1_BBoy_Hardware_Beta699.fwsc'
    assert parent.is_file() and hashlib.sha256(parent.read_bytes()).hexdigest()==exact.FWSC_SHA
    with tempfile.TemporaryDirectory() as td:
        generated=Path(td)/'bboy_beta43.c'; generated.write_text(source)
        final=SimpleNamespace(SOURCE_ID='FM-1_994',inspect=lambda raw,identity:(None,None,None,None,b'simulated parent app'))
        proofs=[]
        original_sha=stageah.sha
        def controlled_fixture_hash(blob):
            if blob==FAKE_BANK: return stagep.LEGACY_SHA
            return original_sha(blob)
        # Fake hash applies ONLY to the synthetic bank; parent/source/reference
        # digests remain genuine and are independently checked above.
        with patch.object(stageah,'sha',controlled_fixture_hash), patch.object(exact,'prove_exact',return_value=exact.POSITIONS):
            fac=stageah.checked_factory(stagep.allow_verified_stagep,stagep,final,
                                        parent,generated,proofs)
            guarded=fac(move_bank)
            assert guarded.stageah_original_historic is not None
            assert stagep.LIMIT==65536 and fac.stageah_original_factory is stagep.allow_verified_stagep
            out,rec=guarded(b'fm775-prebank',ref,SIGNATURE)
            assert rec['bank_offset']==ORIGINAL_SAMPLE_A
            assert len(proofs)==1 and proofs[0]['input_fm775_prebank_sha256']==hashlib.sha256(b'fm775-prebank').hexdigest()
            assert stagep.LIMIT==65536
            # Failed signature and foreign source still STOP before permitting carry.
            refuses(lambda:guarded(b'fm775-prebank',ref,b'bad'*21+b'0'), 'signature')
            generated.write_text(source+'\n')
            refuses(lambda:guarded(b'fm775-prebank',ref,SIGNATURE),'modified source')
            generated.write_text(source)
            corrupted=Path(td)/'altered.fwsc';corrupted.write_bytes(parent.read_bytes()[:-1]+b'X')
            bad=stageah.checked_factory(stagep.allow_verified_stagep,stagep,final,corrupted,generated,[])
            refuses(lambda:bad(move_bank)(b'fm775-prebank',ref,SIGNATURE),'modified parent firmware')
            refuses(lambda:guarded(b'fm775-prebank',b'wrong reference',SIGNATURE),'wrong ROM reference')
    assert stagep.LIMIT==65536
    print('PASS: Stage AH exact FM786 exception retains inherited wrapper and original factory')
    print('PASS: exact audio offset, source digest, parent digest, reference and test carry output required')
    print('PASS: corrupted source/parent/signature/reference safely rejected; 64KiB default unchanged')

if __name__=='__main__':main()
