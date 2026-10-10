#!/usr/bin/env python3
"""B-Boy hardware Beta 5.4 FIX1: 128 FM1 presets + LCD timer-wrap recovery.

Preserves Beta5.3 hardware-tested samples, mixer, LED, LCD and drum sequencer.
The full independent previously validated source-build chain always runs first.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, subprocess, sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
B531=HERE/'build_beta531.py'
if not B531.is_file():raise SystemExit('STOP: require Beta5.3.1 source overlay before Beta5.4')
spec=importlib.util.spec_from_file_location('bboy_beta531_mono_fix',B531)
b531=importlib.util.module_from_spec(spec);spec.loader.exec_module(b531)
b53=b531.b53
base=b531.base
from beta54 import factory54_bank as bank54
PRODUCT='FM-1_958'
MIN_FREE_APP=16384
if len(PRODUCT)!=8:raise SystemExit('STOP: invalid firmware product identity')
_verified54=None


def edit(src,signature,old,new,why):
    return b53.edit_function(src,signature,old,new,'5.4 '+why)


def patch_source(src,rawbank:bytes):
    # The inherited Beta531 source still has a late bb49_mode declaration,
    # which the target C compiler rejected. Add a compatible static forward
    # tentative declaration BEFORE its use; no shadowing/external linkage.
    if src.count('"BBOY STARTUP 957"')!=1 or src.count('"FM MONO SEQ RULES 957"')!=1:
        raise SystemExit('STOP: Beta5.4 requires intact validated 5.3.1 mono source')
    if '"FM FACTORY 128 VOICES 958"' in src:raise SystemExit('STOP: 5.4 already applied')
    bank54.validate_bank(rawbank,b531.b53.b521.b51.b47.b46.factory.packed_voices())
    for old,new in (
        ('"BBOY STARTUP 957"','"BBOY STARTUP 958"'),
        ('"SEQ DESKTOP PARITY 957"','"SEQ DESKTOP PARITY 958"'),
        ('"FM PERFORMANCE CHORD ARP 957"','"FM PERFORMANCE CHORD ARP 958"'),
        ('"FM VOICE PRIORITY CLEAR 957"','"FM VOICE PRIORITY CLEAR 958"'),
    ):src=b53.once(src,old,new,'5.4 marker promotion')
    ids=src.count('FM-1_957')
    if ids<1 or 'FM-1_958' in src:raise SystemExit('STOP: malformed previous product identity')
    src=src.replace('FM-1_957','FM-1_958')
    if src.count('FM-1_958')!=ids:raise SystemExit('STOP: incomplete product identity promotion')

    # Actual pi32v2 compiler failure in the previous candidate:
    # bb49_mode is read by early FM storage/drive code before beta49
    # performance.inc provides its original later tentative declaration.
    src=b53.once(src,
       'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)',
       'static uint8_t bb49_mode; /* Early forward declaration; later Beta49 declaration stays */\n'
       'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)',
       'FM mono mode early C11 declaration')
    # Early prototype required so the two-voice helper can use new bank even
    # if its source definition appears later in the generated translation unit.
    # The PRESETS selector is declared BEFORE the packed bank. The previous
    # source patch defined BB54_FACTORY_COUNT at the bank, too late for Clang.
    src=b53.once(src,'static volatile uint8_t bb46_factory_index;',
        'static volatile uint8_t bb46_factory_index;\n'
        '#define BB54_FACTORY_COUNT 128u\n'
        'static const uint8_t *bb54_voice_data(void);',
        '128-voice count and accessor must precede PRESETS selector')
    # Preserve the original 8 factory VCED arrays and five A-E engineering
    # voices: reachable at invalid indices, so compiler keeps their payloads.
    factory_c=bank54.c_bank(rawbank)
    if factory_c.count('#define BB54_FACTORY_COUNT 128u\n')!=1:
        raise SystemExit('STOP: bank count macro changed; refusing unsafe duplicate')
    # Count macro lives before the first use; remove the later duplicate.
    factory_c=factory_c.replace('#define BB54_FACTORY_COUNT 128u\n','',1)
    src=b53.once(src,'static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)',
        factory_c+'\nstatic __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)',
        '128 packed original factory voices and lossless VCED unpacker')
    src=edit(src,'static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)',
        'bb46_factory_index < BB46_FACTORY_COUNT ? BB46_FACTORY_VCED[bb46_factory_index] : BB_DX7_VOICE_BANK[bb_patch_index]',
        'bb54_voice_data()', 'primary FM voice loads selected original patch')
    src=edit(src,'static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)',
        '''                bb46_factory_index < BB46_FACTORY_COUNT
                ? BB46_FACTORY_VCED[bb46_factory_index]
                : BB_DX7_VOICE_BANK[bb_patch_index],''',
        '                bb54_voice_data(),',
        'second FM voice loads same currently selected original patch')
    src=edit(src,'static __attribute__((noinline,used)) void bb_patch_select_steps(int32_t steps)',
        '''    n=(int32_t)bb46_factory_index + steps;
    while (n<0) n+=BB46_FACTORY_COUNT;
    while (n>=BB46_FACTORY_COUNT) n-=BB46_FACTORY_COUNT;
    bb46_factory_index=(uint8_t)n;''',
        '''    n=(int32_t)bb46_factory_index + steps;
    while (n<0) n+=BB54_FACTORY_COUNT;
    while (n>=BB54_FACTORY_COUNT) n-=BB54_FACTORY_COUNT;
    bb46_factory_index=(uint8_t)n;''',
        'PRESETS encoder traverses full 0..127 rather than 0..7')
    src=edit(src,'static void bb430_render_synth(uint16_t *px,uint32_t sy)',
        'const char *p=bb46_factory_index < BB46_FACTORY_COUNT ? BB46_FACTORY_NAMES[bb46_factory_index] : "ENGINEERING";',
        'const char *p=bb54_voice_name();',
        'selected 001..128 preset number and name safely displayed')
    src=edit(src,'static void bb430_render_synth(uint16_t *px,uint32_t sy)',
        '"PRESETS = 8 FACTORY PATCHES"', '"PRESETS = 128 FACTORY PATCHES"',
        'synth page reveals full 128-voice bank')
    # Hardware LCD freeze after long idle: bb903_not_before was a stale
    # 32-bit tick deadline. Signed subtraction in bb903_due() only works while
    # the difference is within 2^31 ticks. Rebase AFTER a deadline becomes due;
    # never override any future UI debounce or touch active DMA. This also
    # keeps the LCD service working through the hardware timer's wrap point.
    src=edit(src,'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
        '    if (!bb903_due(now)) return;',
        '    if (!bb903_due(now)) return;\n'
        '    bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */',
        'LCD due-time rebase prevents idle-freeze around 32-bit tick wrap')
    validate_source(src)
    return src


def validate_source(src):
    required=('"BBOY STARTUP 958"','"SEQ DESKTOP PARITY 958"',
              '"FM PERFORMANCE CHORD ARP 958"','"FM VOICE PRIORITY CLEAR 958"',
              '"FM MONO SEQ RULES 957"','"FM FACTORY 128 VOICES 958"',
              '#define BB54_FACTORY_COUNT 128u',
              'bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */',
              '_Static_assert(sizeof(BB54_PACKED)==16384u',
              'static uint8_t bb49_mode; /* Early forward declaration',
              'bb54_voice_data()', 'bb54_voice_name()',
              'bb54_cached_index', 'BB46_FACTORY_VCED[idx-BB54_FACTORY_COUNT]',
              'BB_DX7_VOICE_BANK[bb_patch_index]',
              '"PRESETS = 128 FACTORY PATCHES"',
              'n+=BB54_FACTORY_COUNT','n-=BB54_FACTORY_COUNT',
              '"BB01 SIXTEEN DRUMS 956"','"MIXER REAL FIVE BUS 956"',
              '#define BB52_PADS 16u','#define BB_SAMPLE_PAD_COUNT 16u')
    for marker in required:
        if marker not in src:raise SystemExit('STOP: missing Beta54 feature/integrity gate '+marker)
    if 'FM-1_957' in src or src.count('FM-1_958')<1:
        raise SystemExit('STOP: stale/missing FM1 product identity in Beta54')
    if src.count('static uint8_t bb49_mode; /* Early forward declaration')!=1:
        raise SystemExit('STOP: mono mode tentative declaration is missing/duplicated')
    if src.count('static const uint8_t *bb54_voice_data(void);')!=1 or \
       src.count('static const uint8_t *bb54_voice_data(void)\n{')!=1:
        raise SystemExit('STOP: new voice bank declaration/definition ambiguous')
    if src.count('#define BB54_FACTORY_COUNT 128u')!=1:
        raise SystemExit('STOP: 128 preset count must be defined exactly once')
    count_at=src.index('#define BB54_FACTORY_COUNT 128u')
    select_at=src.index('static __attribute__((noinline,used)) void bb_patch_select_steps(int32_t steps)')
    if count_at>=select_at:
        raise SystemExit('STOP: BB54_FACTORY_COUNT defined too late for PRESETS selector')
    ui_start=src.index('static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)')
    ui_end=base._find_matching_brace(src,src.index('{',ui_start))+1
    service=src[ui_start:ui_end]
    if service.count('bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */')!=1:
        raise SystemExit('STOP: LCD scheduler time rebase missing/duplicated')
    if service.index('    if (!bb903_due(now)) return;')>service.index('bb903_not_before=now; /* refresh'):
        raise SystemExit('STOP: LCD rebase would break UI debounce')
    if src.count('bb54_voice_data(),')!=2:
        raise SystemExit('STOP: both primary and secondary FM voices must use 128 preset data')
    if src.count('bb54_voice_data(), (uint8_t)(53u + key)')!=1:
        # generated original start may have line breaks; accept only unique primary fn call.
        i=src.index('static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)')
        e=base._find_matching_brace(src,src.index('{',i))+1
        if src[i:e].count('bb54_voice_data()')!=1:
            raise SystemExit('STOP: primary FM voice source not uniquely routed')


_original_mat=base.SEED['materialise_beta43']
def materialise_beta54():
    global _verified54
    hashes=_original_mat()  # full Beta531, 53, 521, 51 validated chain
    rawbank=bank54.load_bank(base.BUILD/'FM-1_factory_128voices_packed.bin',
                            b531.b53.b521.b51.b47.b46.factory.packed_voices())
    _verified54=rawbank
    path=base.GEN/'bboy_beta43.c';src=patch_source(path.read_text(),rawbank)
    path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    hashes['factory128_original_git_blob_sha1']=bank54.GIT_BLOB_SHA1
    return hashes
base.SEED['materialise_beta43']=materialise_beta54

# Adapt exactly the inherited binary identity expectation and no other
# sections/instructions of its validated linker executable function.
_original=base.SEED['build_app']
code=_original.__code__;cs=list(code.co_consts);found=[]
for i,c in enumerate(cs):
    if type(c) is bytes and c==b'FM-1_957':found.append((i,None))
    elif type(c) is tuple:found.extend((i,j) for j,x in enumerate(c) if type(x) is bytes and x==b'FM-1_957')
if len(found)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: inherited Beta531 product marker check cannot be safely adapted')
i,j=found[0]
if j is None:cs[i]=b'FM-1_958'
else:
    t=list(cs[i]);t[j]=b'FM-1_958';cs[i]=tuple(t)
changed=code.replace(co_consts=tuple(cs))
if changed.co_code!=code.co_code or changed.co_names!=code.co_names or changed.co_varnames!=code.co_varnames:
    raise SystemExit('STOP: linker safety program changed unexpectedly')
_new=FunctionType(changed,_original.__globals__,_original.__name__,_original.__defaults__,_original.__closure__)
_new.__kwdefaults__=_original.__kwdefaults__
base.SEED['build_app']=_new


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: frozen official V15 firmware SHA256 mismatch')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: pinned JieLi cross toolchain unavailable (Docker Desktop)')
    app,meta=base.SEED['build_app']();src=(base.GEN/'bboy_beta43.c').read_text()
    validate_source(src)
    if _verified54 is None:raise SystemExit('STOP: full 128 factory bank never validated')
    if app.count(_verified54)!=1:
        raise SystemExit('STOP: linked original 16KB 128-voice FM1 packed bank missing/duplicated')
    if len(b53._encoded53)!=16:raise SystemExit('STOP: validated sixteen-drum bank incomplete')
    for hit in b53._encoded53:
        if app.count(hit['coded'])!=1:raise SystemExit('STOP: changed drum sample '+hit['file'])
    for sample in base.SOURCE_BANK():
        if app.count(sample['encoded'])!=1:raise SystemExit('STOP: original A/B/C loop changed '+sample['letter'])
    for voice in b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: old factory diagnostic VCED missing')
    for tag in (b'BBOY STARTUP 958',b'SEQ DESKTOP PARITY 958',
                b'FM PERFORMANCE CHORD ARP 958',b'FM VOICE PRIORITY CLEAR 958',
                b'FM FACTORY 128 VOICES 958',b'FM MONO SEQ RULES 957',
                b'BB01 SIXTEEN DRUMS 956',b'MIXER REAL FIVE BUS 956',
                b'MODE STATE LED AUDIT 956',b'DRUM UI STABLE SELECT 955'):
        if app.count(tag)!=1:raise SystemExit('STOP: compiled marker not unique: '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_958',b'IDENTITY FM-1_958'):
        if app.count(tag)!=1:raise SystemExit('STOP: incorrect linked identity: '+repr(tag))
    if app.count(b'FM-1_958')!=2 or b'FM-1_957' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: stale or unsafe firmware identity')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit(f'STOP: insufficient app reserve {free} bytes')
    if meta['ram_data_bss']>98304 or meta['ram_text']>24576:
        raise SystemExit('STOP: RAM/fast-code budget exceeded')
    package,pkgmeta=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta54.fwsc';out.write_bytes(package)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta54_Preflight.txt').write_text(pre.stdout)
    if pre.returncode:out.unlink(missing_ok=True);raise SystemExit('STOP: protected flash/boot preflight failed')
    report=['B-BOY BETA 5.4 - 128 ORIGINAL FM1 FACTORY PATCHES + MONO RULES', '='*66,'',
        f'Candidate: {out}',f'Identity: {PRODUCT}',f'Package SHA256: {pkgmeta["package_sha256"]}',
        f'Package bytes: {len(package)}',f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
        f'Free app tail: {free}',f'RAM data+bss: {meta["ram_data_bss"]} / 98304',
        f'RAM flash code: {meta["ram_text"]} / 24576',f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {pkgmeta["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
        'FM BANK: original recovered FM1 128 DX7 VMEM factory voices / 16384 bytes',
        f'FM BANK: exact pinned original Git blob SHA1: {bank54.GIT_BLOB_SHA1}',
        'FM BANK: 128 voices unpacked losslessly to one 155-byte scratch voice on selection',
        'FM BANK: PRESETS encoder cycles all 128; names show 001..128',
        'FM AUDIO: original six-operator DX engine / dual-voice allocation unchanged',
        'FM MONO: prior 5.3.1 sequencer behaviour preserved; late bb49_mode forward declaration fixed',
        'LCD: fixes 32-bit signed tick deadline starvation after long idle; DMA/audio unchanged',
        'FIX1: #define BB54_FACTORY_COUNT placed before PRESETS selector to compile on pi32v2',
        'FM MIX: Beta5.3 independent FM channel gain and safe 65% default preserved',
        'BB01: sixteen original drums/lane sequencers unaffected',
        'PRESERVED: A/B/C, boot/recovery/flash geometry, mixer/LED logic; LCD DMA unchanged',
        'LIMIT: No persistent patterns/settings. Listening test needed before further FM DSP changes.',
        'DO NOT FLASH until actual compiled FWSC independently reviewed.']
    (base.BUILD/'Beta54_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',out)
    print('Upload FWSC + Beta54_Build_Report.txt + Beta54_Preflight.txt before flashing.')

if __name__=='__main__':main()
