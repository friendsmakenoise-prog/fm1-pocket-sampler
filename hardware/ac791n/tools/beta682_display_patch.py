"""Beta 6.8 FIX2C (979): isolated drum-pad nav and FM caption display patch.

After validated Beta 6.8 FIX1 generation. Avoid all clock, DSP, voice, note,
sequencer storage and recovery changes. Visual-only; strict source fingerprints.
"""
from __future__ import annotations
import re
from beta68_header_patch import _function, validate as validate68

BASE = 'FM-1_978'
IDENTITY = 'FM-1_979'
DR_MARKER = 'DR PAD NAV 979'
FM_MARKER = 'FM CAPTION HIDDEN 979'
DR_SIG = 'static void bb52_render(uint16_t *px,uint32_t sy)'


def _drum_definition(src: str) -> tuple[int, int, str]:
    """Locate the sole C definition, not the inherited forward prototype.

    The real Beta 5.2+ firmware has BOTH `static void bb52_render(...);`
    and `static void bb52_render(...){...}`. The inherited Beta68 `_function`
    demands that the signature occur only once, so using it on the entire C
    file incorrectly STOPs even though the renderer is unambiguous.
    """
    defs=list(re.finditer(r'(?m)^[ \t]*'+re.escape(DR_SIG)+r'\s*\{',src))
    decls=list(re.finditer(r'(?m)^[ \t]*'+re.escape(DR_SIG)+r'\s*;',src))
    if len(defs)!=1 or len(decls)>1 or len(defs)+len(decls)!=src.count(DR_SIG):
        raise SystemExit('STOP: FIX2 expected exactly one drum renderer definition'
                         ' with at most one forward declaration')
    # Only the definition-bearing tail is passed to the proven brace parser.
    # The original declaration is not rewritten or removed.
    start=src.index(DR_SIG,defs[0].start())
    ra,rb,body=_function(src[start:],DR_SIG)
    if ra!=0 or not body.startswith(DR_SIG):
        raise SystemExit('STOP: FIX2 drum definition scan failed')
    return start,start+rb,body
DR_HEADER_OLD = '''    bb903_rect(px,sy,0,0,240,5,BB_GREEN);
    bb903_text(px,sy,8,9,"DR SEQ",BB_GREEN,2);
    bb903_text(px,sy,90,12,bb52_pad_labels[p],BB_CYAN,1);
    bb903_text(px,sy,155,12,bpm,BB_WHITE,1);
    bb903_text(px,sy,185,12,bb430_seq_running?"PLAY":"STOP",BB_YELLOW,1);
    bb903_text(px,sy,215,12,bb440_rec_label(),rec,1);'''
DR_HEADER_NEW = '''    /* Compact standard top header: selected drum voice, BPM, transport and REC. */
    bb903_rect(px,sy,0,0,240,5,BB_GREEN);
    bb903_text(px,sy,8,9,"SEQ",BB_GREEN,2);
    bb903_text(px,sy,50,12,"DR",BB_CYAN,1);
    bb903_text(px,sy,69,12,bb52_pad_labels[p],BB_CYAN,1);
    bb903_text(px,sy,109,12,bpm,BB_WHITE,1);
    bb903_text(px,sy,129,12,"BPM",BB_DIM,1);
    bb903_text(px,sy,155,12,bb440_countin_active?"COUNT":
        (bb430_seq_running?"PLAY":"STOP"),
        (bb430_seq_running||bb440_countin_active)?BB_YELLOW:BB_DIM,1);
    bb903_text(px,sy,192,12,bb440_rec_label(),rec,1);'''
