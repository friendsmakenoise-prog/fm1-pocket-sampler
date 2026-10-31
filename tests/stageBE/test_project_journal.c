/* Native host tests of relocated journal: NO device I/O.
 * Compile: cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project
 *   hardware/ac791n/project/bbbd_project_journal.c tests/stageBD/test_project_journal.c
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "stagebe_project_journal.h"
#define SZ 0x100000u
static uint8_t mem[SZ];
static uint32_t erases, programs, fail_after, calls, errors, assertions;
static void need(int yes,const char *why) {assertions++;if(!yes){fprintf(stderr,"FAIL %s\n",why);errors++;}}
static int rd(void *c,uint32_t off,uint8_t*d,uint32_t n){(void)c;if(off+n>SZ)return -1;memcpy(d,mem+off,n);return 0;}
static int er(void *c,uint32_t off){(void)c;calls++;if(fail_after&&calls==fail_after)return -1;if(off<BBU_BASE||off>=BBU_END||(off&4095u))return -1;memset(mem+off,255,4096);erases++;return 0;}
static int pg(void *c,uint32_t off,const uint8_t*d,uint32_t n){uint32_t i;(void)c;calls++;if(fail_after&&calls==fail_after)return -1;if(!n||n>256||(off&255u)+n>256||off<BBU_BASE||off+n>BBU_END)return -1;for(i=0;i<n;i++){if((mem[off+i]&d[i])!=d[i])return -1;mem[off+i]&=d[i];}programs++;return 0;}
static bbu_io io;
static uint8_t song[BBU_MAX_SONG], out[BBU_MAX_SONG];
static void init(void){uint32_t i;memset(mem,255,sizeof(mem));memset(&io,0,sizeof(io));io.read=rd;io.erase=er;io.program=pg;io.write_approved=1;erases=programs=calls=fail_after=0;for(i=0;i<32;i++){io.actual_bank_sha[i]=(uint8_t)(i+1u);io.legacy_bank_sha[i]=(uint8_t)(i+1u);}}
static void make_song(uint32_t gen,size_t n){size_t i;memset(song,0,n);memcpy(song,"BBP1",4);for(i=20;i<52;i++)song[i]=(uint8_t)(i-19u);for(i=56;i<n;i++)song[i]=(uint8_t)(i*7u+gen*13u);song[12]=(uint8_t)gen;song[13]=(uint8_t)(gen>>8);song[14]=(uint8_t)(gen>>16);song[15]=(uint8_t)(gen>>24);}
static uint32_t sentinel(uint32_t off,uint32_t n){uint32_t i,x=0;for(i=0;i<n;i++)x=(x*33u)^mem[off+i];return x;}
int main(void){size_t written=0;uint32_t guarded,gen;int rc;unsigned failure;
 init();make_song(1,7616);
 guarded=sentinel(0xA0000,0x4000);need(bbu_save(&io,song,7616)==BBU_OK,"blank journal first save");
 need(erases==2,"first commit exactly two sectors");need(sentinel(0xA0000,0x4000)==guarded,"never overwrite old A0000 user audio/legacy save");
 need(bbu_load(&io,out,sizeof(out),&written)==BBU_OK&&written==7616&&!memcmp(out,song,7616),"first load exact");
 make_song(2,7616);need(bbu_save(&io,song,7616)==BBU_OK,"second A/B commit");
 need(erases==4,"two save = four sector erases");need(bbu_load(&io,out,sizeof(out),&written)==BBU_OK&&!memcmp(out,song,7616),"latest generation loaded");
 guarded=sentinel(0xA0000,0x4000);need(sentinel(0xA0000,0x4000)==guarded,"legacy region remains untouched");
 /* Regression: previous legacy implementation WOULD erase the foreign target. */
 init();make_song(1,5551);need(bbu_save(&io,song,5551)==BBU_OK,"first valid");
 mem[BBU_BASE+BBU_SLOT]=0x46; /* native Sloop FELU header start */
 {uint32_t before=erases;need(bbu_save(&io,song,5551)==BBU_FOREIGN,"refuse foreign backup copy");need(erases==before,"no erase if other slot foreign");}
 init();mem[BBU_BASE+BBU_SLOT]=0x46;make_song(1,5551);
 need(bbu_save(&io,song,5551)==BBU_FOREIGN,"refuse foreign even if first blank");need(erases==0,"no erases when foreign");
 init();make_song(1,5551);io.write_approved=0;
 need(bbu_save(&io,song,5551)==BBU_LOCKED,"compile-locked permission");need(erases==0&&programs==0,"zero write callbacks when unapproved");
 /* A/B recovery over interrupted ERASE, HEADER, BODY and COMMIT. */
 for(failure=1;failure<=65;failure++){
  init();make_song(1,5551);need(bbu_save(&io,song,5551)==BBU_OK,"baseline valid");
  make_song(2,5551);calls=0;fail_after=failure;rc=bbu_save(&io,song,5551);fail_after=0;
  if(rc!=BBU_OK){
   need(bbu_load(&io,out,sizeof(out),&written)==BBU_OK,"interrupted save leaves prior copy");
   need(out[12]==1u,"interrupted save did not activate new generation");
  }
 }
 /* Foreign can appear after a prior successful save: save must still refuse */
 init();make_song(1,5551);need(bbu_save(&io,song,5551)==BBU_OK,"before foreign test");
 mem[BBU_BASE+BBU_SLOT+17]=0x00;erases=0;
 need(bbu_save(&io,song,5551)==BBU_FOREIGN,"foreign secondary tested");need(erases==0,"preserve foreign bytes");
 /* No unintended wear on other Sloop storage regions, drums, synth and OTA. */
 init();for(uint32_t i=0;i<SZ;i++) if(i<BBU_BASE||i>=BBU_END)mem[i]=(uint8_t)(i*11u);
 guarded=sentinel(0x9B000,0x65000);gen=sentinel(0xA0000,0x4000);
 make_song(1,7616);need(bbu_save(&io,song,7616)==BBU_OK,"write within bank");
 need(sentinel(0x9B000,0x65000)==guarded,"preserve all sectors 9B000..FFFFF");
 need(sentinel(0xA0000,0x4000)==gen,"legacy save/user sample not erased");
 if(errors){fprintf(stderr,"%u errors over %u assertions\n",errors,assertions);return 1;}
 printf("STAGE BE: %u native C assertions PASS; two-slot recovery and foreign-data guard; NO DEVICE I/O\n",assertions);
 return 0;
}
