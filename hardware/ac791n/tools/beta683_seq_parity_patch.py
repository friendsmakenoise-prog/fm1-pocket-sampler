"""Beta 6.8.3 / FM-1_980: match the proven Sample A sequence UI.

UI-renderer-only overlay of hardware-tested Beta 6.8 FIX2C. No changes to
pattern storage, notes, dispatch/timing, buttons, DMA, USB or audio.
"""
from __future__ import annotations
import re
from beta682_display_patch import _drum_definition, validate as validate682, DR_HEADER_NEW, LABELS
from beta68_header_patch import _function

BASE='FM-1_979'
PRODUCT='FM-1_980'
MARKER='ALL SEQ SCREEN PARITY 980'
DR_SIG='static void bb52_render(uint16_t *px,uint32_t sy)'
BASS_SIG='static void bb65_render_seq(uint16_t *px,uint32_t sy)'
NATIVE_SIG='static void bb430_render_seq(uint16_t *px,uint32_t sy)'

# Six-letter pad names (SHAKER) must not collide with the BPM readout.
# Unlike the sample A/FM page, the DR renderer includes the selected pad name.
DR_HEADER='''    /* Beta683: canonical SEQ header; full pad names fit before BPM. */
    bb903_rect(px,sy,0,0,240,5,BB_GREEN);
    bb903_text(px,sy,8,9,"SEQ",BB_GREEN,2);
    bb903_text(px,sy,51,12,bb52_pad_labels[p],BB_CYAN,1);
    bb903_text(px,sy,101,12,bpm,BB_WHITE,1);
    bb903_text(px,sy,123,12,"BPM",BB_DIM,1);
    bb903_text(px,sy,150,12,bb440_countin_active?"COUNT":
        (bb430_seq_running?"PLAY":"STOP"),
        (bb430_seq_running||bb440_countin_active)?BB_YELLOW:BB_DIM,1);
    bb903_text(px,sy,199,12,bb440_rec_label(),rec,1);'''

# Note: drum K4 acts on bb631_pad_level[p] (not the general velocity), and
# drums have shared pattern *bars* instead of per-track LEN. Preserve HITS.
DR_STATUS='''
        /* Same four information rows as the Sample A screen. */
        bb903_text(px,sy,8,174,bb440_grid_label(bb52_grid[p]),BB_CYAN,1);
        bb903_text(px,sy,48,174,"SW",BB_DIM,1);bb903_text(px,sy,66,174,sw,BB_WHITE,1);
        bb903_text(px,sy,94,174,"BAR",BB_DIM,1);bb903_text(px,sy,120,174,bars,BB_WHITE,1);
        bb903_text(px,sy,151,174,bb52_mute[p]?"MUTE":"LIVE",bb52_mute[p]?BB_RED:BB_GREEN,1);
        bb903_text(px,sy,184,174,"HITS",BB_DIM,1);
        bb903_text(px,sy,209,174,hits,BB_WHITE,1);
        bb903_text(px,sy,8,190,bb440_click_on?"CLK ON":"CLK OFF",
                   bb440_click_on?BB_YELLOW:BB_DIM,1);
        bb903_text(px,sy,58,190,bb440_click_label(),BB_WHITE,1);
        bb903_text(px,sy,101,190,"CI",BB_DIM,1);
        bb903_text(px,sy,119,190,bb440_count_label(),BB_WHITE,1);
        bb903_text(px,sy,170,190,bb440_timing_label(),BB_CYAN,1);
        bb903_text(px,sy,8,206,"LVL",BB_DIM,1);
        bb903_text(px,sy,34,206,vel,BB_WHITE,1);
        bb903_text(px,sy,67,206,"K1 BAR K2 STEP K3 BPM K4 LVL",BB_GREEN,1);
        bb903_text(px,sy,8,222,bb63_clear_pending?"CLEAR NEXT BAR":
                   (bb62_resize_pending?"RESIZE NEXT BAR":
                    "ARP CLICK FX Q  GLO CI/TOOLS  HOLD SEL UNDO"),BB_DIM,1);
'''

