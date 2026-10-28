#!/usr/bin/env python3
"""Regression for narrowly pinned -188049 byte ROM relocation; no hardware access."""
from pathlib import Path
import hashlib, sys, tempfile
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'hardware'/'ac791n'/'tools'))
import beta71_stage_d_finalize as final
import stageah_exact_relocation_gate as gate

BUILD=ROOT/'hardware'/'ac791n'/'build'
COMPILED=BUILD/'FM1_BBoy_Hardware_Beta699.fwsc'
def need(ok,why):
    if not ok:raise AssertionError(why)
def fails(fn,label):
    try:fn()
    except ValueError:return
    raise AssertionError('expected STOP: '+label)

need(COMPILED.is_file(),'missing failed-build compiled Beta699 intermediate')
need(gate.sha(COMPILED.read_bytes())==gate.FWSC_SHA,
     'failed-build intermediate changed; do not generalise relocation exception')
_,_,_,_,app=final.inspect(COMPILED.read_bytes(),final.SOURCE_ID)
original=final.locate_legacy_bank
fails(lambda:original(app),'old 64 KiB bound must still STOP')
guarded=gate.checked_locator(original,final,COMPILED)
need(guarded.stageah_original_locator is original,'old locator not retained')
need(guarded(app)==gate.POSITIONS,'exact authenticated migration refused')
need(final.locate_legacy_bank is original,'guard changed installed global outside build')

changed=bytearray(app);changed[0x1000]^=0x01
fails(lambda:guarded(bytes(changed)),'unknown executable content')
changed=bytearray(app);changed[gate.POSITIONS['B']+7654]^=0x01
fails(lambda:guarded(bytes(changed)),'changed sample data')
fails(lambda:guarded(b'fake app'),'missing bank')
with tempfile.TemporaryDirectory() as tmp:
    other=Path(tmp)/'Beta699.fwsc'
    other.write_bytes(COMPILED.read_bytes()[:-1]+bytes([COMPILED.read_bytes()[-1]^1]))
    guarded_other=gate.checked_locator(original,final,other)
    fails(lambda:guarded_other(app),'changed FWSC')

# Unrelated historical errors never become an AH relocation permit.
fails(lambda:guarded(bytes(len(app))),'missing/changed source bank')
need(final.locate_legacy_bank is original,'original locator lost after adversarial tests')
print('PASS: historical locator still rejects >64KiB migration by default')
print('PASS: single pinned FWSC/app/ABC sample arrangement gets exact exception')
print('PASS: code, sample, outer FWSC, and missing fingerprint modifications STOP')
print('PASS: no persistent guard replacement or firmware changes')
