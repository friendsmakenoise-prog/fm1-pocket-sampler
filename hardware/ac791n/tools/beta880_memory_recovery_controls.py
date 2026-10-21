"""B-Boy Beta 8.8 / FM-1_779: remove audible Beat Repeat; trim FX1 delay RAM.

Strictly anchored edit of exact audited FM-1_778 generated source. Preserve
all other DSP, samples, USB, LCD, compressor, and sequencer handling.
Never opens a device, writes NOR flash, or changes firmware partitions.
"""
from __future__ import annotations
import hashlib

# Exact source fingerprint of installed 778's generated C, inherited from
# beta878_chop_only_controls.py. Do not lower/disable this check.
PARENT_SHA = 'cf2bf7bd33e1e1506b2b9632298a2a43294e9347ebacdca786de610475a6f310'
TARGET_SHA = None  # Derived ONLY from hash-pinned 773 -> 775 -> 778 source.
PRODUCT = 'FM-1_779'  # Binary uploader identity set by inherited authenticated builder.
OLD_RING = 3072
NEW_RING = 2560

# Keep the original 763 feature marker because inherited boot/link audit
# expects the historic source lineage. Executable DSP is actually removed.
RETIRED_REPEAT = '''/* Beat Repeat retired for B-Boy Beta 8.8 to recover application code.
 * Keep page declaration in the same early scope and historical audit marker. */
#define BB430_PAGE_MIXER 4u
static uint8_t bb430_page;
static const char BB78_MARKER[] __attribute__((used))="BB78 UPPER KEY AUDIO REPEAT 763";
'''

MIXER_BEFORE = '''static void bb53_mixer_keys(uint32_t notes)
{
    static const uint8_t mute_key[5]={0u,2u,4u,6u,7u};
    static const uint8_t repeat_key[4]={21u,23u,24u,26u};
    uint32_t c,p=notes&~bb53_mixer_prev;
    uint8_t held=0u;
    bb53_mixer_prev=notes;
    /* Key presses already held before mixer navigation must not trigger FX. */
    bb78_repeat_latched=(bb78_repeat_latched&notes)|
        (p&((1u<<21u)|(1u<<23u)|(1u<<24u)|(1u<<26u)));
    if(p&(1u<<9u)){bb65_muted^=1u;bb903_mark_full();}
    for(c=0u;c<5u;c++)if(p&(1u<<mute_key[c])){
        bb53_mute[c]^=1u;bb903_mark_full();
    }
    for(c=0u;c<4u;c++)if(bb78_repeat_latched&(1u<<repeat_key[c]))held=(uint8_t)(c+1u);
    if(bb74_repeat_div!=held){
        bb74_repeat_div=held;bb903_mark_full();
    }
}
'''
MIXER_AFTER = '''static void bb53_mixer_keys(uint32_t notes)
{
    /* Mixer mutes kept exactly; former upper Beat Repeat keys are spare. */
    static const uint8_t mute_key[5]={0u,2u,4u,6u,7u};
    uint32_t c,p=notes&~bb53_mixer_prev;
    bb53_mixer_prev=notes;
    if(p&(1u<<9u)){bb65_muted^=1u;bb903_mark_full();}
    for(c=0u;c<5u;c++)if(p&(1u<<mute_key[c])){
        bb53_mute[c]^=1u;bb903_mark_full();
    }
}
'''

