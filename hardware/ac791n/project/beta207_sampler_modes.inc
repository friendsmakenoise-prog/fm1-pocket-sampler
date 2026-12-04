/* SPDX-License-Identifier: GPL-3.0-only */
/* Optional tag-3 suffix: SM01 + 36 bytes of paired 4-bit slice modes.
 * Legacy projects have no suffix. Mode bit 2 (LOOP) requires GATE. */
#define BB207_MODE_BYTES 40u
static const char BB207_MARK[] __attribute__((used))="B207 SAVED SLICE MODES";
static uint32_t bb207_mode_valid(uint8_t m)
{
    return m<8u && (!(m&4u) || (m&2u));
}
static uint8_t bb207_mode_next(uint8_t m)
{
    return (uint8_t)((m&1u)|((m&4u)?0u:((m&2u)?6u:2u)));
}
static int bb207_modes_valid(const uint8_t *p,size_t n)
{
    size_t i;
    if(!n)return 1;
    if(n!=BB207_MODE_BYTES || !p || p[0]!='S' || p[1]!='M' || p[2]!='0' || p[3]!='1')return 0;
    for(i=4u;i<n;i++)if(!bb207_mode_valid(p[i]&15u)||!bb207_mode_valid(p[i]>>4))return 0;
    return 1;
}
static int bb207_modes_pack(uint8_t *p)
{
    uint32_t t,k,any=0u,i=4u;
    for(t=0u;t<BB410_TRACKS;t++)for(k=0u;k<BB_CHOP_COUNT;k++){
        uint8_t m=bb203_modes[t][k];if(!bb207_mode_valid(m))return -1;any|=m;
    }
    if(!any)return 0;
    p[0]='S';p[1]='M';p[2]='0';p[3]='1';
    for(t=0u;t<BB410_TRACKS;t++)for(k=0u;k<BB_CHOP_COUNT;k+=2u)
        p[i++]=(uint8_t)(bb203_modes[t][k]|(bb203_modes[t][k+1u]<<4));
    return (int)i;
}
static int bb207_modes_load(const uint8_t *p,size_t n)
{
    uint32_t t,k,i=4u;
    if(!bb207_modes_valid(p,n))return 0;
    for(t=0u;t<BB410_TRACKS;t++)for(k=0u;k<BB_CHOP_COUNT;k+=2u){
        uint8_t pair=n?p[i++]:0u;
        bb203_modes[t][k]=pair&15u;bb203_modes[t][k+1u]=pair>>4;
    }
    return 1;
}
