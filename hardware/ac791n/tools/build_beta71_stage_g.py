#!/usr/bin/env python3
"""REVIEW ONLY: Stage D RAM save + Stage G bounded read-only physical gap backup.

Uses the exact audited Stage D source lineage, preserved FM-1_998 samples,
and the exact hardware-tested FM-1_999 as independent protected baseline.
PROPOSED FM-1_750 identity is syntactically three decimal digits, but actual
M-UPGRADE/device OTA acceptance of downgrade numbers is UNKNOWN.
No installation approval is implied by any successful build or preflight.
"""
from __future__ import annotations
import argparse,hashlib,shutil,subprocess,sys,zipfile
from pathlib import Path
import build_beta699 as b699
import beta71_stage_d_finalize as final
import beta71_stage_g_controls as gate

ROOT=Path(__file__).resolve().parents[3]
HW=ROOT/'hardware'/'ac791n'
BUILD=HW/'build';PROJECT=HW/'project';GENERATED=b699.base.GEN
ORIGINAL_MATERIALISE=b699.base.SEED['materialise_beta43']
TARGET=gate.PROPOSED_ID

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def require(ok,msg):
    if not ok:raise SystemExit('STOP: '+msg)

def regen():
    hashes=ORIGINAL_MATERIALISE()
    p=GENERATED/'bboy_beta43.c'
    s=p.read_text()
    require(sha(s.encode())==gate.stage_d.PINNED_SOURCE_SHA,
      'generated 994 source does not match original Stage B fingerprint')
    patched=gate.patch(s)
    p.write_text(patched)
    for name in ['bb71_project_format.c','bb71_project_format.h','bb71_stage_d.c','bb71g_gap_read.c']:
        shutil.copyfile(PROJECT/name,GENERATED/name)
    hashes['bboy_beta43.c']=sha(p.read_bytes())
    return hashes

