/* Host-only flash-mapped mock: no device I/O. */
#include "bk11h_nor_bank.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static unsigned char raw[8192];
static int mismatch;
static int read_fake(void *ctx,uint32_t addr,uint8_t *out,uint32_t n)
{
    uint32_t base=*(uint32_t *)ctx;
    if(addr<base || addr-base>8192u || n>8192u-(addr-base))return -1;
    memcpy(out,raw+addr-base,n);
    if(mismatch && addr-base==4096u)out[0]^=0x80u;
    return 0;
}
int main(int argc,char **argv)
{
    unsigned char mapped[8192],voice[155];unsigned i;
    uint32_t physical=0x30000000u; /* HOST MOCK ONLY, outside real physical flash */
    bk11h_readonly_nor nor={&physical,read_fake,mapped,physical,physical+8192u,1};
    FILE *f;
    if(argc!=3)return 2;
    f=fopen(argv[1],"rb");if(!f)return 2;
    if(fread(raw,1,8192,f)!=8192||fgetc(f)!=EOF){fclose(f);return 3;}
    fclose(f);memcpy(mapped,raw,8192);
    if(!strcmp(argv[2],"unapproved"))nor.ownership_certified=0;
    if(!strcmp(argv[2],"sample"))nor.base=0xD9000u;
    if(!strcmp(argv[2],"fm6"))nor.base=0xE5000u;
    if(!strcmp(argv[2],"userpreset"))nor.base=0xDC000u;
    if(!strcmp(argv[2],"vm"))nor.base=0x93000u;
    if(!strcmp(argv[2],"autosave"))nor.base=0x9B000u;
    if(!strcmp(argv[2],"usr4"))nor.base=0xE7000u;
    if(!strcmp(argv[2],"badmap"))mapped[200]^=1u;
    if(!strcmp(argv[2],"rawdiff"))mismatch=1;
    if(!strcmp(argv[2],"trunc"))nor.end_exclusive=nor.base+8191u;
    if(!strcmp(argv[2],"noraw"))nor.read=0;
    if(bk11h_mount_nor(&nor)!=0){if(bk11h_active())return 4;return 1;}
    if(!bk11h_active())return 5;
    for(i=1u;i<=128u;i++){
        if(bk11h_decode_voice(i,voice)){
            if(fwrite(voice,1,155,stdout)!=155)return 6;
        }
    }
    /* A failed remount always disables the previous bank. */
    if(bk11h_mount_image(mapped,8191u,1)==0 || bk11h_active())return 7;
    return 0;
}
