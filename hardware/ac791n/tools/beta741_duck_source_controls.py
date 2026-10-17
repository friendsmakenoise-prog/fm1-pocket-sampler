"""FM-1_756 Beta 7.4.1 — visible duck trigger source selection, UI only.

Patches exactly the independently audited FM-1_755 generated source; no DSP,
sequencer, project-format, persistence, or flash-write changes.
"""
from __future__ import annotations
import hashlib
PARENT_SHA = 'ef6526dd151def1f64d4834fee34d2762f5760c3c3e8ba30c39ee09481da2d65'
MARKER = 'BB741 DUCK SOURCE UI 756'
def sha(value: str | bytes) -> str:
    return hashlib.sha256(value if isinstance(value,bytes) else value.encode()).hexdigest()

REPLACEMENTS = (
('static uint8_t bb74_duck_attack=10u,bb74_duck_release=120u;\n', '''static uint8_t bb74_duck_attack=10u,bb74_duck_release=120u;
/* Duck source is a visible drum-key number 0..15 (P01..P16), NOT an internal
 * BB52 pad number. Map via BB432_DRUM_KEY_TO_PAD when adding duck audio DSP. */
static const char BB741_MARKER[] __attribute__((used))="BB741 DUCK SOURCE UI 756";
'''),
('''        if(bb74_layer==BB74_DUCK){
            delta=fm1_in.enc_steps[BB40_ENC_PRESETS];
            if(delta){next=(int32_t)bb74_duck_source+(delta>0?1:15);
                bb74_duck_source=(uint8_t)(next%16);bb903_mark_full();}
        }
''','''        if(bb74_layer==BB74_DUCK){
            /* Rotate through the 16 drum keys in their playable/displayed
             * order, including multi-detent input and reverse wrap. */
            delta=fm1_in.enc_steps[BB40_ENC_PRESETS];
            if(delta){
                next=((int32_t)bb74_duck_source+delta)%16;
                if(next<0)next+=16;
                bb74_duck_source=(uint8_t)next;
                bb903_mark_full();
            }
        }
'''),
('''    if(bb74_repeat_div){
        bb903_text(px,sy,8,209,"REPEAT",BB_YELLOW,1);
        bb903_text(px,sy,85,209,rates[bb74_repeat_div],BB_YELLOW,1);
    }else bb903_text(px,sy,8,209,"LO MUTES / HI REPEAT KEYS",BB_GREEN,1);
    bb903_text(px,sy,8,225,"UI TEST ONLY - FX DSP INACTIVE",BB_RED,1);
''','''    if(bb74_layer==BB74_DUCK){
        /* Show PRESETS source number and matching DRUM pad name without
         * disturbing the six faders or the high-key beat-repeat indicator. */
        bb903_text(px,sy,8,209,"DUCK SRC",BB_CYAN,1);
        /* Two-digit label agrees with DRUM P01..P16 and desktop Project UI. */
        {char src_id[3];bb682_number2(src_id,(uint32_t)bb74_duck_source+1u);
         bb903_text(px,sy,71,209,"P",BB_WHITE,1);
         bb903_text(px,sy,78,209,src_id,BB_WHITE,1);}
        bb903_text(px,sy,100,209,
            bb52_pad_labels[BB432_DRUM_KEY_TO_PAD[bb74_duck_source]],BB_GREEN,1);
        if(bb74_repeat_div){
            bb903_text(px,sy,168,209,"REP",BB_YELLOW,1);
            bb903_text(px,sy,193,209,rates[bb74_repeat_div],BB_YELLOW,1);
        }
        bb903_text(px,sy,8,225,"PRE=SRC / UI ONLY - FX INACTIVE",BB_RED,1);
    }else{
        if(bb74_repeat_div){
            bb903_text(px,sy,8,209,"REPEAT",BB_YELLOW,1);
            bb903_text(px,sy,85,209,rates[bb74_repeat_div],BB_YELLOW,1);
        }else bb903_text(px,sy,8,209,"LO MUTES / HI REPEAT KEYS",BB_GREEN,1);
        bb903_text(px,sy,8,225,"UI TEST ONLY - FX DSP INACTIVE",BB_RED,1);
    }
'''))

def patch(source: str)->str:
    if sha(source)!=PARENT_SHA:raise ValueError('STOP: not independently audited FM-1_755 source')
    updated=source
    for i,(old,new) in enumerate(REPLACEMENTS):
        if updated.count(old)!=1:raise ValueError(f'STOP: 7.4.1 anchor {i} count {updated.count(old)}')
        updated=updated.replace(old,new,1)
    if updated.count(MARKER)!=1:raise ValueError('STOP: 7.4.1 marker duplicated or missing')
    return updated

def shadow(source: str)->str:
    updated=source
    for i,(old,new) in reversed(list(enumerate(REPLACEMENTS))):
        if updated.count(new)!=1:raise ValueError(f'STOP: 7.4.1 reverse anchor {i} mismatch')
        updated=updated.replace(new,old,1)
    if sha(updated)!=PARENT_SHA:raise ValueError('STOP: reverse does not reconstruct audited 755')
    return updated