def main():
    arg=argparse.ArgumentParser()
    arg.add_argument('--stock',type=Path,required=True)
    arg.add_argument('--reference998',type=Path,required=True)
    arg.add_argument('--reference999',type=Path,required=True)
    a=arg.parse_args()
    reference998=a.reference998.expanduser().resolve().read_bytes()
    reference999=a.reference999.expanduser().resolve().read_bytes()
    require(sha(reference998)==gate.stage_d.PINNED_997_FW_SHA,'wrong hardware-confirmed FM-1_998')
    require(sha(reference999)==gate.REFERENCE_999_SHA,'wrong hardware-confirmed FM-1_999')
    _,refouter,_,_,refapp=final.inspect(reference999,'FM-1_999')
    offsets={'A':0x463fb,'B':0x58ffb,'C':0x6bbfb}
    known=b''.join(refapp[offsets[ch]:offsets[ch]+76800] for ch in 'ABC')
    require(sha(known)==gate.REFERENCE_BANK_SHA,'FM-1_999 bank does not match Stage D audit')
    require(refapp.count(b'BBOY RAM MUSICAL STATE 71 STAGE D')==1,'FM-1_999 RAM snapshot marker absent')
    # Never allow version values with unexpected width/character set.
    require(len(TARGET)==8 and TARGET.startswith('FM-1_') and TARGET[5:].isdecimal() and TARGET!='FM-1_999',
            'invalid or identical experimental 3-digit version')
    candidate=BUILD/f'FM1_BBoy_Beta71_StageG_{TARGET}_REVIEW_ONLY.fwsc'
    bundle=BUILD/'Beta71_StageG_Review_Bundle.zip'
    for f in [candidate,bundle,BUILD/'Beta71_StageG_Build_Report.txt',BUILD/'Beta71_StageG_Preflight.txt']:
        f.unlink(missing_ok=True)
    b699.base.SEED['materialise_beta43']=regen
    # Preserve all original Beta699->698->697->694 validation checks. Only
    # their source input is an exact, independently pinned Stage D shadow;
    # actual compiled firmware continues to contain the Stage G service.
    inherited_validator=b699.validate_linked
    def validate_stage_g_app(app:bytes,real_source:str):
        return gate.validate_compiled_with_inherited(app,real_source,inherited_validator)
    oldargv=sys.argv
    try:
        b699.validate_linked=validate_stage_g_app
        sys.argv=[str(Path(__file__)),'--stock',str(a.stock)]
        b699.main()
    finally:
        b699.validate_linked=inherited_validator
        sys.argv=oldargv
    compiled=BUILD/'FM1_BBoy_Hardware_Beta699.fwsc'
    require(compiled.is_file(),'missing compiled intermediate')
    prior=final.TARGET_ID
    try:
        final.TARGET_ID=TARGET
        firmware,info=final.package(compiled.read_bytes(),reference998)
    finally:final.TARGET_ID=prior
    _,newouter,_,_,newapp=final.inspect(firmware,TARGET)
    require(newapp.count(gate.MARKER.encode())==1,'read-only gap marker not linked')
    require(newapp.count(gate.stage_d.MARKER.encode())==1,'Stage D RAM SAVE marker not linked')
    require(all(refouter[name]['data']==newouter[name]['data'] for name in refouter if name!='flash.bin'),
       'protected outer payload changed')
    require(newouter['flash.bin']['data'][:final.fw.FLASH_START]==refouter['flash.bin']['data'][:final.fw.FLASH_START],
        'protected boot changed')
    # The format helper already authenticated and inserted the identical bank
    # from 998; check digest and materialisation after repack.
    require(info['bank_sha256']==gate.REFERENCE_BANK_SHA,'rom bank mismatches live 999')
    txt=(GENERATED/'bboy_beta43.c').read_text()
    require(txt.count(gate.GUARD)==1 and txt.count(gate.DISPATCH_NEW)==1,'source write gate changed')
    probe=(GENERATED/'bb71g_gap_read.c').read_text()
    require('ota_fread(off,buf,BB71G_READ_BYTES)' in probe,'physical read missing')
    for bad in ('fl_erase(', 'fl_write(', 'fl_prog(', 'ota_erase(', 'ota_prog(', 'flash_write(', 'flash_erase('):
        require(bad not in probe,'write/erase primitive in Stage G probe: '+bad)
    candidate.write_bytes(firmware)
    pre=subprocess.run([sys.executable,str(HW/'tools'/'preflight.py'),str(candidate)],
                       cwd=ROOT,text=True,capture_output=True)
    (BUILD/'Beta71_StageG_Preflight.txt').write_text(pre.stdout+pre.stderr)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        candidate.unlink(missing_ok=True)
        raise SystemExit('STOP: protected preflight failed; no candidate released\n'+pre.stdout+pre.stderr)
    report=[
      'FM-1 B-BOY BETA 7.1 STAGE G: PHYSICAL GAP RAW BACKUP (REVIEW ONLY)',
      'NO FLASH APPROVAL. VERSION COMPATIBILITY WITH M-UPGRADE/DEVICE UNKNOWN.',
      'Proposed ID: '+TARGET+' (three decimal digits, purposely different from 999)',
      'Reference 999 SHA256: '+gate.REFERENCE_999_SHA,
      'New firmware SHA256: '+sha(firmware),
      'Compiled intermediate SHA256: '+info['compiled_sha256'],
      'FWSC size: '+str(len(firmware)),
      'Generated source SHA256: '+sha((GENERATED/'bboy_beta43.c').read_bytes()),
      'A/B/C bank SHA256: '+info['bank_sha256'],
      'Legacy linked ROM A/B/C offsets: '+str(info['compiled_offsets']),
      'COMMAND: SysEx 7D 42 42 01 05 nonceL nonceH pageL pageH chunk',
      'READ: 512*32 bytes physical 0x93000..0x96FFF ONLY; 7-bit nibble transport.',
      'READ: only while stopped/idle and only if flash_ok; no writes or erases.',
      'PERSISTENT STORAGE: ZERO BYTES AUTHORISED; readback does NOT grant ownership.',
      'PRESERVED: OTA-only flash write gate, all outer recovery, Stage D RAM saves.',
      'STOP: no hardware flash before independent binary audit PLUS updater/device compatibility decision.',
    ]
    (BUILD/'Beta71_StageG_Build_Report.txt').write_text('\n'.join(report)+'\n')
    with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
        for p in [candidate,compiled,BUILD/'Beta71_StageG_Build_Report.txt',BUILD/'Beta71_StageG_Preflight.txt',
                  BUILD/'Beta699_Build_Report.txt',BUILD/'Beta699_Preflight.txt',GENERATED/'bboy_beta43.c',
                  GENERATED/'bb71g_gap_read.c']:
            require(p.is_file(),'missing review artifact '+str(p))
            z.write(p,p.name)
    print(pre.stdout)
    print('REVIEW-ONLY: DO NOT FLASH',candidate)
    print('UPLOAD:',bundle)

if __name__=='__main__':main()
