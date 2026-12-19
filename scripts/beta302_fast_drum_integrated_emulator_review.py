#!/usr/bin/env python3
"""B302: re-run the nine verified serial/CPU1 emulator cases on EXACT B301 app.

Rebinds all emulator ABI addresses from B301's actual native ELF symbols;
does NOT reuse stale B288/B290 entry-point PCs. Independently verifies the
two appended FM855 overlays and nine patched calls before running B286's
already-validated nine-case audio/voice/retrigger/fault harness.
NO FWSC, NO DEVICE ACCESS, NO FLASH and NO PHYSICAL DEADLINE CLAIM.
"""
from __future__ import annotations
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta289_cpu0_fm_cpu1_drum_emulator_review as b289
import beta286_fm855_diagnostic_emulator_review as harness
import beta276_fm854_drum_rebase_review as old

BUILD=ROOT/'hardware/ac791n/build'
SOURCE='B301_FAST_DRUM_FM855_OVERLAY_NATIVE_REVIEW_ONLY.zip'
SOURCE_SHA='72c4d4d6590f2c4f58af4775ddb1a368c83e7e6b4acde0fd5629ebad2b1d60c6'
ELF_SHA='361964f0e5396bf24e63feabb8336937b4a8e44478dd2ef785ddba29df537eb4'
PARENT_SHA='7b8909e9985bd5c2debe1e82caefb65a41c183267ead12e0e0d2c90f19e00ae0'
APP_SHA='1b9c1fb6d04c81c120b65b4c565903f19b7e5c555c39016c672c3f6b78846ece'
FILTER_SHA='d3dadb7cd54b8d30dcfbd176c40f12c2db691abd397f0e5d3727d23014b8ea2c'
APP=b289.APP
BASE=b289.BASE
OVERLAY=b289.OVERLAY
REPORT=b289.REPORT
APP_BYTES=185180
PARENT_BYTES=182264
OUTPUT='B302_FAST_DRUM_INTEGRATED_EMULATOR_EVIDENCE_REVIEW_ONLY.zip'
RESULTS={}

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(ok:bool,reason:str):
    if not ok:raise ValueError('STOP B302: '+reason)

def locate()->Path:
    files=[BUILD/SOURCE,Path.home()/'Downloads'/SOURCE]
    files+=sorted(BUILD.glob('B301_FAST32_OVERLAY_*/'+SOURCE))
    for p in dict.fromkeys(files):
        if (p.is_file() and not p.is_symlink() and
            0<p.stat().st_size<20_000_000 and sha(p.read_bytes())==SOURCE_SHA):
            return p
    raise ValueError('STOP B302: exact SHA-pinned B301 owner ZIP not found')

