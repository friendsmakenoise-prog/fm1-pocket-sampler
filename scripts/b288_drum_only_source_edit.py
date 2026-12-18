#!/usr/bin/env python3
"""B288 source transform: CPU0 all FM/Bass, CPU1 only the detached drum bus.

Input MUST already be B284 (B275+B283 R1) source. Does not change the tracked
firmware files, switch power/flash policy, relax worker deadlines or make FWSC.
This transform is a candidate, not functional/hardware proof.
"""
from __future__ import annotations

def once(text: str, old: str, new: str, label: str) -> str:
    n=text.count(old)
    if n!=1:
        raise ValueError(f"STOP B288: {label}: expected one source anchor, found {n}")
    return text.replace(old,new,1)

def region(text: str, first: str, last: str, replacement: str, label: str) -> str:
    if text.count(first)!=1:
        raise ValueError(f"STOP B288: ambiguous {label} opening marker")
    a=text.index(first)
    if last=='\n#endif':
        # B275 introduces internal #ifdef/#endif blocks before the final
        # header guard; the final #endif is the only legal function boundary.
        if not text.endswith('\n#endif\n'):
            raise ValueError(f"STOP B288: {label} missing closing header guard")
        b=text.rfind(last)
    else:
        if text.count(last)!=1:
            raise ValueError(f"STOP B288: ambiguous {label} closing marker")
        b=text.index(last,a+len(first))
    if b<=a:raise ValueError(f"STOP B288: {label} marker order")
    return text[:a]+replacement+text[b:]

