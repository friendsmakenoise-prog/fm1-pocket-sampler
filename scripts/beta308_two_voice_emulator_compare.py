#!/usr/bin/env python3
"""B308: matched B301 (one pre-join voice) and B307 (two) dual-core emulator.

Runs the already-reviewed B286 nine-case actual-JieLi-application harness
twice, using the exact native B301 and B307 binaries, comparing output/state
hashes across the two scheduling arrangements. This checks functional parity,
not CPU timing: simulator instruction counts are not a calibrated 1 ms deadline.
Review only; generates no FWSC and accesses no physical device.
"""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta302_fast_drum_integrated_emulator_review as reference
import beta286_fm855_diagnostic_emulator_review as harness
import beta289_cpu0_fm_cpu1_drum_emulator_review as layout
import beta276_fm854_drum_rebase_review as native
import beta306_cpu_overlap_source_matrix_review as overlap

BUILD=ROOT/'hardware/ac791n/build'
NAME='B307_CPU0_TWO_VOICE_OVERLAP_NATIVE_REVIEW_ONLY.zip'
ZIP_SHA='70f41acfecb05fc0853e1344d8231a93357387614e5a2654ff1bb11b192ddb98'
ELF_SHA='17e15ece9f520e66401e982f777c75e83166aa26d97873d7e82795fddb485674'
PARENT_SHA='6a765af8ba45152a8b18a8d60045416c19248cf96553b21d1f51747568e341a7'
APP_SHA='9f594820d20b55f41238823ab8d198a0b439e966199cfe4a4e6a2e47318b5dc2'
HEADER_SHA='fe407bb019b196659e04a11abb43c119a8d770c8f1649e97724cffe5af6718e4'
FIXTURE_SHA='9196108d5c89ba0e2f729cc91dc8e9f16a0204d7a68fa24d570775ab8017bf95'
B300_MAIN_SHA='87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98'
APP_BYTES=185164
PARENT_BYTES=182248
OUTPUT='B308_B301_VS_B307_TWO_CORE_EMULATOR_REVIEW_ONLY.zip'
OUT_BASE='B308_B301_REFERENCE_NINE_CASE_EMULATOR_REVIEW_ONLY.zip'
OUT_NEW='B308_B307_TWO_VOICE_NINE_CASE_EMULATOR_REVIEW_ONLY.zip'
HASH_FIELDS=('audio_hash','voice_hash','drum_voice_hash','drum_gain_hash','nonzero')
SOURCE_PATH=None
RESULTS={}

def sha(raw:bytes)->str:
    return hashlib.sha256(raw).hexdigest()

def need(ok:bool,why:str)->None:
    if not ok:raise ValueError('STOP B308: '+why)

def locate()->Path:
    paths=([SOURCE_PATH] if SOURCE_PATH else
           [BUILD/NAME,Path.home()/'Downloads'/NAME]+
           sorted(BUILD.glob('B307_TWO_VOICE_NATIVE_*/'+NAME)))
    for p in dict.fromkeys(paths):
        if (p and p.is_file() and not p.is_symlink()
                and 0 < p.stat().st_size < 20_000_000
                and sha(p.read_bytes()) == ZIP_SHA):
            return p
    raise ValueError('STOP B308: exact SHA-pinned B307 ZIP unavailable')

