"""B-Boy Beta 6.8: strictly scoped legacy five-lane sequencer navigation UI.

Called *after* Beta67 generated and checked its source. No sound, transport,
recording, sample, synth, boot or DMA logic is changed. Strict guards stop
rather than guessing if the inherited renderer changes.
"""
from __future__ import annotations

IDENTITY = 'FM-1_978'
BASE = 'FM-1_977'
FEATURE = 'SEQ NAV HEADER 978'
RENDER_SIG = 'static void bb430_render_seq(uint16_t *px,uint32_t sy)'
MASK_SIG = 'static uint16_t bb431_seq_step_mask(uint32_t step)'


def _function(src: str, sig: str) -> tuple[int, int, str]:
    if src.count(sig) != 1:
        raise SystemExit(f'STOP: Beta68 expected one {sig}, got {src.count(sig)}')
    a = src.index(sig)
    opening = src.find('{', a + len(sig))
    if opening < 0: raise SystemExit('STOP: Beta68 missing function body: '+sig)
    n = 0
    i = opening
    state = 'code'
    while i < len(src):
        c = src[i]; nxt = src[i+1] if i+1 < len(src) else ''
        if state == 'code':
            if c == '/' and nxt == '/': state = 'line'; i += 2; continue
            if c == '/' and nxt == '*': state = 'block'; i += 2; continue
            if c in ('"', "'"): state = c; i += 1; continue
            if c == '{': n += 1
            if c == '}':
                n -= 1
                if n == 0: return a, i+1, src[a:i+1]
        elif state == 'line':
            if c == '\n': state = 'code'
        elif state == 'block':
            if c == '*' and nxt == '/': state = 'code'; i += 2; continue
        else:
            if c == '\\': i += 2; continue
            if c == state: state = 'code'
        i += 1
    raise SystemExit('STOP: Beta68 unterminated C function '+sig)


# Two-digit values match working Bass navigation strip: BAR 01/04, STEP
# 01/64, E01. Retains the inherited top row REC/OVR/WAIT, BPM and transport.
NAV = r'''    /* Beta68 - same musical navigation as Bass 6.7, all A/B/C/FM/DR. */
    {
        uint32_t bb68_t=(uint32_t)bb430_seq_track;
        uint32_t bb68_len=(uint32_t)bb440_seq_length[bb68_t];
        uint32_t bb68_grid=bb440_grid_ticks(bb440_seq_grid[bb68_t]);
        uint32_t bb68_period=bb68_len*bb68_grid;
        uint32_t bb68_local=bb68_period?(bb440_transport_tick%bb68_period):0u;
        uint32_t bb68_bar=(bb68_local/384u)+1u;
        uint32_t bb68_bars=(bb68_period+383u)/384u;
        uint32_t bb68_step=bb430_seq_running?((uint32_t)bb430_seq_step+1u)
                       :((uint32_t)bb440_seq_edit_step[bb68_t]+1u);
        uint32_t bb68_edit=(uint32_t)bb440_seq_edit_step[bb68_t]+1u;
        char bb68_cb[3],bb68_tb[3],bb68_cs[3],bb68_ts[3],bb68_es[3];
        if(!bb68_len || !bb68_grid || bb68_len>64u || !bb68_bars || bb68_bars>99u)
            return; /* inherited bounds are expected; never access out of range */
        if(!bb430_seq_running)bb68_bar=(((bb68_edit-1u)*bb68_grid)/384u)+1u;
        bb68_number2(bb68_cb,bb68_bar);bb68_number2(bb68_tb,bb68_bars);
        bb68_number2(bb68_cs,bb68_step);bb68_number2(bb68_ts,bb68_len);
        bb68_number2(bb68_es,bb68_edit);
        bb903_text(px,sy,8,29,"BAR",BB_DIM,1);
        bb903_text(px,sy,31,29,bb68_cb,BB_YELLOW,1);
        bb903_text(px,sy,45,29,"/",BB_DIM,1);
        bb903_text(px,sy,53,29,bb68_tb,BB_WHITE,1);
        bb903_text(px,sy,105,29,"STEP",BB_DIM,1);
        bb903_text(px,sy,140,29,bb68_cs,BB_YELLOW,1);
        bb903_text(px,sy,154,29,"/",BB_DIM,1);
        bb903_text(px,sy,162,29,bb68_ts,BB_WHITE,1);
        bb903_text(px,sy,194,29,"E",BB_CYAN,1);
        bb903_text(px,sy,205,29,bb68_es,BB_CYAN,1);
    }
'''

NUM2 = '''/* Beta68 compact display numerals (defined before native seq renderer). */
static const char BB68_SEQ_MARKER[] __attribute__((used))="SEQ NAV HEADER 978";
static void bb68_number2(char out[3],uint32_t n)
{
    out[0]=(char)('0'+((n/10u)%10u));
    out[1]=(char)('0'+(n%10u));out[2]=0;
}
'''

# Beta68 FIX1: Both y=9 transport and y=29 navigation must update.
# The inherited header flag (0x0001) refreshes strip zero only; row-0's
# 0x0006 accidentally refreshes strip one until the playhead hits step 17.
# Steps 18-64 are on other rows and no longer refresh y29; the display
# counter appears frozen at 17 although the transport remains running.
# Expand the shared header flag to include BOTH header strips (0x0003).
# This also covers stopped/armed transitions and native five-lane pages.
# Existing mask helper adds header flag for playback AND selected edit.
ROWS = ['BB431_SEQ_ROW0_MASK','BB431_SEQ_ROW1_MASK',
        'BB431_SEQ_ROW2_MASK','BB431_SEQ_ROW3_MASK']


