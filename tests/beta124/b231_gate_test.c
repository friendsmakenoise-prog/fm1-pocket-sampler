#include "b231_gate.h"
#include <assert.h>
#include <stdio.h>
int main(void){
 unsigned n=0;
 for(unsigned p=0;p<256;p++)for(unsigned r=0;r<2;r++)for(unsigned e=0;e<2;e++)for(unsigned k=0;k<2;k++){
 unsigned expected=e?7:(!(p&1)||(p&0x7c)||r)?8:!k?9:0;
 assert(b231_gate(e,p,r?0x20:0,k?400:0,400,k)==expected);n++;
 }
 for(unsigned s=0;s<=400;s++){assert(b231_gate(0,1,0,s,400,1)==(s>300?0:9));n++;}
 assert(b231_gate(0,1,0,0,0,1)==9);
 assert(b231_gate(0,1,0,4097,4097,1)==9);
 assert(b231_gate(0,1,0,401,400,1)==9);
 printf("%u combinations and 3 bounds checks passed\n",n);
}