# Bass has an instrument-specific note GATE instead of sample VEL. The
# signal/time and controls retain their original semantics; only placement
# and the available help are brought into line with the other sequencers.
BASS_HEADER_OLD='''    bb903_text(px,sy,78,12,bpm,BB_WHITE,1);
    bb903_text(px,sy,104,12,"BPM",BB_DIM,1);
    bb903_text(px,sy,135,12,bb440_countin_active?"COUNT":(playing?"PLAY":"STOP"),run,1);
    bb903_text(px,sy,181,12,mode,bb66_mode==BB66_OFF?BB_DIM:BB_RED,1);
    if(bb440_countin_active)bb903_text(px,sy,216,12,"CI",BB_YELLOW,1);'''
BASS_HEADER_NEW='''    /* The four-letter BASS title now has its own space; no BPM overlap. */
    bb903_text(px,sy,94,12,bpm,BB_WHITE,1);
    bb903_text(px,sy,117,12,"BPM",BB_DIM,1);
    bb903_text(px,sy,150,12,bb440_countin_active?"COUNT":(playing?"PLAY":"STOP"),run,1);
    bb903_text(px,sy,199,12,mode,bb66_mode==BB66_OFF?BB_DIM:BB_RED,1);'''
BASS_KNOBS_OLD='''        bb903_text(px,sy,89,206,"K1 LEN K2 STEP",BB_GREEN,1);
        bb903_text(px,sy,182,206,"K3 BPM",BB_GREEN,1);'''
BASS_KNOBS_NEW='''        bb903_text(px,sy,65,206,"K1 LEN K2 STEP K3 BPM K4 GATE",BB_GREEN,1);'''
BASS_FOOTER_OLD='"PLAY START/STOP REC MODE K4 GATE"'
BASS_FOOTER_NEW='"ARP CLICK FX Q  GLO CI/TOOLS  HOLD SEL UNDO"'


def _status_span(dr: str) -> tuple[int,int,str]:
    """Locate the drum renderer's sole *normal-mode* else by its grid label.

    Do not rely on the historical renderer's pagination or hit-count strings:
    the working Mac-generated source has legitimately evolved. Only exact
    topology (one grid-label branch, properly brace-balanced) is assumed.
    """
    anchor='bb903_text(px,sy,8,174,bb440_grid_label(bb52_grid[p]),BB_CYAN,1);'
    if dr.count(anchor)!=1:raise SystemExit('STOP: 6.8.3 expected drum normal status once')
    point=dr.index(anchor)
    m=list(re.finditer(r'\}\s*else\s*\{',dr[:point]))
    if not m:raise SystemExit('STOP: 6.8.3 drum normal-mode else missing')
    opening=dr.index('{',m[-1].start());i=opening+1;depth=1
    while i<len(dr) and depth:
        if dr[i]=='{':depth+=1
        elif dr[i]=='}':depth-=1
        i+=1
    if depth or point>=i or i>len(dr):raise SystemExit('STOP: 6.8.3 drum else unbalanced')
    original=dr[opening+1:i-1]
    for required in ('bb52_mute[p]','bb52_grid[p]','bb440_click_on',
                     '"LVL"','bb63_clear_pending','bb62_resize_pending'):
        if required not in original:raise SystemExit('STOP: 6.8.3 missing inherited drum status '+required)
    return opening+1,i-1,original


