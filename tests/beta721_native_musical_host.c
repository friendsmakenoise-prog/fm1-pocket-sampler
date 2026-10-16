/* Freestanding simulator for B-Boy Stage D RAM musical-state snapshot. */
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
#define BB430_SEQ_TRACKS 5u
#define BB430_SEQ_STEPS 64u
#define BB65_STEPS 64u
#define BB410_TRACKS 3u
#define BB_CHOP_COUNT 24u
#define BB_CHOP_BREAK_FRAMES 76800u
#define BB52_PADS 16u
#define BB52_MAX_EVENTS 128u
#define BB52_TICKS_BAR 384u
#define BB_SAMPLE_PAD_COUNT 16u
#define BB691_FIELDS 26u
#define BB691_UNSET 255u
#define BB71_RAM_CAP 8192u
#include "bb71_project_format.c"
static uint8_t bb430_seq_event[BB430_SEQ_TRACKS][BB430_SEQ_STEPS];
static uint8_t bb440_seq_length[BB430_SEQ_TRACKS];
static uint8_t bb440_seq_grid[BB430_SEQ_TRACKS],bb440_seq_swing[BB430_SEQ_TRACKS];
static uint8_t bb440_seq_mute[BB430_SEQ_TRACKS],bb440_seq_velocity[BB430_SEQ_TRACKS][BB430_SEQ_STEPS];
static uint8_t bb440_seq_free[BB430_SEQ_TRACKS][BB430_SEQ_STEPS];
static uint16_t bb440_seq_raw_tick[BB430_SEQ_TRACKS][BB430_SEQ_STEPS],bb440_fm_gate[BB430_SEQ_STEPS];
static uint8_t bb48_note2[BB430_SEQ_STEPS],bb60_note[4][64],bb61_seq_octave[6][64],bb62_seq_midi[6][64];
static uint16_t bb48_gate2[BB430_SEQ_STEPS],bb60_gate[4][64];
static uint8_t bb65_pattern[BB65_STEPS],bb66_free[BB65_STEPS],bb65_length;
static uint16_t bb66_raw[BB65_STEPS],bb66_gate[BB65_STEPS];
static uint8_t bb66_grid,bb66_swing,bb66_timing,bb65_preset,bb65_level,bb65_muted;
typedef struct {
 uint32_t master_start,master_end,slice_start[BB_CHOP_COUNT],slice_end[BB_CHOP_COUNT];
 uint32_t track_gain_q15,slice_gain_q15[BB_CHOP_COUNT];
 int8_t track_tune,slice_tune[BB_CHOP_COUNT];
 uint8_t edit_stage,chop_mode,link_chops,manual_armed,manual_started,manual_next;
 uint8_t selected_slice,active_slices,zoom,focus_end,muted;
} bb410_track_state_t;
static bb410_track_state_t bb410_track_state[BB410_TRACKS];
static uint8_t bb410_active_track;static int8_t bb_sample_tune;
static uint8_t bb40_manual_armed,bb40_manual_started,bb40_wave_cache_valid;
static uint8_t bb691_fm_edits[128][BB691_FIELDS],bb691_bass_edits[10][BB691_FIELDS];
static uint8_t bb690_fm_adsr[4],bb690_bass_adsr[10][4];
static uint8_t bb46_factory_index,bb65_arp,bb65_arp_rate,bb65_gate,bb49_mode,bb49_chord;
static uint8_t bb49_pattern,bb49_rate,bb49_gate,bb49_user_count,bb65_boost,bb65_seq_enabled;
static uint8_t bb691_fm_dirty[128],bb54_cached_index;
static uint8_t bb53_level[5],bb53_mute[5],bb631_pad_level[16];
static uint16_t bb631_pad_gain_q8[16];
static uint8_t bb686_shape[2],bb686_rate[2],bb686_depth[2];
static int8_t bb686_vol[2][2];static uint32_t bb686_cached_bpm;
typedef struct {uint16_t tick;uint8_t vel,reserved;} bb52_event_t;
static bb52_event_t bb52_hits[BB52_PADS][BB52_MAX_EVENTS];
static uint8_t bb52_count[BB52_PADS],bb52_grid[BB52_PADS],bb52_swing[BB52_PADS];
static uint8_t bb52_mute[BB52_PADS],bb52_pad_velocity[BB52_PADS],bb52_bars,bb52_selected_pad;
static uint8_t bb440_drum_selected_pad,bb440_click_on,bb52_step_armed;
static uint16_t bb430_bpm;static uint8_t bb430_seq_step,bb430_seq_record,bb440_undo_valid,bb66_undo_good;
static uint8_t bb71_record[BB71_RAM_CAP];static size_t bb71_record_size;
static uint32_t bb71_generation;static uint8_t bb71_record_valid,bb71_status;
static const uint8_t bb71_bank[32]={42};
static uint32_t bb71_snapshot_allowed(uint32_t notes){return notes==0u;}
static void bb430_mark_page(void){}
static void bb410_save_working(uint32_t t){(void)t;}
static void bb410_load_working(uint32_t t){(void)t;}
static void bb40_preview_stop(void){}
#include "bb71_stage_d.c"

