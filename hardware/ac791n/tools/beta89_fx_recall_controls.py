"""FM-1_782 Beta 8.9 FX-complete BBP1 snapshot: hash-pinned *include-file* edits.

The existing 8-section BBP1 wire format is retained. This module changes only
its 36-byte MIXER_FX payload to 78 bytes on save and accepts both on recall.
No persistent flash, USB protocol or sound bank changes. REVIEW ONLY.
"""
from __future__ import annotations
import hashlib
PARENT_SHA='cb10043e5bf3fbd795cf6c233406d5557689fb262c16a7c5f13ca959726bc455'
TARGET_SHA='cbbe59c1deed6577f6702023cb57b09eb8a06c75d35f54978f78d06cbf028d95'
DSP_MAIN_SHA='610b515305939ccfb39df7004e9e9a8a07d9bb89ab8811ed624f61e467f02e2f'
TARGET='FM-1_782'
MARKER='BB89 FULL FX PROJECT RECALL 782'
EDITS=(('static const char BB71D_MARKER[] __attribute__((used)) = "BBOY RAM MUSICAL STATE 71 STAGE D";', 'static const char BB71D_MARKER[] __attribute__((used)) = "BBOY RAM MUSICAL STATE 71 STAGE D";\n/* Beta 8.9: FX snapshot extension INSIDE existing tag 5. Eight section tags,\n * BBP1 header, USB packet protocol and sample bank remain unchanged. */\nstatic const char BB89_MARKER[] __attribute__((used)) = "BB89 FULL FX PROJECT RECALL 782";', 'marker'), ('#define BB71D_MIX_FIELDS(X) X(bb53_level) X(bb53_mute) X(bb631_pad_level) \\\n X(bb686_shape) X(bb686_rate) X(bb686_depth) X(bb686_vol)', '#define BB71D_MIX_LEGACY_FIELDS(X) X(bb53_level) X(bb53_mute) X(bb631_pad_level) \\\n X(bb686_shape) X(bb686_rate) X(bb686_depth) X(bb686_vol)\n/* 42 new bytes: all current user-adjustable FX controls, NOT transient DSP\n * ring/envelope/filter history. Persist control parameters, never live echoes. */\n#define BB89_FX_FIELDS(X) X(bb74_filter) X(bb74_comp) X(bb74_duck) \\\n X(bb74_delay) X(bb74_crush) X(bb74_delay_mode) X(bb74_feedback) \\\n X(bb74_crush_character) X(bb74_master_comp) X(bb74_duck_source) \\\n X(bb74_duck_attack) X(bb74_duck_release) X(bb87_mode) X(bb75_lfo_filter)\n#define BB71D_MIX_FIELDS(X) BB71D_MIX_LEGACY_FIELDS(X) BB89_FX_FIELDS(X)', 'fields'), ('#define BB71D_MIX_LEN (0u BB71D_MIX_FIELDS(BB71D_FIELD_LEN))', '#define BB71D_MIX_LEGACY_LEN (0u BB71D_MIX_LEGACY_FIELDS(BB71D_FIELD_LEN))\n#define BB71D_MIX_LEN (0u BB71D_MIX_FIELDS(BB71D_FIELD_LEN))\n_Static_assert(BB71D_MIX_LEGACY_LEN==36u && BB71D_MIX_LEN==78u,\n               "FX project wire layout changed: requires a new format version");', 'mix len'), ('static void bb71d_unpack_mix(const uint8_t *src){size_t at=0u;uint32_t p;BB71D_MIX_FIELDS(BB71D_GET);\n for(p=0u;p<BB_SAMPLE_PAD_COUNT;p++)bb631_pad_gain_q8[p]=(uint16_t)(((uint32_t)bb631_pad_level[p]*256u+50u)/100u);\n bb686_cached_bpm=0u;}', "/* Reject malformed FX *before* touching musical state on project recall.\n * Old 36-byte tag-5 payloads remain valid and reset FX to a known neutral\n * configuration, rather than silently inheriting another project's settings. */\nstatic int bb89d_valid_fx(const uint8_t *src,size_t n){uint32_t i;\n const uint8_t *v;\n if(n==BB71D_MIX_LEGACY_LEN)return 1;\n if(n!=BB71D_MIX_LEN)return 0;\n v=src+BB71D_MIX_LEGACY_LEN;\n for(i=0u;i<6u;i++)if((int8_t)v[i]<-100 || (int8_t)v[i]>100)return 0;\n for(i=6u;i<30u;i++)if(v[i]>100u)return 0;\n if(v[30]>5u || v[31]>78u || v[32]>100u || v[33]>100u ||\n    v[34]>=16u || v[35]>250u || v[36]<40u || v[36]>250u || v[37]>1u)\n    return 0;\n for(i=38u;i<42u;i++)if((int8_t)v[i]<-100 || (int8_t)v[i]>100)return 0;\n return 1;\n}\nstatic void bb71d_unpack_mix(const uint8_t *src,size_t n){size_t at=0u;uint32_t p;\n BB71D_MIX_LEGACY_FIELDS(BB71D_GET);\n if(n==BB71D_MIX_LEN){BB89_FX_FIELDS(BB71D_GET);}\n else{ /* backward compatibility: explicit neutral FX for old projects */\n  for(p=0u;p<6u;p++){\n   bb74_filter[p]=0;bb74_comp[p]=0u;bb74_duck[p]=0u;\n   bb74_delay[p]=0u;bb74_crush[p]=0u;\n  }\n  bb74_delay_mode=2u;bb74_feedback=32u;bb74_crush_character=62u;\n  bb74_master_comp=0u;bb74_duck_source=0u;\n  bb74_duck_attack=10u;bb74_duck_release=120u;bb87_mode=0u;\n  for(p=0u;p<2u;p++){bb75_lfo_filter[p][0]=0;bb75_lfo_filter[p][1]=0;}\n }\n for(p=0u;p<BB_SAMPLE_PAD_COUNT;p++)bb631_pad_gain_q8[p]=(uint16_t)(((uint32_t)bb631_pad_level[p]*256u+50u)/100u);\n /* Drop prior project's *transient* DSP state. New song cannot hear old\n  * delay echoes or stale compressor/filter history. No new audio buffers. */\n for(p=0u;p<BB77_RING;p++)bb77_ring[p]=0u;\n bb77_pos=0u;bb77_phase=0u;bb77_tail=0u;bb77_active=0u;\n bb77_wet_hold=0;bb77_sum=0;bb77_frame_send=0;\n bb881_wet_out=0;bb881_wet_step=0;\n bb77_mode_cache=255u;bb77_bpm_cache=0u;\n for(p=0u;p<6u;p++){bb75_pole[p]=0;bb75_wet[p]=0u;\n  bb76_wet[p]=0u;bb76_held[p]=0;bb76_rem[p]=0u;}\n bb87_sc_env=0u;bb87_kick=0u;bb87_active=0u;bb87_drum_frame=0;\n bb87_peak[0]=0u;bb87_peak[1]=0u;\n bb87_gain[0]=32768u;bb87_gain[1]=32768u;\n bb686_cached_bpm=0u;\n}", 'restore and validate'), ('  sections[4].tag!=BB71_SEC_MIXER_FX || sections[4].length!=sizeof(bb71d_mix) ||', '  sections[4].tag!=BB71_SEC_MIXER_FX || !bb89d_valid_fx(sections[4].bytes,sections[4].length) ||', 'validation'), ('bb71d_unpack_sample(sp);bb71d_unpack_synth(sy);bb71d_unpack_mix(sections[4].bytes);', 'bb71d_unpack_sample(sp);bb71d_unpack_synth(sy);bb71d_unpack_mix(sections[4].bytes,sections[4].length);', 'apply'))

def sha(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()

def patch(text):
    if sha(text)!=PARENT_SHA:raise ValueError('STOP: wrong generated musical-snapshot source')
    for old,new,label in EDITS:
        if text.count(old)!=1:raise ValueError('STOP: missing/ambiguous FX patch anchor '+label)
        text=text.replace(old,new,1)
    if sha(text)!=TARGET_SHA or text.count(MARKER)!=1:raise ValueError('STOP: FX patch output hash mismatch')
    return text

def shadow(text):
    if sha(text)!=TARGET_SHA:raise ValueError('STOP: unknown new FX snapshot source')
    for old,new,label in reversed(EDITS):
        if text.count(new)!=1:raise ValueError('STOP: altered FX patch anchor '+label)
        text=text.replace(new,old,1)
    if sha(text)!=PARENT_SHA:raise ValueError('STOP: FX reverse patch does not match prior source')
    return text
