/* SPDX-License-Identifier: GPL-3.0-only */
/* Original startup chime, mixed into the existing free DMA half. */
static uint32_t bb199_start,bb199_pos,bb199_phase;
static uint8_t bb199_active,bb199_frame,bb199_ding;
static const char BB199_MARK[] __attribute__((used))="B199 DROP TITLE UI";
static const int16_t bb199_sine[32]={0,6393,12539,18204,23170,27245,30273,32137,32767,32137,30273,27245,23170,18204,12539,6393,0,-6393,-12539,-18204,-23170,-27245,-30273,-32137,-32767,-32137,-30273,-27245,-23170,-18204,-12539,-6393};
static void bb199_begin(void)
{
    bb199_start=fm1_ticks();bb199_active=1u;bb199_frame=0u;
    bb199_ding=0u;bb199_pos=0u;bb199_phase=0u;
}
static void bb199_stop(void)
{
    bb199_active=0u;bb199_ding=0u;
}
static void bb199_chime(int32_t *out)
{
    uint32_t i;
    if(!bb199_active || !bb199_ding)return;
    for(i=0u;i<BB_HALF_FRAMES && bb199_pos<11025u;i++){
        uint32_t p=bb199_pos++,idx=bb199_phase>>27;
        int32_t env=(int32_t)(p<256u?p:(11025u-p)*256u/10769u);
        int32_t wave=(int32_t)bb199_sine[idx]+(int32_t)bb199_sine[(idx*2u)&31u]/4;
        int32_t s=(wave*env)>>4;
        s=(int32_t)(((int64_t)s*(int32_t)bb_master_q12)>>12);
        out[i*2u]=bb_clip24(out[i*2u]+s);
        out[i*2u+1u]=bb_clip24(out[i*2u+1u]+s);
        bb199_phase+=114436203u;
    }
    if(bb199_pos>=11025u)bb199_ding=0u;
}
