#!/usr/bin/env python3
"""Stage AF FIX3: run the original Beta691 voice check using a read-only shadow.

Critically, original nested Beta691 receives an older-identity source; the
full Stage AF reverse check must use the ACTUAL generated FM792 source.
"""
import hashlib
import importlib.util
import pathlib
import sys
import tempfile
import types
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'hardware/ac791n/tools'))
import beta904_stageaf_controls as af

with zipfile.ZipFile(ROOT/'hardware/ac791n/build/Beta903_FM791_BBX1_Receiver_Review_Bundle.zip') as z:
    assert z.testzip() is None
    parent=z.read('bboy_beta43.c').decode()
    full_app=z.read('bboy_beta43.bin')
    fw=z.read('FM1_BBoy_Beta903_FM-1_791_BBX1_RX_REVIEW_ONLY.fwsc')
assert hashlib.sha256(fw).hexdigest()=='6164dbd4eef26541cbab37d25db4abfe9e788bb297230d7eb35a2af404a23502'
real=af.patch_791(parent)
voices=tuple(bytes(row) for row in af.extract_rows(af.LEGACY))
assert len(voices)==8 and sum(map(len,voices))==1240
mock=full_app
for voice in voices:
    assert mock.count(voice)==1
    mock=mock.replace(voice,b'',1)
af.stageaf_link_equivalence(mock,real,voices)

# The real build has factory46_bank.py; provide only its exact pinned data for
# this standalone regression fixture if the base repository isn't present.
try:
    import factory46_bank
except ImportError:
    factory46_bank=types.ModuleType('factory46_bank')
    factory46_bank.validated_voices=lambda: list(voices)
    sys.modules['factory46_bank']=factory46_bank

# Force the old checker to run all its unrelated tests and its original raw
# eight-voice assertion (rather than rewriting the function's source).
source='''
VOICES = ()
seen = []
def check_linked(app:bytes,src:str)->None:
    if b'OTHER_GATE_OK' not in app: raise SystemExit('STOP: unrelated safety gate')
    if src != 'OLD_IDENTITY_SHADOW_988': raise SystemExit('STOP: original identity-shadow gate')
    voices=VOICES
    for voice in voices:
        if app.count(voice)!=1:raise SystemExit('STOP: original synth voice changed')
    seen.append((len(app),src))
'''
with tempfile.TemporaryDirectory() as td:
    path=pathlib.Path(td)/'upstream_beta691_test.py'
    path.write_text(source)
    spec=importlib.util.spec_from_file_location('upstream_beta691_test',path)
    m=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=m
    spec.loader.exec_module(m)
    m.VOICES=voices
    pinned=[real]
    wrapped=af.link_validator_for_dedup(m.check_linked, lambda:pinned[0])
    raw_fingerprint=hashlib.sha256(mock).hexdigest()
    wrapped(mock+b'OTHER_GATE_OK','OLD_IDENTITY_SHADOW_988')
    assert len(m.seen)==1 and m.seen[0]==(len(mock)+len(b'OTHER_GATE_OK')+1240,'OLD_IDENTITY_SHADOW_988')
    assert wrapped.stageaf_check_calls==[1]
    assert hashlib.sha256(mock).hexdigest()==raw_fingerprint
    # A different nested identity shadow must fail inside the untouched checker.
    try:wrapped(mock+b'OTHER_GATE_OK','BAD_IDENTITY_SHADOW')
    except SystemExit as e:assert 'identity-shadow' in str(e)
    else:raise AssertionError('legacy identity verification skipped')
    # Unrelated safety check still fails.
    try:wrapped(mock,'OLD_IDENTITY_SHADOW_988')
    except SystemExit as e:assert 'unrelated safety' in str(e)
    else:raise AssertionError('legacy unrelated check skipped')
    # Real firmware must be the uniquely approved FM792 source, even though the
    # nested source is historically remapped to an old firmware identity.
    pinned[0]=real.replace('BB54_COMPACT_COUNT 50u','BB54_COMPACT_COUNT 49u',1)
    try:wrapped(mock+b'OTHER_GATE_OK','OLD_IDENTITY_SHADOW_988')
    except ValueError:pass
    else:raise AssertionError('unexpected actual C accepted')
    pinned[0]=real
    try:wrapped(full_app+b'OTHER_GATE_OK','OLD_IDENTITY_SHADOW_988')
    except SystemExit as e:assert 'redundant VCED' in str(e)
    else:raise AssertionError('redundant original table accepted')
    broken=bytearray(mock)
    a=real.index('static const uint8_t BB54_PACKED[BB54_COMPACT_COUNT][128] = {')
    b=real.index('_Static_assert(sizeof(BB54_PACKED)',a)
    bank=b''.join(bytes(row) for row in af.extract_rows(real[a:b]))
    idx=broken.find(bank)
    assert idx>=0
    broken[idx+125]^=1
    try:wrapped(bytes(broken)+b'OTHER_GATE_OK','OLD_IDENTITY_SHADOW_988')
    except SystemExit as e:assert '50-voice bank' in str(e)
    else:raise AssertionError('corrupted linked packed voice bank accepted')
    # Unexpected changes to the old validator itself are blocked upfront.
    altered=source.replace('STOP: original synth voice changed','STOP: changed original voice')
    path.write_text(altered)
    exec(compile(altered,str(path),'exec'),m.__dict__)
    try:af.link_validator_for_dedup(m.check_linked,lambda:real)
    except ValueError:pass
    else:raise AssertionError('unreviewed Beta691 check accepted')

print('PASS: original Beta691 linked validator called unchanged on verification-only view')
print('PASS: pinned real FM792 source and 50-voice app checked independently')
print('PASS: nested old-identity shadow, unrelated safety checks, bad source/bank all fail closed')