# Each drum pad has an independent grid, can extend to 128 steps over four
# bars (1/32). Use three-digit counters; never silently wrap values at 99.
DR_NAV = '''    /* Drum pads are independent 1-4 bar lanes; each may contain 128 steps.
     * Follow the selected pad, NOT the generic DR track length/step count. */
    {
        uint32_t bb682_count=bb52_steps(p);
        uint32_t bb682_current=bb430_seq_running?
           bb52_current_step(p,bb440_transport_tick):edit;
        uint32_t bb682_tick=bb430_seq_running?
           bb440_transport_tick%bb52_period():bb52_step_tick(p,edit);
        uint32_t bb682_bar=bb682_tick/BB52_TICKS_BAR+1u;
        char bb682_cb[3],bb682_tb[3],bb682_cs[4],bb682_ts[4],bb682_es[4];
        if(!bb682_count || bb682_count>128u || !bb52_bars ||
           bb52_bars>4u || edit>=bb682_count || bb682_current>=bb682_count)
            return; /* fail closed if an inherited lane invariant is broken */
        bb682_number2(bb682_cb,bb682_bar);
        bb682_number2(bb682_tb,(uint32_t)bb52_bars);
        bb40_num3(bb682_cs,bb682_current+1u);
        bb40_num3(bb682_ts,bb682_count);
        bb40_num3(bb682_es,edit+1u);
        bb903_text(px,sy,8,29,"BAR",BB_DIM,1);
        bb903_text(px,sy,31,29,bb682_cb,BB_YELLOW,1);
        bb903_text(px,sy,45,29,"/",BB_DIM,1);
        bb903_text(px,sy,53,29,bb682_tb,BB_WHITE,1);
        bb903_text(px,sy,88,29,"STEP",BB_DIM,1);
        bb903_text(px,sy,123,29,bb682_cs,BB_YELLOW,1);
        bb903_text(px,sy,144,29,"/",BB_DIM,1);
        bb903_text(px,sy,152,29,bb682_ts,BB_WHITE,1);
        bb903_text(px,sy,185,29,"E",BB_CYAN,1);
        bb903_text(px,sy,195,29,bb682_es,BB_CYAN,1);
    }
'''
NUMBER2 = '''/* FIX2C: two digit pad bar counter. Three digit note and edit counters
 * use the pre-existing bb40_num3 helper; no new event/sequence logic. */
static const char BB682_DRUM_MARKER[] __attribute__((used))="DR PAD NAV 979";
static const char BB682_FM_MARKER[] __attribute__((used))="FM CAPTION HIDDEN 979";
static void bb682_number2(char out[3],uint32_t n)
{
    out[0]=(char)('0'+((n/10u)%10u));
    out[1]=(char)('0'+(n%10u));out[2]=0;
}
'''

# New 979 builder retains all 978 marker labels and their presence tests.
LABELS = ('BBOY STARTUP','SEQ DESKTOP PARITY',
    'FM PERFORMANCE CHORD ARP','FM VOICE PRIORITY CLEAR',
    'FM SIX VOICE SAFE DSP','FM USER CHORD SIX',
    'DRUM LANE REC SAFE','FM SIX VOICE CPU TEST',
    'FM SIX VOICE PEAK','FM DIAG LCD IDLE',
    'FM SIX NOTE CHORD SEQ','FM OCTAVE LIVE MIDI',
    'EXT FM PITCH LIVE DR RESIZE','DR GLO CLEAR UI CLEAN',
    'LED STABILITY BATTERY HOME','DR PAD LEVEL BAT RIGHT',
    'BASS SEVENTH VOICE','BASS K4 GAIN SAFE',
    'BASS MUSICAL SUSTAIN','BASS SEQ PARITY','BASS SEQ PLAYHEAD',
    'SEQ NAV HEADER')


