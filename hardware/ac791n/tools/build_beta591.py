#!/usr/bin/env python3
"""B-Boy Beta 5.9.1: idle-only diagnostic footer refresh.

Builds on hardware-tested Beta 5.9 (FM-1_963). Updates only the existing
SYNTH PERFORMANCE status-strip invalidation and its displayed-value snapshot.
The Beta 4.3.2+ cooperative LCD-DMA scheduler, DSP, notes, memory banks,
recovery and flash geometry are inherited unmodified. Only the diagnostic
footer requests are deferred until the full six-voice engine is silent. New 8-char identity FM-1_964.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P59=HERE/'build_beta59.py'
if not P59.is_file():raise SystemExit('STOP: Beta59 inherited diagnostics builder missing')
spec=importlib.util.spec_from_file_location('bboy_beta59_idle_display_parent',P59)
b59=importlib.util.module_from_spec(spec);spec.loader.exec_module(b59)
b58=b59.b58
base=b59.base
PRODUCT='FM-1_964'
if len(PRODUCT)!=8:raise SystemExit('STOP: Beta591 product marker length differs from 8')
MIN_FREE_APP=b59.MIN_FREE_APP
MAX_RAM_DATA=b59.MAX_RAM_DATA
MAX_RAM_FAST=b59.MAX_RAM_FAST

PERF_RENDER=b59.PERF_RENDER
PERF_CONTROLS=b59.PERF_CONTROLS
AUDIO_SERVICE='static __attribute__((noinline,used)) void bb_audio_service(void)'
UI_SERVICE='static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)'

# Compare the most recent metrics against the values last rendered into the
# diagnostic strip. Do not invalidate strips while idle if values are equal.
# UINT8_MAX / UINT32_MAX makes the initial footer eligible for one refresh.
LCD_SNAPSHOT=r'''/* B-Boy 5.9.1: refresh diagnostic footer AFTER sound is idle.
 * The inherited nonblocking strip scheduler still enforces the original
 * notes/audio-idle and DMA safety gates; never force an LCD transfer here. */
static const char BB591_MARKER[] __attribute__((used))="FM DIAG LCD IDLE 964";
static uint8_t bb591_drawn_active=255u,bb591_drawn_held=255u;
static uint32_t bb591_drawn_us=0xFFFFFFFFu;
'''
PROMOTE=(
 ('"BBOY STARTUP 963"','"BBOY STARTUP 964"'),
 ('"SEQ DESKTOP PARITY 963"','"SEQ DESKTOP PARITY 964"'),
 ('"FM PERFORMANCE CHORD ARP 963"','"FM PERFORMANCE CHORD ARP 964"'),
 ('"FM VOICE PRIORITY CLEAR 963"','"FM VOICE PRIORITY CLEAR 964"'),
 ('"FM SIX VOICE SAFE DSP 963"','"FM SIX VOICE SAFE DSP 964"'),
 ('"FM USER CHORD FOUR 963"','"FM USER CHORD FOUR 964"'),
 ('"DRUM LANE REC SAFE 963"','"DRUM LANE REC SAFE 964"'),
 ('"FM SIX VOICE CPU TEST 963"','"FM SIX VOICE CPU TEST 964"'),
 ('"FM SIX VOICE PEAK 963"','"FM SIX VOICE PEAK 964"'),
)


def func(src,sig):
    return b59.func(src,sig)


def once(src,old,new,where):
    n=src.count(old)
    if n!=1:raise SystemExit(f'STOP: Beta591 {where}: anchor count {n}, expected 1')
    return src.replace(old,new,1)


def require_current_lcd_guard(src):
    """Verify the ACTIVE 4.3.2+ cooperative LCD path, not obsolete 4.0.3 rule.

    This same service function is compared byte-for-byte before/after overlay.
    Neither this checker nor the overlay disables or patches its DMA/audio gates.
    """
    service=func(src,UI_SERVICE)
    gates=(
        '(void)notes;',
        'if (!bb903_due(now)) return;',
        'bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */',
        'if (bb903_prepared)',
        'if (!bb903_lcd_ready()) return;',
        'lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H',
        'bb_audio_service(); return;',
        'if (!bb903_dirty_mask) return;',
        'bb903_render_strip(strip,buf);',
        'bb903_prepared=1u;',
    )
    for token in gates:
        if service.count(token)!=1:
            raise SystemExit('STOP: Beta591 inherited cooperative LCD guard missing/ambiguous '+token)
    if 'if (notes || !bb40_audio_idle() || !bb903_due(now)) return;' in service:
        raise SystemExit('STOP: old pre-4.3.2 LCD service unexpectedly restored')
    if not (service.index('if (!bb903_due(now)) return;') <
            service.index('bb903_not_before=now;') <
            service.index('if (bb903_prepared)') <
            service.index('if (!bb903_lcd_ready()) return;') <
            service.index('lcd_blit(') <
            service.index('bb_audio_service(); return;') <
            service.index('bb903_render_strip(strip,buf);')):
        raise SystemExit('STOP: Beta591 cooperative LCD timing/DMA order changed')
    return service


def patch_source(src):
    # Verify the complete inherited Beta59 source before any changes.
    b59.validate_source(src)
    if 'FM DIAG LCD IDLE 964' in src or PRODUCT in src:
        raise SystemExit('STOP: Beta591 source already patched')
    keep_sigs=(b58.RENDER_SIG,b58.ALLOC_SIG,b58.OFF_SIG,b58.PRIOR_SIG,
               b58.AUDIO_STOP,AUDIO_SERVICE,UI_SERVICE,
               b58.DRUM_CLEAR,b58.DRUM_TAKE,b58.DRUM_WAIT,b58.DRUM_DISPATCH,
               b58.FM_REC,b58.CHORD_SIG)
    preserve={sig:func(src,sig) for sig in keep_sigs}
    before_ctrl=func(src,PERF_CONTROLS)
    before_ui=func(src,PERF_RENDER)
    require_current_lcd_guard(src)
    if 'bb903_mark(BB903_STATUS_MASK);' not in src:
        raise SystemExit('STOP: inherited bounded LCD dirty-mask support missing')
    # Place state where both the audio meter and the performance UI can see it.
    src=once(src,'static volatile uint8_t bb59_peak_active,bb59_peak_held;',
       'static volatile uint8_t bb59_peak_active,bb59_peak_held;\n'+LCD_SNAPSHOT.rstrip(),
       'small displayed-meter snapshot')
    src=b59.edit(src,PERF_CONTROLS,
       '    if(k1||k2||k3||k4||pre)bb430_mark_page();',
       '    if(k1||k2||k3||k4||pre)bb430_mark_page();\n'
       '    /* The 4.3.2+ UI can service strips during audio. Only request\n'
       '     * a diagnostic refresh after all six FM envelopes and sampler\n'
       '     * voices are idle, and never invalidate a prepared footer DMA. */\n'
       '    {\n'
       '        uint32_t j;\n'
       '        uint8_t quiet=(uint8_t)(!fm1_in.notes && bb40_audio_idle());\n'
       '        for(j=0u;quiet && j<BB55_POLY_VOICES;j++)\n'
       '            if(bb55_key[j]<27u || bb_msfa_voice_active(bb55_voice[j]))quiet=0u;\n'
       '        if(quiet && (bb591_drawn_active!=bb59_peak_active ||\n'
       '           bb591_drawn_held!=bb59_peak_held ||\n'
       '           bb591_drawn_us!=bb_fm_peak_us) &&\n'
       '           !(bb903_dirty_mask&BB903_STATUS_MASK) &&\n'
       '           !(bb903_prepared && bb903_prepared_strip==9u))\n'
       '            bb903_mark(BB903_STATUS_MASK);\n'
       '    }',
       'idle-only, non-starving diagnostic footer invalidation')
    src=b59.edit(src,PERF_RENDER,
       'bb903_text(px,sy,185u,220u,peak,BB_GREEN,1);',
       'bb903_text(px,sy,185u,220u,peak,BB_GREEN,1);\n'
       '        /* Acknowledge only after actually rendering the footer strip. */\n'
       '        if(sy==9u*BB903_STRIP_H){\n'
       '            bb591_drawn_active=bb59_peak_active;\n'
       '            bb591_drawn_held=bb59_peak_held;\n'
       '            bb591_drawn_us=bb_fm_peak_us;\n'
       '        }',
       'acknowledge diagnostic redraw only for strip nine')
    for old,new in PROMOTE:src=once(src,old,new,'product and feature identity')
    n=src.count('FM-1_963')
    if n<1 or PRODUCT in src:raise SystemExit('STOP: Beta591 expected Beta59 product ID absent')
    src=src.replace('FM-1_963',PRODUCT)
    if src.count(PRODUCT)!=n or 'FM-1_963' in src:
        raise SystemExit('STOP: Beta591 stale/malformed product identity')
    # Byte-exact C body comparison: NO change to DSP, allocation, any notes,
    # sequencer, drum, LCD DMA, audio service, or recovery handling.
    for sig,old in preserve.items():
        if func(src,sig)!=old:raise SystemExit('STOP: Beta591 unexpectedly modified '+sig)
    if before_ctrl==func(src,PERF_CONTROLS) or before_ui==func(src,PERF_RENDER):
        raise SystemExit('STOP: Beta591 diagnostic UI patch did not apply')
    validate_source(src)
    return src


def validate_source(src):
    for old,new in PROMOTE:
        if old in src or src.count(new)!=1:
            raise SystemExit('STOP: Beta591 feature promotion missing '+new)
    if src.count('"FM DIAG LCD IDLE 964"')!=1 or src.count(PRODUCT)<1 or 'FM-1_963' in src:
        raise SystemExit('STOP: Beta591 marker/identity missing')
    ctrl=func(src,PERF_CONTROLS)
    ui=func(src,PERF_RENDER)
    service=func(src,UI_SERVICE)
    for term in ('bb591_drawn_active!=bb59_peak_active',
                 'bb591_drawn_held!=bb59_peak_held',
                 'bb591_drawn_us!=bb_fm_peak_us',
                 'bb903_mark(BB903_STATUS_MASK);',
                 '!fm1_in.notes && bb40_audio_idle()',
                 'bb55_key[j]<27u || bb_msfa_voice_active(bb55_voice[j])',
                 '!(bb903_dirty_mask&BB903_STATUS_MASK)',
                 '!(bb903_prepared && bb903_prepared_strip==9u)'):
        if ctrl.count(term)!=1:raise SystemExit('STOP: Beta591 missing selective dirty mark '+term)
    if ctrl.count('if(k1||k2||k3||k4||pre)bb430_mark_page();')!=1:
        raise SystemExit('STOP: Beta591 changed inherited page-navigation repaint')
    if ui.count('if(sy==9u*BB903_STRIP_H)')!=1:
        raise SystemExit('STOP: Beta591 snapshot not scoped to strip nine')
    for term in ('bb591_drawn_active=bb59_peak_active;',
                 'bb591_drawn_held=bb59_peak_held;',
                 'bb591_drawn_us=bb_fm_peak_us;'):
        if ui.count(term)!=1:raise SystemExit('STOP: Beta591 drawn-value snapshot missing '+term)
    require_current_lcd_guard(src)
    # Normalise only feature identity for full inherited Beta59 source checks;
    # the *actual* new UI logic stays present for independent structural checks.
    legacy=src.replace(PRODUCT,'FM-1_963')
    for old,new in PROMOTE:legacy=legacy.replace(new,old)
    b59.validate_source(legacy)


_previous_materialise=base.SEED['materialise_beta43']
def materialise_beta591():
    hashes=_previous_materialise()  # ALL Beta59 chain gates first
    path=base.GEN/'bboy_beta43.c'
    src=patch_source(path.read_text());path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta591

# Only the inherited product identity expected by post-link checks changes;
# the rest of the linked code and all stock safety checks are unmodified.
_original=base.SEED['build_app']
code=_original.__code__;const=list(code.co_consts);hits=[]
for i,v in enumerate(const):
    if type(v) is bytes and v==b'FM-1_963':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_963')
if len(hits)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta591 inherited link identity gate missing')
i,j=hits[0]
if j is None:const[i]=b'FM-1_964'
else:
    seq=list(const[i]);seq[j]=b'FM-1_964';const[i]=tuple(seq)
newcode=code.replace(co_consts=tuple(const))
if (newcode.co_code!=code.co_code or newcode.co_names!=code.co_names or
    newcode.co_varnames!=code.co_varnames):
    raise SystemExit('STOP: Beta591 changed linker security gate instructions')
fn=FunctionType(newcode,_original.__globals__,_original.__name__,
                _original.__defaults__,_original.__closure__)
fn.__kwdefaults__=_original.__kwdefaults__
base.SEED['build_app']=fn


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: wrong official pinned V15 firmware image')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: pinned JieLi cross toolchain unavailable')
    app,meta=base.SEED['build_app']()
    src=(base.GEN/'bboy_beta43.c').read_text()
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    validate_source(src)
    for guard in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if guard not in core:raise SystemExit('STOP: inherited six-operator DSP saturation guard missing '+guard)
    if b59.b56.b54._verified54 is None or app.count(b59.b56.b54._verified54)!=1:
        raise SystemExit('STOP: original 128 factory FM preset bank corrupted')
    if len(b59.b56.b53._encoded53)!=16:
        raise SystemExit('STOP: original 16-drum bank invalid')
    for x in b59.b56.b53._encoded53:
        if app.count(x['coded'])!=1:raise SystemExit('STOP: original drum payload missing '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: original sampler payload missing '+x['letter'])
    for voice in b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: FM diagnostic voice changed')
    tags=(b'BBOY STARTUP 964',b'SEQ DESKTOP PARITY 964',
          b'FM PERFORMANCE CHORD ARP 964',b'FM VOICE PRIORITY CLEAR 964',
          b'FM SIX VOICE SAFE DSP 964',b'FM USER CHORD FOUR 964',
          b'DRUM LANE REC SAFE 964',b'FM SIX VOICE CPU TEST 964',
          b'FM SIX VOICE PEAK 964',b'FM DIAG LCD IDLE 964',
          b'FM FACTORY 128 VOICES 958',b'FM MONO SEQ RULES 957',
          b'BB01 SIXTEEN DRUMS 956',b'MIXER REAL FIVE BUS 956')
    for tag in tags:
        if app.count(tag)!=1:raise SystemExit('STOP: Beta591 linked feature marker missing '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_964',b'IDENTITY FM-1_964'):
        if app.count(tag)!=1:raise SystemExit('STOP: Beta591 linked product identity wrong '+repr(tag))
    if app.count(b'FM-1_964')!=2 or b'FM-1_963' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: stale ID or unsafe boot mailbox')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit('STOP: insufficient app reserve '+str(free))
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: Beta591 RAM resource budget exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta591.fwsc';out.write_bytes(pkg)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                       capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta591_Preflight.txt').write_text(pre.stdout)
    if pre.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: Beta591 boot/flash layout preflight rejected')
    report=[
        'B-BOY BETA 5.9.1 -- AUDIO-IDLE DIAGNOSTIC LCD AUTO-REFRESH',
        '='*62,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
        f'Free app tail: {free}',f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {info["stock_sha256"]}',
        f'SLOOP HAL: {meta["sloop_commit"]}',
        'DIAGNOSTICS: bottom strip refresh only when six FM voices and samples are idle',
        'AUDIO SAFETY: original 4.3.2+ cooperative LCD/DMA scheduler preserved',
        'LCD: no repeated invalidation of pending or prepared diagnostic strip',
        'FM DSP: Beta59 verified 6-voice engine, six-slot allocators unchanged',
        'RETAINED: Beta57 lane-specific REC, Beta56 4-note chord, 2-note FM SEQ',
        'RETAINED: original factory banks, five-channel mixer, boot and recovery',
        'CANDIDATE ONLY: firmware+report audit required BEFORE FLASH',
    ]
    (base.BUILD/'Beta591_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',out)
    print('Upload firmware + Beta591_Build_Report.txt + Beta591_Preflight.txt BEFORE FLASH')

if __name__=='__main__':main()