def native_fixture():
    # Strictly use the previously verified emulator ABI/harness from B289.
    # Our only change is the image and absolute symbol pointers.
    image,headers,aliases,pcs=b289.input_fixture()
    with zipfile.ZipFile(locate()) as z:
        names=z.namelist()
        need(z.testzip() is None and len(names)==len(set(names))
             and not any(n.startswith('/') or '..' in n.split('/') for n in names),
             'B301 ZIP CRC/unique/safe entries')
        receipt=json.loads(z.read('receipt.json'))
        need(receipt.get('guards_pass') is True
             and receipt.get('firmware_generated') is False
             and receipt.get('flash_approved') is False
             and receipt.get('device_access') is False
             and receipt.get('all_nine_calls_exclusively_patched') is True
             and receipt.get('auto_overlay_rebased') is True
             and receipt.get('resonant_fast_overlay_rebased') is True
             and receipt.get('original_b288_filter_header_restored') is True
             and receipt.get('native_static_free_ram')==5876
             and receipt.get('host_regressions_passed') is True,
             'owner B301 native/overlay PASS provenance')
        elf=z.read('B301_FAST32_FILTER_CALL_NATIVE_REVIEW_ONLY.elf')
        parent=z.read('B301_NATIVE_PARENT_APP_READ_ONLY.bin')
        app=z.read('B301_FAST32_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin')
        need(sha(elf)==ELF_SHA==receipt['native_elf_sha256']
             and sha(parent)==PARENT_SHA==receipt['native_parent_sha256']
             and sha(app)==APP_SHA==receipt['rebased_app_sha256']
             and len(parent)==PARENT_BYTES
             and len(app)==APP_BYTES==receipt['rebased_app_bytes'],
             'native ELF/app SHA/size drift')
        need(sha(z.read('b237_filter.h'))==FILTER_SHA
             and b'int64_t b237_run(b237_filter *s,int64_t input);'
                 in z.read('b237_filter.h'),
             'B301 external filter ABI not restored')
        sytext=z.read('symbols.txt').decode()
        sy=old.symbols(sytext)
        ext=old.elf_sections(elf)
        need(ext['.text'][0]==APP and
             {'.text','.ram_text','.data','.bss'}<=set(ext) and
             ext['.text'][1]+ext['.ram_text'][1]+ext['.data'][1]==parent,
             'B301 ELF not the packed native parent')
        need(old.sym(sy,'_bss_end')==0x01c1e90c and
             old.sym(sy,'b228_stack_top')-old.sym(sy,'b228_stack')==3072
             and old.sym(sy,'b251_batch')==old.sym(sy,'b228_stack_top'),
             'B301 worker stack/ABI memory changed')
        hooks=receipt['original_nine_hooks']
        need(len(hooks)==9 and len({h['address'] for h in hooks})==9,
             'missing or ambiguous nine FM855 calls')
        allowed={int(h['address'],16)-APP+i for h in hooks for i in range(4)}
        need(all(i in allowed or a==b for i,(a,b) in enumerate(zip(parent,app))),
             'non-overlay native byte changed')
        for h in hooks:
            a=int(h['address'],16);offset=a-APP
            need(parent[offset:offset+4].hex()==h['before']
                 and app[offset:offset+4]==old.op_call(a,int(h['destination'],16))
                 and app[offset:offset+4].hex()==h['after'],
                 'actual patched hook mismatches B301 receipt '+hex(a))
        ac=old.elf_sections(z.read('B301_AUTO_REBASED_REVIEW_ONLY.elf'))['.text']
        fc=old.elf_sections(z.read('B301_FAST_FILTER_REBASED_REVIEW_ONLY.elf'))['.text']
        need(len(ac[1])==receipt['auto_overlay_bytes']==2688
             and len(fc[1])==receipt['fast_overlay_bytes']==228
             and ac[0]==APP+len(parent)
             and fc[0]==APP+len(parent)+len(ac[1])
             and app[len(parent):]==ac[1]+fc[1],
             'exact native overlay bytes/placement')
        need(app.count(b'FM-1_994')==2
             and b'FM-1_857' not in app,
             'emulator should have two original review identity markers')
        dis=z.read('text_disassembly.txt').decode()
        calls=[int(a,16) for a in re.findall(
             r'^\s*([0-9a-f]+):[^\n]*\bcall\b[^\n]*<normal_loop\s*:',dis,re.M)]
        need(len(calls)==1,'exact one original boot normal_loop CALL')
        boot=calls[0]
        normal=old.sym(sy,'normal_loop')
        need(app[boot-APP:boot-APP+4]==old.op_call(boot,normal),
             'original emulator boot hook not unmodified call to normal_loop')
        need(boot not in {int(h['address'],16) for h in hooks},
             'emulator boot hook overlaps native production overlay')
        for name in b289.ALIASES:
            aliases[name]=old.sym(sy,name)
        for name in b289.TRACE:
            pcs[name]=old.sym(sy,name)
        pcs['b283_note_digest']=old.sym(sy,'b283_note_digest')
        pcs['normal_loop']=normal
        aliases['b253_report']=REPORT
        need(REPORT>=old.sym(sy,'_bss_end')
             and REPORT+128<=b289.RAM_LIMIT-b289.RESERVE,
             'test-only report SRAM trespasses protected reserve')
        # Reuse original exact verified header protocols, which were
        # not touched by B300 or B301; include external filter header
        # for future emulator extensions, but harness compiles only its
        # own three original ABI headers.
        need(headers['b250_render.h']==z.read('b250_render.h'),
             'native dispatch ABI differs from accepted B288')
    image[APP-BASE:APP-BASE+len(app)]=app
    need(image[APP-BASE:APP-BASE+len(app)]==app,
         'actual B301 image copy into emulator')
    RESULTS.update(boot_hook=hex(boot),normal_loop=hex(normal),
                   native_parent_bytes=len(parent),
                   integrated_app_sha256=APP_SHA,
                   exact_nine_overlay_hooks_verified=True,
                   original_B288_filter_restored=True)
    return image,headers,aliases,pcs

def main():
    # B286 harness is a separate simulator: no changes to the actual
    # target firmware ELF and no runtime monkeypatch to audio DSP.
    _,_,_,pcs=native_fixture()
    boot=int(RESULTS['boot_hook'],16)
    harness.input_fixture=native_fixture
    harness.HOOK=boot
    harness.B285_APP_SHA=APP_SHA
    harness.OUTNAME=OUTPUT
    harness.PASS_STATUS=(
      'PASS B302 9/9 FAST DRUM INTEGRATED SERIAL/CPU1 '
      'AUDIO/STATE/RETRIGGER/FAULT EMULATOR - REVIEW ONLY')
    harness.REPORT_INPUTS={
      'b301_owner_zip_sha256':SOURCE_SHA,
      'b301_native_elf_sha256':ELF_SHA,
      'b301_integrated_app_sha256':APP_SHA,
      'b301_app_bytes':APP_BYTES,
      'b301_parent_sha256':PARENT_SHA,
      'b301_actual_normal_loop_boot_hook':RESULTS['boot_hook'],
      'b301_restored_external_filter_header_sha256':FILTER_SHA,
      'b301_nine_call_sites_verified':True,
      'b301_auto_core_overlay_bytes':2688,
      'b301_resonant_filter_overlay_bytes':228,
      'static_ram_free':5876,
      'worker_design':'CPU0 six FM/Bass voices, CPU1 sixteen sample drums',
      'physical_audio_deadlines_proven':False,
      'actual_firmware_SAVE_idle_wake_tested':False,
      'no_firmware_generated':True,
      'flash_approved':False,'device_access':False,
    }
    return harness.run()

if __name__=='__main__':
    raise SystemExit(main())
