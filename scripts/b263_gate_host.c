#include <assert.h>
#include <stdio.h>
#include "b263_gate.h"
int main(void){volatile uint32_t p[4]={0};uint32_t v=0;
 assert(b261_take(p,&v)==0);
 b261_arm(p,0xfb740f1fu);assert(b261_take(p,&v)==1&&v==0xfb740f1fu);assert(b261_take(p,&v)==0);
 for(unsigned i=0;i<4;i++){b261_arm(p,0xfb740f1fu);p[i]^=1u;assert(b261_take(p,&v)==-1);assert(b261_take(p,&v)==0);}
 b261_arm(p,0xfb740f1fu);b261_clear(p);assert(b261_take(p,&v)==0);
 assert(b263_combo(1,0,0,10,2));
 assert(!b263_combo(0,0,0,10,2));assert(!b263_combo(1,1,0,10,2));
 assert(!b263_combo(1,0,1,10,2));assert(!b263_combo(1,0,0,10,0));
 assert(!b263_combo(1,0,0,2,2));assert(!b263_combo(1,0,0,8,8));assert(!b263_combo(1,0,0,11,2));
 puts("PASS: 8 combo checks");
 puts("PASS: default, one-shot, 4 torn marker cases, reset clear");return 0;}
