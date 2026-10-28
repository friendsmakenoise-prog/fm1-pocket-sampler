"""Isolated no-USB tests for Stage AH diagnostic bank-scan logic.

Avoid toolchain imports: install a synthetic in-memory Stage D module first.
"""
from pathlib import Path
import importlib.util,hashlib,sys,types,random
HERE=Path(__file__).resolve().parents[2]
AUDIT=HERE/'hardware/ac791n/tools/stageah_relocation_audit.py'
def sha(b):return hashlib.sha256(b).hexdigest()
def run():
    size=76800
    samples={c:random.Random(111+j).randbytes(size) for j,c in enumerate('ABC')}
    sig={}
    for c in 'ABC':sig[c]=(1024,samples[c][1024:1088],sha(samples[c]))
    # Populate a fake linked app with authentic bank at >64 KiB relocation.
    old={'A':0x10000,'B':0x10000+size,'C':0x10000+size*2}
    new=old['A']+0x11000
    app=bytearray(b'\xFF'*580000)
    for k,c in enumerate('ABC'):app[new+k*size:new+(k+1)*size]=samples[c]
    stage=types.ModuleType('beta71_stage_d_finalize');stage.LEGACY_SAMPLE_SIGNATURES=sig
    stage.ORIGINAL_SAMPLES_SHA=sha(b''.join(samples[c] for c in 'ABC'));stage.OFFSETS=old
    stage.fw=types.SimpleNamespace(APP_SLOT=len(app))
    saved=sys.modules.get('beta71_stage_d_finalize');sys.modules['beta71_stage_d_finalize']=stage
    try:
        sp=importlib.util.spec_from_file_location('stageah_audit',AUDIT);audit=importlib.util.module_from_spec(sp);sp.loader.exec_module(audit)
        values,actual=audit.inspect_samples(bytes(app))
        assert all(x[3]==0x11000 for x in values)
        assert all(actual[c]==samples[c] for c in 'ABC')
        for invalid in ('corrupt','swap','duplicate'):
            b=bytearray(app)
            if invalid=='corrupt':b[new+500]^=0xFF
            elif invalid=='swap':b[new+size:new+size*2]=samples['A']
            else:b[30000:30064]=sig['A'][1]
            try:audit.inspect_samples(bytes(b))
            except audit.Stop:pass
            else:raise AssertionError('accepted '+invalid)
        print('PASS: >64 KiB relocation is measurable only after whole-bank authentication')
        print('PASS: corrupted, swapped or duplicated sample data fails closed')
    finally:
        if saved is None:sys.modules.pop('beta71_stage_d_finalize',None)
        else:sys.modules['beta71_stage_d_finalize']=saved
if __name__=='__main__':run()
