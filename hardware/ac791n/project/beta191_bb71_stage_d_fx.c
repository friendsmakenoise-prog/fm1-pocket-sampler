/* B-Boy Beta 7.1 Stage D -- bounded musical-state RAM snapshot.
 * Included into the generated hardware C AFTER all musician-state declarations.
 * No headers, heap, flash reads/writes/erases, or USB commands added here.
 * Save/Load gesture remains HOME tap REC / hold REC >=900ms.
 * This is an INTRA-FIRMWARE RAM test, not a stable portable project file.
 */
static const char BB71D_MARKER[] __attribute__((used)) = "BBOY RAM MUSICAL STATE 71 STAGE D";
/* Beta 8.9: FX snapshot extension INSIDE existing tag 5. Eight section tags,
 * BBP1 header, USB packet protocol and sample bank remain unchanged. */
static const char BB89_MARKER[] __attribute__((used)) = "BB89 FULL FX PROJECT RECALL 782";
#define BB71D_DRUM_MAX_HITS 512u
#define BB71D_SEQ_FIELDS(X) \
 X(bb430_seq_event) X(bb440_seq_length) X(bb440_seq_grid) \
 X(bb440_seq_swing) X(bb440_seq_mute) X(bb440_seq_velocity) \
 X(bb440_seq_free) X(bb440_seq_raw_tick) X(bb440_fm_gate) \
 X(bb48_note2) X(bb48_gate2) X(bb60_note) X(bb60_gate) \
 X(bb61_seq_octave) X(bb62_seq_midi)
#define BB71D_BASS_FIELDS(X) X(bb65_pattern) X(bb66_free) X(bb66_raw) X(bb66_gate)
#define BB71D_SYNTH_FIELDS(X) X(bb691_bass_edits) X(bb690_fm_adsr) X(bb690_bass_adsr)
#define BB71D_MIX_LEGACY_FIELDS(X) X(bb53_level) X(bb53_mute) X(bb631_pad_level) \
 X(bb686_shape) X(bb686_rate) X(bb686_depth) X(bb686_vol)
/* 42 new bytes: all current user-adjustable FX controls, NOT transient DSP
 * ring/envelope/filter history. Persist control parameters, never live echoes. */
#define BB89_FX_FIELDS(X) X(bb74_filter) X(bb74_comp) X(bb74_duck) \
 X(bb74_delay) X(bb74_crush) X(bb74_delay_mode) X(bb74_feedback) \
 X(bb74_crush_character) X(bb74_master_comp) X(bb74_duck_source) \
 X(bb74_duck_attack) X(bb74_duck_release) X(bb87_mode) X(bb75_lfo_filter)
#define BB71D_MIX_FIELDS(X) BB71D_MIX_LEGACY_FIELDS(X) BB89_FX_FIELDS(X)
#define BB71D_FIELD_LEN(x) +sizeof(x)
#define BB71D_SEQ_LEN (0u BB71D_SEQ_FIELDS(BB71D_FIELD_LEN))
#define BB71D_BASS_LEN (0u BB71D_BASS_FIELDS(BB71D_FIELD_LEN) + 7u)
#define BB71D_SAMPLE_LEN (sizeof(bb410_track_state)+2u)
#define BB71D_SYNTH_LEN (0u BB71D_SYNTH_FIELDS(BB71D_FIELD_LEN) + BB691_FIELDS + 12u)
#define BB71D_MIX_LEGACY_LEN (0u BB71D_MIX_LEGACY_FIELDS(BB71D_FIELD_LEN))
#define BB71D_MIX_LEN (0u BB71D_MIX_FIELDS(BB71D_FIELD_LEN))
_Static_assert(BB71D_MIX_LEGACY_LEN==36u && BB71D_MIX_LEN==78u,
               "FX project wire layout changed: requires a new format version");
