#include "b249_transfer.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
int main(void){
    uint32_t a[546],b[546],x=123456789u;unsigned tested=0;
    for(unsigned run=0;run<32;run++){
        for(unsigned i=0;i<546;i++){x=x*1664525u+1013904223u;a[i]=x;}
        b249_word_copy(b,a,sizeof a);assert(!memcmp(a,b,sizeof a));
        uint32_t good=b249_word_hash(2166136261u,a,sizeof a);
        for(unsigned i=0;i<546;i++)for(unsigned bit=0;bit<32;bit++){
            b[i]^=1u<<bit;assert(b249_word_hash(2166136261u,b,sizeof b)!=good);b[i]^=1u<<bit;tested++;
        }
        assert(!memcmp(a,b,sizeof a));
    }
    printf("PASS: %u single-bit errors detected; 32 exact batch copies\n",tested);
}