def transform(main: str, transport: str, render: str, entry: str) -> tuple[str,str,str,str]:
    # The drum snapshot/live-state commit and original local drum fallback are
    # intentionally kept from B275. CPU0 still performs ALL FM/Bass renders.
    for marker in ('void b275_snapshot(void)','void b275_worker(void)',
                   'static void b275_commit(void)','b275_snapshot();',
                   'if(b275_status==B250_DONE)b275_commit();'):
        if marker not in main:raise ValueError('STOP B288: detached drum path lost '+marker)
    render=once(render,
        'typedef struct { bb_msfa_voice_t voice[3]; int32_t out[3][64]; bb_msfa_scratch_t scratch; } b250_batch;',
        '''/* B288 detached 64-frame drum bus: no FM voice state/output on CPU1.
 * Keep scratch.bus1 ABI used by B275 mixer, but allocate only 256 bytes. */
typedef struct { struct { int32_t bus1[64]; } scratch; } b250_batch;''',
        'worker batch geometry')
    render=once(render,
        '_Static_assert(sizeof(bb_msfa_voice_t)==472 && sizeof(b250_batch)==2696,"FM846 ABI");',
        '_Static_assert(sizeof(bb_msfa_voice_t)==472 && sizeof(b250_batch)==256,"B288 drum-only ABI");',
        'batch size')
    render=once(render,
        '_Static_assert(_Alignof(bb_msfa_voice_t)>=4 && offsetof(b250_batch,out)%4==0,"word alignment");',
        '_Static_assert(_Alignof(bb_msfa_voice_t)>=4 && offsetof(b250_batch,scratch.bus1)%4==0,"B288 bus alignment");',
        'drum output alignment')
    # B265 diagnostic overlay compiles without B275_REVIEW_DRUM.
    # These declarations still need to be visible in its translation unit
    # because b250_input/output are unconditionally defined below.
    render=once(render,
        '#ifdef B275_REVIEW_DRUM\nextern void b275_worker(void);\nextern uint32_t b275_input_digest(uint32_t h),b275_output_digest(uint32_t h);\n#endif',
        '#ifdef B275_REVIEW_DRUM\nextern void b275_worker(void);\n#endif\nextern uint32_t b275_input_digest(uint32_t h),b275_output_digest(uint32_t h);',
        'digest declarations visible to auto overlay')
    render=region(render,
        'static inline uint32_t b250_input(const b250_batch *b)',
        'static inline void b250_voice(',
        '''/* Worker reads the B275 detached snapshot, never FM voice state. */
static inline uint32_t b250_input(const b250_batch *b){
    (void)b;
    return b275_input_digest(2166136261u);
}
static inline uint32_t b250_output(const b250_batch *b){
    (void)b;
    /* b275_output_digest already incorporates the drum input snapshot. */
    return b275_output_digest(2166136261u);
}
''', 'drum-only transport digest')
    render=region(render,
        'static inline void b250_worker(',
        '/* A transport may not return QUIESCENT',
        '', 'remove remote FM worker')
    render=region(render,
        'static inline int b250_render(',
        '\n#endif',
        '''/* Submit drum snapshot to CPU1 while CPU0 renders all six FM voices
 * and Bass locally. Joined detached drum state is committed by the unchanged
 * B275 caller only on authenticated DONE; otherwise its original serial drum
 * mixer runs. Never use an unparked worker's shared output. */
static inline int b250_render(b250_link *link,bb_msfa_voice_t *v[7],int32_t *o[7]){
    int sent=0;
    if(link){
        sent=link->submit(link->ctx,b250_input(link->batch));
        if(sent<0)return B250_FATAL;
    }
    /* B288 R1: only a bounded part of the CPU0 render may overlap CPU1.
     * Joining after all seven voices can miss JOB_TICKS even if CPU1 finished
     * correctly. Keep the 1ms guard intact and complete remaining FM locally
     * after a verified join/retirement. No timer or fault policy relaxation. */
    b250_voice(v[0],o[0]);
    int result=B250_QUIESCENT;
    if(sent){
        uint32_t digest=0;
        result=link->join(link->ctx,&digest);
        if(result==B250_FATAL)return B250_FATAL;
        if(result==B250_DONE && digest!=b250_output(link->batch)){
            /* Preserve B283 first-fault evidence before safe retirement. */
            extern void b283_note_digest(void);
            b283_note_digest();
            if(!link->retire(link->ctx))return B250_FATAL;
            result=B250_QUIESCENT;
        }
        if(result!=B250_DONE && result!=B250_QUIESCENT)
            return B250_FATAL;
    }
    for(unsigned i=1u;i<7u;i++)b250_voice(v[i],o[i]);
    return result;
}
''', 'local seven-voice CPU0 render')
    transport=once(transport,
        '''    b250_worker(&b251_batch);
#ifdef B275_REVIEW_DRUM
    b275_worker(); /* FM scratch is dead here; drum result uses bus1[0..63]. */
#endif''',
        '''    /* B288: CPU1 runs drums ONLY; CPU0 renders six FM voices + Bass. */
    b275_worker();''',
        'CPU1 compute')
    entry=once(entry,
        'b251_batch:\n    .space 2696',
        'b251_batch:\n    .space 256',
        'assembler-owned shared batch bytes')
    if 'b283_note_digest' not in transport or 'b283_note_digest' not in render:
        raise ValueError('STOP B288: B283 diagnostic retired unexpectedly')
    if '#define JOB_TICKS 24000u' not in transport or '#define HALF_TICKS 120000u' not in transport:
        raise ValueError('STOP B288: worker timing policy changed')
    if 'b250_worker(' in transport or 'b250_worker(' in render:
        raise ValueError('STOP B288: FM worker still referenced on CPU1')
    if 'b250_copy(&b->voice' in render or 'b->out' in render:
        raise ValueError('STOP B288: FM remote copy retained')
    if render.count('b250_voice(v[0],o[0]);')!=1 or render.count('for(unsigned i=1u;i<7u;i++)b250_voice(v[i],o[i]);')!=1:
        raise ValueError('STOP B288: not all voices render on CPU0')
    if not (render.index('b250_voice(v[0],o[0]);') < render.index('link->join(link->ctx,&digest)') < render.index('for(unsigned i=1u;i<7u;i++)')):
        raise ValueError('STOP B288: unsafe late job join after full CPU0 render')
    if entry.count('    .space 256')!=2:
        # One 256B upper stack area and one exactly 256B worker output bus.
        raise ValueError('STOP B288: unexpected assembler 256B sections')
    return main,transport,render,entry