#define BB71D_DRUM_HEADER (4u+5u*BB52_PADS)
#define BB71D_DRUM_LEN (BB71D_DRUM_HEADER+BB71D_DRUM_MAX_HITS*sizeof(bb52_event_t))
_Static_assert(BB52_PADS==16u && sizeof(bb52_event_t)==4u, "Drum event layout changed");
_Static_assert(BB410_TRACKS==3u && BB_CHOP_COUNT==24u,"Sampler geometry changed");
_Static_assert(BB71D_SEQ_LEN<4096u && BB71D_SAMPLE_LEN<1536u,"Section too large");
_Static_assert(BB71D_SEQ_LEN + BB71D_BASS_LEN + BB71D_SAMPLE_LEN + BB71D_SYNTH_LEN + BB71D_MIX_LEN + BB71D_DRUM_LEN + 2u + BB71_HEADER_BYTES + 7u*4u < BB71_RAM_CAP,"Record cap too small");
static uint8_t bb71d_seq[BB71D_SEQ_LEN],bb71d_bass[BB71D_BASS_LEN];
static uint8_t bb71d_sample[BB71D_SAMPLE_LEN],bb71d_drum[BB71D_DRUM_LEN];
static uint8_t bb71d_synth[BB71D_SYNTH_LEN],bb71d_mix[BB71D_MIX_LEN];
static uint8_t bb71d_globals[2];
/* 7.2.1 additive section 8. Implementations appear after bass ARP declarations. */
#define BB721_ARP_CAP (12u+5u*256u+4u*256u)
#define BB721_WIRE_CAP 7616u
static uint8_t bb721_arp_bytes[BB721_ARP_CAP];
static int bb721_pack_arp(uint8_t *dst,size_t cap);
static int bb721_valid_arp(const uint8_t *data,size_t size);
static void bb721_load_arp(const uint8_t *data,size_t size);
static void bb721_clear_arp(void);

#define BB71D_PUT(x) do {bb71_copy_bytes(dst+at,(const uint8_t *)&(x),sizeof(x));at+=sizeof(x);}while(0);
#define BB71D_GET(x) do {bb71_copy_bytes((uint8_t *)&(x),src+at,sizeof(x));at+=sizeof(x);}while(0);
static void bb71d_pack_seq(void){uint8_t *dst=bb71d_seq;size_t at=0u;BB71D_SEQ_FIELDS(BB71D_PUT);(void)dst;(void)at;}
static void bb71d_unpack_seq(const uint8_t *src){size_t at=0u;BB71D_SEQ_FIELDS(BB71D_GET);(void)src;(void)at;}
static void bb71d_pack_bass(void){uint8_t *dst=bb71d_bass;size_t at=0u;BB71D_BASS_FIELDS(BB71D_PUT);
 dst[at++]=bb65_length;dst[at++]=bb66_grid;dst[at++]=bb66_swing;dst[at++]=bb66_timing;
 dst[at++]=bb65_preset;dst[at++]=bb65_level;dst[at++]=bb65_muted;}
static void bb71d_unpack_bass(const uint8_t *src){size_t at=0u;BB71D_BASS_FIELDS(BB71D_GET);
 bb65_length=src[at++];bb66_grid=src[at++];bb66_swing=src[at++];bb66_timing=src[at++];
 bb65_preset=src[at++];bb65_level=src[at++];bb65_muted=src[at++];}
static void bb71d_pack_sample(void){uint8_t *dst=bb71d_sample;size_t at=0u;
 /* Working editor fields lag the per-track backing array until switching banks. */
 bb410_save_working((uint32_t)bb410_active_track);
 BB71D_PUT(bb410_track_state);dst[at++]=bb410_active_track;dst[at++]=(uint8_t)bb_sample_tune;}
static void bb71d_unpack_sample(const uint8_t *src){size_t at=0u;uint32_t t;
 BB71D_GET(bb410_track_state);t=src[at++];bb_sample_tune=(int8_t)src[at++];
 bb410_active_track=(uint8_t)t;bb410_load_working(t);
 bb40_manual_armed=0u;bb40_manual_started=0u;
 bb40_preview_stop();bb40_wave_cache_valid=0u;}
