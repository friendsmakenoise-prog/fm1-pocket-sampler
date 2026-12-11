#include "b228_selftest_math.h"
#include <assert.h>
#include <stdio.h>
int main(void){for(uint32_t i=0;i<10000;i++){uint32_t s=i*2654435761u,r=b228_calc(s);assert(b228_valid(s,0x4331444fu,r,~r,0x43314d4bu));assert(!b228_valid(s,0,r,~r,0x43314d4bu));assert(!b228_valid(s,0x4331444fu,r^1u,~r,0x43314d4bu));assert(!b228_valid(s,0x4331444fu,r,~r^1u,0x43314d4bu));assert(!b228_valid(s,0x4331444fu,r,~r,0));}puts("10000 valid + 40000 invalid results checked");}
