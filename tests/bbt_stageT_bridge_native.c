/* Host-only mock of the actual HOME SAVE/LOAD bridge and BBP1 format.
 * Proves real compact save, rehydration, fallback and corruption behavior.
 * Firmware source uses NULL callbacks, no physical VM/NOR operations.
 */
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "bbp2_compact.h"
#define BB71_HEADER_BYTES 56u
#define BB721_WIRE_CAP 7616u
#define BB71_OK 0
#define BB71_BAD_ARGUMENT -1
#define BB71_RAM_CAP 8192u
static uint8_t bb71_record[BB71_RAM_CAP],bb71_bank[32];
static size_t bb71_record_size;
static uint8_t bb71_record_valid,bb71_status;
static uint32_t bb71_generation;
static uint8_t bb71d_seq[512],bb71d_drum[1024],bb71d_sample[652],bb71d_synth[100];
static uint8_t bb71d_mix[78],bb71d_globals[2],bb71d_bass[160],bb721_arp_bytes[512];
static int restore_calls,mark_calls,passes;
typedef struct { uint16_t tag; const uint8_t *bytes;uint16_t length; }bb71_section;
typedef struct {uint32_t generation;uint32_t record_bytes;uint16_t section_count;uint8_t bank_sha256[32];}bb71_metadata;
#define BBP2_EMBEDDED_MINIMAL 1
#include "bbp2_compact.c"
static int bb71_equal_bytes(const uint8_t *a,const uint8_t*b,size_t n){return bbp2_equal(a,b,n);}
static int bb71_encode(uint8_t*out,size_t cap,const uint8_t bank[32],uint32_t gen,
                       const bb71_section *sec,size_t count,size_t*used){
 size_t i,j=56u;if(count!=8u||!out||!used)return -1;
 for(i=0;i<count;i++)j+=4u+sec[i].length;
 if(j>cap)return -1;
 memcpy(out,"BBP1",4u);bbp2_w16(out+4,1u);bbp2_w16(out+6,56u);
 bbp2_w32(out+8,(uint32_t)j);bbp2_w32(out+12,gen);
 memset(out+16,0,4);memcpy(out+20,bank,32u);
 bbp2_w16(out+52,(uint16_t)count);bbp2_w16(out+54,0u);
 j=56u;for(i=0;i<count;i++){
  bbp2_w16(out+j,sec[i].tag);bbp2_w16(out+j+2,sec[i].length);
  memcpy(out+j+4,sec[i].bytes,sec[i].length);j+=4u+sec[i].length;
 }
 bbp2_w32(out+16,bbp2_crc_bb1(out,j));*used=j;return 0;
}
static int bb71_decode(const uint8_t*p,size_t n,const uint8_t bank[32],
 bb71_section*out,size_t capacity,bb71_metadata*meta){
 size_t i,at=56u;uint16_t count;
 if(bbp2_verify_bbp1(p,n,bank)!=BBP2_OK)return -1;
 count=bbp2_u16(p+52);if(count>capacity)return -1;
 for(i=0;i<count;i++){
  out[i].tag=bbp2_u16(p+at);out[i].length=bbp2_u16(p+at+2u);
  out[i].bytes=p+at+4u;at+=(size_t)out[i].length+4u;
 }
 meta->generation=bbp2_u32(p+12u);meta->section_count=count;
 return 0;
}
static int bb71_snapshot_allowed(uint32_t n){(void)n;return 1;}
static void bb71_restore_snapshot(uint32_t notes){
 bb71_section s[8];bb71_metadata m;(void)notes;
 if(bb71_record_valid&&bb71_decode(bb71_record,bb71_record_size,bb71_bank,s,8u,&m)==0)
  restore_calls++;
}
static void bb430_mark_page(void){mark_calls++;}
#include "bbt_persistence_bridge.c"
static uint8_t stored[8192];static size_t stored_len;static int writes,reads;
static int fake_write(void *ctx,const uint8_t*bytes,size_t n){
 (void)ctx;if(n>sizeof(stored))return -1;
 memcpy(stored,bytes,n);stored_len=n;writes++;return 0;
}
static int fake_read(void *ctx,uint8_t*bytes,size_t cap,size_t*n){
 (void)ctx;reads++;if(stored_len>cap)return -1;
 memcpy(bytes,stored,stored_len);*n=stored_len;return 0;
}
#define CHECK(x) do{if(!(x)){fprintf(stderr,"STOP: StageT bridge %s line %d\n",#x,__LINE__);exit(1);}passes++;}while(0)
static void make_song(unsigned dense){
 bb71_section sec[8];bbp2_sink sinks[8];size_t n=0;unsigned i;
 bb787_sinks(sinks);
 for(i=0;i<8u;i++){
  sec[i].tag=sinks[i].tag;sec[i].bytes=sinks[i].bytes;
  sec[i].length=(uint16_t)(i==1u?148u:i==7u?80u:sinks[i].capacity);
  if(dense){size_t j;for(j=0;j<sec[i].length;j++)sinks[i].bytes[j]=(uint8_t)(j*17u+i*31u+1u);}
  else memset(sinks[i].bytes,0,sec[i].length);
 }
 bb71_generation=17u;
 CHECK(bb71_encode(bb71_record,BB721_WIRE_CAP,bb71_bank,bb71_generation,sec,8u,&n)==0);
 bb71_record_size=n;bb71_record_valid=1u;
}
int main(void){uint8_t original[8192];size_t n;unsigned i;
 for(i=0;i<32u;i++)bb71_bank[i]=(uint8_t)(i+30u);
 make_song(0u);n=bb71_record_size;memcpy(original,bb71_record,n);
 bb785_save_after_snapshot();CHECK(writes==0);CHECK(bb71_record_valid&&bb71_record_size==n);
 CHECK(memcmp(original,bb71_record,n)==0);
 bb787_io.write=fake_write;bb787_io.read=fake_read;
 bb785_save_after_snapshot();CHECK(writes==1);CHECK(stored_len<n);
 CHECK(memcmp(stored,"BBP2",4u)==0);CHECK(bb71_record_size==n);
 CHECK(memcmp(original,bb71_record,n)==0);CHECK(bb71_record_valid);
 bb71_record_valid=0;bb71_record_size=0;bb785_load_or_restore(0u);
 CHECK(reads==1);CHECK(restore_calls==1);CHECK(bb71_record_size==n);
 CHECK(memcmp(original,bb71_record,n)==0);
 bb71_record_valid=0;bb71_record_size=0;stored[25]^=0x40u;
 bb785_load_or_restore(0u);CHECK(restore_calls==1);CHECK(bb71_record_valid==0);
 stored[25]^=0x40u;
 bb71_bank[0]^=0x01u;bb785_load_or_restore(0u);
 CHECK(bb71_record_valid==0);CHECK(restore_calls==1);
 bb71_bank[0]^=0x01u;
 make_song(1u);n=bb71_record_size;memcpy(original,bb71_record,n);
 bb785_save_after_snapshot();CHECK(bb71_record_valid);
 CHECK(memcmp(original,bb71_record,n)==0);
 CHECK(stored_len<=n);
 bb71_record_valid=0;bb71_record_size=0;bb785_load_or_restore(0u);
 CHECK(restore_calls==2);CHECK(memcmp(original,bb71_record,n)==0);
 printf("Stage T: %d real bridge integration assertions PASS, BBP1/BBP2/backup/corruption\n",passes);
 return 0;
}
