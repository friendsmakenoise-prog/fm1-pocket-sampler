/* B183 portable C core host test: NO actual FM-1 or firmware flashing. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "beta183_drum_bulk_read_core.h"

static unsigned reads, faults, failures;
static int fake_read(void *ctx,uint32_t addr,uint8_t *dst,uint32_t n){
    unsigned i;
    (void)ctx;
    if(n!=B183_BLOCK||addr<B183_BASE||
       addr+B183_BLOCK>B183_END)return -1;
    if(faults)return -1;
    reads++;
    for(i=0u;i<n;i++)dst[i]=(uint8_t)(((addr-B183_BASE)+i)*7u+3u);
    return 0;
}
static void req(uint8_t *dst,uint8_t op,uint16_t nonce,
                uint8_t sector,uint16_t index){
    unsigned i,sum=0u;
    dst[0]=0x7d;dst[1]=0x42;dst[2]=0x42;dst[3]=0x07;
    dst[4]=op;dst[5]=(uint8_t)(nonce&127u);
    dst[6]=(uint8_t)((nonce>>7u)&127u);
    dst[7]=sector;dst[8]=(uint8_t)(index&127u);
    dst[9]=(uint8_t)((index>>7u)&127u);
    dst[10]=0u;
    for(i=0u;i<11u;i++)sum+=dst[i];
    dst[11]=(uint8_t)((127u-(sum&127u))&127u);
}
#define CHECK(cond) do{if(!(cond)){fprintf(stderr,"B183 CORE FAIL line %d: %s\n",__LINE__,#cond);failures++;}}while(0)
static unsigned raw_checksum(const uint8_t *frame,size_t n){
    unsigned sum=0u;size_t i;
    for(i=1u;i<n-1u;i++)sum+=frame[i];
    return sum&127u;
}
int main(void){
    uint8_t msg[B183_REQ_DATA_SIZE],resp[B183_READ_REPLY];
    b183_answer ans;
    b183_read_backend bd;
    size_t n;
    unsigned sector,index,pass,i;
    bd.read=fake_read;bd.ctx=0;
    CHECK(B183_SECTOR_SIZE*B183_SECTORS==229376u);
    CHECK(B183_READ_REPLY==271u);
    CHECK(B183_BLOCK==128u);
    CHECK(B183_BLOCKS_PER_SECTOR==32u);

    req(msg,B183_CAPS,42u,0u,0u);
    CHECK(b183_receive(&bd,1u,1u,msg,sizeof(msg),&ans)==1);
    CHECK(ans.status==B183_OK && ans.with_data==0u);
    n=b183_reply(&ans,resp,sizeof(resp));
    CHECK(n==15u && resp[0]==0xf0u && resp[n-1u]==0xf7u);
    CHECK(raw_checksum(resp,n)==127u);
    CHECK(reads==0u);

    req(msg,B183_READ128,1234u,55u,31u);
    CHECK(b183_receive(&bd,1u,1u,msg,sizeof(msg),&ans)==1);
    CHECK(ans.status==B183_ACCEPT && ans.with_data==1u);
    CHECK(reads==1u && ans.nonce==1234u &&
          ans.sector==55u && ans.index==31u);
    for(i=0u;i<128u;i++){
        uint32_t offset=55u*4096u+31u*128u+i;
        CHECK(ans.data[i]==(uint8_t)(offset*7u+3u));
    }
    n=b183_reply(&ans,resp,sizeof(resp));
    CHECK(n==271u && resp[n-1u]==0xf7u);
    CHECK(resp[1]==0x7d && resp[4]==0x07 &&
          resp[5]==0x60 && resp[6]==B183_READ128);
    CHECK(raw_checksum(resp,n)==127u);
    for(i=0u;i<128u;i++){
        CHECK(resp[13u+i*2u]==(uint8_t)(ans.data[i]>>4u));
        CHECK(resp[14u+i*2u]==(uint8_t)(ans.data[i]&15u));
    }
    CHECK(b183_reply(&ans,resp,B183_READ_REPLY-1u)==0u);

    /* Explicitly prove no memory read for ANY out-of-range or write op. */
    reads=0u;
    req(msg,B183_READ128,3u,56u,0u);
    CHECK(b183_receive(&bd,1u,1u,msg,12u,&ans)==1);
    CHECK(ans.status==B183_INVALID && reads==0u);
    req(msg,B183_READ128,3u,0u,32u);
    CHECK(b183_receive(&bd,1u,1u,msg,12u,&ans)==1);
    CHECK(ans.status==B183_INVALID && reads==0u);
    req(msg,0x21u,3u,0u,0u); /* Legacy B126 write BEGIN forbidden */
    CHECK(b183_receive(&bd,1u,1u,msg,12u,&ans)==1);
    CHECK(ans.status==B183_INVALID && reads==0u);
    req(msg,0x23u,3u,0u,0u); /* Legacy DATA forbidden */
    CHECK(b183_receive(&bd,1u,1u,msg,12u,&ans)==1);
    CHECK(ans.status==B183_INVALID && reads==0u);
    req(msg,B183_READ128,3u,0u,0u);
    msg[11]^=1u;  /* corrupt request CRC */
    CHECK(b183_receive(&bd,1u,1u,msg,12u,&ans)==1);
    CHECK(ans.status==B183_INVALID && reads==0u);
    req(msg,B183_READ128,3u,0u,0u);
    CHECK(b183_receive(&bd,0u,1u,msg,12u,&ans)==1);
    CHECK(ans.status==B183_LOCKED && reads==0u);
    CHECK(b183_receive(&bd,1u,0u,msg,12u,&ans)==1);
    CHECK(ans.status==B183_LOCKED && reads==0u);
    faults=1u;
    CHECK(b183_receive(&bd,1u,1u,msg,12u,&ans)==1);
    CHECK(ans.status==B183_IO && reads==0u && ans.with_data==0u);
    faults=0u;
    msg[3]=0x05;
    CHECK(b183_receive(&bd,1u,1u,msg,12u,&ans)==0);
    CHECK(reads==0u);
    msg[3]=0x06; /* B174 signed restore-authorisation namespace */
    CHECK(b183_receive(&bd,1u,1u,msg,12u,&ans)==0);
    CHECK(reads==0u);

    reads=0u;
    for(pass=0u;pass<2u;pass++){
        for(sector=0u;sector<56u;sector++){
            for(index=0u;index<32u;index++){
                req(msg,B183_READ128,(uint16_t)(100u+pass),
                    (uint8_t)sector,(uint16_t)index);
                CHECK(b183_receive(&bd,1u,1u,msg,12u,&ans)==1);
                CHECK(ans.status==B183_ACCEPT && ans.with_data==1u);
            }
        }
    }
    CHECK(reads==3584u);
    if(failures){fprintf(stderr,"%u B183 C failures\n",failures);return 1;}
    printf("PASS B183 C read-only 128B: 3584 double-read commands; "
           "legacy write commands/out-of-range blocked; 271-byte ACK CRC\n");
    return 0;
}
