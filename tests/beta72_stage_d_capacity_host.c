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
static int test(void){uint32_t i,p;
 bb430_bpm=107;bb65_length=16;bb65_level=72;bb52_bars=1;bb52_selected_pad=7;
 bb440_drum_selected_pad=7;bb46_factory_index=13;bb49_rate=2;
 for(i=0;i<5;i++)bb440_seq_length[i]=16;
 for(i=0;i<3;i++){
  bb410_track_state[i].master_start=0;
  bb410_track_state[i].master_end=76800;
  bb410_track_state[i].track_gain_q15=32768;
  for(p=0;p<24;p++){bb410_track_state[i].slice_start[p]=p*3000;bb410_track_state[i].slice_end[p]=(p+1)*3000;}
 }
 for(i=0;i<16;i++)bb52_pad_velocity[i]=127;
 bb52_count[7]=2;bb52_hits[7][0]=(bb52_event_t){0,127,0};bb52_hits[7][1]=(bb52_event_t){192,80,0};
 bb430_seq_event[0][0]=12;bb440_seq_velocity[0][0]=95;
 bb440_seq_raw_tick[0][0]=4;bb60_note[0][9]=20;
 bb71_take_snapshot(0);if(bb71_status!=1 || !bb71_record_valid || bb71_record_size>8192)return 11;
 bb430_bpm=90;bb65_level=3;bb52_count[7]=0;bb440_seq_velocity[0][0]=0;
 bb440_seq_raw_tick[0][0]=0;bb60_note[0][9]=0;
 bb430_seq_event[0][0]=0;bb410_track_state[0].slice_start[0]=100;
 bb71_restore_snapshot(0);
 if(bb71_status!=2 || bb430_bpm!=107 || bb65_level!=72 || bb52_count[7]!=2 || bb52_hits[7][1].tick!=192 || bb52_hits[7][1].vel!=80)return 12;
 if(bb440_seq_velocity[0][0]!=95 || bb440_seq_raw_tick[0][0]!=4 || bb60_note[0][9]!=20 || bb430_seq_event[0][0]!=12 || bb410_track_state[0].slice_start[0]!=0)return 13;
 /* oversized beat refuses to replace last good snapshot */
 for(i=0;i<16;i++)bb52_count[i]=40;
 uint32_t gen=bb71_generation;bb71_take_snapshot(0);
 if(bb71_status!=5 || bb71_generation!=gen || !bb71_record_valid)return 14;
 /* existing snapshot still valid; CRC failure correctly blocked */
 bb71_record[75]^=0x80u;
 bb71_restore_snapshot(0);if(bb71_status!=4)return 15;
 return 0;
}
int main(void){
 const size_t cap=(size_t)BB71_HEADER_BYTES+7u*4u+(size_t)BB71D_SEQ_LEN+
 (size_t)BB71D_BASS_LEN+(size_t)BB71D_SAMPLE_LEN+(size_t)BB71D_SYNTH_LEN+
 (size_t)BB71D_MIX_LEN+2u+(size_t)BB71D_DRUM_HEADER+
 BB71D_DRUM_MAX_HITS*sizeof(bb52_event_t);
 printf("COMPILED STAGE D MAX: %zu\n",cap);
 if(cap!=7473u)return 17;
 return test();
}