def validated_new():
    """Independently inspect the real B307 ELF, overlays and safety gates."""
    path=locate()
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        need(z.testzip() is None and len(names)==len(set(names)) and
             not any(n.startswith('/') or '..' in n.split('/') for n in names),
             'B307 archive CRC/duplicate/path')
        r=json.loads(z.read('receipt.json'))
        need(r.get('guards_pass') is True and r.get('native_compiled') is True
             and r.get('host_regressions_passed') is True
             and r.get('all_nine_calls_exclusively_patched') is True
             and r.get('auto_overlay_rebased') is True
             and r.get('resonant_fast_overlay_rebased') is True
             and r.get('native_static_free_ram')==5876
             and r.get('cpu0_voices_before_join')==2
             and r.get('cpu0_voices_after_join')==5
             and r.get('cpu1_drums_unchanged')==16
             and r.get('original_24k_worker_guard_unchanged') is True
             and r.get('original_120k_half_guard_unchanged') is True
             and r.get('firmware_generated') is False
             and r.get('flash_approved') is False
             and r.get('device_access') is False,
             'B307 acceptance/safety guards')
        elf=z.read('B301_FAST32_FILTER_CALL_NATIVE_REVIEW_ONLY.elf')
        parent=z.read('B307_TWO_VOICE_NATIVE_PARENT_APP_REVIEW_ONLY.bin')
        app=z.read('B307_TWO_VOICE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin')
        header=z.read('b250_render.h')
        need(sha(elf)==ELF_SHA==r.get('native_elf_sha256') and
             sha(parent)==PARENT_SHA==r.get('native_parent_sha256') and
             sha(app)==APP_SHA==r.get('rebased_app_sha256') and
             len(parent)==PARENT_BYTES==r.get('native_parent_bytes') and
             len(app)==APP_BYTES==r.get('rebased_app_bytes'),
             'linked native ELF/parent/app hash or size')
        need(sha(header)==HEADER_SHA==r.get('two_voice_render_header_sha256') and
             sha(z.read('b288_protocol_host.c'))==FIXTURE_SHA==
             r.get('two_voice_host_fixture_sha256') and
             sha(z.read('main_b300.c'))==B300_MAIN_SHA,
             'two-voice fixture and original fast-drum source')
        need(header.count(b'for(unsigned i=0u;i<2u;i++)')==1 and
             header.count(b'for(unsigned i=2u;i<7u;i++)')==1 and
             z.read('b288_protocol_host.c').count(b'assert(rendered==2u);')==2,
             'two-voice source selection')
        need(sha(z.read('b237_filter.h'))==reference.FILTER_SHA,
             'original B288 external filter ABI')
        sy=native.symbols(z.read('symbols.txt').decode())
        sections=native.elf_sections(elf)
        need({'.text','.ram_text','.data','.bss'}<=set(sections) and
             sections['.text'][0]==layout.APP and
             sections['.text'][1]+sections['.ram_text'][1]+
             sections['.data'][1]==parent,
             'ELF load/parent equality')
        need(native.sym(sy,'_bss_end')==0x01c1e90c and
             native.sym(sy,'b228_stack_top')-native.sym(sy,'b228_stack')==3072
             and native.sym(sy,'b251_batch')==native.sym(sy,'b228_stack_top'),
             'static RAM and CPU1 batch/stack boundaries')
        hooks=r['original_nine_hooks']
        need(len(hooks)==9 and len({h['address'] for h in hooks})==9,
             'missing or duplicated native call hooks')
        allowed={int(h['address'],16)-layout.APP+i for h in hooks for i in range(4)}
        need(all(i in allowed or a==b
                 for i,(a,b) in enumerate(zip(parent,app))),
             'parent modified outside nine native hooks')
        for h in hooks:
            pc=int(h['address'],16);at=pc-layout.APP
            need(parent[at:at+4].hex()==h['before'] and
                 app[at:at+4]==native.op_call(pc,int(h['destination'],16))
                 and app[at:at+4].hex()==h['after'],
                 'encoded call mismatch at '+h['address'])
        auto=native.elf_sections(
            z.read('B301_AUTO_REBASED_REVIEW_ONLY.elf'))['.text']
        filt=native.elf_sections(
            z.read('B301_FAST_FILTER_REBASED_REVIEW_ONLY.elf'))['.text']
        need(auto[0]==layout.APP+len(parent) and
             filt[0]==auto[0]+len(auto[1]) and
             len(auto[1])==r['auto_overlay_bytes']==2688 and
             len(filt[1])==r['fast_overlay_bytes']==228 and
             app[len(parent):]==auto[1]+filt[1],
             'native automatic-core/filter overlay placement')
        dis=z.read('text_disassembly.txt').decode()
        calls=[int(x,16) for x in re.findall(
            r'^\s*([0-9a-f]+):[^\n]*\bcall\b[^\n]*<normal_loop\s*:',dis,re.M)]
        need(len(calls)==1,'unique native boot call')
        boot=calls[0]
        normal=native.sym(sy,'normal_loop')
        need(boot==0x0201cf12 and normal==0x02017576 and
             app[boot-layout.APP:boot-layout.APP+4]==native.op_call(boot,normal)
             and boot not in {int(h['address'],16) for h in hooks},
             'test-only boot injection address/shape')
        need(app.count(b'FM-1_994')==2 and b'FM-1_857' not in app,
             'non-flash review-only firmware markers')
        headers={name:z.read(name) for name in
                 ('b250_render.h','b247_protocol.h','bboy_msfa_core.h')}
    RESULTS.update(b307_zip_sha256=ZIP_SHA, b307_app_sha256=APP_SHA,
                   b307_native_elf_sha256=ELF_SHA,
                   b307_native_parent_bytes=PARENT_BYTES,
                   b307_rebased_app_bytes=APP_BYTES,
                   b307_boot_hook=hex(boot),
                   b307_normal_loop=hex(normal),
                   nine_call_sites_verified=True)
    return app,headers,sy,boot

