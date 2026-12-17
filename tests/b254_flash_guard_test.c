#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
extern void b254_flash_guard(void);
static jmp_buf j; static int q,h,qs,hs,fs;
int b251_quiet(void){qs++;return q;}
int b228_hold(void){hs++;return h;}
void __attribute__((noreturn)) b250_audio_fault(void){fs++;longjmp(j,1);}
int main(void){for(volatile int i=0;i<4;i++){q=i&1;h=(i>>1)&1;qs=hs=fs=0;volatile int ret=0;if(!setjmp(j)){b254_flash_guard();ret=1;}assert(qs==1&&hs==q&&fs==!(q&&h)&&ret==(q&&h));} puts("4/4 guard truth-table cases PASS");}
