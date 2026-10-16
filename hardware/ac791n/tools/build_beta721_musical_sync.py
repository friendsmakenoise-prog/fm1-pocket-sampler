#!/usr/bin/env python3
"""REVIEW ONLY: Beta7.2.1 complete musical-state RAM sync over inherited Stage G.

Uses the exact audited Stage D source lineage, preserved FM-1_998 samples,
and the exact hardware-tested FM-1_999 as independent protected baseline.
FM-1_752 is an experimental identity: compile and independently audit first.
No installation approval is implied by any successful build or preflight.
"""
from __future__ import annotations
import argparse,hashlib,shutil,subprocess,sys,zipfile
from pathlib import Path
import build_beta699 as b699
import beta71_stage_d_finalize as final
import beta71_stage_g_controls as gate
import beta72_sync_controls as sync

ROOT=Path(__file__).resolve().parents[3]
HW=ROOT/'hardware'/'ac791n'
BUILD=HW/'build';PROJECT=HW/'project';GENERATED=b699.base.GEN
ORIGINAL_MATERIALISE=b699.base.SEED['materialise_beta43']
TARGET='FM-1_752'

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def require(ok,msg):
    if not ok:raise SystemExit('STOP: '+msg)

def regen():
    hashes=ORIGINAL_MATERIALISE()
    p=GENERATED/'bboy_beta43.c'
    s=p.read_text()
    require(sha(s.encode())==gate.stage_d.PINNED_SOURCE_SHA,
      'generated 994 source does not match original Stage B fingerprint')
    protected_files={
      'bb71_stage_d.c':'cb10043e5bf3fbd795cf6c233406d5557689fb262c16a7c5f13ca959726bc455',
      'bb71_project_format.h':'f1a7de4e4b548dfb11fa0c4695854251af461bcffea4efd9decf0f6cc20c9cff',
      'bb72_project_sync.c':'7578acc2a45f5d362b74bba528e5bd19057b52f221c86d46343186dfb499edd3',
      'bb721_arp_bridge.c':'097f80ba3c9b99c113f9d0065eda43285d2b103f74351ed0a30ff0fb1e0e6166',
      'bb71_project_format.c':'aa4f9cbbb40733c4958f423bed2e85948b7cb78108357f6ff5e25435ac5c0162',

    }
    for name,expected in protected_files.items():
        require(sha((PROJECT/name).read_bytes())==expected,
                'pinned musical-state source changed: '+name)
    patched=sync.patch(s)
    # Add bridge ONLY at late include after all synth and bass ARP arrays exist.
    anchor='#include "bb72_project_sync.c"\n'
    replacement='#include "bb721_arp_bridge.c"\n'+anchor
    require(patched.count(anchor)==1,'late ARP bridge anchor missing')
    patched=patched.replace(anchor,replacement,1)
    p.write_text(patched)
    for name in ['bb71_project_format.c','bb71_project_format.h','bb71_stage_d.c','bb71g_gap_read.c','bb72_project_sync.c','bb721_arp_bridge.c']:
        shutil.copyfile(PROJECT/name,GENERATED/name)
    # Stage D's already-audited BBP1 parser supports 8192 bytes. The Beta 7.2
    # transport intentionally imposes the stricter 7616-byte Stage I slot cap.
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
    candidate=BUILD/f'FM1_BBoy_Beta721_MusicalSync_{TARGET}_REVIEW_ONLY.fwsc'
    bundle=BUILD/'Beta721_MusicalSync_Review_Bundle.zip'
    for f in [candidate,bundle,BUILD/'Beta721_MusicalSync_Build_Report.txt',BUILD/'Beta721_MusicalSync_Preflight.txt']:
        f.unlink(missing_ok=True)
    b699.base.SEED['materialise_beta43']=regen
    # Pin reverse-shadows, but NEVER compile the shadow. Actual candidate
    # includes both G read-only probe and Beta72 transfer service.
    inherited_validator=b699.validate_linked
    def validate_stage_g_app(app:bytes,real_source:str):
        # Strip only the new include before checking the EXACT legacy 7.2 source.
        anchor='#include "bb721_arp_bridge.c"\n'
        require(real_source.count(anchor)==1,'7.2.1 bridge link missing')
        parent=sync.shadow_for_inherited(real_source.replace(anchor,'',1))
        return gate.validate_compiled_with_inherited(app,parent,inherited_validator)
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
    require(newapp.count(sync.MARKER.encode())==1,'USB project sync marker not linked')
    require(newapp.count(b'BBOY COMPLETE MUSICAL ARP 721')==1,'ARP bridge missing in linked app')
    require(newapp.count(gate.stage_d.MARKER.encode())==1,'Stage D RAM SAVE marker not linked')
    require(len(newapp)<=final.fw.APP_SLOT,'linked app over slot')
    require(all(refouter[name]['data']==newouter[name]['data'] for name in refouter if name!='flash.bin'),
       'protected outer payload changed')
    require(newouter['flash.bin']['data'][:final.fw.FLASH_START]==refouter['flash.bin']['data'][:final.fw.FLASH_START],
        'protected boot changed')
    # The format helper already authenticated and inserted the identical bank
    # from 998; check digest and materialisation after repack.
    require(info['bank_sha256']==gate.REFERENCE_BANK_SHA,'rom bank mismatches live 999')
    hdr=(GENERATED/'bb71_project_format.h').read_text()
    require('#define BB71_MAX_RECORD_BYTES 8192u' in hdr,'BBP1 record cap not raised')
    txt=(GENERATED/'bboy_beta43.c').read_text()
    require(txt.count(gate.GUARD)==1 and txt.count(sync.NEW)==1,'source write gate changed')
    require(txt.count('#include "bb721_arp_bridge.c"')==1,'late musical bridge missing')
    probe=(GENERATED/'bb71g_gap_read.c').read_text()
    require('ota_fread(off,buf,BB71G_READ_BYTES)' in probe,'physical read missing')
    for name in ('bb71g_gap_read.c','bb72_project_sync.c','bb721_arp_bridge.c'):
        probe=(GENERATED/name).read_text()
        for bad in ('fl_erase(', 'fl_write(', 'fl_prog(', 'ota_erase(', 'ota_prog(', 'flash_write(', 'flash_erase('):
            require(bad not in probe,'write/erase primitive in USB service: '+bad)
    candidate.write_bytes(firmware)
    pre=subprocess.run([sys.executable,str(HW/'tools'/'preflight.py'),str(candidate)],
                       cwd=ROOT,text=True,capture_output=True)
    (BUILD/'Beta721_MusicalSync_Preflight.txt').write_text(pre.stdout+pre.stderr)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        candidate.unlink(missing_ok=True)
        raise SystemExit('STOP: protected preflight failed; no candidate released\n'+pre.stdout+pre.stderr)
    report=[
      'FM-1 B-BOY BETA 7.2.1: MUSICAL ARP PROJECT SYNC (REVIEW ONLY)',
      'NO FLASH APPROVAL. UNIT VERSION 751 PROVEN; 752 NOT YET REVIEWED.',
      'Proposed ID: '+TARGET+' (three decimal digits, purposely different from 999)',
      'Reference 999 SHA256: '+gate.REFERENCE_999_SHA,
      'New firmware SHA256: '+sha(firmware),
      'Compiled intermediate SHA256: '+info['compiled_sha256'],
      'FWSC size: '+str(len(firmware)),
      'Generated source SHA256: '+sha((GENERATED/'bboy_beta43.c').read_bytes()),
      'A/B/C bank SHA256: '+info['bank_sha256'],
      'Legacy linked ROM A/B/C offsets: '+str(info['compiled_offsets']),
      'USB RAM project sync: 0x10 INFO, 0x11 READ, 0x12 BEGIN, 0x13 WRITE, 0x14 COMMIT, 0x15 ABORT.',
      'Max record 7616 bytes, 32-byte SysEx chunk framing, sequenced ACK and CRC32.',
      'ARP extra TLV section: v1 packed synth/bass events, FM MIDI pitch, chord intervals.',
      'Upload COMMIT validates 7 legacy or 8 new sections, including printed synth/bass ARP and chord data.',
      'PERSISTENT STORAGE: ZERO BYTES AUTHORISED; readback does NOT grant ownership.',
      'PRESERVED: OTA-only flash write gate, all outer recovery, Stage D RAM saves.',
      'STOP: independent compiled FWSC audit and RAM/CPU gate required before installation.',
    ]
    (BUILD/'Beta721_MusicalSync_Build_Report.txt').write_text('\n'.join(report)+'\n')
    with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
        for p in [candidate,compiled,BUILD/'Beta721_MusicalSync_Build_Report.txt',BUILD/'Beta721_MusicalSync_Preflight.txt',
                  BUILD/'Beta699_Build_Report.txt',BUILD/'Beta699_Preflight.txt',GENERATED/'bboy_beta43.c',
                  GENERATED/'bb71g_gap_read.c',GENERATED/'bb72_project_sync.c',GENERATED/'bb71_project_format.h',GENERATED/'bb721_arp_bridge.c',GENERATED/'bb71_stage_d.c']:
            require(p.is_file(),'missing review artifact '+str(p))
            z.write(p,p.name)
    print(pre.stdout)
    print('REVIEW-ONLY: DO NOT FLASH',candidate)
    print('UPLOAD:',bundle)

if __name__=='__main__':main()