#define BB49_PRINT_MAX 256u
#define BB49_NOTES 27u
#define BB687_CAP 256u
typedef struct {uint16_t tick;uint8_t key,gate;} bb49_print_event_t;
typedef struct {uint16_t tick;uint8_t key,gate;} bb687_event_t;
static bb49_print_event_t bb49_print[256];
static bb687_event_t bb687_ev[256];
static uint8_t bb62_print_midi[256];
static uint16_t bb49_print_count,bb687_count,bb49_print_undo_count,bb687_undo_count;
static uint8_t bb49_print_undo_valid;
static int8_t bb49_user_intervals[6]={0,3,7,10,0,0};
#include "bb721_arp_bridge.c"
static void init(void){
  bb430_bpm=100;bb65_length=16;bb52_bars=1;bb49_user_count=4;
  for(int i=0;i<5;i++)bb440_seq_length[i]=16;
  for(int i=0;i<3;i++){
    bb410_track_state[i].master_start=0;bb410_track_state[i].master_end=76800;
    for(int j=0;j<24;j++){
      bb410_track_state[i].slice_start[j]=j*3000;
      bb410_track_state[i].slice_end[j]=(j+1)*3000;
    }
  }
  for(int i=0;i<16;i++)bb52_pad_velocity[i]=127;
}
static void record_events(void){
  bb49_print_count=3;bb687_count=4;
  bb49_print[0]=(bb49_print_event_t){0,7,12};bb62_print_midi[0]=57;
  bb49_print[1]=(bb49_print_event_t){24,12,8};bb62_print_midi[1]=65;
  bb49_print[2]=(bb49_print_event_t){48,7,12};bb62_print_midi[2]=57;
  bb687_ev[0]=(bb687_event_t){0,5,8};bb687_ev[1]=(bb687_event_t){24,3,11};
  bb687_ev[2]=(bb687_event_t){48,8,7};bb687_ev[3]=(bb687_event_t){72,2,16};
  bb49_user_intervals[1]=4;bb49_user_intervals[3]=12;
  bb52_count[1]=1;bb52_hits[1][0]=(bb52_event_t){0,110,0};
  bb65_pattern[1]=9;
}
static int check_roundtrip(void){
  bb71_section v[8];bb71_metadata m;size_t legacy_sz=0;
  uint8_t legacy[8192];
  init();record_events();
  bb71_take_snapshot(0);
  if(bb71_status!=1u || !bb71_record_valid || bb71_record_size>7616) return 1;
  if(bb71_decode(bb71_record,bb71_record_size,bb71_bank,v,8u,&m)!=BB71_OK || m.section_count!=8u || v[7].tag!=8u)return 2;
  if(v[7].length!=12+5*3+4*4)return 3;
  bb49_print_count=0;bb687_count=0;bb65_pattern[1]=255;
  bb49_user_intervals[1]=3;bb62_print_midi[1]=0;
  bb71_restore_snapshot(0);
  if(bb71_status!=2u || bb49_print_count!=3u || bb687_count!=4u ||
     bb49_print[1].tick!=24 || bb49_print[1].key!=12 || bb62_print_midi[1]!=65 ||
     bb687_ev[3].tick!=72 || bb687_ev[3].gate!=16 ||
     bb49_user_intervals[1]!=4 || bb49_user_intervals[3]!=12 || bb65_pattern[1]!=9)return 4;
  /* Compatible 7-section (user My Beat style) archive clears old ARP RAM. */
  if(bb71_encode(legacy,sizeof(legacy),bb71_bank,10,v,7u,&legacy_sz)!=BB71_OK)return 5;
  bb71_copy_bytes(bb71_record,legacy,legacy_sz);bb71_record_size=legacy_sz;
  bb71_restore_snapshot(0);
  if(bb71_status!=2u || bb49_print_count || bb687_count || bb65_pattern[1]!=9 ||
     bb49_user_intervals[1]!=3)return 6;
  /* Malicious or damaged TLV with authentic outer CRC: reject before state mutation. */
  if(bb71_encode(bb71_record,sizeof(bb71_record),bb71_bank,11,v,8u,&legacy_sz)!=BB71_OK)return 7;
  bb71_record_size=legacy_sz;bb71_record_valid=1u;
  bb49_print_count=2;bb687_count=2;
  /* V was backed by bb71_record; verify that count validation catches absurd lengths. */
  bb71_section w[8];bb71_metadata m2;
  if(bb71_decode(bb71_record,bb71_record_size,bb71_bank,w,8u,&m2)!=BB71_OK)return 8;
  uint8_t bad[128];
  if(w[7].length>sizeof(bad))return 9;
  bb71_copy_bytes(bad,w[7].bytes,w[7].length);bad[1]=255;bad[2]=127;
  w[7].bytes=bad;
  if(bb71_encode(bb71_record,sizeof(bb71_record),bb71_bank,12,w,8u,&legacy_sz)!=BB71_OK)return 10;
  bb71_record_size=legacy_sz;
  bb71_restore_snapshot(0);
  if(bb71_status!=4u || bb49_print_count!=2 || bb687_count!=2)return 11;
  /* Dense drum + ARP must fail safely WITHOUT destroying an earlier record. */
  bb71_take_snapshot(0); /* this smaller save is valid */
  if(bb71_status!=1 || !bb71_record_valid)return 12;
  uint32_t oldgen=bb71_generation;size_t oldlen=bb71_record_size;
  for(int i=0;i<16;i++)bb52_count[i]=32; /* 512 drum events */
  bb49_print_count=15;bb687_count=15; /* >7616; must reject atomically */
  bb71_take_snapshot(0);
  if(bb71_status!=5 || !bb71_record_valid || bb71_generation!=oldgen || bb71_record_size!=oldlen)return 13;
  puts("PASS: 8/7-section musical RAM snapshot, printed ARPs, chords, MIDI, CRC, overflow");
  return 0;
}
int main(void){int rc=check_roundtrip();if(rc)fprintf(stderr,"FAIL native musical save %d\n",rc);return rc;}
