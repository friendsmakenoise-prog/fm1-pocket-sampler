#include <stdint.h>
#include <stdio.h>
#include <string.h>
static void bb682_number2(char out[3],uint32_t n)
{
    out[0]=(char)('0'+((n/10u)%10u));
    out[1]=(char)('0'+(n%10u));out[2]=0;
}
int main(void){for(uint32_t n=0;n<100000u;n++){char b[3];bb682_number2(b,n);if((uint8_t)b[0]!=(uint8_t)('0'+((n/10u)%10u)) || (uint8_t)b[1]!=(uint8_t)('0'+n%10u) || b[2])return 1;}puts("100000 exact 2-digit cases OK");return 0;}
