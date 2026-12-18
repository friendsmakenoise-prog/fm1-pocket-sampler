#!/usr/bin/env python3
"""B289: exact B288 CPU0-FM / CPU1-DRUM native-image emulator gate.

This is the actual B288 native ELF application, not an FM855 FWSC package.
Reuses the pinned B286 R2 nine-case 2-core simulator harness and fault
injection. No physical interface, FWSC, firmware image or flash writes.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta286_fm855_diagnostic_emulator_review as harness
from beta278_fm855_core_drum_emulator import ALIASES, TRACE, sy, sections, call

BUILD=ROOT/'hardware/ac791n/build'
NATIVE_NAME='B288_CPU0_FM_CPU1_DRUM_ONLY_NATIVE_REVIEW_ONLY.zip'
NATIVE_ZIP_SHA='2f2faeb2c1175edefdc70e8bb37165752dc407f936a00a5ea4aa69b67b2c2c37'
NATIVE_ELF_SHA='c7098ca626d109dcb8fd14271f585cd5d6198f60b085a0a45a340e717f21acd5'
NATIVE_APP_SHA='88d4d9ed0a3f4cb9bf7aca778459f4dfde3e36aa115e3c2fbca990388b39ed0e'
B288_HEADER_SHA='303834b4f34c6d42c81f5767c5e16023371ae0065251e7ed4790cdf4ff664bf7'
B288_ENTRY_SHA='264565419d93e6606a448283f62ad2c6d0273dc342d4a854c4d346b644a9182f'
APP=0x02000120
BASE=0x02000000
OVERLAY=0x02040000
BOOT_HOOK=0x0201cefe
REPORT=0x01c1f2a0
RAM_LIMIT=0x01c20000
RESERVE=3072
OUTNAME='B289_CPU0_FM_CPU1_DRUM_EMULATOR_EVIDENCE_REVIEW_ONLY.zip'

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def need(ok,message):
    if not ok:
        raise ValueError('STOP B289: '+message)

def locate():
    paths=[BUILD/NATIVE_NAME,Path.home()/'Downloads'/NATIVE_NAME]
    paths+=sorted(BUILD.glob('B288_DRUM_ONLY_NATIVE_*/'+NATIVE_NAME))
    found=[p for p in dict.fromkeys(paths)
           if p.is_file() and not p.is_symlink()
           and p.stat().st_size<20_000_000 and sha(p.read_bytes())==NATIVE_ZIP_SHA]
    need(len(found)>0,'exact B288 R1 native review ZIP not found; do not substitute')
    return found[0]

def input_fixture():
    path=locate()
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        need(z.testzip() is None and len(names)==len(set(names)),
             'B288 ZIP CRC/unique members')
        receipt=json.loads(z.read('receipt.json'))
        need(receipt.get('guards_pass') is True
            and receipt.get('firmware_generated') is False
            and receipt.get('flash_approved') is False
            and receipt.get('hardware_timing_proven') is False
            and receipt.get('architecture')==
              'CPU0 six FM voices + Bass, CPU1 16 drums only',
             'B288 review-only source provenance or architecture')
        need(receipt.get('native_static_free_ram')==5876
             and receipt.get('native_worker_stack_bytes')==3072
             and receipt.get('native_batch_address')=='0x1c1e7c0'
             and receipt.get('host_drum_equivalence_pass') is True
             and receipt.get('host_handoff_regression_pass') is True,
             'native memory and host review evidence')
        elf=z.read('B288_DRUM_ONLY_FULL_NATIVE_REVIEW_ONLY.elf')
        need(sha(elf)==NATIVE_ELF_SHA==
             receipt.get('native_full_link_elf_sha256'),'pinned B288 ELF mismatch')
        sym=z.read('symbols.txt').decode()
        hdr=z.read('b250_render.h')
        entry=z.read('b251_entry.S')
        need(sha(hdr)==B288_HEADER_SHA and sha(entry)==B288_ENTRY_SHA,
             'B288 drum-only worker header/assembler mismatch')
        need(b'sizeof(b250_batch)==256' in hdr and
             b'for(unsigned i=1u;i<7u;i++)b250_voice' in hdr,
             'CPU0 seven-voice render + 256-byte worker not present')
        need(b'b251_batch:\n    .space 256' in entry,
             'native assembler did not shrink worker storage')
        need(sy(sym,'_bss_end')==0x01c1e90c and
             RAM_LIMIT-sy(sym,'_bss_end')==5876,
             'unexpected B288 memory layout')
        need(sy(sym,'b228_stack_top')-sy(sym,'b228_stack')==3072 and
             sy(sym,'b251_batch')==sy(sym,'b228_stack_top'),
             'worker stack/batch adjacency')
        secs=sections(elf)
        for key in ('.text','.ram_text','.data'):
            need(key in secs and len(secs[key])>0,'missing linked '+key)
        need(len(secs['.text'])==170996,
             'linked B288 .text size drift')
        need(sy(sym,'_rt_load')==APP+len(secs['.text'])
             and sy(sym,'_data_load')==sy(sym,'_rt_load')+len(secs['.ram_text']),
             'native XIP/RAM .text load-order mismatch')
        app=secs['.text']+secs['.ram_text']+secs['.data']
        need(len(app)==182232 and sha(app)==NATIVE_APP_SHA,
             'reconstructed B288 parent application identity')
        need(app.count(b'FM-1_994')==2 and
             len(app)<OVERLAY-APP,
             'native identity/program region')
        pcs={name:sy(sym,name) for name in TRACE}
        pcs['b283_note_digest']=sy(sym,'b283_note_digest')
        pcs['normal_loop']=sy(sym,'normal_loop')
        need(pcs['b251_compute']==0x0201e582 and
             pcs['b275_worker']==0x02000772 and
             pcs['normal_loop']==0x02017562,
             'real B288 worker entry points changed')
        need(app[BOOT_HOOK-APP:BOOT_HOOK-APP+4]==
             call(BOOT_HOOK,pcs['normal_loop']),
             'B288 original boot call is not the pinned normal_loop hook')
        symbols={name:sy(sym,name) for name in ALIASES}
        symbols['b253_report']=REPORT
        need(REPORT>=sy(sym,'_bss_end') and
             REPORT+128<=RAM_LIMIT-RESERVE,
             'test-only emulator reporting area would invade reserved RAM')
        headers={name:z.read(name) for name in (
             'b250_render.h','b247_protocol.h','bboy_msfa_core.h')}
    image=bytearray(b'\xff'*(OVERLAY-BASE))
    image[APP-BASE:APP-BASE+len(app)]=app
    return image,headers,symbols,pcs

def main():
    # Reuse B286's tested nine-case harness without disguising the new parent
    # as its B285/old-FM855 input. Patch stage parameters before invoking it.
    harness.input_fixture=input_fixture
    harness.HOOK=BOOT_HOOK
    harness.B285_APP_SHA=NATIVE_APP_SHA
    harness.OUTNAME=OUTNAME
    harness.PASS_STATUS=(
        'PASS B289 9/9 CPU0 FM / CPU1 DRUM NATIVE EMULATOR '
        'AUDIO/STATE/RETRIGGER/DIGEST - REVIEW ONLY')
    harness.REPORT_INPUTS={
        'native_source':'B288 R1 native CPU0 FM/Bass + CPU1 16 drums',
        'b288_native_zip_sha256':NATIVE_ZIP_SHA,
        'b288_native_elf_sha256':NATIVE_ELF_SHA,
        'b288_parent_app_sha256':NATIVE_APP_SHA,
        'b288_static_free_ram_bytes':5876,
        'b288_boot_hook':hex(BOOT_HOOK),
        'b288_worker_batch_bytes':256,
        'fm855_auto_overlay_rebased':False,
        'fm855_filter_overlay_rebased':False,
        'hardware_idle_save_reset_fixed':False,
        'device_access':False,
        'firmware_generated':False,
        'flash_approved':False,
    }
    return harness.run()

if __name__=='__main__':
    raise SystemExit(main())
