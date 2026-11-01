/* BK11 host-only independent byte-for-byte VCED decoder parity.
 * Reads exactly 6400 bytes from stdin, writes exactly 50*155 bytes to stdout.
 * No firmware, USB, flash or hardware access.
 */
#include <stdio.h>
#include <stdint.h>
#define COUNT 50u
#define PACKED 128u
#define VCED 155u
int main(void){
    uint8_t bank[COUNT][PACKED];
    uint8_t v[VCED];
    unsigned k,op,i,p,u;
    int x;
    for(k=0;k<COUNT;k++)for(i=0;i<PACKED;i++){
        x=getchar();if(x==EOF)return 2;
        bank[k][i]=(uint8_t)x;
    }
    if(getchar()!=EOF)return 3;
    for(k=0;k<COUNT;k++){
        const uint8_t *b=bank[k];
        for(op=0;op<6;op++){
            p=op*17u;u=op*21u;
            for(i=0;i<11;i++)v[u+i]=b[p+i];
            v[u+11]=b[p+11]&3u;
            v[u+12]=(b[p+11]>>2u)&3u;
            v[u+13]=b[p+12]&7u;
            v[u+14]=b[p+13]&3u;
            v[u+15]=(b[p+13]>>2u)&7u;
            v[u+16]=b[p+14];
            v[u+17]=b[p+15]&1u;
            v[u+18]=(b[p+15]>>1u)&31u;
            v[u+19]=b[p+16];
            v[u+20]=(b[p+12]>>3u)&15u;
        }
        for(i=0;i<9;i++)v[126+i]=b[102+i];
        v[135]=b[111]&7u;v[136]=(b[111]>>3u)&1u;
        for(i=0;i<4;i++)v[137+i]=b[112+i];
        v[141]=b[116]&1u;v[142]=(b[116]>>1u)&7u;
        v[143]=(b[116]>>4u)&7u;v[144]=b[117];
        for(i=0;i<10;i++)v[145+i]=b[118+i];
        for(i=0;i<VCED;i++)if(putchar((int)v[i])==EOF)return 4;
    }
    if(fflush(stdout)!=0)return 5;
    return 0;
}