def patch(src: str) -> str:
    validate682(src)
    if PRODUCT in src or MARKER in src or src.count(BASE)<1:
        raise SystemExit('STOP: 6.8.3 wrong inherited identity or duplicate patch')
    original=src
    a,b,dr=_drum_definition(src)
    if dr.count(DR_HEADER_NEW)!=1:raise SystemExit('STOP: 6.8.3 unexpected drum header')
    start,end,status_old=_status_span(dr)
    if status_old.count('bb903_text(')<12:raise SystemExit('STOP: 6.8.3 drum status incomplete')
    dr=dr[:start]+DR_STATUS+dr[end:]
    dr=dr.replace(DR_HEADER_NEW,DR_HEADER,1)
    if dr.replace(DR_HEADER,DR_HEADER_NEW,1).replace(DR_STATUS,status_old,1)!=_drum_definition(src)[2]:
        raise SystemExit('STOP: 6.8.3 drum changes exceeded header/status displays')
    src=src[:a]+dr+src[b:]
    a,b,bass=_function(src,BASS_SIG)
    for old in (BASS_HEADER_OLD,BASS_KNOBS_OLD,BASS_FOOTER_OLD):
        if bass.count(old)!=1:raise SystemExit('STOP: 6.8.3 unexpected Bass display anchor '+old[:55])
    oldbass=bass
    bass=bass.replace(BASS_HEADER_OLD,BASS_HEADER_NEW,1).replace(BASS_KNOBS_OLD,BASS_KNOBS_NEW,1).replace(BASS_FOOTER_OLD,BASS_FOOTER_NEW,1)
    if bass.replace(BASS_HEADER_NEW,BASS_HEADER_OLD,1).replace(BASS_KNOBS_NEW,BASS_KNOBS_OLD,1).replace(BASS_FOOTER_NEW,BASS_FOOTER_OLD,1)!=oldbass:
        raise SystemExit('STOP: 6.8.3 Bass changes exceeded renderer layout scope')
    src=src[:a]+bass+src[b:]
    # Original five-track sample/FM renderer is already the desired reference;
    # leave it EXACTLY unchanged apart from global feature identity stamps.
    _,_,old_native=_function(original,NATIVE_SIG)
    _,_,new_native=_function(src,NATIVE_SIG)
    if old_native!=new_native:raise SystemExit('STOP: 6.8.3 Sample/FM renderer altered')
    # Marker immediately before the sole drum renderer definition. The linked
    # marker plus promoted 980 feature stamps independently verify this build.
    a,_,_=_drum_definition(src)
    src=src[:a]+'static const char BB683_SCREEN_MARKER[] __attribute__((used))="'+MARKER+'";\n'+src[a:]
    for label in (*LABELS,'DR PAD NAV','FM CAPTION HIDDEN'):
        old='"'+label+' 979"';new='"'+label+' 980"'
        if src.count(old)!=1 or new in src:raise SystemExit('STOP: 6.8.3 unexpected feature stamp '+label)
        src=src.replace(old,new,1)
    n=src.count(BASE);src=src.replace(BASE,PRODUCT)
    if not n or src.count(PRODUCT)!=n or BASE in src:
        raise SystemExit('STOP: 6.8.3 product identity mismatch')
    validate(src)
    return src


def validate(src: str) -> None:
    if BASE in src or PRODUCT not in src or src.count('"'+MARKER+'"')!=1:
        raise SystemExit('STOP: 6.8.3 screen parity identity failed')
    _,_,dr=_drum_definition(src)
    _,_,bass=_function(src,BASS_SIG)
    _,_,native=_function(src,NATIVE_SIG)
    for x in ('bb52_pad_labels[p],BB_CYAN','bb903_text(px,sy,209,174,hits',
              'bb903_text(px,sy,119,190,bb440_count_label()',
              'bb903_text(px,sy,170,190,bb440_timing_label()',
              '"K1 BAR K2 STEP K3 BPM K4 LVL"', '"ARP CLICK FX Q  GLO CI/TOOLS  HOLD SEL UNDO"'):
        if x not in dr:raise SystemExit('STOP: 6.8.3 drum missing shared status '+x)
    for x in ('bb903_text(px,sy,65,206,"K1 LEN K2 STEP K3 BPM K4 GATE"',
              'bb903_text(px,sy,94,12,bpm','bb903_text(px,sy,199,12,mode',
              'bb440_count_label()', 'bb66_gate[bb65_edit_step]'):
        if x not in bass:raise SystemExit('STOP: 6.8.3 Bass missing shared status '+x)
    for render in (native,bass,dr):
        for label in ('"BAR"','"STEP"','"E"'):
            if label not in render:raise SystemExit('STOP: 6.8.3 missing sequence navigation '+label)
    if src.count('#define BB431_SEQ_HEADER_MASK 0x0003u')!=1:
        raise SystemExit('STOP: 6.8.3 missing two-strip playhead refresh')
    for label in (*LABELS,'DR PAD NAV','FM CAPTION HIDDEN'):
        if src.count('"'+label+' 980"')!=1:
            raise SystemExit('STOP: 6.8.3 inherited marker missing/duplicate '+label)
