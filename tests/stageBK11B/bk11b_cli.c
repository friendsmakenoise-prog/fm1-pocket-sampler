/* Host command-line test driver only. No device APIs, serial or flash writes. */
#include "bk11b_bank.h"
#include <stdio.h>
#include <stdint.h>
int main(int argc,char **argv)
{
    uint8_t image[BK11B_IMAGE_BYTES], voice[BK11B_VCED_BYTES];
    bk11b_bank b;unsigned id,n=0;FILE *f;
    if(argc!=2)return 2;
    f=fopen(argv[1],"rb");if(!f)return 3;
    if(fread(image,1,sizeof(image),f)!=sizeof(image)||fgetc(f)!=EOF){fclose(f);return 4;}
    fclose(f);
    if(bk11b_bank_validate(image,sizeof(image),&b))return 5;
    for(id=1u;id<=BK11B_PRESETS;id++){
        if(b.id_map[id-1u]==255u)continue;
        if(bk11b_bank_decode(&b,id,voice))return 6;
        if(fwrite(voice,1,sizeof(voice),stdout)!=sizeof(voice))return 7;
        n++;
    }
    if(n!=BK11B_VOICES)return 8;
    return 0;
}