static void bb71d_pack_synth(void){uint8_t *dst=bb71d_synth;size_t at=0u;
 /* Store currently selected patch edits plus the ten bass edits, NOT all 128 FM presets. */
 if(bb46_factory_index<128u)
  bb71_copy_bytes(dst+at,bb691_fm_edits[bb46_factory_index],BB691_FIELDS);
 else for(uint32_t i=0u;i<BB691_FIELDS;i++)dst[at+i]=BB691_UNSET;
 at+=BB691_FIELDS;
 BB71D_SYNTH_FIELDS(BB71D_PUT);
 dst[at++]=bb46_factory_index;dst[at++]=bb65_arp;dst[at++]=bb65_arp_rate;
 dst[at++]=bb65_gate;dst[at++]=bb49_mode;dst[at++]=bb49_chord;
 dst[at++]=bb49_pattern;dst[at++]=bb49_rate;dst[at++]=bb49_gate;
 dst[at++]=bb49_user_count;dst[at++]=bb65_boost;dst[at++]=bb65_seq_enabled;}
static void bb71d_unpack_synth(const uint8_t *src){size_t at=0u;uint8_t selected=src[BB691_FIELDS+sizeof(bb691_bass_edits)+sizeof(bb690_fm_adsr)+sizeof(bb690_bass_adsr)];
 bb46_factory_index=selected;
 if(selected<128u)bb71_copy_bytes(bb691_fm_edits[selected],src+at,BB691_FIELDS);
 at+=BB691_FIELDS;
 BB71D_SYNTH_FIELDS(BB71D_GET);
 at++;bb65_arp=src[at++];bb65_arp_rate=src[at++];bb65_gate=src[at++];
 bb49_mode=src[at++];bb49_chord=src[at++];bb49_pattern=src[at++];
 bb49_rate=src[at++];bb49_gate=src[at++];bb49_user_count=src[at++];
 bb65_boost=src[at++];bb65_seq_enabled=src[at++];
 if(selected<128u)bb691_fm_dirty[selected]=1u;
 bb54_cached_index=255u;}
static void bb71d_pack_mix(void){uint8_t *dst=bb71d_mix;size_t at=0u;BB71D_MIX_FIELDS(BB71D_PUT);}
/* Reject malformed FX *before* touching musical state on project recall.
 * Old 36-byte tag-5 payloads remain valid and reset FX to a known neutral
 * configuration, rather than silently inheriting another project's settings. */
