#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "bbu_sector_journal.h"
#define SIZE (BBU_END-BBU_BASE)
static uint8_t flash[SIZE];
static int steps,cut,erased,programmed;
static int read_flash(void *ctx,uint32_t a,uint8_t*d,uint32_t n){(void)ctx;assert(a>=BBU_BASE&&a+n<=BBU_END);memcpy(d,flash+(a-BBU_BASE),n);return 0;}
static int erase_flash(void*ctx,uint32_t a){(void)ctx;assert(a>=BBU_BASE&&a<BBU_END&&a%4096==0);if(cut>0&&++steps==cut)return -1;memset(flash+(a-BBU_BASE),255,4096);erased++;return 0;}
static int program_flash(void*ctx,uint32_t a,const uint8_t*d,uint32_t n){uint32_t i;(void)ctx;assert(a>=BBU_BASE&&a+n<=BBU_END&&n<=256&&(a%256+n)<=256);if(cut>0&&++steps==cut)return -1;
 for(i=0;i<n;i++){uint8_t old=flash[a-BBU_BASE+i];assert((old&d[i])==d[i]);flash[a-BBU_BASE+i]=d[i];}programmed++;return 0;}
static uint8_t legacy[32],actual[32];
static bbu_io io={0,1,read_flash,erase_flash,program_flash,{0},{0}};
static size_t sample(uint8_t*out,size_t n,uint32_t gen,uint8_t id){size_t i;assert(n<=BBU_MAX_SONG);memset(out,0,n);memcpy(out,"BBP2",4);out[4]=2;out[6]=56;out[8]=n;out[9]=n>>8;out[12]=gen;out[13]=gen>>8;out[14]=gen>>16;out[15]=gen>>24;memcpy(out+20,legacy,32);for(i=56;i<n;i++)out[i]=(uint8_t)((i*19+id)%251);return n;}
static void reset(void){memset(flash,255,sizeof(flash));steps=cut=erased=programmed=0;}
int main(void){uint8_t song[BBU_MAX_SONG],back[BBU_MAX_SONG];size_t n,len;int rc,i,interrupted=0;
 for(i=0;i<32;i++){legacy[i]=(uint8_t)i;actual[i]=(uint8_t)(255-i);}memcpy(io.legacy_bank_sha,legacy,32);memcpy(io.actual_bank_sha,actual,32);reset();
 assert(bbu_load(&io,back,sizeof(back),&len)==BBU_EMPTY);assert(len==0);
 io.write_approved=0;n=sample(song,7616,1,1);assert(bbu_save(&io,song,n)==BBU_LOCKED&&erased==0&&programmed==0);io.write_approved=1;
 assert(bbu_save(&io,song,n)==BBU_OK);assert(erased==2&&programmed>0);
 assert(bbu_load(&io,back,sizeof(back),&len)==BBU_OK&&len==n&&memcmp(song,back,len)==0);
 /* New generation chooses other slot, preservation of old if torn. */
 n=sample(song,5600,2,9);steps=0;cut=3;assert(bbu_save(&io,song,n)==BBU_IO);cut=0;steps=0;
 assert(bbu_load(&io,back,sizeof(back),&len)==BBU_OK&&len==7616&&back[12]==1);
 assert(bbu_save(&io,song,n)==BBU_OK);
 assert(bbu_load(&io,back,sizeof(back),&len)==BBU_OK&&len==5600&&back[12]==2);
 /* Newest copy corrupted: load previous generation. */
 flash[(BBU_BASE+2*BBU_SLOT-1)-BBU_BASE]=0; /* unrelated spare erased location */
 flash[BBU_SLOT+BBU_PAYLOAD_OFFSET+512]^=0x80;
 assert(bbu_load(&io,back,sizeof(back),&len)==BBU_OK&&len==7616&&back[12]==1);
 /* Refuse to overwrite foreign page even when one valid copy remains. */
 reset();flash[0]='X';n=sample(song,1000,1,1);
 assert(bbu_save(&io,song,n)==BBU_FOREIGN&&erased==0);
 /* Foreign data in second slot also blocks, even though first blank. */
 reset();flash[BBU_SLOT+4]='X';assert(bbu_save(&io,song,n)==BBU_FOREIGN&&erased==0);
 /* Refuse unknown bank, no erases. */
 reset();assert(bbu_save(&io,song,n)==BBU_OK);{uint8_t altered[32];memset(altered,3,32);memcpy(io.actual_bank_sha,altered,32);n=sample(song,1000,2,2);i=erased;
  assert(bbu_save(&io,song,n)==BBU_BANK&&erased==i);memcpy(io.actual_bank_sha,actual,32);}
 /* Full-size song always fits both-sector slot; malformed/oversize blocked. */
 reset();n=sample(song,7616,42,4);assert(bbu_save(&io,song,n)==BBU_OK);assert(bbu_save(&io,song,n)==BBU_STALE);
 assert(bbu_load(&io,back,sizeof(back),&len)==BBU_OK&&len==n&&memcmp(song,back,n)==0);
 /* Fail each write step on second slot and confirm last good copy remains. */
 for(i=1;i<=38;i++){reset();sample(song,500,1,1);assert(bbu_save(&io,song,500)==BBU_OK);sample(song,7616,2,2);
   steps=0;cut=i;rc=bbu_save(&io,song,7616);cut=0;
   if(rc==BBU_IO){interrupted++;assert(bbu_load(&io,back,sizeof(back),&len)==BBU_OK&&back[12]==1);}
 }
 assert(interrupted>=34);
 /* Interrupted header program: ownership marker is ours, CRC incomplete. */
 reset();sample(song,500,1,1);assert(bbu_save(&io,song,500)==BBU_OK);
 memcpy(flash+BBU_SLOT,"BBJP",4);flash[BBU_SLOT+4]=1;flash[BBU_SLOT+5]=1;
 assert(bbu_load(&io,back,sizeof(back),&len)==BBU_OK&&back[12]==1);
 sample(song,500,2,2);assert(bbu_save(&io,song,500)==BBU_OK);
 /* Unknown second header blocks SAVING but never hides a valid older copy. */
 flash[BBU_SLOT] = 'X';
 assert(bbu_load(&io,back,sizeof(back),&len)==BBU_OK&&back[12]==1);
 i=erased;assert(bbu_save(&io,song,500)==BBU_FOREIGN&&erased==i);
 printf("Stage U: A/B journal PASS (%d injected interruption points, 7616-byte records, partial headers, foreign protection)\n",interrupted);
 return 0;}