# Replace only exact, unique regions found in the independent FM-1_773
# source and inherited unchanged by 775 and 778, except mapped LED status.
def edits():
    import beta78_beat_repeat_controls as bb78
    return [
        (bb78.REPEAT_DSP, RETIRED_REPEAT, 'remove 5 KB of beat-repeat DSP source'),
        ('{int64_t echoed=bb78_output_mix((int64_t)s);',
         '{int64_t echoed=bb77_delay_mix((int64_t)s);',
         'restore ordinary shared FX1 delay path'),
        ('#define BB77_RING 3072u', '#define BB77_RING 2560u',
         'save 512 bytes of static RAM, no delay tail modification'),
        (MIXER_BEFORE, MIXER_AFTER, 'retire performance repeat key binding; preserve mutes'),
        ('static uint32_t bb78_repeat_latched; /* only post-navigation key-downs trigger repeat */\n',
         '/* BB78 input latch removed. Upper-key actions now unassigned. */\n', 'discard obsolete repeat latch'),
        # Use whole-context anchors for BOTH forward and reverse. The shorter
        # replacement strings exist elsewhere in the original UI source,
        # making source-shadow validation ambiguous even though patch() passes.
        ('bb74_fx_active=0u;bb74_repeat_div=0u;bb78_repeat_latched=0u;\n'
         '    bb430_page=BB430_PAGE_HOME;',
         'bb74_fx_active=0u;bb74_repeat_div=0u;\n'
         '    bb430_page=BB430_PAGE_HOME;', 'home input reset'),
        ('        bb78_repeat_latched=0u;bb53_mixer_prev=notes;\n'
         '    }else{',
         '        bb53_mixer_prev=notes;\n'
         '    }else{', 'mixer navigation reset'),
        ('    bb78_repeat_latched=0u;\n'
         '    bb430_silence_input_edges(notes);bb53_mixer_prev=notes;\n'
         '    bb430_mark_page();\n'
         '}\nstatic void bb53_mixer_keys',
         '    bb430_silence_input_edges(notes);bb53_mixer_prev=notes;\n'
         '    bb430_mark_page();\n'
         '}\nstatic void bb53_mixer_keys', 'FX quick return reset'),
        ('"LO MUTES / HI REPEAT KEYS"',
         '"LOW KEYS MUTE / HI SPARE"', 'clear obsolete mixer display legend'),
    ]


def sha(s: str) -> str:
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def patch(s: str) -> str:
    if sha(s) != PARENT_SHA:
        raise ValueError('STOP: exact FM-1_778 generated source fingerprint mismatch')
    for old, new, label in edits():
        if s.count(old) != 1:
            raise ValueError('STOP: missing or ambiguous memory recovery anchor: ' + label + ' (' + str(s.count(old)) + ')')
        s = s.replace(old, new, 1)
    if ('bb78_output_mix(' in s or 'bb78_repeat_latched' in s or
            'static uint8_t bb78_state;' in s or '#define BB77_RING 3072u' in s):
        raise ValueError('STOP: retired Beat Repeat code survived')
    if s.count('bb77_tail=352800u;') != 1 or s.count('#define BB77_RING 2560u') != 1:
        raise ValueError('STOP: preserved delay tail or new buffer capacity not found')
    if TARGET_SHA is not None and sha(s) != TARGET_SHA:
        raise ValueError('STOP: target generated-source hash mismatch')
    return s


def shadow(s: str) -> str:
    if TARGET_SHA is None or sha(s) != TARGET_SHA:
        raise ValueError('STOP: unauthenticated FM-1_779 generated source')
    for old, new, label in reversed(edits()):
        if s.count(new) != 1:
            raise ValueError('STOP: memory recovery reverse anchor changed: ' + label)
        s = s.replace(new, old, 1)
    if sha(s) != PARENT_SHA:
        raise ValueError('STOP: reversal did not recover byte-identical FM-1_778')
    return s


def initialise_target_from_pinned_sources(root):
    """Derive and verify new hash from three independently pinned parent stages."""
    from pathlib import Path
    import beta871_comp_punch_controls as bb775
    import beta878_chop_only_controls as bb778
    global TARGET_SHA
    pin = Path(root) / 'hardware/ac791n/baselines/bboy_fm773_source.c'
    if not pin.is_file() or sha(pin.read_text()) != bb775.PARENT_SHA:
        raise ValueError('STOP: exact audited 773 baseline absent or altered')
    s775 = bb775.patch(pin.read_text())
    s778 = bb778.patch(s775)
    if sha(s778) != PARENT_SHA:
        raise ValueError('STOP: 773 -> 775 -> 778 source lineage invalid')
    TARGET_SHA = None
    result = patch(s778)
    TARGET_SHA = sha(result)
    if shadow(result) != s778:
        raise ValueError('STOP: new source failed exact 778 reversal')
    return TARGET_SHA
