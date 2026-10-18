"""Beta 7.6.2: targeted running-sequencer navigation voice guard.

Exact FM-1_760 (Beta 7.6.1) audited-source parent only. The only edit is the
shared HOME/FX/SEQ transition helper. No DSP, note scheduling, USB, or flash edits.
"""
import hashlib
PARENT_SHA='3c757fc8787b8c8b44c426b352d92751b621b60e4baa0b7a96e6184b2319ff9b'
MARKER='BB762 NAV LIVE RELEASE SEQ SAFE 761'
OLD='static void bb430_silence_input_edges(uint32_t notes)\n{\n    bb430_seq_prev_notes=notes;\n    bb430_drum_prev_notes=notes&BB430_DRUM_KEY_MASK;\n    bb410_track_prev_notes=notes&BB410_TRACK_KEY_MASK;\n    bb_chop_prev_notes=notes&BB_CHOP_KEY_MASK;\n    bb40_edit_prev_notes=notes&BB_CHOP_KEY_MASK;\n    bb_sample_from_keys(0u);\n    bb_fm_from_keys(0u);\n    bb47_poly_all_off(notes);\n}\n'
NEW='static const char BB762_MARKER[] __attribute__((used))="BB762 NAV LIVE RELEASE SEQ SAFE 761";\nstatic void bb430_silence_input_edges(uint32_t notes)\n{\n    bb430_seq_prev_notes=notes;\n    bb430_drum_prev_notes=notes&BB430_DRUM_KEY_MASK;\n    bb410_track_prev_notes=notes&BB410_TRACK_KEY_MASK;\n    bb_chop_prev_notes=notes&BB_CHOP_KEY_MASK;\n    bb40_edit_prev_notes=notes&BB_CHOP_KEY_MASK;\n    bb_sample_from_keys(0u);\n    bb_fm_from_keys(0u);\n    if(bb430_seq_running){\n        /* HOME, quick FX, and SEQ navigation must not kill/retrigger notes\n         * whose gates still belong to the running FM sequencer. Release\n         * physical key ownership but keep bb48_seq_mask and voice state. */\n        bb48_drive(0u);\n    }else{\n        /* Preserve the proven full live-voice release when transport stops. */\n        bb47_poly_all_off(notes);\n    }\n}\n'
def sha(value):
    if isinstance(value,str):value=value.encode('utf-8')
    return hashlib.sha256(value).hexdigest()
def patch(source):
    if sha(source)!=PARENT_SHA:raise ValueError('STOP: source is not exact audited FM-1_760')
    if source.count(OLD)!=1:raise ValueError('STOP: unique FM-1_760 page guard missing')
    updated=source.replace(OLD,NEW,1)
    if updated.count(MARKER)!=1:raise ValueError('STOP: Beta762 marker not unique')
    return updated
def shadow(source):
    if source.count(NEW)!=1 or source.count(MARKER)!=1:raise ValueError('STOP: Beta762 patch not present uniquely')
    parent=source.replace(NEW,OLD,1)
    if sha(parent)!=PARENT_SHA:raise ValueError('STOP: cannot reverse to exact FM-1_760')
    return parent
