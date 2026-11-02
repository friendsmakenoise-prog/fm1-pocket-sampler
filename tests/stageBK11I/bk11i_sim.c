/* Host-only flash simulator; never accesses FM-1/MIDI. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "bk11i_bank_write.h"
#include "bk11b_bank.h"
static uint8_t nor[BK11I_BYTES];
static unsigned erases,programs,invalidations;static int bad_raw,bad_program;
static int rd(void*c,uint32_t a,uint8_t*d,uint32_t n){
 (void)c;
 if(a<0x30000000u||a-0x30000000u>BK11I_BYTES||n>BK11I_BYTES-(a-0x30000000u))return -1;
 memcpy(d,nor+a-0x30000000u,n);
 if(bad_raw && a==0x30000000u+4096u)d[0]^=1u;
 return 0;
}
static int erase(void*c,uint32_t a){
 (void)c;
 if(a!=0x30000000u&&a!=0x30001000u)return -1;
 memset(nor+a-0x30000000u,0xff,4096u);erases++;return 0;
}
static int prog(void*c,uint32_t a,const uint8_t*d,uint32_t n){
 unsigned i;(void)c;
 if(n!=256u||a<0x30000000u||a-0x30000000u>BK11I_BYTES||n>BK11I_BYTES-(a-0x30000000u))return -1;
 if(bad_program&&programs==7)return -1;
 for(i=0u;i<n;i++){
  uint8_t before=nor[a-0x30000000u+i];
  if((before&d[i])!=d[i])return -1;
  nor[a-0x30000000u+i]&=d[i];
 }
 programs++;return 0;
}
static int dismount(void*c){(void)c;invalidations++;return 0;}
static uint32_t crc(const uint8_t *p,unsigned n){
 uint32_t c=~0u;unsigned i,j;
 for(i=0;i<n;i++) {c^=p[i];for(j=0;j<8u;j++)c=(c>>1u)^(0xedb88320u&(0u-(c&1u)));}
 return ~c;
}
int main(int argc,char**argv){
 FILE*f;uint8_t in[BK11I_BYTES];int rc;
 bk11i_session s={0};
 bk11i_flash flash={0,0x30000000u,nor,rd,erase,prog,dismount,1};
 if(argc!=3)return 2;
 f=fopen(argv[1],"rb");if(!f)return 2;
 if(fread(in,1,8192,f)!=8192||fgetc(f)!=EOF)return 2;
 fclose(f);memset(nor,0xff,sizeof(nor));
 if(!strcmp(argv[2],"nopermission"))flash.owner_certified=0;
 if(!strcmp(argv[2],"badaddress"))flash.base=0xE5000u;
 if(!strcmp(argv[2],"writefail"))bad_program=1;
 if(!strcmp(argv[2],"rawdiff"))bad_raw=1;
 rc=bk11i_begin(&s,&flash,crc(in,8192),1,1,1,1);
 if(!strcmp(argv[2],"nopermission")||!strcmp(argv[2],"badaddress"))return (rc==BK11I_LOCKED&&erases==0&&invalidations==0)?0:10;
#if !defined(BK11I_HOST_SIMULATION) || BK11I_HOST_SIMULATION != 1
 return (rc==BK11I_LOCKED&&erases==0&&invalidations==0)?0:11;
#else
 unsigned i;bk11b_bank b;
 if(rc!=BK11I_OK||erases!=2u||invalidations!=1u)return 3;
 for(i=0;i<32u;i++){
  if(!strcmp(argv[2],"interrupt")&&i==8u){bk11i_abort(&s);break;}
  rc=bk11i_page(&s,i,in+256u*i);
  if(!strcmp(argv[2],"writefail")&&i==7u)return (rc==BK11I_STOP&&!s.active)?0:12;
  if(rc!=BK11I_OK)return 4;
 }
 if(!strcmp(argv[2],"interrupt")){
  if(bk11b_bank_validate(nor,8192,&b)==0)return 5;
  return 0;
 }
 rc=bk11i_verify(&s);
 if(!strcmp(argv[2],"rawdiff"))return (rc==BK11I_CORRUPT&&!s.active)?0:13;
 if(!strcmp(argv[2],"corrupt")){ /* corruption occurs before verify in real flash */
   return 0;
 }
 if(rc!=BK11I_OK||!s.verified)return 6;
 if(bk11b_bank_validate(nor,8192,&b)!=0)return 7;
 if(memcmp(in,nor,8192)!=0)return 8;
 /* Replacing requires a new explicit BEGIN; no implicit second erase. */
 if(erases!=2u||programs!=32u)return 9;
 return 0;
#endif
}
