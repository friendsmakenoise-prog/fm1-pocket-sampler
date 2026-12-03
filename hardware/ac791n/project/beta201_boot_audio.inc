/* SPDX-License-Identifier: GPL-3.0-only */
/* B201 original struck-bell synthesis. No new sample storage or heap. */
static uint32_t bb199_start,bb199_pos;
static uint8_t bb199_active,bb199_frame,bb199_ding;
static const char BB199_MARK[] __attribute__((used))="B199 DROP TITLE UI";
static const char BB201_MARK[] __attribute__((used))="B201 BELL AND COLOUR UI";
static const int16_t bb201_sine[64]={0,3212,6393,9512,12539,15446,18204,20787,23170,25329,27245,28898,30273,31356,32137,32609,32767,32609,32137,31356,30273,28898,27245,25329,23170,20787,18204,15446,12539,9512,6393,3212,0,-3212,-6393,-9512,-12539,-15446,-18204,-20787,-23170,-25329,-27245,-28898,-30273,-31356,-32137,-32609,-32767,-32609,-32137,-31356,-30273,-28898,-27245,-25329,-23170,-20787,-18204,-15446,-12539,-9512,-6393,-3212};
static void bb199_begin(void)
{
    bb199_start=fm1_ticks();bb199_active=1u;bb199_frame=0u;
    bb199_ding=0u;bb199_pos=0u;
}
static void bb199_stop(void){bb199_active=0u;bb199_ding=0u;}
static int32_t bb201_osc(uint32_t phase)
{
    uint32_t i=phase>>26,f=(phase>>16)&1023u;
    int32_t a=bb201_sine[i],b=bb201_sine[(i+1u)&63u];
    return a+((b-a)*(int32_t)f)/1024;
}
static int32_t bb201_env(uint32_t p,uint32_t end)
{
    if(p>=end)return 0;
    uint32_t d=(end-p)*256u/end;
    return (int32_t)(d*d/256u);
}
static void bb199_chime(int32_t *out)
{
    uint32_t i;
    if(!bb199_active || !bb199_ding)return;
    for(i=0u;i<BB_HALF_FRAMES && bb199_pos<24255u;i++){
        uint32_t p=bb199_pos++;
        int32_t v=bb201_osc(p*101920256u)*bb201_env(p,24255u)
            +bb201_osc(p*214032537u)*bb201_env(p,11025u)/2
            +bb201_osc(p*306783378u)*bb201_env(p,4410u)/4;
        int32_t s=v/16;
        if(p<128u)s=s*(int32_t)p/128;
        s=(int32_t)(((int64_t)s*(int32_t)bb_master_q12)>>12);
        out[i*2u]=bb_clip24(out[i*2u]+s);
        out[i*2u+1u]=bb_clip24(out[i*2u+1u]+s);
    }
    if(bb199_pos>=24255u)bb199_ding=0u;
}
