/* SPDX-License-Identifier: GPL-3.0-only
 * B-BOY Beta133 PURE READ-ONLY logical 16-pad adapter.
 *
 * Separate future-firmware source. NO device HAL, NO flash operations,
 * NO SysEx dispatch hook, NO installed FM816 modification.
 *
 * Every pad is addressed exclusively by its immutable physical key
 * 1..16. The name is data in the validated CURRENT sound bank:
 * a pad may hold any sound, multiple names may be SNARE/HAT, and
 * renaming a sample NEVER changes the sequencer lane or transfer key.
 *
 * The legacy BBD1 on-device metadata has only a 16-character name and
 * this first logical ABI replies with 12 display bytes; the longer
 * filename remains on the host in the editor's WAV path, never a key.
 *
 * Must be compiled alongside beta124_drum_image.c. A future FM817
 * firmware may instantiate b133_logical_view from a validated mounted
 * bank, but MUST retain idle/flash/rate validation. Only the read side
 * has been implemented. Write opcodes remain unsupported by core v1.
 */
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include "beta124_drum_image.h"
#include "beta133_logical_sound_abi_v1.h"

typedef struct {
    const uint8_t *bytes;
    b124_drum_image image;
    uint8_t mounted;
} b133_logical_view;

int b133_logical_open(b133_logical_view *out,const uint8_t *bank,size_t size){
    b124_drum_image checked;
    if(!out)return -1;
    memset(out,0,sizeof(*out));
    if(!bank||size!=B124_BYTES||
       b124_drum_validate(bank,size,&checked)!=0||
       !checked.valid)return -1;
    out->bytes=bank;
    out->image=checked;
    out->mounted=1u;
    return 0;
}

static int b133_pad_info(void *context,uint8_t physical_key,
                         bbls_pad_info *out){
    b133_logical_view *view=(b133_logical_view*)context;
    unsigned voice,i;
    const b124_drum_slot *s;
    const uint8_t *row;
    if(!view||!view->mounted||!out)return -1;
    voice=b124_physical_key_to_voice(physical_key);
    if(voice>=B124_PADS)return -1;
    s=&view->image.slot[voice];
    if(!s->data||!s->length||s->length>s->capacity)return -1;
    row=view->bytes+64u+40u*voice;
    memset(out,0,sizeof(*out));
    out->physical_key=physical_key;
    out->voice=(uint8_t)voice;
    out->codec=BBLS_CODEC_ULAW;
    out->bytes=s->length;
    out->rate_hz=s->rate_hz;
    out->capacity=s->capacity;
    out->crc32=(uint32_t)row[20u]|((uint32_t)row[21u]<<8u)|
               ((uint32_t)row[22u]<<16u)|((uint32_t)row[23u]<<24u);
    /* DISPLAY ONLY: never compare or route by this label. */
    for(i=0u;i<sizeof(out->label);i++){
        uint8_t ch=row[24u+i];
        out->label[i]=(ch==0u||((ch>=32u)&&(ch<=126u)))?ch:(uint8_t)'_';
    }
    return 0;
}

static int b133_pad_read(void *context,uint8_t physical_key,
                         uint32_t start,uint8_t *dst,uint32_t n){
    b133_logical_view *view=(b133_logical_view*)context;
    unsigned voice;
    const b124_drum_slot *s;
    if(!view||!view->mounted||!dst||!n||n>BBLS_CHUNK)return -1;
    voice=b124_physical_key_to_voice(physical_key);
    if(voice>=B124_PADS)return -1;
    s=&view->image.slot[voice];
    if(!s->data||start>=s->length||n>s->length-start)return -1;
    memcpy(dst,s->data+start,n);
    return 0;
}

bbls_backend b133_logical_backend(b133_logical_view *view,
                                   const char *firmware_identity,
                                   uint8_t idle){
    bbls_backend result;
    memset(&result,0,sizeof(result));
    result.ctx=view;
    result.pad_info=b133_pad_info;
    result.pad_read=b133_pad_read;
    result.firmware_identity=firmware_identity;
    result.idle=(view&&view->mounted&&idle)?1u:0u;
    result.sample_abc_supported=1u;
    result.synth_dx7bass_supported=1u;
    return result;
}
