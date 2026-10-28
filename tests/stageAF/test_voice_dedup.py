#!/usr/bin/env python3
"""Validate exact legacy factory-voice deduplication against the actual FM791 review bundle."""
from pathlib import Path
import hashlib
import sys
import zipfile
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'hardware/ac791n/tools'))
import beta904_stageaf_controls as af
bundle=root/'hardware/ac791n/build/Beta903_FM791_BBX1_Receiver_Review_Bundle.zip'
assert bundle.exists(), 'STOP: audited FM791 firmware review bundle missing'
with zipfile.ZipFile(bundle) as z:
    assert z.testzip() is None,'STOP: parent FM791 ZIP damaged'
    s=z.read('bboy_beta43.c').decode('utf-8')
    fw=z.read('FM1_BBoy_Beta903_FM-1_791_BBX1_RX_REVIEW_ONLY.fwsc')
assert hashlib.sha256(fw).hexdigest()=='6164dbd4eef26541cbab37d25db4abfe9e788bb297230d7eb35a2af404a23502'
ids=af.prove_voice_equivalence(s)
patched=af.patch_791(s)
assert af.reverse_792(patched)==s
assert 'static const uint8_t BB46_FACTORY_VCED[8][155]' not in patched
assert patched.count('bb904_legacy_id')==2
assert 'BB54_PACKED[BB54_COMPACT_COUNT][128]' in patched
# Source and exact 8-voice contract fail closed on tiny unexpected changes.
for invalid in (s.replace('BB54_COMPACT_COUNT 50u','BB54_COMPACT_COUNT 49u',1),
                s.replace(af.OLD_BRANCH,'',1),
                s.replace(af.LEGACY,'',1)):
    try:af.patch_791(invalid)
    except ValueError:pass
    else:raise AssertionError('STOP: wrong pinned source accepted')
try:af.patch_791(patched)
except ValueError:pass
else:raise AssertionError('STOP: double patch accepted')
print('PASS: all eight legacy 155-byte DX7 voices equal existing 50-voice packed-bank playback bytes')
print('PASS: FM791 source SHA pinned, exact reversible C transformation, no new OTA/VM/audio asset changes')
print('LEGACY BANK: 1240 bytes of redundant VCED; true linker saving must be measured by Mac')
