#!/usr/bin/env python3
"""B285 native FM855-behaviour overlay rebase on audited B284 diagnostic ELF.

REVIEW ONLY: no .fwsc, no device access, no flash approval. Replays B276
native overlay compilation with new hook addresses, and substitutes the B284
R1 footer source. This is not a physical-timing or pad-trigger fix.
"""
from __future__ import annotations
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta276_fm854_drum_rebase_review as d

B284_NAME='B284_CPU1_RETIREMENT_NATIVE_BASE_REVIEW_ONLY.zip'
B284_SHA='d9c969f871c5f5961bd5d608a5eced28c8b9e41b03bca3db0ee0ba774a0ba858'
B284_ELF_SHA='e4fa405da38b7e8447115885cdd97fccc9526c3902c9026ab0a91129b82a3b40'
B284_POLICY_SHA='2bd26c9662b4a4408ba7750163e466e12ea83b3ea3c549838944f32d5293e67a'
FM854_SHA='6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf'
RECEIPT_NAME='B285_FM855_RETIREMENT_OVERLAY_NATIVE_REVIEW_ONLY.zip'

# Precisely re-established from the B284 actual linked disassembly; old B276
# addresses are INVALID after the native diagnostic was added.
AUTO_HOOKS=(
    (0x0201cf22,'show_normal','b265_prepare'),
    (0x0201b162,'bb_audio_service','b265_poll'),
    (0x0201f1aa,'b251_quiet','b265_flash_quiet'),
    (0x02000ce4,'b251_quiet','b265_audio_quiet'),
    (0x0200b8d4,'bb903_text','b265_footer'),
    (0x0200b8ea,'bb903_text','b265_footer'),
    (0x0200b900,'bb903_text','b265_footer'),
    (0x0200b914,'bb903_text','b265_footer'),
)
FILTER_HOOK=(0x02001988,'b237_run','b271_filter')
ORIGINAL_B276_HOOKS=d.AUTO_HOOKS
ORIGINAL_B276_FILTER=d.FILTER_HOOK
HOST_ASSETS=d.ASSETS
BUILD=d.BUILD

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def need(cond, message:str):
    if not cond:
        raise ValueError('STOP B285: '+message)

def locate(name:str, expected:str)->Path:
    """Find an exact pinned review artifact; never accept mismatched contents."""
    locations=[HOST_ASSETS, BUILD, ROOT/'hardware/ac791n/build', Path.home()/'Downloads']
    matches=[]
    for directory in dict.fromkeys(locations):
        if not directory.exists():continue
        direct=directory/name
        if direct.is_file() and not direct.is_symlink():
            matches.append(direct)
        # Previously generated native reviews live inside B275_DRUM_NATIVE_*.
        if directory==BUILD:
            matches.extend(p for p in directory.glob('B275_DRUM_NATIVE_*/'+name) if p.is_file() and not p.is_symlink())
            matches.extend(p for p in directory.glob('B284_*/'+name) if p.is_file() and not p.is_symlink())
    for p in dict.fromkeys(matches):
        if sha(p.read_bytes())==expected:
            return p
    raise ValueError('STOP B285: pinned prerequisite missing or wrong SHA: '+name+
                     '; candidates found='+str(len(matches)))

class OverlaySourceZip:
    """Read-only view: replace only prior B265 source with B284 R1 diagnostics."""
    def __init__(self,z:zipfile.ZipFile,override:bytes):
        self.z=z
        self.override=override
    def read(self,name,*args):
        if name=='b265_live.c':return self.override
        return self.z.read(name,*args)
    def close(self):return self.z.close()

