#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include "bbp2_compact.h"
static uint32_t rng=0x871c44d1u;
static uint32_t random32(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
static int eq(const uint8_t*a,const uint8_t*b,size_t n){size_t i;for(i=0;i<n;i++)if(a[i]!=b[i])return 0;return 1;}
static void put16(uint8_t*p,unsigned v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);}
static void put32(uint8_t*p,uint32_t v){size_t i;for(i=0;i<4;i++)p[i]=(uint8_t)(v>>(8u*i));}
static uint32_t crc(const uint8_t*p,size_t n){size_t i;unsigned j;uint32_t c=~0u;for(i=0;i<n;i++){
 c^=(i>=16u&&i<20u)?0u:p[i];for(j=0;j<8;j++)c=(c>>1)^(0xedb88320u&(0u-(c&1u)));}return ~c;}
static uint8_t original[8192],encoded[8192],restored[8192],bank[32],wrong[32];
static size_t populate(unsigned style){
 const size_t sizes[8]={3100u,350u,650u,240u,78u,2u,400u,120u};
 size_t j,k,at=56u;unsigned i;
 for(i=0;i<32u;i++)bank[i]=(uint8_t)(i*7u+3u);
 for(i=0;i<32u;i++)wrong[i]=(uint8_t)(bank[i]^0x55u);
 for(i=0;i<56u;i++)original[i]=0u;
 original[0]='B';original[1]='B';original[2]='P';original[3]='1';
 put16(original+4,1u);put16(original+6,56u);put32(original+12,42u);
 for(i=0;i<32u;i++)original[20+i]=bank[i];put16(original+52,8u);
 for(j=0;j<8u;j++){
  put16(original+at,(unsigned)j+1u);put16(original+at+2u,(unsigned)sizes[j]);at+=4u;
  for(k=0;k<sizes[j];k++){
   uint8_t v;
   if(style==0u){v=((k%97u)==0u)?(uint8_t)((j+1u)*11u):0u;}
   else if(style==1u){v=(k%3u==0u)?0u:(uint8_t)random32();}
   else if(style==2u){v=(uint8_t)random32();}
   else if(style==3u){v=(k%101u<80u)?0xffu:(uint8_t)random32();}
   else {v=(k%29u<23u)?0u:(uint8_t)random32();}
   original[at++]=v;
  }
 }
 put32(original+8,(uint32_t)at);put32(original+16,crc(original,at));return at;
}
static int tests=0;
#define CHECK(e) do{if(!(e)){fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#e);return 1;}}while(0)
static int scenario(unsigned style,const char*name){size_t len=populate(style),packed=0,out=0,best=0;int rc;
 rc=bbp2_encode(original,len,encoded,sizeof(encoded),&packed);CHECK(rc==BBP2_OK);
 CHECK(packed>=56u&&packed<=8192u);
 {bbp2_section sec[8];size_t off=56u,compact2=0;uint8_t other[8192];unsigned k;
  for(k=0;k<8u;k++){unsigned len=(unsigned)original[off+2u]|((unsigned)original[off+3u]<<8u);
   sec[k].tag=(uint16_t)k+1u;sec[k].length=(uint16_t)len;sec[k].bytes=original+off+4u;off+=4u+len;}
  rc=bbp2_encode_sections(sec,8u,bank,42u,other,sizeof(other),&compact2);
  if(packed<len){CHECK(rc==BBP2_OK);CHECK(compact2==packed&&eq(encoded,other,packed));}
  else CHECK(rc==BBP2_NOT_SMALLER);
 }
 CHECK(bbp2_decode(encoded,packed,restored,sizeof(restored),&out,bank)==BBP2_OK);
 CHECK(out==len&&eq(restored,original,len));
 CHECK(bbp2_restore(encoded,packed,restored,sizeof(restored),&out,bank)==BBP2_OK);
 CHECK(out==len&&eq(restored,original,len));
 CHECK(bbp2_best(original,len,encoded,sizeof(encoded),&best)==BBP2_OK);
 CHECK(best<=len);CHECK(bbp2_restore(encoded,best,restored,sizeof(restored),&out,bank)==BBP2_OK);
 CHECK(out==len&&eq(restored,original,len));
 printf("%-22s BBP1=%4zu compact=%4zu chosen=%4zu reduction=%5.1f%%\n",name,len,packed,best,100.0*(1.0-(double)best/(double)len));
 tests++;return 0;
}
static int abuse(void){size_t n=populate(0),z=0,w=0;int rc;
 CHECK(bbp2_encode(original,n,encoded,sizeof(encoded),&z)==BBP2_OK);
 CHECK(bbp2_decode(encoded,z,restored,sizeof(restored),&w,wrong)==BBP2_BANK);tests++;
 encoded[z-1u]^=0x19u;CHECK(bbp2_decode(encoded,z,restored,sizeof(restored),&w,bank)!=BBP2_OK);tests++;encoded[z-1u]^=0x19u;
 CHECK(bbp2_decode(encoded,z-1u,restored,sizeof(restored),&w,bank)!=BBP2_OK);tests++;
 CHECK(bbp2_decode(encoded,z,restored,32u,&w,bank)==BBP2_SPACE);tests++;
 CHECK(bbp2_encode(original,n,original,sizeof(original),&w)==BBP2_ALIAS);tests++;
 CHECK(bbp2_decode(encoded,z,encoded,sizeof(encoded),&w,bank)==BBP2_ALIAS);tests++;
 CHECK(bbp2_restore(original,n,restored,sizeof(restored),&w,bank)==BBP2_OK&&w==n&&eq(original,restored,n));tests++;
 CHECK(bbp2_restore(original,n,restored,sizeof(restored),&w,wrong)==BBP2_BANK);tests++;
 original[100u]^=1u;CHECK(bbp2_best(original,n,encoded,sizeof(encoded),&w)==BBP2_INVALID);tests++;original[100u]^=1u;
 CHECK(bbp2_encode(original,n,encoded,55u,&w)==BBP2_SPACE);tests++;
 CHECK(bbp2_encode(original,n,encoded,sizeof(encoded),&w)==BBP2_OK);
 encoded[6u]=55u;CHECK(bbp2_decode(encoded,w,restored,sizeof(restored),&z,bank)==BBP2_INVALID);tests++;encoded[6u]=56u;
 encoded[56u+6u]=99u;CHECK(bbp2_decode(encoded,w,restored,sizeof(restored),&z,bank)==BBP2_UNSUPPORTED);tests++;encoded[56u+6u]=1u;
 encoded[56u]=encoded[56u+8u+2u];CHECK(bbp2_decode(encoded,w,restored,sizeof(restored),&z,bank)!=BBP2_OK);tests++;
 (void)rc;return 0;
}
int main(void){size_t n,z,k,i;int rc;
 CHECK(scenario(0u,"Sparse beat") ==0);
 CHECK(scenario(1u,"Mixed nonzero events")==0);
 CHECK(scenario(2u,"Dense/random project")==0);
 CHECK(scenario(3u,"FF default fields")==0);
 CHECK(scenario(4u,"Repetitive sparse song")==0);
 CHECK(abuse()==0);
 /* Fuzz 400 valid random BBP1 sections; corrupted input must not be trusted. */
 for(i=0;i<400u;i++){
  n=populate(i%5u);CHECK(bbp2_best(original,n,encoded,sizeof(encoded),&z)==BBP2_OK);
  CHECK(bbp2_restore(encoded,z,restored,sizeof(restored),&k,bank)==BBP2_OK);
  CHECK(k==n&&eq(original,restored,n));
 }
 tests++;
 /* Reject oversized/malformed original project rather than corrupting state. */
 n=populate(0u);put32(original+8,7617u);put32(original+16,crc(original,n));
 rc=bbp2_encode(original,n,encoded,sizeof(encoded),&z);CHECK(rc==BBP2_INVALID);tests++;
 printf("RESULT: %d test groups PASS (including 400 project roundtrips)\n",tests);return 0;
}
