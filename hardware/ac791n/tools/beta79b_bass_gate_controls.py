"""Bass held-note gate finalisation, based on audited hardware FM-1_763.

No effect changes. Source-only patch. STOP unless every anchor and baseline
SHA matches. Patching and unpatching are exact inverses.
"""
import hashlib
PARENT_SHA = 'e29b516dfe39d64d1b78eb4a2e7c3279978d8f3e9d30c0a6d6d2029e26d346aa'
TARGET_SHA = '5e40613b1881f3a5af1cb4fed14f511bc1e56e7acd45edaf0700782e008f1b2a'
def sha(s): return hashlib.sha256(s.encode()).hexdigest()
PAIRS = [
    ('static void bb66_begin_take(void);\nstatic void bb66_transport_play(void);', 'static void bb66_begin_take(void);\nstatic void bb66_key_released(uint32_t key); /* commit a pending held Bass note */\nstatic void bb66_transport_play(void);'),
    ('    bb430_seq_running=0u; bb430_seq_step=0u; bb440_transport_tick=0u;\n', '    /* Commit the final held Bass gate before clearing the transport clock. */\n    bb66_key_released(bb66_rec_key);\n    bb430_seq_running=0u; bb430_seq_step=0u; bb440_transport_tick=0u;\n'),
    ('static __attribute__((noinline,used)) void bb430_go_home(uint32_t notes)\n{\n    if (bb430_page==BB430_PAGE_SAMPLER)', 'static __attribute__((noinline,used)) void bb430_go_home(uint32_t notes)\n{\n    if(bb430_page==BB65_PAGE_BASS_SEQ)bb66_key_released(bb66_rec_key);\n    if (bb430_page==BB430_PAGE_SAMPLER)'),
    ('    if(bb430_page==BB65_PAGE_BASS_SEQ){bb430_page=BB65_PAGE_BASS;bb65_prev_held=notes;bb430_mark_page();return;}', '    if(bb430_page==BB65_PAGE_BASS_SEQ){bb66_key_released(bb66_rec_key);bb430_page=BB65_PAGE_BASS;bb65_prev_held=notes;bb430_mark_page();return;}'),
    ('    if(bb430_seq_running && bb66_recording){\n        local=bb440_transport_tick%bb66_period();', '    if(bb430_seq_running && bb66_recording){\n        /* Mono handoff: finalise the previous key before overwriting its slot. */\n        bb66_key_released(bb66_rec_key);\n        local=bb440_transport_tick%bb66_period();'),
    ('        if(bb66_recording){bb66_recording=0u;bb65_record=0u;bb66_mode=BB66_OFF;}', '        if(bb66_recording){bb66_key_released(bb66_rec_key);bb66_recording=0u;bb65_record=0u;bb66_mode=BB66_OFF;}'),
    ('    if(bb430_page==BB65_PAGE_BASS_SEQ && !bb65_arp)\n        for(k=0u;k<27u;k++)if(release&(1u<<k))bb66_key_released(k);', '    if(bb430_page==BB65_PAGE_BASS_SEQ)\n        for(k=0u;k<27u;k++)if(release&(1u<<k))bb66_key_released(k);'),
]
def patch(source):
    if sha(source)!=PARENT_SHA: raise ValueError('STOP: FM-1_763 source fingerprint mismatch')
    for a,b in PAIRS:
        if source.count(a)!=1:raise ValueError('STOP: ambiguous Bass gate anchor')
        source=source.replace(a,b,1)
    if sha(source)!=TARGET_SHA:raise ValueError('STOP: generated Bass fix fingerprint mismatch')
    return source
def shadow(source):
    if sha(source)!=TARGET_SHA:raise ValueError('STOP: Bass fix source fingerprint mismatch')
    for a,b in reversed(PAIRS):
        if source.count(b)!=1:raise ValueError('STOP: ambiguous Bass gate reverse anchor')
        source=source.replace(b,a,1)
    if sha(source)!=PARENT_SHA:raise ValueError('STOP: Bass fix not reversible to FM-1_763')
    return source