def input_overrides():
    # Check all source artifacts and historical rolled-back image before compiling.
    b284=locate(B284_NAME,B284_SHA)
    b265=locate('B265_FM850_AUTO_CORE_NATIVE_REVIEW_ONLY.zip',
                d.SHA['B265_FM850_AUTO_CORE_NATIVE_REVIEW_ONLY.zip'])
    b271=locate('B271_FM851_RESONANT_FAST_NATIVE_REVIEW_ONLY.zip',
                d.SHA['B271_FM851_RESONANT_FAST_NATIVE_REVIEW_ONLY.zip'])
    locate('FM854_Beta272_RESONANT_FAST.fwsc',FM854_SHA)
    a=zipfile.ZipFile(b284);b=zipfile.ZipFile(b265);c=zipfile.ZipFile(b271)
    for name,z in [(B284_NAME,a),('B265',b),('B271',c)]:
        need(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),
             'ZIP CRC/duplicate members '+name)
        receipt=json.loads(z.read('receipt.json'))
        need(receipt.get('guards_pass') is True and receipt.get('flash_approved') is False,
             'not an accepted review source '+name)
    first=json.loads(a.read('receipt.json'))
    need(first.get('fm855_rebase_complete') is False and first.get('firmware_generated') is False,
         'B284 base-only provenance')
    need(sha(a.read('B275_FULL_NATIVE_REVIEW_ONLY.elf'))==B284_ELF_SHA,'B284 ELF SHA')
    auto=a.read('b265_live_b283.c')
    need(sha(auto)==B284_POLICY_SHA,'B284 diagnostic footer SHA')
    need(b'WORK/FLASH' in auto and b'WORK/JOB' in auto,'diagnostic labels not present')
    # The same B284 ELF must contain both B275 drum worker and B283 linker.
    symbols=a.read('symbols.txt').decode()
    need('b275_worker' in symbols and 'b283_note_digest' in symbols,
         'missing diagnostic/worker symbol')
    for address,source,_ in (*AUTO_HOOKS,FILTER_HOOK):
        dis=a.read('text_disassembly.txt').decode()
        match = __import__('re').search(
            r'^\s*'+format(address,'x')+r':[^\n]*\bcall\b[^\n]*<'+source+r'\s*:',dis,__import__('re').M)
        need(match is not None, 'B284 displaced hook '+hex(address)+' target '+source)
    return {'B275':a,'B265':OverlaySourceZip(b,auto),'B271':c}

def stage_review(out:Path,report:dict)->int:
    report.update(
        stage='B285_FM855_DIAGNOSTIC_OVERLAY_NATIVE_REVIEW_ONLY',
        b284_input_sha256=B284_SHA,
        b284_elf_sha256=B284_ELF_SHA,
        b284_r1_policy_sha256=B284_POLICY_SHA,
        exact_fm854_rollback_sha256=FM854_SHA,
        old_b276_hook_addresses_rejected=True,
        adjusted_b284_hook_addresses=[hex(x[0]) for x in (*AUTO_HOOKS,FILTER_HOOK)],
        firmware_generated=False,
        physical_flash_approved=False,
        flash_approved=False,
        device_access=False,
        hardware_timing_proven=False,
        fm855_sound_restore_verified=False)
    if report.get('guards_pass'):
        report['status']='PASS B285 FM855-BEHAVIOUR DIAGNOSTIC OVERLAYS - REVIEW ONLY, DO NOT FLASH'
    else:
        report['status']='STOP B285: '+report.get('status','unknown native error')
    (out/'receipt.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    dest=out/RECEIPT_NAME
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for file in sorted(out.iterdir()):
            if file.is_file() and file!=dest and file.suffix in (
                '.c','.h','.o','.elf','.ld','.json','.txt','.log','.bin','.py'):
                z.write(file,file.name)
    with zipfile.ZipFile(dest) as z:
        need(z.testzip() is None,'written review ZIP CRC')
    print(report['status'])
    print('UPLOAD:',dest)
    print('REVIEW ONLY / NO FWSC / NO FLASH')
    return 0 if report.get('guards_pass') else 1

def main():
    # Native toolchain, helpers and all B276 code provenance stay unchanged;
    # only pinned B284 parent, new call addresses and overlay source differ.
    d.load_inputs=input_overrides
    d.SHA['B275_FULL_NATIVE_REVIEW_ONLY.elf']=B284_ELF_SHA
    d.AUTO_HOOKS=AUTO_HOOKS
    d.FILTER_HOOK=FILTER_HOOK
    d.stage_zip=stage_review
    return d.main()

if __name__=='__main__':
    raise SystemExit(main())
