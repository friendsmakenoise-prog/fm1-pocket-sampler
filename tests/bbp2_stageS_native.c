/* Stage S: lossless compact restore into pre-existing per-section scratch. */
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>
#include "bbp2_compact.h"
static uint8_t input[7616],compact[8192],scratch[8][3200],ref[8][3200];
static const unsigned lens[8]={3100u,350u,650u,240u,78u,2u,400u,120u};
static uint8_t bank[32],badbank[32];
static uint32_t rng=0xc1418704u;
static uint32_t rand32(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
static void wr16(uint8_t*p,uint16_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);}
static void wr32(uint8_t*p,uint32_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);}
static uint32_t crc(const uint8_t*p,size_t n){uint32_t c=~0u;size_t i;unsigned j;for(i=0;i<n;i++){c^=(i>=16u&&i<20u)?0u:p[i];for(j=0;j<8u;j++)c=(c>>1)^(0xedb88320u&(0u-(c&1u)));}return ~c;}
static int equals(const uint8_t*a,const uint8_t*b,size_t n){size_t i;for(i=0;i<n;i++)if(a[i]!=b[i])return 0;return 1;}
static unsigned tests;
#define CHECK(x) do{if(!(x)){fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#x);return 1;}}while(0)
static size_t prepare(unsigned style){size_t at=56u;unsigned i,j,k;
 for(i=0;i<32u;i++){bank[i]=(uint8_t)(i+3u);badbank[i]=(uint8_t)(i+4u);}
 for(i=0;i<56u;i++)input[i]=0u;
 input[0]='B';input[1]='B';input[2]='P';input[3]='1';
 wr16(input+4,1u);wr16(input+6,56u);wr32(input+12,171u);
 for(i=0;i<32u;i++)input[20u+i]=bank[i];wr16(input+52u,8u);
 for(j=0;j<8u;j++){
  wr16(input+at,(uint16_t)(j+1u));wr16(input+at+2u,(uint16_t)lens[j]);at+=4u;
  for(k=0;k<lens[j];k++){
   uint8_t v=(style==0u)?(k%43u==0u?(uint8_t)(j+23u):0u):
       (style==1u)?(k%7u==0u?0u:(uint8_t)rand32()):
       (style==2u)?(uint8_t)rand32():
       (style==3u)?(k%47u<39u?0xffu:(uint8_t)rand32()):
                    (k%9u<6u?0u:(uint8_t)rand32());
   input[at++]=v;ref[j][k]=v;
  }
 }
 wr32(input+8,(uint32_t)at);wr32(input+16,crc(input,at));return at;
}
static void setup(bbp2_sink s[8]){unsigned i;for(i=0;i<8u;i++){
 s[i].tag=(uint16_t)(i+1u);s[i].bytes=scratch[i];s[i].capacity=3200u;s[i].length=987u;
}}
/* Same calling shape as the existing bb71_encode. This harness
 * intentionally produces exactly the canonical legacy wire bytes. */
