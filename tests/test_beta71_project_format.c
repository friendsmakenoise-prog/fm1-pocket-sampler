#include "../hardware/ac791n/project/bb71_project_format.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>

static uint8_t bank[32],other[32],a[4096],b[4096];
static const uint8_t seq[]={0,24,0xff,3,4,11};
static const uint8_t mix[]={120,40,90,0,1};
static const uint8_t synth[]={7,4,3,2};
static bb71_section input[3];
static size_t na,nb;
static void wr32(uint8_t *p,uint32_t v) {p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);}
static uint32_t crc(const uint8_t *p,size_t n)
{
 uint32_t c=~0u;size_t i;int k;
 for(i=0;i<n;i++){
  c^= (i>=16 && i<20)?0:p[i];
  for(k=0;k<8;k++)c=(c>>1)^(0xEDB88320u & (0u-(c&1u)));
 }
 return ~c;
}
static void reseal(uint8_t *p,size_t n){wr32(p+16,0);wr32(p+16,crc(p,n));}
int main(void)
{
    bb71_section out[BB71_MAX_SECTIONS];bb71_metadata info;int choice=-1;
    size_t count;
    for(count=0;count<32;count++) {bank[count]=(uint8_t)count;other[count]=(uint8_t)(count+1);}
    input[0]=(bb71_section){BB71_SEC_SEQUENCER,seq,sizeof(seq)};
    input[1]=(bb71_section){BB71_SEC_MIXER_FX,mix,sizeof(mix)};
    input[2]=(bb71_section){BB71_SEC_SYNTH,synth,sizeof(synth)};
    assert(bb71_encode(a,sizeof(a),bank,25,input,3,&na)==BB71_OK);
    assert(na==BB71_HEADER_BYTES+4+sizeof(seq)+4+sizeof(mix)+4+sizeof(synth));
    assert(bb71_decode(a,na,bank,out,BB71_MAX_SECTIONS,&info)==BB71_OK);
    assert(info.generation==25 && info.section_count==3 && info.record_bytes==na);
    assert(memcmp(info.bank_sha256,bank,32)==0);
    assert(out[0].tag==BB71_SEC_SEQUENCER && out[0].length==sizeof(seq));
    assert(!memcmp(out[0].bytes,seq,sizeof(seq)));
    assert(out[1].tag==BB71_SEC_MIXER_FX && !memcmp(out[1].bytes,mix,sizeof(mix)));
    assert(out[2].tag==BB71_SEC_SYNTH && !memcmp(out[2].bytes,synth,sizeof(synth)));
    assert(bb71_decode(a,na,other,out,BB71_MAX_SECTIONS,&info)==BB71_BANK_MISMATCH);
    assert(bb71_decode(a,na-1,bank,out,BB71_MAX_SECTIONS,&info)==BB71_BAD_RECORD);
    assert(bb71_decode(a,na,bank,out,2,&info)==BB71_BAD_RECORD);
    assert(bb71_decode(a,na,bank,out,BB71_MAX_SECTIONS,NULL)==BB71_BAD_ARGUMENT);
    assert(bb71_encode(b,BB71_HEADER_BYTES,bank,26,input,3,&nb)==BB71_TOO_LARGE);
    assert(bb71_encode(b,BB71_HEADER_BYTES+3,bank,26,input,3,&nb)==BB71_TOO_LARGE);
    input[1].tag=input[0].tag;
    assert(bb71_encode(b,sizeof(b),bank,26,input,3,&nb)==BB71_BAD_ARGUMENT);
    input[1].tag=BB71_SEC_MIXER_FX;
    assert(bb71_encode(b,sizeof(b),bank,26,input,3,&nb)==BB71_OK);
    assert(bb71_choose_latest(a,na,b,nb,bank,&choice)==BB71_OK && choice==1);
    b[na-1]^=1;
    assert(bb71_choose_latest(a,na,b,nb,bank,&choice)==BB71_OK && choice==0);
    assert(bb71_decode(b,nb,bank,out,BB71_MAX_SECTIONS,&info)==BB71_BAD_RECORD);
    b[na-1]^=1;
    /* Corrupt TLV length, reseal CRC; framing still fails. */
    b[BB71_HEADER_BYTES+2]=255;
    reseal(b,nb);
    assert(bb71_decode(b,nb,bank,out,BB71_MAX_SECTIONS,&info)==BB71_BAD_RECORD);
    assert(bb71_choose_latest(a,na,b,nb,bank,&choice)==BB71_OK && choice==0);
    memcpy(b,a,na);nb=na;
    /* duplicate tag with a valid CRC must still be rejected */
    {size_t second=BB71_HEADER_BYTES+4+sizeof(seq);b[second]=BB71_SEC_SEQUENCER;b[second+1]=0;reseal(b,nb);}
    assert(bb71_decode(b,nb,bank,out,BB71_MAX_SECTIONS,&info)==BB71_BAD_RECORD);
    assert(bb71_choose_latest(b,nb,b,nb,bank,&choice)==BB71_BAD_RECORD);
    assert(bb71_choose_latest(a,na,a,na,other,&choice)==BB71_BANK_MISMATCH);
    /* generation wrap selection */
    assert(bb71_encode(a,sizeof(a),bank,0xffffffffu,input,3,&na)==BB71_OK);
    assert(bb71_encode(b,sizeof(b),bank,0u,input,3,&nb)==BB71_OK);
    assert(bb71_choose_latest(a,na,b,nb,bank,&choice)==BB71_OK && choice==1);
    puts("BB71 SAVE FORMAT TEST PASS: roundtrip, sections, CRC, bank mismatch, torn write, fallback, generation wrap, bounds");
    return 0;
}