static int bb89d_valid_fx(const uint8_t *src,size_t n){uint32_t i;
 const uint8_t *v;
 if(n==BB71D_MIX_LEGACY_LEN)return 1;
 if(n!=BB71D_MIX_LEN)return 0;
 v=src+BB71D_MIX_LEGACY_LEN;
 for(i=0u;i<6u;i++)if((int8_t)v[i]<-100 || (int8_t)v[i]>100)return 0;
 for(i=6u;i<30u;i++)if(v[i]>100u)return 0;
 if(v[30]>5u || v[31]>78u || v[32]>100u || v[33]>100u ||
    v[34]>=16u || v[35]>250u || v[36]<40u || v[36]>250u || v[37]>1u)
    return 0;
 for(i=38u;i<42u;i++)if((int8_t)v[i]<-100 || (int8_t)v[i]>100)return 0;
 return 1;
}
static void bb71d_unpack_mix(const uint8_t *src,size_t n){size_t at=0u;uint32_t p;
 BB71D_MIX_LEGACY_FIELDS(BB71D_GET);
 if(n==BB71D_MIX_LEN){BB89_FX_FIELDS(BB71D_GET);}
 else{ /* backward compatibility: explicit neutral FX for old projects */
  for(p=0u;p<6u;p++){
   bb74_filter[p]=0;bb74_comp[p]=0u;bb74_duck[p]=0u;
   bb74_delay[p]=0u;bb74_crush[p]=0u;
  }
  bb74_delay_mode=2u;bb74_feedback=32u;bb74_crush_character=62u;
  bb74_master_comp=0u;bb74_duck_source=0u;
  bb74_duck_attack=10u;bb74_duck_release=120u;bb87_mode=0u;
  for(p=0u;p<2u;p++){bb75_lfo_filter[p][0]=0;bb75_lfo_filter[p][1]=0;}
 }
 for(p=0u;p<BB_SAMPLE_PAD_COUNT;p++)bb631_pad_gain_q8[p]=(uint16_t)(((uint32_t)bb631_pad_level[p]*256u+50u)/100u);
 /* Drop prior project's *transient* DSP state. New song cannot hear old
  * delay echoes or stale compressor/filter history. No new audio buffers. */
 for(p=0u;p<BB77_RING;p++)bb77_ring[p]=0u;
 bb77_pos=0u;bb77_phase=0u;bb77_tail=0u;bb77_active=0u;
 bb77_wet_hold=0;bb77_sum=0;bb77_frame_send=0;
 bb881_wet_out=0;bb881_wet_step=0;
 bb77_mode_cache=255u;bb77_bpm_cache=0u;
 for(p=0u;p<6u;p++){bb75_pole[p]=0;bb75_wet[p]=0u;
  bb76_wet[p]=0u;bb76_held[p]=0;bb76_rem[p]=0u;}
 bb87_sc_env=0u;bb87_kick=0u;bb87_active=0u;bb87_drum_frame=0;
 bb87_peak[0]=0u;bb87_peak[1]=0u;
 bb87_gain[0]=32768u;bb87_gain[1]=32768u;
 bb686_cached_bpm=0u;
}
static int bb71d_pack_drum(void){size_t at=0u;uint32_t p,n,total=0u;
 bb71d_drum[at++]=bb52_bars;bb71d_drum[at++]=bb52_selected_pad;
 bb71d_drum[at++]=bb440_drum_selected_pad;bb71d_drum[at++]=bb440_click_on;
 for(p=0u;p<BB52_PADS;p++){
  bb71d_drum[at++]=bb52_count[p];bb71d_drum[at++]=bb52_grid[p];
  bb71d_drum[at++]=bb52_swing[p];bb71d_drum[at++]=bb52_mute[p];
  bb71d_drum[at++]=bb52_pad_velocity[p];total+=bb52_count[p];
 }
 if(total>BB71D_DRUM_MAX_HITS)return -1;
 for(p=0u;p<BB52_PADS;p++){
  n=(uint32_t)bb52_count[p]*sizeof(bb52_event_t);
  bb71_copy_bytes(bb71d_drum+at,(const uint8_t *)bb52_hits[p],n);at+=n;
 }
 return (int)at;
}
static int bb71d_validate_drum(const uint8_t *src,size_t length){uint32_t p,n,total=0u,at=BB71D_DRUM_HEADER,prev,tick;
 if(length<BB71D_DRUM_HEADER || src[0]<1u || src[0]>4u || src[1]>=BB52_PADS || src[2]>=BB52_PADS)return 0;
 for(p=0u;p<BB52_PADS;p++){
  n=src[4u+5u*p];if(n>BB52_MAX_EVENTS || src[4u+5u*p+4u]>127u)return 0;
  total+=n;if(total>BB71D_DRUM_MAX_HITS)return 0;
 }
 if(length!=BB71D_DRUM_HEADER+total*sizeof(bb52_event_t))return 0;
 for(p=0u;p<BB52_PADS;p++){
  n=src[4u+5u*p];prev=0u;
  for(uint32_t k=0;k<n;k++){
   tick=(uint32_t)src[at] | ((uint32_t)src[at+1u]<<8u);
   if(tick>=(uint32_t)src[0]*BB52_TICKS_BAR || (k && tick<prev) || src[at+2u]>127u)return 0;
   prev=tick;at+=sizeof(bb52_event_t);
  }
 }
 return at==length;
}
static void bb71d_unpack_drum(const uint8_t *src){uint32_t p,n;size_t at=BB71D_DRUM_HEADER;
 bb52_bars=src[0];bb52_selected_pad=src[1];bb440_drum_selected_pad=src[2];bb440_click_on=src[3];
 for(p=0u;p<BB52_PADS;p++){
  bb52_count[p]=src[4u+5u*p];bb52_grid[p]=src[4u+5u*p+1u];
  bb52_swing[p]=src[4u+5u*p+2u];bb52_mute[p]=src[4u+5u*p+3u];
  bb52_pad_velocity[p]=src[4u+5u*p+4u];
 }
 for(p=0u;p<BB52_PADS;p++){
  n=(uint32_t)bb52_count[p]*sizeof(bb52_event_t);
  bb71_copy_bytes((uint8_t *)bb52_hits[p],src+at,n);at+=n;
 }
 bb52_step_armed=0u;}
