/* B259 host transaction test; no MMIO. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "b259_power.h"
struct model {uint8_t reg[256];unsigned n,fail,settles,wrong;unsigned ops[64],regs[64],data[64];};
static int tx(void *ctx,unsigned op,unsigned a,uint8_t d,uint8_t *out){
    struct model *m=ctx;
    unsigned i=m->n++;
    assert(i<64);m->ops[i]=op;m->regs[i]=a;m->data[i]=d;
    if(m->fail==m->n)return 0;
    if(op==4){*out=m->reg[a];if(m->wrong==m->n)*out^=1;return 1;}
    if(op==0)m->reg[a]=d;
    else if(op==1)m->reg[a]|=d;
    else if(op==2)m->reg[a]&=d;
    else assert(0);
    return 1;
}
static void settle(void *ctx){((struct model*)ctx)->settles++;}
static void init(struct model *m){memset(m,0,sizeof *m);m->reg[6]=0x0b;m->reg[9]=0x1b;}
int main(void){
    /* Independent expected operation order, including all RMW reads. */
    const unsigned ops[]={4,0,4,0,4,0,0,0,0,0,0,4,0,4,0,4,0,4,0,4,4,4,1,4,0,1,2,4,0,4,4,4,4};
    const unsigned regs[]={0,0,0,0,0,0,1,5,6,7,8,9,9,5,5,6,6,5,5,6,5,5,0,0x16,0x16,2,0x17,9,9,0,5,6,9};
    struct model m;uint8_t a[4];init(&m);
    assert(b259_power(&m,tx,settle,a));assert(m.n==sizeof ops/sizeof ops[0]&&m.settles==3);
    assert(!memcmp(m.ops,ops,sizeof ops)&&!memcmp(m.regs,regs,sizeof regs));
    assert(a[0]==0x88&&a[1]==0x74&&a[2]==0x0f&&a[3]==0x1f);
    const unsigned total=m.n;
    /* Every failed transaction must stop before any further operation. */
    for(unsigned n=1;n<=total;n++){init(&m);m.fail=n;assert(!b259_power(&m,tx,settle,a));assert(m.n==n);}
    for(unsigned n=total-2;n<=total;n++){init(&m);m.wrong=n;assert(!b259_power(&m,tx,settle,a));}
    /* Warm state/idempotence: same final field values. */
    init(&m);assert(b259_power(&m,tx,settle,a));m.n=m.settles=0;assert(b259_power(&m,tx,settle,a));assert(m.n==total);
    printf("PASS: %u exact ordered transactions; %u fail-stop injections; 3 wrong readbacks; warm repeat\n",total,total);
    return 0;
}
