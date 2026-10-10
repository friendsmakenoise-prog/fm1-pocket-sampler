#!/usr/bin/env python3
"""B-Boy hardware Beta 5.5 -- 4-voice FM pilot / safer DSP / names.

Strict overlay of independently audited and hardware-tested Beta 5.4 FIX1.
The COMPLETE inherited source/stock/sample/voice validity chain runs before edits.
No changes to bootloader, drum samples, sampler, drum sequencer, LCD DMA or mixer.
Target firmware is a candidate until user's JieLi build and independent audit.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, subprocess, sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P54=HERE/'build_beta54.py'
if not P54.is_file():raise SystemExit('STOP: require working Beta 5.4 FIX1 source patch first')
spec=importlib.util.spec_from_file_location('bboy_beta54_banked',P54)
b54=importlib.util.module_from_spec(spec);spec.loader.exec_module(b54)
base=b54.base
b53=b54.b53
PRODUCT='FM-1_959'
MIN_FREE_APP=16384
MAX_RAM_DATA=98304
MAX_RAM_FAST=24576

VOICE_GLOBALS=r'''/* B-BOY 5.5: experimental four independent MSFA envelopes/oscillators.
 * Each voice is computed serially; msfa's scratch buses cannot run in parallel.
 * Keep original bb_voice / bb47_extra_voice for proven single/two voice routes. */
static const char BB55_FM_MARKER[] __attribute__((used))="FM FOUR VOICE SAFE DSP 959";
#define BB55_POLY_VOICES 4u
#define BB55_VOICE_RAMP 64u
static bb_msfa_voice_t bb55_voice3,bb55_voice4;
static int32_t bb55_block3[BB_MSFA_N],bb55_block4[BB_MSFA_N];
static uint8_t bb55_key[BB55_POLY_VOICES]={255u,255u,255u,255u};
static uint32_t bb55_epoch,bb55_release_epoch[BB55_POLY_VOICES];
static int32_t bb55_last_sample[BB55_POLY_VOICES],bb55_old_sample[BB55_POLY_VOICES];
static uint8_t bb55_fade_left[BB55_POLY_VOICES];
static bb_msfa_voice_t *const bb55_voice[BB55_POLY_VOICES]={
    &bb_voice,&bb47_extra_voice,&bb55_voice3,&bb55_voice4
};
'''

POLY_OFF=r'''static __attribute__((noinline,used)) void bb47_poly_all_off(uint32_t notes)
{
    uint32_t i;
    for(i=0u;i<BB55_POLY_VOICES;i++){
        if(bb55_key[i]<27u){
            if(i==0u)bb_fm_note_off_key(bb55_key[i]);
            else bb_msfa_voice_keyup(bb55_voice[i]);
        }
        bb55_key[i]=255u;
        bb55_fade_left[i]=0u;
        bb55_release_epoch[i]=++bb55_epoch;
    }
    bb47_primary_key=0xFFu;bb47_second_key=0xFFu;
    bb47_poly_prev_notes=notes;
}
'''

POLY_KEYS=r'''static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)
{
    uint32_t i,k,press=notes&~bb47_poly_prev_notes;
    /* Remove pitches that leave the selected (maximum four) voice set.
     * Always release the previous envelope before its slot is reassigned. */
    for(i=0u;i<BB55_POLY_VOICES;i++)if(bb55_key[i]<27u &&
       !(notes&(1u<<bb55_key[i]))){
        if(i==0u)bb_fm_note_off_key(bb55_key[i]);
        else bb_msfa_voice_keyup(bb55_voice[i]);
        bb55_key[i]=255u;
        bb55_release_epoch[i]=++bb55_epoch;
    }
    for(k=0u;k<27u;k++)if(press&(1u<<k)){
        uint32_t pick=BB55_POLY_VOICES,age=0xFFFFFFFFu;
        /* A still-held key is never stolen. Prefer fully inactive slots;
         * otherwise reuse the oldest already-released voice with 64-sample
         * continuity ramp. No dynamic allocation or heap calls. */
        for(i=0u;i<BB55_POLY_VOICES;i++)if(bb55_key[i]==255u &&
           !bb_msfa_voice_active(bb55_voice[i])){pick=i;break;}
        if(pick==BB55_POLY_VOICES){
            for(i=0u;i<BB55_POLY_VOICES;i++)if(bb55_key[i]==255u &&
               bb55_release_epoch[i]<=age){pick=i;age=bb55_release_epoch[i];}
        }
        if(pick==BB55_POLY_VOICES)continue; /* fully held four-note chord */
        bb55_old_sample[pick]=bb55_last_sample[pick];
        bb55_fade_left[pick]=bb_msfa_voice_active(bb55_voice[pick])?BB55_VOICE_RAMP:0u;
        if(pick==0u)bb_fm_start_now(k);
        else bb_msfa_voice_init(bb55_voice[pick],bb54_voice_data(),
                                (uint8_t)(53u+k),100u);
        bb55_key[pick]=(uint8_t)k;
    }
    bb47_primary_key=bb55_key[0];bb47_second_key=bb55_key[1];
    bb47_poly_prev_notes=notes;
}
'''

PRIORITY=r'''static __attribute__((noinline,used)) uint32_t bb50_priority_mask(uint32_t physical,uint32_t sequenced)
{
    uint32_t requested=(physical|sequenced)&0x07FFFFFFu;
    uint32_t starts=requested&~bb50_prev_requested;
    uint32_t selected=0u,k,count=0u,choice,stamp;
    for(k=0u;k<27u;k++)if(starts&(1u<<k))bb50_note_epoch[k]=++bb50_epoch;
    bb50_prev_requested=requested;
    for(k=0u;k<27u;k++)if(requested&(1u<<k))++count;
    if(count<=BB55_POLY_VOICES)return requested;
    /* Protect the first physically held pitch. All remaining slots go to
     * newest notes. MONO already provides a one-note physical/SEQ mask. */
    for(k=0u;k<27u;k++)if(physical&(1u<<k)){
        selected|=1u<<k;break;
    }
    while(1){
        uint32_t filled=0u;
        for(k=0u;k<27u;k++)if(selected&(1u<<k))++filled;
        if(filled>=BB55_POLY_VOICES)break;
        choice=27u;stamp=0u;
        for(k=0u;k<27u;k++)if((requested&(1u<<k))&&!(selected&(1u<<k))){
            if(choice==27u || bb50_note_epoch[k]>stamp){
                choice=k;stamp=bb50_note_epoch[k];
            }
        }
        if(choice==27u)break;
        selected|=1u<<choice;
    }
    return selected;
}
'''

FM_RENDER=r'''static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)
{
    uint32_t b,i,pos=0u,j,active;
    const int32_t master=(int32_t)bb_master_q12;
    for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++){
        uint8_t handoff=(uint8_t)(bb_mono_handoff_pending&&bb_pending_key<27u);
        if(handoff && !bb_msfa_voice_active(&bb_voice)){
            bb_fm_commit_pending();handoff=0u;
        }
        if(bb_msfa_voice_active(&bb_voice))bb_msfa_voice_compute(&bb_voice,bb_msfa_block);
        else for(i=0u;i<BB_MSFA_N;i++)bb_msfa_block[i]=0;
        if(bb_msfa_voice_active(&bb47_extra_voice))bb_msfa_voice_compute(&bb47_extra_voice,bb47_extra_block);
        else for(i=0u;i<BB_MSFA_N;i++)bb47_extra_block[i]=0;
        if(bb_msfa_voice_active(&bb55_voice3))bb_msfa_voice_compute(&bb55_voice3,bb55_block3);
        else for(i=0u;i<BB_MSFA_N;i++)bb55_block3[i]=0;
        if(bb_msfa_voice_active(&bb55_voice4))bb_msfa_voice_compute(&bb55_voice4,bb55_block4);
        else for(i=0u;i<BB_MSFA_N;i++)bb55_block4[i]=0;
        active=(uint32_t)bb_msfa_voice_active(&bb_voice)+
               (uint32_t)bb_msfa_voice_active(&bb47_extra_voice)+
               (uint32_t)bb_msfa_voice_active(&bb55_voice3)+
               (uint32_t)bb_msfa_voice_active(&bb55_voice4);
        /* Avoid summing four hot 6-op carriers at full gain. Soft musical
         * headroom is applied here BEFORE the 24-bit output clip/mixer. */
        for(i=0u;i<BB_MSFA_N;i++,pos++){
            int32_t raw[BB55_POLY_VOICES]={
                bb_msfa_block[i]>>BB_MSFA_OUTPUT_SHIFT,
                bb47_extra_block[i]>>BB_MSFA_OUTPUT_SHIFT,
                bb55_block3[i]>>BB_MSFA_OUTPUT_SHIFT,
                bb55_block4[i]>>BB_MSFA_OUTPUT_SHIFT};
            int64_t sum=0;
            for(j=0u;j<BB55_POLY_VOICES;j++){
                int64_t v=(int64_t)raw[j];
                if(bb55_fade_left[j]){
                    uint32_t rem=(uint32_t)bb55_fade_left[j];
                    v=(v*(int64_t)(BB55_VOICE_RAMP-rem)+
                      (int64_t)bb55_old_sample[j]*(int64_t)rem)/(int64_t)BB55_VOICE_RAMP;
                    --bb55_fade_left[j];
                }
                bb55_last_sample[j]=raw[j];
                sum+=v;
            }
            if(handoff){
                sum=(sum*(int64_t)(BB_MONO_XFADE_SAMPLES - i))>>BB_MSFA_LG_N;
            }
            /* One note keeps full punch; chords receive progressive headroom. */
            if(active==2u)sum=(sum*3)/4;
            else if(active==3u)sum=(sum*3)/5;
            else if(active>=4u)sum=sum/2;
            /* Keep the full original five-bus audio route. Only the FM
             * voice sum above differs from Beta5.4; each other source uses
             * its inherited synthesis/mixer/level and mute implementation. */
            if(sum>0x7FFFFFLL)sum=0x7FFFFFLL;
            if(sum<(-0x800000LL))sum=-0x800000LL;
            int32_t s=bb53_gain_i32((int32_t)sum,3u);
            s=bb_sample_mix_one(s);
            s=bb440_click_mix_one(s);
            s=bb_chop_mix_one(s);
            s=bb40_preview_mix_one(s);
            s=(int32_t)(((int64_t)s*(int64_t)master)>>12);
            s=bb_clip24(s);
            out[2u*pos]=s;
            out[2u*pos+1u]=s;
        }
        if(handoff)bb_fm_commit_pending();
    }
}
'''

# Low-level C DSP wrap guards.  Use defined 32-bit modulo arithmetic for
# oscillator PHASE offsets, saturating adds for the shared modulation buses,
# and wide feedback accumulation (strong original factory sounds trigger both).
DSP_SAT='''static int32_t bb55_sat_add(int32_t a,int32_t b)
{
    int64_t s=(int64_t)a+(int64_t)b;
    if(s>2147483647LL)return 2147483647;
    if(s<(-2147483647LL-1LL))return (-2147483647-1);
    return (int32_t)s;
}
'''


def patch_dsp(core:str)->str:
    if 'bb55_sat_add' in core:raise SystemExit('STOP: Beta55 DSP already applied')
    core=b53.once(core,'static void bb_kernel(int32_t *output,',DSP_SAT+'\nstatic void bb_kernel(int32_t *output,','DSP saturating adder placement')
    # All three native FM oscillator kernels have the same accumulator idiom.
    old='if (add) output[i] += y1; else output[i] = y1;'
    if core.count(old)!=2:raise SystemExit('STOP: expected exactly two pure/modulation output accumulators')
    core=core.replace(old,'if (add) output[i] = bb55_sat_add(output[i],y1); else output[i] = y1;')
    old='if (add) output[i] += y; else output[i] = y;'
    core=b53.once(core,old,'if (add) output[i] = bb55_sat_add(output[i],y); else output[i] = y;','feedback output sat')
    core=b53.once(core,'bb_sin_lookup(phase + input[i]);',
        'bb_sin_lookup((int32_t)((uint32_t)phase+(uint32_t)input[i]));','defined modulation phase wrap')
    core=b53.once(core,'scaled_fb = (y0 + y) >> (fb_shift + 1);',
        'scaled_fb = (int32_t)(((int64_t)y0+(int64_t)y) >> (fb_shift+1));','wide feedback accumulation')
    core=b53.once(core,'bb_sin_lookup(phase + scaled_fb);',
        'bb_sin_lookup((int32_t)((uint32_t)phase+(uint32_t)scaled_fb));','defined feedback phase wrap')
    return core


def patch_source(src:str)->str:
    if src.count('"BBOY STARTUP 958"')!=1 or src.count('"FM FACTORY 128 VOICES 958"')!=1:
        raise SystemExit('STOP: Beta55 requires validated 5.4 FIX1 generated C source')
    if 'FM FOUR VOICE SAFE DSP 959' in src:raise SystemExit('STOP: Beta55 already applied')
    for old,new in (( '"BBOY STARTUP 958"','"BBOY STARTUP 959"'),
       ('"SEQ DESKTOP PARITY 958"','"SEQ DESKTOP PARITY 959"'),
       ('"FM PERFORMANCE CHORD ARP 958"','"FM PERFORMANCE CHORD ARP 959"'),
       ('"FM VOICE PRIORITY CLEAR 958"','"FM VOICE PRIORITY CLEAR 959"')):
        src=b53.once(src,old,new,'5.5 marker promotion')
    n=src.count('FM-1_958')
    if n<1 or 'FM-1_959' in src:raise SystemExit('STOP: Beta55 malformed prior identity')
    src=src.replace('FM-1_958','FM-1_959')
    if src.count('FM-1_959')!=n:raise SystemExit('STOP: Beta55 identity incomplete')
    # Insert global voice storage before all audio/keyboard calls and source
    # both original MSFA voice slots by their exact existing declarations.
    src=b53.once(src,'static int32_t bb47_extra_block[BB_MSFA_N];',
        'static int32_t bb47_extra_block[BB_MSFA_N];\n'+VOICE_GLOBALS,
        'early third/fourth FM voice state')
    src=b53.swap_function(src,
        'static __attribute__((noinline,used)) void bb47_poly_all_off(uint32_t notes)',
        POLY_OFF,'four voice page/navigation note-offs')
    src=b53.swap_function(src,
        'static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)',
        POLY_KEYS,'four voice slot allocator')
    src=b53.swap_function(src,
        'static __attribute__((noinline,used)) uint32_t bb50_priority_mask(uint32_t physical,uint32_t sequenced)',
        PRIORITY,'four-voice priority mask')
    src=b53.swap_function(src,
        'static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)',
        FM_RENDER,'bounded 4-voice synthesis and safe summation')
    # Reset extra voices on panic/stop. Previous cleanup zeros first two only.
    src=b53.edit_function(src,'static __attribute__((noinline,used)) void bb_audio_stop(void)',
        '    bb47_primary_key=0xFFu; bb47_second_key=0xFFu; bb47_poly_prev_notes=0u;',
        '    bb47_primary_key=0xFFu; bb47_second_key=0xFFu; bb47_poly_prev_notes=0u;\n'
        '    for (i=0u;i<sizeof(bb55_voice3);i++) ((uint8_t *)&bb55_voice3)[i]=0u;\n'
        '    for (i=0u;i<sizeof(bb55_voice4);i++) ((uint8_t *)&bb55_voice4)[i]=0u;\n'
        '    for (i=0u;i<BB55_POLY_VOICES;i++){bb55_key[i]=255u;bb55_fade_left[i]=0u;bb55_last_sample[i]=0;}',
        'four voice clean audio shutdown')
    # Note: hardware raster font currently only handles A..Z. The actual
    # original 006 name is mixed case "Organ 2"; normalize LCD glyphs only.
    src=b53.once(src,'bb54_label[i+4u]=(char)b[118u+i];',
        'bb54_label[i+4u]=(char)((b[118u+i]>=97u && b[118u+i]<=122u)?'
        '(b[118u+i]-32u):b[118u+i]);',
        'preserve original bank, show all mixed-case names')
    # Beta 5.4's synth UI still labels its 128 factory presets, but no longer
    # contains the older 4.7 "2-VOICE KEYBED TEST" caption. Modify the ONE
    # already-validated Beta 5.4 synth-page legend, not an obsolete anchor.
    # Scope to the actual render function: don't rewrite an unrelated label.
    src=b53.edit_function(src,'static void bb430_render_synth(uint16_t *px,uint32_t sy)',
        '"PRESETS = 128 FACTORY PATCHES"',
        '"128 PRESETS - 4 VOICE FM"',
        '5.4 synth page capacity caption')
    validate_source(src)
    return src


def validate_source(src:str)->None:
    for marker in ('"BBOY STARTUP 959"','"SEQ DESKTOP PARITY 959"',
        '"FM PERFORMANCE CHORD ARP 959"','"FM VOICE PRIORITY CLEAR 959"',
        '"FM FOUR VOICE SAFE DSP 959"','"FM FACTORY 128 VOICES 958"',
        '"BB01 SIXTEEN DRUMS 956"','"MIXER REAL FIVE BUS 956"',
        '#define BB55_POLY_VOICES 4u','static bb_msfa_voice_t bb55_voice3,bb55_voice4;',
        'bb54_voice_data()','bb55_fade_left',
        'bb55_key[BB55_POLY_VOICES]','"128 PRESETS - 4 VOICE FM"',
        'bb54_label[i+4u]=(char)((b[118u+i]>=97u',
        'bb50_priority_mask(uint32_t physical,uint32_t sequenced)',
        'bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */'):
        if marker not in src:raise SystemExit('STOP: Beta55 generated C missing '+marker)
    if 'FM-1_958' in src or src.count('FM-1_959')<1:raise SystemExit('STOP: wrong Beta55 identity')
    if src.count('"FM FOUR VOICE SAFE DSP 959"')!=1:raise SystemExit('STOP: duplicate Beta55 identity')
    if src.count('static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)')!=1:
        raise SystemExit('STOP: ambiguous final FM mixer')
    if src.count('static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)')!=1:
        raise SystemExit('STOP: ambiguous four voice allocator')
    if src.count('static bb_msfa_voice_t *const bb55_voice[BB55_POLY_VOICES]')!=1:
        raise SystemExit('STOP: voice slot table incorrect')
    # Beta 3.4.1 -> 4.3.2 inherited mono-handoff gate requires this
    # exact expression in the live FM renderer.  Keep the 64-frame fade,
    # and FAIL rather than relaxing the inherited source checker.
    render_sig='static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'
    render_start=src.index(render_sig)
    render_open=src.index('{',render_start+len(render_sig))
    render_end=base._find_matching_brace(src,render_open)+1
    rendered=src[render_start:render_end]
    # Validate the *final* Beta5.5 renderer, not just the earlier source
    # inheritance checks: replacing a whole function must keep ALL audio buses.
    audio_path=(
        'bb53_gain_i32((int32_t)sum,3u)',
        's=bb_sample_mix_one(s);',
        's=bb440_click_mix_one(s);',
        's=bb_chop_mix_one(s);',
        's=bb40_preview_mix_one(s);',
        's=(int32_t)(((int64_t)s*(int64_t)master)>>12);',
        's=bb_clip24(s);',
    )
    if any(rendered.count(tok)!=1 for tok in audio_path) or \
       list(map(rendered.index,audio_path))!=sorted(map(rendered.index,audio_path)):
        raise SystemExit('STOP: Beta55 final 5-bus audio mix path missing or reordered')
    if rendered.count('out[2u*pos]=s;')!=1 or rendered.count('out[2u*pos+1u]=s;')!=1:
        raise SystemExit('STOP: Beta55 final audio output does not use full mix')
    if rendered.count('BB_MONO_XFADE_SAMPLES - i')!=1 or \
       rendered.count('if(handoff)bb_fm_commit_pending();')!=1:
        raise SystemExit('STOP: Beta55 lost inherited mono 64-sample handoff fade')
    if src.index('static bb_msfa_voice_t *const bb55_voice')>src.index('static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'):
        raise SystemExit('STOP: new voices defined after first audio use')



def retain_bb_fm_note_on_linker(linker_path:Path)->str:
    """Retain the inherited real mono note-on entry after 5.5's allocator
    stops referencing it directly. The validated legacy linker symbol gate
    stays active; no C voice logic, old builder, or firmware is modified.
    """
    src=linker_path.read_text()
    original="        KEEP(*(.text.crt0))\n        *(.text*)"
    new="        KEEP(*(.text.crt0))\n        KEEP(*(.text.bb_fm_note_on))\n        *(.text*)"
    if src.count(original)!=1 or "KEEP(*(.text.bb_fm_note_on))" in src:
        raise SystemExit("STOP: Beta55 linker layout changed or FM note-on already retained")
    patched=src.replace(original,new,1)
    if patched.count("KEEP(*(.text.bb_fm_note_on))")!=1:
        raise SystemExit("STOP: Beta55 FM note-on linker retention failed")
    linker_path.write_text(patched)
    return hashlib.sha256(linker_path.read_bytes()).hexdigest()

_old_mat=base.SEED['materialise_beta43']
def materialise_beta55():
    hashes=_old_mat()  # ALL previous exhaustive provenance checks run first
    main=base.GEN/'bboy_beta43.c';src=patch_source(main.read_text());main.write_text(src)
    # Legacy Beta 4.3.2's post-link symbol validation requires this original
    # function. Beta 5.5's four-voice allocator now calls bb_fm_start_now()
    # directly, so --gc-sections would otherwise discard bb_fm_note_on().
    # Preserve it as a real compiled function, not a placeholder or bypass.
    if src.count('static __attribute__((noinline,used)) void bb_fm_note_on(uint32_t key)')!=1:
        raise SystemExit('STOP: Beta55 original mono note-on function lost or ambiguous')
    hashes['app.ld']=retain_bb_fm_note_on_linker(base.GEN/'app.ld')
    core=base.GEN/'bboy_msfa_core.c'
    if not core.is_file():raise SystemExit('STOP: generated FM core missing')
    updated=patch_dsp(core.read_text());core.write_text(updated)
    hashes['bboy_beta43.c']=hashlib.sha256(main.read_bytes()).hexdigest()
    hashes['bboy_msfa_core.c']=hashlib.sha256(core.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta55

# Keep the complete inherited linked-image safety validation unchanged,
# updating only the single expected product identity constant.
_original=base.SEED['build_app']
code=_original.__code__;co=list(code.co_consts);hits=[]
for idx,value in enumerate(co):
    if type(value) is bytes and value==b'FM-1_958':hits.append((idx,None))
    elif type(value) is tuple:hits.extend((idx,j) for j,v in enumerate(value) if type(v) is bytes and v==b'FM-1_958')
if len(hits)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta55 binary identity gate unavailable')
i,j=hits[0]
if j is None:co[i]=b'FM-1_959'
else:
    tmp=list(co[i]);tmp[j]=b'FM-1_959';co[i]=tuple(tmp)
revised=code.replace(co_consts=tuple(co))
if revised.co_code!=code.co_code or revised.co_names!=code.co_names or revised.co_varnames!=code.co_varnames:
    raise SystemExit('STOP: inherited binary validation instructions changed')
func=FunctionType(revised,_original.__globals__,_original.__name__,_original.__defaults__,_original.__closure__)
func.__kwdefaults__=_original.__kwdefaults__
base.SEED['build_app']=func


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();stock=args.stock.expanduser().resolve();raw=stock.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: frozen official stock V15 reference mismatch')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: pinned JieLi cross toolchain unavailable')
    app,meta=base.SEED['build_app']();src=(base.GEN/'bboy_beta43.c').read_text()
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    validate_source(src)
    for token in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if token not in core:raise SystemExit('STOP: compiled FM core overflow guards absent '+token)
    if b54._verified54 is None or app.count(b54._verified54)!=1:
        raise SystemExit('STOP: 128 genuine original preset bytes missing/duplicated')
    if len(b53._encoded53)!=16:raise SystemExit('STOP: validated 16 voice drum pack absent')
    for hit in b53._encoded53:
        if app.count(hit['coded'])!=1:raise SystemExit('STOP: drum sample changed '+hit['file'])
    for item in base.SOURCE_BANK():
        if app.count(item['encoded'])!=1:raise SystemExit('STOP: original A/B/C loop changed '+item['letter'])
    for voice in b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: inherited factory diagnostic voice changed')
    for tag in (b'BBOY STARTUP 959',b'SEQ DESKTOP PARITY 959',
        b'FM PERFORMANCE CHORD ARP 959',b'FM VOICE PRIORITY CLEAR 959',
        b'FM FOUR VOICE SAFE DSP 959',b'FM FACTORY 128 VOICES 958',
        b'FM MONO SEQ RULES 957',b'BB01 SIXTEEN DRUMS 956',b'MIXER REAL FIVE BUS 956'):
        if app.count(tag)!=1:raise SystemExit('STOP: linked Beta55 marker absent/duplicate '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_959',b'IDENTITY FM-1_959'):
        if app.count(tag)!=1:raise SystemExit('STOP: wrong linked app identity '+repr(tag))
    if app.count(b'FM-1_959')!=2 or b'FM-1_958' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: product ID or unsafe ROM entry')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit(f'STOP: insufficient app reserve {free} bytes')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: RAM resource budget overrun')
    package,pkg=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    path=base.BUILD/'FM1_BBoy_Hardware_Beta55.fwsc';path.write_bytes(package)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(path)],capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta55_Preflight.txt').write_text(pre.stdout)
    if pre.returncode:path.unlink(missing_ok=True);raise SystemExit('STOP: stock boot/recovery preflight failed')
    report=['B-BOY BETA 5.5 -- FOUR VOICE FM AND SAFE DSP', '='*58,'',
        f'Candidate: {path}',f'Identity: {PRODUCT}',f'Package SHA256: {pkg["package_sha256"]}',
        f'Package bytes: {len(package)}',f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
        f'Free app tail: {free}',f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {pkg["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
        'FM: four-voice experimental maximum, serial MSFA per voice, two additional static envelopes',
        'FM: held-note protection / oldest released voice reuse / continuity ramp',
        'FM: signed overflow guards for operator sums, modulation phase and feedback',
        'FM: 64-bit four-voice accumulation and dynamic chord headroom before output clipping',
        'FM NAMES: upper-case LCD glyph conversion; exact original 128*128 VMEM bytes unchanged',
        'PRESERVED: 128 original presets, 16 BB01 drums, 16 lanes, A/B/C, mixer, LCD, LED, boot',
        'EXPERIMENTAL: 4 FM voices increases CPU cost; stress-test with sequencer/drums',
        'LIMIT: patterns and settings not persistent across power-off',
        'CANDIDATE ONLY: DO NOT FLASH without independent review.']
    (base.BUILD/'Beta55_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',path)
    print('Upload FWSC + Beta55_Build_Report.txt + Beta55_Preflight.txt before flashing.')

if __name__=='__main__':main()