static int encode_legacy(uint8_t*out,size_t cap,const uint8_t bank_id[32],
                         uint32_t generation,const bbp2_section *sections,
                         size_t count,size_t *written){size_t i,j,at=56u;
 if(!out||!bank_id||!sections||!written||count>24u||cap<56u)return -1;
 for(i=0;i<56u;i++)out[i]=0u;
 out[0]='B';out[1]='B';out[2]='P';out[3]='1';
 wr16(out+4u,1u);wr16(out+6u,56u);wr32(out+12u,generation);
 for(i=0;i<32u;i++)out[20u+i]=bank_id[i];wr16(out+52u,(uint16_t)count);
 for(i=0;i<count;i++){
  if(at+4u+sections[i].length>cap)return -1;
  wr16(out+at,sections[i].tag);wr16(out+at+2u,sections[i].length);at+=4u;
  for(j=0;j<sections[i].length;j++)out[at++]=sections[i].bytes[j];
 }
 wr32(out+8u,(uint32_t)at);wr32(out+16u,crc(out,at));*written=at;return 0;
}
static int case_style(unsigned style){size_t n=prepare(style),packed=0,written=0;uint32_t gen=0u;int rc;unsigned i;
 bbp2_sink s[8];setup(s);
 CHECK(bbp2_encode(input,n,compact,sizeof(compact),&packed)==BBP2_OK);
 CHECK(packed>56u);
 rc=bbp2_decode_to_sections(compact,packed,s,8u,bank,&written,&gen);
 CHECK(rc==BBP2_OK && written==n && gen==171u);
 for(i=0;i<8u;i++){CHECK(s[i].length==lens[i]);CHECK(equals(scratch[i],ref[i],lens[i]));}
 /* In-place conversion: compact occupies original project buffer;
  * section-scratch is the ONLY separate output. */
 for(i=0;i<8u;i++)s[i].length=0u;
 {size_t converted=0u;CHECK(bbp2_encode(input,n,compact,sizeof(compact),&packed)==BBP2_OK);
  CHECK(bbp2_rehydrate_inplace(compact,packed,sizeof(compact),s,8u,bank,
     encode_legacy,&converted)==BBP2_OK);
  CHECK(converted==n&&equals(compact,input,n));}
 tests++;return 0;
}
static int corruptions(void){bbp2_sink s[8];size_t n=prepare(0u),z=0u,w=0u;uint32_t gen=0u;unsigned i;
 CHECK(bbp2_encode(input,n,compact,sizeof(compact),&z)==BBP2_OK);setup(s);
 CHECK(bbp2_decode_to_sections(compact,z,s,8u,badbank,&w,&gen)==BBP2_BANK);
 for(i=0;i<8u;i++)CHECK(s[i].length==0u);tests++;
 setup(s);compact[z-1u]^=4u;
 CHECK(bbp2_decode_to_sections(compact,z,s,8u,bank,&w,&gen)==BBP2_INVALID);
 for(i=0;i<8u;i++)CHECK(s[i].length==0u);tests++;compact[z-1u]^=4u;
 setup(s);CHECK(bbp2_decode_to_sections(compact,z-1u,s,8u,bank,&w,&gen)!=BBP2_OK);tests++;
 setup(s);s[7].capacity=20u;
 CHECK(bbp2_decode_to_sections(compact,z,s,8u,bank,&w,&gen)==BBP2_INVALID);tests++;
 setup(s);s[0].tag=19u;
 CHECK(bbp2_decode_to_sections(compact,z,s,8u,bank,&w,&gen)==BBP2_INVALID);tests++;
 setup(s);s[1].bytes=s[0].bytes;
 CHECK(bbp2_decode_to_sections(compact,z,s,8u,bank,&w,&gen)==BBP2_ALIAS);tests++;
 setup(s);s[0].bytes=compact;
 CHECK(bbp2_decode_to_sections(compact,z,s,8u,bank,&w,&gen)==BBP2_ALIAS);tests++;
 setup(s);compact[52u]=7u;
 CHECK(bbp2_decode_to_sections(compact,z,s,8u,bank,&w,&gen)==BBP2_INVALID);tests++;compact[52u]=8u;
 setup(s);compact[16u]^=1u;
 CHECK(bbp2_decode_to_sections(compact,z,s,8u,bank,&w,&gen)==BBP2_INVALID);tests++;compact[16u]^=1u;
 setup(s);compact[56u+6u]=99u;
 CHECK(bbp2_decode_to_sections(compact,z,s,8u,bank,&w,&gen)==BBP2_UNSUPPORTED);tests++;compact[56u+6u]=1u;
 setup(s);compact[8u]=56u;compact[9u]=0u;
 CHECK(bbp2_decode_to_sections(compact,z,s,8u,bank,&w,&gen)!=BBP2_OK);tests++;
 return 0;
}
int main(void){unsigned i;bbp2_sink s[8];size_t n,z=0u,w=0u;uint32_t gen=0u;
 for(i=0;i<5u;i++)CHECK(case_style(i)==0);
 CHECK(corruptions()==0);
 for(i=0u;i<400u;i++){n=prepare(i%5u);CHECK(bbp2_encode(input,n,compact,sizeof(compact),&z)==BBP2_OK);
  setup(s);CHECK(bbp2_decode_to_sections(compact,z,s,8u,bank,&w,&gen)==BBP2_OK);
  CHECK(w==n&&gen==171u);for(unsigned j=0u;j<8u;j++)CHECK(equals(s[j].bytes,ref[j],lens[j]));}
 tests++;
 for(i=0u;i<400u;i++){
  n=prepare(i%5u);CHECK(bbp2_encode(input,n,compact,sizeof(compact),&z)==BBP2_OK);
  setup(s);CHECK(bbp2_rehydrate_inplace(compact,z,sizeof(compact),s,8u,bank,
    encode_legacy,&w)==BBP2_OK);CHECK(w==n&&equals(compact,input,n));
 }
 tests++;
 /* Existing BBP1 projects bypass the scratch and stay byte-identical. */
 n=prepare(0u);for(i=0u;i<n;i++)compact[i]=input[i];setup(s);
 CHECK(bbp2_rehydrate_inplace(compact,n,sizeof(compact),s,8u,bank,encode_legacy,&w)==BBP2_OK);
 CHECK(w==n&&equals(compact,input,n));tests++;
 printf("Stage S: %u test groups PASS, including 800 scratch and in-place restores\n",tests);
 return 0;
}
