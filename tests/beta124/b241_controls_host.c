#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#define BB74_LEVEL 0u
#define BB74_FILTER 1u
#define BB74_COMP 2u
#define BB74_DUCK 3u
#define BB74_DELAY 4u
#define BB74_CRUSH 5u
#define BB74_MASTER 6u
#define BB40_ENC_SELECT 0u
#define BB40_ENC_ALGORITHM 1u
#define BB40_ENC_K1 2u
#define BB40_ENC_K2 3u
#define BB40_ENC_K3 4u
#define BB40_ENC_K4 5u
#define BB40_ENC_PRESETS 6u
#define FM1_NENC 7u
#define BB903_STRIP_H 16u
#define BB_RED 0xf800u
static struct { int16_t enc_steps[7]; } fm1_in;
static int8_t bb74_filter[6];
static int32_t bb686_wave[2];
static uint8_t bb686_depth[2],bb74_layer=BB74_FILTER,bb74_delay_mode,bb74_feedback,bb74_crush_character,bb74_master_comp,bb74_duck_attack,bb74_duck_release,bb74_comp[6],bb74_duck[6],bb74_delay[6],bb74_crush[6],bb74_duck_source,bb87_mode,bb87_sc_env,bb87_kick,bb65_level,bb53_level[6],bb65_muted,bb53_mute[6],bb77_clamped;
static uint8_t BB432_DRUM_KEY_TO_PAD[16];
static const char *bb52_pad_labels[16];
static unsigned dirty;static const char *shown;
static void bb903_mark(unsigned m){dirty|=m;}
static void bb903_mark_full(void){dirty|=0x3ffu;}
static void bb903_rect(uint16_t *p,uint32_t sy,int32_t x,int32_t y,int32_t w,int32_t h,uint16_t c){(void)p;(void)sy;(void)x;(void)y;(void)w;(void)h;(void)c;}
static void bb903_text(uint16_t *p,uint32_t sy,int32_t x,int32_t y,const char *t,uint16_t c,uint32_t scale){(void)p;(void)sy;(void)x;(void)c;if(y==9 && scale==2 && x==140)shown=t;}
static void bb40_num3(char *p,uint32_t n){snprintf(p,4,"%03u",(unsigned)(n%1000));}
static void bb682_number2(char *p,uint32_t n){snprintf(p,3,"%02u",(unsigned)(n%100));}
#include "extracted.inc"
static void step(int n){fm1_in.enc_steps[BB40_ENC_PRESETS]=(int16_t)n;bb53_mixer_controls();assert(!fm1_in.enc_steps[BB40_ENC_PRESETS]);}
static void blocks(unsigned n){for(unsigned b=0;b<n;b++){bb75_filter_prepare();for(unsigned j=0;j<64;j++)for(unsigned c=0;c<6;c++)(void)bb75_filter_bus(c,1000000);}}
int main(void){
 static const char *expected[]={"LEGACY","SOFT","WARM","DJ","EXTREME"};
 bb237_reset();for(unsigned c=0;c<6;c++)bb74_filter[c]=-50;
 bb75_lfo_filter[0][0]=100;bb686_depth[0]=50;bb686_wave[0]=50;
 blocks(20);assert(bb75_wet[0]>0);step(4);assert(bb241_target==4&&bb237_res==0);assert(dirty&1);
 blocks(1);assert(bb237_res==0);blocks(32);assert(bb237_res==4&&bb241_changed&&bb237_filter_bank[0].wet==32768);
 assert(bb74_filter[0]==-50&&bb75_lfo_filter[0][0]==100);
 for(int i=4;i>=1;i--){assert(bb241_target==i);shown=0;bb430_render_mixer(0,0);assert(shown&&!strcmp(shown,expected[i]));blocks(8);assert(bb237_res==i);step(-1);}
 assert(bb237_res==1&&bb241_target==0);blocks(1);assert(bb237_res==1);blocks(32);assert(bb237_res==0&&bb75_wet[0]>0);assert(bb237_filter_bank[0].wet==0);
 shown=0;bb430_render_mixer(0,0);assert(shown&&!strcmp(shown,"LEGACY"));
 step(100);assert(bb241_target==4);step(-100);assert(bb241_target==0);blocks(2);assert(bb237_res==0);
 step(4);blocks(2);step(-4);blocks(32);assert(bb237_res==0&&bb75_wet[0]>0);
 step(4);blocks(32);assert(bb237_res==4);bb237_reset();assert(bb237_res==0&&bb241_target==0&&!bb241_changed);
 puts("B241 exact extracted mixer control, labels, live handover, cancel and reset passed");
}
