/* Stage W: compile exact firmware LOAD bridge with fake backend and musical
 * restore. Verifies FLASH priority/failure even when a RAM snapshot exists.
 * This test does NOT access flash or replace Stage S codec/journal tests.
 */
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define BB71_HEADER_BYTES 56u
#define BB721_WIRE_CAP 7616u
#define BB71_OK 0
#define BBU_OK 0
#define BB71_BAD_ARGUMENT -1
#define BBP2_OK 0
#define BBP2_NOT_SMALLER 1
#define BBP2_INVALID -1
typedef struct {uint16_t tag;const uint8_t *bytes;uint16_t length;} bb71_section;
typedef struct {uint32_t generation,record_bytes;uint16_t section_count;} bb71_metadata;
typedef struct {uint16_t tag;const uint8_t *bytes;uint16_t length;} bbp2_section;
typedef struct {uint16_t tag;uint8_t *bytes;uint16_t capacity,length;} bbp2_sink;
static uint8_t bb71_record[BB721_WIRE_CAP],bb71_bank[32];
static uint8_t bb71d_seq[100],bb71d_drum[100],bb71d_sample[100],bb71d_synth[100],bb71d_mix[100],bb71d_globals[2],bb71d_bass[100],bb721_arp_bytes[100];
static uint8_t bb71_record_valid,bb71_status;
static size_t bb71_record_size;
static uint32_t bb71_generation;
static int flash_ok=1,bb430_seq_running=0,can_load=1,idle=1,backend_case=0;
static int reads=0,restores=0,changed_music=0,marked=0;
static int bb40_audio_idle(void){return idle;}
static int bb71_snapshot_allowed(uint32_t notes){(void)notes;return can_load;}
static void bb430_mark_page(void){marked++;}
static void bb71_restore_snapshot(uint32_t notes){
 (void)notes;restores++;
 if(backend_case==3){bb71_status=4;return;}
 if(bb71_record_valid && !memcmp(bb71_record,"BBP1",4)){bb71_status=2;changed_music++;}
 else bb71_status=4;
}
static int bb71_equal_bytes(const uint8_t *a,const uint8_t *b,size_t n){return memcmp(a,b,n)==0;}
static int bb71_decode(const uint8_t *x,size_t n,const uint8_t *bank,bb71_section *sections,size_t cap,bb71_metadata *m){
 (void)x;(void)n;(void)bank;(void)sections;(void)cap;(void)m;return BB71_BAD_ARGUMENT;
}
static int bb71_encode(uint8_t *dst,size_t cap,const uint8_t *bank,uint32_t gen,
 const bb71_section *sec,size_t count,size_t *written){
 (void)dst;(void)cap;(void)bank;(void)gen;(void)sec;(void)count;(void)written;return BB71_BAD_ARGUMENT;
}
static int bbp2_encode_sections(const bbp2_section *sec,size_t count,const uint8_t *bank,uint32_t gen,
 uint8_t *out,size_t cap,size_t *written){
 (void)sec;(void)count;(void)bank;(void)gen;(void)out;(void)cap;(void)written;return BBP2_INVALID;
}
typedef struct {int noop;} bbu_io;
static bbu_io bbu_make_io(void){bbu_io i={0};return i;}
static int bbu_next_generation(const bbu_io *io,uint32_t *next){(void)io;*next=5;return 0;}
static int bbu_device_write(void *ctx,const uint8_t *bytes,size_t n){
 (void)ctx;(void)bytes;(void)n;return -1;
}
static int bbu_device_read(void *ctx,uint8_t *dst,size_t cap,size_t *size){
 (void)ctx;reads++;assert(cap>=64);
 if(backend_case==1){/* partially overwritten buffer, failed NOR read */memset(dst,0xAC,20);return -1;}
 memset(dst,0,64);memcpy(dst,"BBP2",4);*size=64;
 dst[12]=7;
 if(backend_case==2)dst[0]='X';
 return 0;
}
static int bbp2_rehydrate_inplace(uint8_t *record,size_t stored,size_t cap,bbp2_sink *sinks,size_t count,
 const uint8_t *bank,int (*encoder)(uint8_t*,size_t,const uint8_t*,uint32_t,const bbp2_section*,size_t,size_t*),size_t *restored){
 (void)cap;(void)sinks;(void)count;(void)bank;(void)encoder;
 if(stored!=64||memcmp(record,"BBP2",4))return BBP2_INVALID;
 memcpy(record,"BBP1",4);*restored=64;return BBP2_OK;
}
#include "../hardware/ac791n/project/bbt_persistence_bridge.c"
static void reset(void){
 memset(bb71_record,0,sizeof bb71_record);memcpy(bb71_record,"RAM!",4);
 bb71_record_valid=1;bb71_record_size=64;bb71_status=0;bb71_generation=2;
 backend_case=0;reads=0;restores=0;changed_music=0;marked=0;can_load=1;
 bb787_io.read=bbu_device_read;bb787_io.write=bbu_device_write;
}
int main(void){
 reset();bb785_load_or_restore(0);
 assert(reads==1&&restores==1&&changed_music==1&&bb71_status==8&&bb71_record_valid==1);
 assert(bb71_generation==7&&memcmp(bb71_record,"BBP1",4)==0);
 reset();backend_case=1;bb785_load_or_restore(0);
 assert(reads==1&&restores==0&&changed_music==0&&bb71_status==9&&bb71_record_valid==0);
 reset();backend_case=2;bb785_load_or_restore(0);
 assert(reads==1&&restores==0&&changed_music==0&&bb71_status==9&&bb71_record_valid==0);
 reset();backend_case=3;bb785_load_or_restore(0);
 assert(reads==1&&restores==1&&changed_music==0&&bb71_status==9&&bb71_record_valid==0);
 reset();can_load=0;bb785_load_or_restore(0);
 assert(reads==0&&restores==0&&bb71_status==3&&bb71_record_valid==1);
 reset();bb787_io.read=NULL;bb785_load_or_restore(0);
 assert(reads==0&&restores==0&&bb71_status==9&&bb71_record_valid==1);
 puts("Stage W: 6 explicit FLASH recall and failure/unchanged-live-state scenarios PASS");
 return 0;
}