static uint32_t bb71d_u32(const uint8_t *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8u)|((uint32_t)p[2]<<16u)|((uint32_t)p[3]<<24u);}
static int bb71d_validate_sample(const uint8_t *src){uint32_t t,k,start,end;
 if(src[sizeof(bb410_track_state)]>=BB410_TRACKS)return 0;
 for(t=0u;t<BB410_TRACKS;t++){
  const uint8_t *p=src+t*sizeof(bb410_track_state_t);
  start=bb71d_u32(p+offsetof(bb410_track_state_t,master_start));
  end=bb71d_u32(p+offsetof(bb410_track_state_t,master_end));
  if(end>BB_CHOP_BREAK_FRAMES || start>=end)return 0;
  for(k=0u;k<BB_CHOP_COUNT;k++){
   start=bb71d_u32(p+offsetof(bb410_track_state_t,slice_start)+k*4u);
   end=bb71d_u32(p+offsetof(bb410_track_state_t,slice_end)+k*4u);
   if(start>end || end>BB_CHOP_BREAK_FRAMES)return 0;
  }
 }
 return 1;
}
static int bb71d_validate_seq(const uint8_t *src){uint32_t t;
 const uint8_t *length=src+sizeof(bb430_seq_event);
 for(t=0u;t<BB430_SEQ_TRACKS;t++)if(length[t]<1u || length[t]>BB430_SEQ_STEPS)return 0;
 return 1;
}
static void bb71_take_snapshot(uint32_t notes){bb71_section sections[8];size_t outsz=0u;int dr,arp;uint16_t bpm;
 if(!bb71_snapshot_allowed(notes)){bb71_status=3u;bb430_mark_page();return;}
 bb71d_pack_seq();bb71d_pack_bass();bb71d_pack_sample();bb71d_pack_synth();bb71d_pack_mix();
 dr=bb71d_pack_drum();if(dr<0){bb71_status=5u;bb430_mark_page();return;}
 arp=bb721_pack_arp(bb721_arp_bytes,sizeof(bb721_arp_bytes));
 if(arp<0){bb71_status=5u;bb430_mark_page();return;}
 bpm=bb430_bpm;bb71d_globals[0]=(uint8_t)bpm;bb71d_globals[1]=(uint8_t)(bpm>>8);
 sections[0]=(bb71_section){BB71_SEC_SEQUENCER,bb71d_seq,(uint16_t)sizeof(bb71d_seq)};
 sections[1]=(bb71_section){BB71_SEC_DRUMS,bb71d_drum,(uint16_t)dr};
 sections[2]=(bb71_section){BB71_SEC_SAMPLER,bb71d_sample,(uint16_t)sizeof(bb71d_sample)};
 sections[3]=(bb71_section){BB71_SEC_SYNTH,bb71d_synth,(uint16_t)sizeof(bb71d_synth)};
 sections[4]=(bb71_section){BB71_SEC_MIXER_FX,bb71d_mix,(uint16_t)sizeof(bb71d_mix)};
 sections[5]=(bb71_section){BB71_SEC_GLOBAL,bb71d_globals,2u};
 sections[6]=(bb71_section){BB71_SEC_BASS,bb71d_bass,(uint16_t)sizeof(bb71d_bass)};
 sections[7]=(bb71_section){8u,bb721_arp_bytes,(uint16_t)arp};
 /* Check capacity BEFORE writing into the only saved record. */
 if(BB71_HEADER_BYTES+8u*4u+sizeof(bb71d_seq)+(size_t)dr+sizeof(bb71d_sample)+sizeof(bb71d_synth)+sizeof(bb71d_mix)+2u+sizeof(bb71d_bass)+(size_t)arp>BB721_WIRE_CAP){
  bb71_status=5u;bb430_mark_page();return;
 }
 if(bb71_encode(bb71_record,BB721_WIRE_CAP,bb71_bank,bb71_generation+1u,sections,8u,&outsz)==BB71_OK){
  bb71_generation++;bb71_record_size=outsz;bb71_record_valid=1u;bb71_status=1u;
 }else{bb71_record_valid=0u;bb71_status=4u;}
 bb430_mark_page();
}
static void bb71_restore_snapshot(uint32_t notes){bb71_section sections[8];bb71_metadata info;uint16_t bpm;int rc;
 const uint8_t *sp,*sy;
 if(!bb71_snapshot_allowed(notes)){bb71_status=3u;bb430_mark_page();return;}
 if(!bb71_record_valid){bb71_status=4u;bb430_mark_page();return;}
 rc=bb71_decode(bb71_record,bb71_record_size,bb71_bank,sections,8u,&info);
 if(rc!=BB71_OK || (info.section_count!=7u && info.section_count!=8u) ||
  sections[0].tag!=BB71_SEC_SEQUENCER || sections[0].length!=sizeof(bb71d_seq) ||
  sections[1].tag!=BB71_SEC_DRUMS || !bb71d_validate_drum(sections[1].bytes,sections[1].length) ||
  sections[2].tag!=BB71_SEC_SAMPLER || sections[2].length!=sizeof(bb71d_sample) ||
  sections[3].tag!=BB71_SEC_SYNTH || sections[3].length!=sizeof(bb71d_synth) ||
  sections[4].tag!=BB71_SEC_MIXER_FX || !bb89d_valid_fx(sections[4].bytes,sections[4].length) ||
  sections[5].tag!=BB71_SEC_GLOBAL || sections[5].length!=2u ||
  sections[6].tag!=BB71_SEC_BASS || sections[6].length!=sizeof(bb71d_bass) ||
  (info.section_count==8u && (sections[7].tag!=8u || !bb721_valid_arp(sections[7].bytes,sections[7].length)))){
  bb71_status=4u;bb430_mark_page();return;
 }
 bpm=(uint16_t)sections[5].bytes[0] | ((uint16_t)sections[5].bytes[1]<<8);
 sp=sections[2].bytes;sy=sections[3].bytes;
 if(bpm<40u || bpm>240u || !bb71d_validate_seq(sections[0].bytes) ||
  !bb71d_validate_sample(sp) ||
  sections[6].bytes[sizeof(bb65_pattern)+sizeof(bb66_free)+sizeof(bb66_raw)+sizeof(bb66_gate)]<1u ||
  sections[6].bytes[sizeof(bb65_pattern)+sizeof(bb66_free)+sizeof(bb66_raw)+sizeof(bb66_gate)]>BB65_STEPS ||
  sy[BB691_FIELDS+sizeof(bb691_bass_edits)+sizeof(bb690_fm_adsr)+sizeof(bb690_bass_adsr)]>=136u){
  bb71_status=4u;bb430_mark_page();return;
 }
 /* Decode and validate every section first; only then commit musical state. */
 bb71d_unpack_seq(sections[0].bytes);bb71d_unpack_drum(sections[1].bytes);
 bb71d_unpack_sample(sp);bb71d_unpack_synth(sy);bb71d_unpack_mix(sections[4].bytes,sections[4].length);
 bb71d_unpack_bass(sections[6].bytes);bb430_bpm=bpm;
 if(info.section_count==8u)bb721_load_arp(sections[7].bytes,sections[7].length);
 else bb721_clear_arp(); /* Legacy 7-section projects MUST NOT inherit stale arp RAM. */
 bb430_seq_step=0u;bb430_seq_record=0u;bb440_undo_valid=0u;bb66_undo_good=0u;
 bb71_status=2u;bb430_mark_page();
}
#undef BB71D_PUT
#undef BB71D_GET
