#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#include <string.h>
#define BB410_TRACKS 3u
#define BB430_SEQ_STEPS 64u
#define BB_CHOP_COUNT 24u
#define BB203_GATE 2u
#define BB430_PAGE_SEQ 2u
#define BB430_PAGE_SAMPLER 1u
#define BB440_INFO_MASK 1u
static uint8_t bb430_seq_event[5][64],bb203_modes[3][24],bb430_seq_running,bb440_recording_active,bb440_record_track,bb430_page,bb430_seq_return_page,bb430_seq_track,bb410_active_track,bb440_seq_grid[5];
static uint32_t bb440_transport_tick;
static uint32_t bb440_grid_ticks(uint32_t grid){(void)grid;return 24;}
static void bb431_seq_mark(uint32_t mask){(void)mask;}
#include "beta209_sampler_gate.inc"
int main(void){
 uint8_t buf[BB209_GATE_BYTES];uint16_t old[3][64];
 assert(bb209_gate_pack(buf)==0);assert(bb209_duration(0,1)==24);
 bb430_seq_running=bb440_recording_active=1;bb430_page=2;bb430_seq_return_page=1;bb203_modes[0][4]=2;
 bb440_transport_tick=370;bb209_store(0,15,4);bb430_seq_event[0][15]=4;
 bb440_transport_tick=430;bb209_poll(1u<<4);assert(bb209_pending);bb209_poll(0);assert(bb209_gate[0][15]==60&&!bb209_pending);
 bb440_transport_tick=UINT32_MAX-4;bb209_store(0,15,4);bb440_transport_tick=5;bb209_finish(5);assert(bb209_gate[0][15]==10);
 bb209_store(0,15,4);bb209_finish(5);assert(bb209_gate[0][15]==1);
 bb209_store(0,15,4);bb209_finish(10000);assert(bb209_gate[0][15]==6144);
 bb209_store(0,15,5);bb430_seq_event[0][15]=5;assert(!bb209_pending&&bb209_gate[0][15]==0);
 for(unsigned t=0;t<3;t++)for(unsigned s=0;s<64;s++)bb209_gate[t][s]=t*64+s;
 memcpy(old,bb209_gate,sizeof old);assert(bb209_gate_pack(buf)==388);assert(bb209_gate_valid(buf,388));memset(bb209_gate,0,sizeof old);bb209_gate_load(buf,388);assert(!memcmp(old,bb209_gate,sizeof old));
 buf[5]=255;assert(!bb209_gate_valid(buf,388));bb209_gate_load(buf,388);assert(!memcmp(old,bb209_gate,sizeof old));bb209_gate_load(0,0);assert(bb209_gate_pack(buf)==0);
 return 0;
}
