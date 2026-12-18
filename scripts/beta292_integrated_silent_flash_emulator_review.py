#!/usr/bin/env python3
"""B292: exact B290 emulator silent-DMA and flash-quiet lifecycle gate.

Runs real B288 CPU0 synth/CPU1 drum jobs, B290 native B265 flash_quiet
routine and original B251 transport, injected from an emulator-only overlay.
This is 32 bounded manual render blocks, NOT wall-clock idle and NOT a
firmware SAVE/journal/PLAY emulator. NO FWSC, USB, real hardware or flash.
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
import beta291_integrated_drum_only_emulator_review as b291
import beta286_fm855_diagnostic_emulator_review as harness
from beta278_fm855_core_drum_emulator import sy

# Save the original B286 generator *before* main() replaces the harness hook.
# Calling harness.retrigger_source() from our replacement after that point
# recursively calls source() forever, as the first owner ZIP demonstrated.
ORIGINAL_RETRIGGER_SOURCE=harness.retrigger_source

B291_EVIDENCE_SHA='616b5f44d69ffd24a64f805ac939af9bfb6f438c9bb038bc86ae1bfef71c29c2'
B291_EVIDENCE_NAME='B291_INTEGRATED_DRUM_ONLY_EMULATOR_EVIDENCE_REVIEW_ONLY.zip'
B292_OUTPUT='B292_INTEGRATED_SILENT_FLASH_QUIET_EMULATOR_EVIDENCE_REVIEW_ONLY.zip'
PASSES=((14,'serial_silent_32'),
        (12,'cpu1_silent_32'),
        (13,'cpu1_silent_then_flash_quiet'))
# B292 R3: the exact B290 image calls b265_flash_quiet 40 times during
# ordinary startup BEFORE b253_run. Tracing those plus 32 manual render
# entries exhausts fm1-emu 0.6.0's 64-breakpoint capture cap, even when the
# serial test itself completes normally. Preserve the startup flash evidence
# and detect any additional call AFTER test entry. The 32 renders are verified
# through the native report counter and (for CPU1) 128 actual seq/ACK/joins.
TRACE=('b253_run','b265_flash_quiet','b250_audio_fault','b253_done')
REPORT=0x01c1f2a0
EXTRA_FIELDS=('silence_confirmed','seq_after_first_render',
              'additional_renders','seq_before_stop','ack_before_stop',
              'audio_hash_before_stop','flash_quiet_result',
              'reason_before_audio_stop','reason_after_audio_stop')
FIELDS=tuple(harness.FIELDS)+EXTRA_FIELDS
assert len(FIELDS)==32

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def need(cond,reason):
    if not cond:raise ValueError('STOP B292: '+reason)

def find_b291_evidence():
    build=ROOT/'hardware/ac791n/build'
    paths=[build/B291_EVIDENCE_NAME,
           Path.home()/'Downloads'/B291_EVIDENCE_NAME]
    paths+=sorted(build.glob('B286_FM855_DIAG_EMU_*/'+B291_EVIDENCE_NAME))
    for p in dict.fromkeys(paths):
        if (p.is_file() and not p.is_symlink()
                and p.stat().st_size < 2_000_000
                and sha(p.read_bytes()) == B291_EVIDENCE_SHA):
            with zipfile.ZipFile(p) as z:
                need(z.testzip() is None,'B291 evidence ZIP CRC')
                r=json.loads(z.read('receipt.json'))
                need(r.get('guards_pass') is True and
                     r.get('emulator_cases_passed')==9 and
                     r.get('b290_integrated_app_sha256')==b291.B290_APP_SHA and
                     r.get('firmware_generated') is False,
                     'pinned B291 successful reference results')
                need(len(r.get('cases',[]))==9 and
                     all(c['case_pass'] is True and
                         c['returncode']==0 and
                         sha(z.read(c['name']+'.log'))==c['log_sha256']
                         for c in r['cases']),
                     'B291 reference case logs differ')
            return p
    raise ValueError('STOP B292: pinned successful B291 emulator ZIP not found')

def fixture():
    # Verify both exact native source + integrated overlay image again. This
    # prevents a B292 PASS based on a stale/modified firmware parent.
    find_b291_evidence()
    image,headers,aliases,pcs=b291.fixture()
    with zipfile.ZipFile(b291.locate()) as z:
        sym=z.read('auto_overlay_symbols.txt').decode()
        pc=sy(sym,'b265_flash_quiet')
        need(b291.APP<=pc<b291.APP+b291.B290_LEN,
             'flash-quiet code address outside B290 native load')
        pcs['b265_flash_quiet']=pc
        # The emulator overlay links separately from B290's auto-core ELF.
        # Bind its call to the already-linked B290 absolute address; a trace
        # PC alone does NOT resolve the external native linker symbol.
        need('b265_flash_quiet' not in aliases,
             'unexpected duplicate flash-quiet symbol linker alias')
        aliases['b265_flash_quiet']=pc
        need('b265_flash_quiet' in z.read('auto_overlay_disassembly.txt').decode(),
             'native B265 flash guard routine absent')
    return image,headers,aliases,pcs

def source()->bytes:
    # Use the precise B291-PASS input harness; modify only test-fixture logic.
    s=ORIGINAL_RETRIGGER_SOURCE().decode()
    anchor='void __attribute__((noinline,noreturn,used)) b253_run(void){'
    need(s.count(anchor)==1,'emulator-only runner entry missing')
    s=s.replace(anchor,'extern int b265_flash_quiet(void);\n'+anchor,1)

    # B286 starts a worker for nonzero modes, except earlier serial fixtures.
    # The new serial_silent_32 (mode 14) must *not* boot CPU1 or test its
    # deliberately-uninitialised worker stack canary.
    old='b253_case!=10u'
    need(s.count(old)==2,'CPU1 selection/canary patch anchors missing')
    s=s.replace(old,'b253_case!=10u && b253_case!=14u')

    anchor='    Q[1]=3; b251_begin_half(TIMER);'
    need(s.count(anchor)==1,'original bounded render start missing')
    setup='''    if(b253_case==12u || b253_case==13u || b253_case==14u){
        /* This is a stopped/silent audio scenario, not a transport change.
         * Remove all seven FM/Bass voices and all active drum voices from
         * this emulator fixture; never modify device/project memory. */
        for(unsigned j=0;j<7u;j++){
            volatile uint8_t *q=(volatile uint8_t *)v[j];
            for(unsigned k=0;k<sizeof *v[j];k++)q[k]=0u;
        }
        for(unsigned j=0;j<16u;j++)bb_sample_voice[j].active=0u;
        for(unsigned j=0;j<6u;j++)bb55_key[j]=255u;
        Q[23]=1u;
        for(unsigned j=0;j<7u;j++)if(bb_msfa_voice_active(v[j]))Q[23]=0u;
        for(unsigned j=0;j<16u;j++)if(bb_sample_voice[j].active)Q[23]=0u;
    }
'''
    s=s.replace(anchor,setup+anchor,1)
    anchor='    Q[1]=4;'
    need(s.count(anchor)==1,'initial real audio render completion anchor missing')
    after='''    Q[1]=4;
    if(b253_case==12u || b253_case==13u || b253_case==14u){
        Q[24]=b228_mb.seq;
        /* Including the original render, 32 x 256 stereo frames.
         * Every 256-frame render runs four 64-frame drum blocks.
         * Re-arm the existing 5ms half budget; never relax JOB_TICKS. */
        for(unsigned n=1u;n<32u;n++){
            b251_begin_half(TIMER);
            bb_fm_render(bb_abuf);
            Q[25]++;
        }
        Q[26]=b228_mb.seq;Q[27]=b228_mb.ack;
        Q[28]=b250_hash(2166136261u,bb_abuf,512u*4u);
        if(b253_case==13u){
            Q[29]=(uint32_t)b265_flash_quiet();
            Q[30]=b228_mb.pad0[4]; /* B265_FLASH (2) before audio stop */
        }
    }
'''
    s=s.replace(anchor,after,1)
    anchor='    Q[13]=b228_mb.retired==B247_RETIRED'
    need(s.count(anchor)==1,'post-audio-quiet retirement evidence anchor')
    s=s.replace(anchor,'    Q[31]=b228_mb.pad0[4]; /* after normal test shutdown */\n'+anchor,1)
    need('Q[30]=b228_mb.pad0[4];' in s and
         'for(unsigned n=1u;n<32u;n++)' in s,
         'bounded silence/flash test injection absent')
    return s.encode()

def parse(log:str, pcs:dict[str,int],mode:int)->dict:
    words={}
    for address,line in re.findall(
        r'^\s*(0x[0-9a-fA-F]+): ((?:[0-9a-fA-F]{8} ?)+)$',log,re.M):
        for i,w in enumerate(line.split()):
            words[int(address,16)+i*4]=int(w,16)
    q={name:words.get(REPORT+4*i) for i,name in enumerate(FIELDS)}
    hits=[(int(cpu),int(address,16)) for cpu,address in
          re.findall(r'^break c(\d+) pc=(0x[0-9a-fA-F]+)',log,re.M)]
    seen={name:[cpu for cpu,pc in hits if pc==addr]
          for name,addr in pcs.items()}
    # Do not interpret native flash-quiet calls in the unmodified boot
    # sequence as an explicit B292 flash test! The owner R2 log has 40
    # calls before b253_run; the injected mode-13 call must occur afterward.
    run_hits=[i for i,(cpu,pc) in enumerate(hits)
              if pc==pcs.get('b253_run') and cpu==0]
    entry=run_hits[0] if len(run_hits)==1 else None
    flash_addr=pcs.get('b265_flash_quiet')
    flash_before=sum(1 for i,(cpu,pc) in enumerate(hits)
                     if entry is not None and i<entry
                     and pc==flash_addr and cpu==0)
    flash_after=sum(1 for i,(cpu,pc) in enumerate(hits)
                    if entry is not None and i>entry
                    and pc==flash_addr and cpu==0)
    parallel=mode in (12,13)
    seq=128 if parallel else 0
    base=(
        q['magic']==0xb253d00d and q['phase']==5 and
        q['mode']==mode and q['active']==7 and q['boot_audio']==1 and
        q['stop_audio']==0 and q['held']==1 and
        q['link_disabled']==1 and q['first_failure']==0 and
        q['silence_confirmed']==1 and q['additional_renders']==31 and
        q['seq_after_first_render']==(4 if parallel else 0) and
        q['seq_before_stop']==q['ack_before_stop']==seq and
        q['seq']==q['ack']==seq and q['canary']==1 and
        q['drum_voices']==4 and q['nonzero']==0 and
        q['audio_hash']==q['audio_hash_before_stop'] and
        q['joins']==seq and
        seen.get('b253_run')==[0] and
        seen.get('b253_done')==[0] and
        flash_before>=1 and flash_after==(1 if mode==13 else 0) and
        not seen.get('b250_audio_fault')
    )
    if parallel:
        base=base and q['started']==1 and q['retired']==1
    else:
        base=base and q['started']==0
    if mode==13:
        base=base and (
            q['flash_quiet_result']==1 and
            q['reason_before_audio_stop']==2 and
            flash_after==1)
    else:
        base=base and (
            q['flash_quiet_result']==0 and
            q['reason_before_audio_stop']==0 and
            flash_after==0)
    return {'case_pass':bool(base),'words':q,'breakpoint_hits':seen,
            'breakpoint_events':len(hits),
            'startup_flash_quiet_calls':flash_before,
            'test_flash_quiet_calls':flash_after,
            'mode':mode}

def main():
    harness.input_fixture=fixture
    # Verify the underlying implementation is not already monkey-patched.
    # A second invocation in the same process must fail closed, not recurse.
    need(harness.retrigger_source in (ORIGINAL_RETRIGGER_SOURCE,source),
         'unexpected shared emulator source-generator hook')
    harness.retrigger_source=source
    harness.parse=parse
    harness.CASES=PASSES
    harness.TRACE=TRACE
    harness.B285_APP_SHA=b291.B290_APP_SHA
    harness.HOOK=b291.HOOK
    harness.OUTNAME=B292_OUTPUT
    harness.PASS_STATUS=(
        'PASS B292 3/3 B290 SILENT DMA / FLASH-QUIET CPU1 LIFECYCLE '
        '- EMULATOR REVIEW ONLY')
    harness.REPORT_INPUTS={
        'b290_integrated_app_sha256':b291.B290_APP_SHA,
        'b290_native_zip_sha256':b291.B290_SHA,
        'b291_pass_evidence_sha256':B291_EVIDENCE_SHA,
        'bounded_render_blocks':32,'expected_jobs_per_cpu1_case':128,
        'normal_core_activation_tested':False,
        'onboard_flash_erase_write_tested':False,
        'sustained_real_time_idle_tested':False,
        'SAVE_to_PLAY_reset_fixed':False,
        'firmware_generated':False,'device_access':False,'flash_approved':False,
    }
    return harness.run()

if __name__=='__main__':
    raise SystemExit(main())