def candidate_fixture():
    image,headers,aliases,pcs=reference.native_fixture()
    app,new_headers,sy,boot=validated_new()
    need(new_headers['b250_render.h']==
         overlap.variant(headers['b250_render.h'].decode(),2).encode(),
         'B307 scheduling differs by more than the two loop bounds')
    for name in ('b247_protocol.h','bboy_msfa_core.h'):
        need(headers[name]==new_headers[name],'shared CPU1 protocol/voice ABI drift')
    need(len(app)<reference.APP_BYTES,'expected new app to fit inside old emulator slot')
    # Clear the whole prior image's application extent: B307 is 16 bytes
    # shorter than B301 and must not inherit a stale overlay tail.
    image[layout.APP-layout.BASE:layout.APP-layout.BASE+reference.APP_BYTES]=(
        b'\xff'*reference.APP_BYTES)
    image[layout.APP-layout.BASE:layout.APP-layout.BASE+len(app)]=app
    for name in layout.ALIASES:aliases[name]=native.sym(sy,name)
    for name in layout.TRACE:pcs[name]=native.sym(sy,name)
    pcs['b283_note_digest']=native.sym(sy,'b283_note_digest')
    pcs['normal_loop']=native.sym(sy,'normal_loop')
    aliases['b253_report']=layout.REPORT
    need(layout.REPORT>=native.sym(sy,'_bss_end') and
         layout.REPORT+128<=layout.RAM_LIMIT-layout.RESERVE,
         'test-only SRAM report overlaps protected reserve')
    headers.update(new_headers)
    RESULTS['b307_worker_pc']=hex(pcs['b275_worker'])
    RESULTS['b307_cpu0_render_pc']=hex(pcs['bb_fm_render'])
    return image,headers,aliases,pcs

def emulator_pass(fixture,app_sha,boot,name,designation):
    harness.input_fixture=fixture
    harness.HOOK=boot
    harness.B285_APP_SHA=app_sha
    harness.OUTNAME=name
    harness.PASS_STATUS='PASS B308 '+designation+' 9/9 DUAL-CORE EMULATOR - REVIEW ONLY'
    harness.REPORT_INPUTS={
        'exact_app_sha256':app_sha, 'configuration':designation,
        'physical_audio_deadlines_proven':False,
        'emulator_timing_calibrated':False,
        'flash_approved':False, 'device_access':False}
    class Mirror(io.StringIO):
        def write(self,chunk):
            self.live.write(chunk)
            self.live.flush()
            return super().write(chunk)
    capture=Mirror()
    # B286 parses process arguments. Our --b307-zip/--prepare-only flags must
    # never bleed into its nine-case runner.
    saved_argv=sys.argv
    original_stdout=sys.stdout
    try:
        sys.argv=[saved_argv[0]]
        # Keep the nine emulator case progress visible on the owner's Mac
        # while also retaining the exact tool output for review evidence.
        capture.live=original_stdout
        with contextlib.redirect_stdout(capture):
            rc=harness.run()
    finally:
        sys.argv=saved_argv
    output=capture.getvalue()
    m=re.search(r'^UPLOAD:\s*(.+)\s*$',output,re.M)
    need(m is not None,'emulator evidence output path missing')
    path=Path(m.group(1).strip())
    need(path.is_file(),'emulator did not write evidence ZIP')
    with zipfile.ZipFile(path) as z:
        need(z.testzip() is None,'emulator evidence ZIP CRC')
        result=json.loads(z.read('receipt.json'))
    need(rc==0 and result.get('guards_pass') is True and
         result.get('emulator_cases_passed')==9 and
         len(result.get('cases',[]))==9,
         designation+' emulator returned STOP; inspect evidence ZIP at '+str(path))
    return result,path,output

