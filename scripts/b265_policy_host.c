#include <assert.h>
#include <stdio.h>
#include "b265_policy.h"
int main(void){
 assert(b265_action(1,0,4096,4096,0,0));assert(b265_action(1,1,0,0,1,1));
 assert(!b265_action(0,0,4096,4096,0,0));assert(!b265_action(1,0,4096,0,0,0));
 assert(!b265_action(1,0,4104,4096,0,0));assert(!b265_action(1,1,4096,4096,1,1));
 assert(!b265_action(1,1,0,0,1,0));assert(!b265_action(1,1,0,0,0,1));
 assert(!b265_action(1,1,8,8,1,1));
 uint32_t v[]={1,0,0,0,0,0,12,12,12,12,0xb247deadu,~0xb247deadu,17,~17u};
 #define CHECK() b265_retired_ok(v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7],v[8],v[9],v[10],v[11],v[12],v[13])
 assert(CHECK());for(unsigned i=0;i<14;i++){v[i]^=1;assert(!CHECK());v[i]^=1;}
 v[6]=v[7]=v[8]=v[9]=v[12]=v[13]=0;assert(CHECK());
 puts("PASS: 9 musical-action cases; 14 retirement corruption/veto cases; zero-job retirement");
 return 0;
}