def patch(src: str) -> str:
    validate68(src)  # parent FIX1 must remain intact BEFORE altering identity
    if src.count(BASE)<1 or IDENTITY in src or DR_MARKER in src:
        raise SystemExit('STOP: FIX2 wrong base or patch applied twice')
    a,b,dr=_drum_definition(src)
    if dr.count(DR_HEADER_OLD)!=1 or dr.count('    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){')!=1:
        raise SystemExit('STOP: FIX2 drum-pad renderer/header is not expected 6.8 version')
    # Only TWO alterations are authorised, irrespective of how the inherited
    # pad engine happens to spell its paging, grid or event-count expressions:
    # replace the known top display block and prepend nav immediately before
    # the already-matched 4x16 grid. Compare the *entire* original function to
    # the inverse of those two edits. That protects every remaining statement
    # (including all original grid and tools) byte-for-byte, without inventing
    # brittle historical string requirements that aren't present on the Mac.
    anchor='    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){'
    original_dr=dr
    dr=dr.replace(DR_HEADER_OLD,DR_HEADER_NEW,1)
    dr=dr.replace(anchor,DR_NAV+anchor,1)
    if (dr.count(DR_NAV)!=1 or dr.count(DR_HEADER_NEW)!=1 or
        dr.replace(DR_NAV,'',1).replace(DR_HEADER_NEW,DR_HEADER_OLD,1)!=original_dr):
        raise SystemExit('STOP: FIX2C drum renderer edits exceeded authorised display scope')
    src=src[:a]+dr+src[b:]
    a,_,_=_drum_definition(src)
    src=src[:a]+NUMBER2+'\n'+src[a:]
    _drum_definition(src)  # function and original forward declaration survive
    # Update exactly the 978 feature stamps; all other source material remains.
    for label in LABELS:
        old='"'+label+' 978"';new='"'+label+' 979"'
        if src.count(old)!=1 or new in src:
            raise SystemExit('STOP: FIX2 unexpected inherited feature marker '+label)
        src=src.replace(old,new,1)
    n=src.count(BASE)
    src=src.replace(BASE,IDENTITY)
    if not n or src.count(IDENTITY)!=n or BASE in src:
        raise SystemExit('STOP: FIX2 firmware identity transformation failed')
    validate(src)
    return src


def validate(src: str) -> None:
    if BASE in src or IDENTITY not in src or src.count('"'+DR_MARKER+'"')!=1 or src.count('"'+FM_MARKER+'"')!=1:
        raise SystemExit('STOP: FIX2 source identity/feature markers failed')
    _,_,dr=_drum_definition(src)
    _,_,native=_function(src,'static void bb430_render_seq(uint16_t *px,uint32_t sy)')
    _,_,bass=_function(src,'static void bb65_render_seq(uint16_t *px,uint32_t sy)')
    for term in ('bb52_steps(p)', 'bb682_count>128u',
                 'bb682_current+1u','bb52_current_step(p,bb440_transport_tick)',
                 'bb682_number2(bb682_cb,bb682_bar)',
                 'bb903_text(px,sy,88,29,"STEP"',
                 'bb903_text(px,sy,185,29,"E"'):
        if term not in dr:raise SystemExit('STOP: FIX2 missing independent pad nav '+term)
    if DR_HEADER_OLD in dr or '"DR SEQ"' in dr:
        raise SystemExit('STOP: FIX2 stale drum title or overlapping header')
    if 'bb903_text(px,sy,8,29,"BAR"' not in native or 'bb903_text(px,sy,8,29,"BAR"' not in bass:
        raise SystemExit('STOP: FIX2 disturbed inherited native/Bass navigation')
    if src.count('#define BB431_SEQ_HEADER_MASK 0x0003u')!=1:
        raise SystemExit('STOP: FIX2 lost two-strip live counter fix')
    for label in LABELS:
        if src.count('"'+label+' 979"')!=1:
            raise SystemExit('STOP: FIX2 stale/duplicate marker '+label)


def hide_fm_caption(app: bytes) -> bytes:
    """Exact one literal, one bounded UI-data replacement, after link checks.

    Historical POLY 6 NOTES label overlaps updated synth/SEQ layout; this
    change suppresses only displayed text, never FM DSP, polyphony or code.
    The original C/linker may pool this legacy label: operate on verified
    NUL-terminated caption bytes without assuming neighbouring rodata order.
    """
    needle=b'POLY 6 NOTES\x00'
    if app.count(needle)!=1 or b'POLY 2 NOTES\x00' in app:
        raise SystemExit('STOP: FIX2 unexpected old FM UI caption multiplicity')
    offset=app.index(needle)
    out=bytearray(app)
    out[offset:offset+len(needle)]=b'\x00'*len(needle)
    changed=[i for i in range(offset,offset+len(needle)) if out[i]!=app[i]]
    if not changed or len(out)!=len(app) or out.count(needle)!=0:
        raise SystemExit('STOP: FIX2 FM caption removal failed')
    # No changes outside the verified rodata caption region.
    if bytes(out[:offset])!=app[:offset] or bytes(out[offset+len(needle):])!=app[offset+len(needle):]:
        raise SystemExit('STOP: FIX2 altered bytes outside FM caption')
    return bytes(out)
