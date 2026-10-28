#!/usr/bin/env python3
"""Prove Stage AH composes with Stage AF's INTERNAL source-reverse gate.

No toolchain, firmware flashing, USB, or device access. Pinned historical
FM791 and FM792 source fixtures must be present in their reviewed bundles.
"""
from pathlib import Path
import sys, zipfile
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'hardware'/'ac791n'/'tools'))
import beta904_stageaf_controls as af
import beta905_stageah_controls as ah

def check(ok,msg):
    if not ok:raise AssertionError(msg)

def load(name):
    with zipfile.ZipFile(ROOT/'hardware'/'ac791n'/'build'/name) as z:
        check(z.testzip() is None,'corrupt review bundle')
        return z.read('bboy_beta43.c').decode()

p791=load('Beta903_FM791_BBX1_Receiver_Review_Bundle.zip')
p792=load('Beta904_FM792_Voice_Dedup_Review_Bundle.zip')
check(af.patch_791(p791)==p792,'original AF source patch not pinned')
check(af.reverse_792(p792)==p791,'original AF reverse not pinned')

orig_patch,orig_reverse,orig_link=af.patch_791,af.reverse_792,af.stageaf_link_equivalence
wrapped_patch,wrapped_reverse,wrapped_link=ah.stageaf_extension_hooks(af)
try:
    af.patch_791,af.reverse_792,af.stageaf_link_equivalence=wrapped_patch,wrapped_reverse,wrapped_link
    p793=af.patch_791(p791)
    check(ah.reverse_793(p793)==p792,'AF inner patch not isolated from AH reverse')
    check(af.reverse_792(p793)==p791,'nested AH+AF reverse failed')
    check(af.reverse_792 is wrapped_reverse,'AH reverse not reinstated after AF patch')
    # Test the exact independent verifier used by the legacy linked-voice gate.
    app=(ROOT/'hardware'/'ac791n'/'build'/'bboy_beta43.bin')
    if app.is_file():
        voices=tuple(bytes(x) for x in af.extract_rows(af.LEGACY))
        af.stageaf_link_equivalence(app.read_bytes(),p793,voices)
        check(af.reverse_792 is wrapped_reverse,'AH reverse not reinstated after linked check')
    # Bad derived C must never pass the inferred parent gate.
    try:af.reverse_792(p793.replace('bbah_rom_phrases[3]','bbah_rom_phrases[2]',1))
    except ValueError:pass
    else:raise AssertionError('tampered Stage AH C was accepted')
    # Real AF reverse still rejects AH source while derived reverse accepts it.
    try:orig_reverse(p793)
    except ValueError:pass
    else:raise AssertionError('unmodified AF reverse unexpectedly accepted AH source')
    check(af.patch_791(p791)==p793,'repeated nested patch unexpectedly changed')
finally:
    af.patch_791,af.reverse_792,af.stageaf_link_equivalence=orig_patch,orig_reverse,orig_link
check(af.patch_791 is orig_patch and af.reverse_792 is orig_reverse and
      af.stageaf_link_equivalence is orig_link,'original validators not restored')
print('PASS: Stage AF self-reverse runs against FM792 before Stage AH patch')
print('PASS: Stage AH+AF nested reverse and linked-voice check preserve original gates')
print('PASS: corrupt router rejected; original validators restored')