def compare(ref,new):
    a={c['name']:c for c in ref['cases']}
    b={c['name']:c for c in new['cases']}
    need(len(ref['cases'])==len(new['cases'])==len(harness.CASES) and
         set(a)==set(b)=={n for _,n in harness.CASES},
         'emulator comparison case mismatch/duplicate')
    checks={}
    for name in sorted(a):
        need(a[name]['case_pass'] and b[name]['case_pass'],
             name+' emulator trace gate')
        checks[name]={}
        for field in HASH_FIELDS:
            x=a[name]['words'][field];y=b[name]['words'][field]
            need(x is not None and x==y,name+' output/state '+field+' changed')
            checks[name][field]=x
    return checks

def main():
    global SOURCE_PATH
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--b307-zip',type=Path,
                    help='Exact B307 owner archive; default searches build/Downloads')
    ap.add_argument('--prepare-only',action='store_true',
                    help='Validate native images but do not start emulator')
    args=ap.parse_args()
    SOURCE_PATH=args.b307_zip
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B308_TWO_CORE_EMULATOR_',dir=BUILD))
    receipt={'status':'STOP B308: unfinished', 'guards_pass':False,
             'emulator_timing_calibrated':False,'hardware_timing_proven':False,
             'physical_crackle_fixed':False, 'flash_approved':False,
             'firmware_generated':False,'device_access':False,
             'native_instruction_timing_comparison_proven':False}
    try:
        reference.native_fixture()
        candidate_fixture()
        receipt.update(RESULTS)
        receipt.update(b301_reference_zip_sha256=reference.SOURCE_SHA,
                       b301_reference_app_sha256=reference.APP_SHA,
                       b301_boot_hook=reference.RESULTS['boot_hook'],
                       b301_prejoin_voices=1,b307_prejoin_voices=2)
        if args.prepare_only:
            receipt.update(status='PASS B308 PINNED NATIVE IMAGE PREFLIGHT ONLY - NO EMULATOR',
                           guards_pass=True,emulator_cases_passed=0)
        else:
            a,apath,alog=emulator_pass(reference.native_fixture,
                reference.APP_SHA,int(reference.RESULTS['boot_hook'],16),
                OUT_BASE,'B301_ONE_VOICE')
            (out/'reference_console.log').write_text(alog)
            shutil.copyfile(apath,out/OUT_BASE)
            b,bpath,blog=emulator_pass(candidate_fixture,APP_SHA,
                int(RESULTS['b307_boot_hook'],16),OUT_NEW,'B307_TWO_VOICES')
            (out/'candidate_console.log').write_text(blog)
            shutil.copyfile(bpath,out/OUT_NEW)
            agreement=compare(a,b)
            (out/'matched_case_hashes.json').write_text(
                json.dumps(agreement,indent=2,sort_keys=True)+'\n')
            receipt.update(status='PASS B308 18/18 MATCHED CPU0/CPU1 EMULATOR CASES - NO FWSC',
                           guards_pass=True,emulator_cases_passed=18,
                           matched_case_count=9,
                           b301_evidence_sha256=sha(apath.read_bytes()),
                           b307_evidence_sha256=sha(bpath.read_bytes()),
                           all_matched_audio_and_state_hashes=True)
    except (Exception,SystemExit) as e:
        receipt['status']='STOP B308: '+type(e).__name__+': '+str(e)
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    target=out/OUTPUT
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if (p.is_file() and p != target
                    and p.suffix in ('.json','.log','.txt','.zip')):
                z.write(p,p.name)
    print(receipt['status'])
    print('UPLOAD:',target)
    print('EMULATOR FUNCTIONAL PARITY ONLY / NO CALIBRATED TIMING / NO FWSC')
    return 0 if receipt['guards_pass'] else 1

if __name__=='__main__':
    raise SystemExit(main())