def patch(src: str) -> str:
    if src.count(BASE) < 1 or IDENTITY in src or FEATURE in src:
        raise SystemExit('STOP: Beta68 wrong base identity or already applied')
    a,b,render = _function(src,RENDER_SIG)
    marker = '    for (r=0u;r<4u;r++) for (c=0u;c<16u;c++) {'
    if (render.count(marker)!=1 or 'bb440_seq_length[t]' not in render \
            or 'bb440_rec_label()' not in render or 'bb903_text(px,sy,51,12,tn[t]' not in render):
        raise SystemExit('STOP: Beta68 native five-lane seq renderer shape changed')
    if 'bb903_text(px,sy,8,29,"BAR"' in render or 'bb68_' in render:
        raise SystemExit('STOP: Beta68 nav line already exists')
    # Parent preserves the exact header and 4x16 grid. New row uses previously
    # blank vertical range 29-36, while existing grid begins at y44.
    render = render.replace(marker,NAV+'\n'+marker,1)
    src = src[:a] + render + src[b:]
    a,b,mask = _function(src,MASK_SIG)
    if mask.count('return ')!=4:
        raise SystemExit('STOP: Beta68 seq-row marker shape changed')
    for row in ROWS:
        old='return '+row+';'
        if mask.count(old)!=1:
            raise SystemExit('STOP: Beta68 unexpected row mask '+row)
        mask=mask.replace(old,'return (uint16_t)('+row+'|BB431_SEQ_HEADER_MASK);',1)
    src=src[:a]+mask+src[b:]
    # FIX1: the 24-pixel strip at y=24..47 holds BAR/STEP/E at y29.
    # Alter one unambiguous shared LCD dirty-mask constant only.
    old_header='#define BB431_SEQ_HEADER_MASK 0x0001u'
    new_header='#define BB431_SEQ_HEADER_MASK 0x0003u'
    if src.count(old_header)!=1 or src.count(new_header)!=0:
        raise SystemExit('STOP: Beta68 FIX1 unexpected header strip mask')
    src=src.replace(old_header,new_header,1)
    # Helper declaration before bb430_render_seq (avoids implicit declarations)
    if src.count(RENDER_SIG)!=1: raise SystemExit('STOP: Beta68 lost native renderer')
    src=src.replace(RENDER_SIG,NUM2+'\n'+RENDER_SIG,1)
    # Identity promotion applies ONLY exact product IDs and 977-marked
    # inherited feature literals already audited by Beta67 parent builder.
    count=src.count(BASE)
    src=src.replace(BASE,IDENTITY)
    if src.count(IDENTITY)!=count or BASE in src:
        raise SystemExit('STOP: Beta68 device identity promotion incorrect')
    labels=('BBOY STARTUP','SEQ DESKTOP PARITY',
        'FM PERFORMANCE CHORD ARP','FM VOICE PRIORITY CLEAR',
        'FM SIX VOICE SAFE DSP','FM USER CHORD SIX',
        'DRUM LANE REC SAFE','FM SIX VOICE CPU TEST',
        'FM SIX VOICE PEAK','FM DIAG LCD IDLE',
        'FM SIX NOTE CHORD SEQ','FM OCTAVE LIVE MIDI',
        'EXT FM PITCH LIVE DR RESIZE','DR GLO CLEAR UI CLEAN',
        'LED STABILITY BATTERY HOME','DR PAD LEVEL BAT RIGHT',
        'BASS SEVENTH VOICE','BASS K4 GAIN SAFE',
        'BASS MUSICAL SUSTAIN','BASS SEQ PARITY','BASS SEQ PLAYHEAD')
    for label in labels:
        old='"'+label+' 977"';new='"'+label+' 978"'
        if src.count(old)!=1:
            raise SystemExit('STOP: Beta68 inherited marker absent/multiple '+label)
        src=src.replace(old,new,1)
    validate(src)
    return src


def validate(src: str) -> None:
    if BASE in src or IDENTITY not in src or src.count('"'+FEATURE+'"')!=1:
        raise SystemExit('STOP: Beta68 stale identity or feature marker')
    _,_,render=_function(src,RENDER_SIG)
    _,_,mask=_function(src,MASK_SIG)
    if src.count('#define BB431_SEQ_HEADER_MASK 0x0003u')!=1 or '#define BB431_SEQ_HEADER_MASK 0x0001u' in src:
        raise SystemExit('STOP: Beta68 FIX1 nav-strip refresh guard failed')
    required=('bb68_number2(bb68_cb,bb68_bar)',
              'bb903_text(px,sy,8,29,"BAR"',
              'bb903_text(px,sy,105,29,"STEP"',
              'bb903_text(px,sy,194,29,"E"',
              'bb440_transport_tick%bb68_period',
              'bb440_seq_edit_step[bb68_t]',
              'bb440_grid_ticks(bb440_seq_grid[bb68_t])')
    for x in required:
        if x not in render: raise SystemExit('STOP: Beta68 missing navigation '+x)
    for row in ROWS:
        if 'return (uint16_t)('+row+'|BB431_SEQ_HEADER_MASK);' not in mask:
            raise SystemExit('STOP: Beta68 missing live header refresh '+row)
    if render.index('bb903_text(px,sy,8,29,"BAR"')>render.index('for (r=0u;r<4u;r++) for (c=0u;c<16u;c++) {'):
        raise SystemExit('STOP: Beta68 navigation overlaps grid draw order')
