/* SPDX-License-Identifier: GPL-3.0-only */
/* Original angled block-letter wordmark; existing strip buffers only. */
#define BB199_INK 0x18A4u
#define BB199_VIOLET 0x514Bu
#define BB199_MINT 0xAF79u
#define BB199_CORAL 0xFBCBu
#define BB199_PAPER 0xF77Bu
static const uint8_t bb199_letters[5][7]={
    {30,17,17,30,17,17,30}, {0,0,0,31,0,0,0},
    {30,17,17,30,17,17,30}, {14,17,17,17,17,17,14},
    {17,17,10,4,4,4,4}
};
static int32_t bb199_y(uint32_t frame)
{
    return -44+(int32_t)(frame*frame*143u/64u);
}
static void bb199_word(uint16_t *px,uint32_t sy,int32_t y,int32_t dx,int32_t dy,uint16_t color)
{
    uint32_t g,row,col;
    for(row=0u;row<7u;row++){
        int32_t yy=y+(int32_t)row*6+dy;
        if(yy+6<=(int32_t)sy || yy>=(int32_t)(sy+BB903_STRIP_H))continue;
        for(g=0u;g<5u;g++)for(col=0u;col<5u;col++)
            if(bb199_letters[g][row]&(1u<<(4u-col)))
                bb903_rect(px,sy,27+(int32_t)(g*36u+col*6u)+(int32_t)(6u-row)*2+dx,yy,6,6,color);
    }
}
static void bb199_render(uint16_t *px,uint32_t sy)
{
    int32_t y=bb199_y(bb199_frame);
    bb903_rect(px,sy,0,0,240,240,BB199_INK);
    bb903_rect(px,sy,0,0,240,4,BB199_CORAL);
    bb903_rect(px,sy,0,236,240,4,BB199_MINT);
    bb199_word(px,sy,y,5,6,BB199_VIOLET);
    bb199_word(px,sy,y,2,3,BB199_CORAL);
    bb199_word(px,sy,y,0,0,BB199_MINT);
    if(bb199_frame==8u){
        bb903_rect(px,sy,30,151,180,2,BB199_CORAL);
        bb903_text(px,sy,99,164,"FM-1",BB199_PAPER,1u);
    }
}
static void bb199_tick(uint32_t now)
{
    uint32_t elapsed,frame,i;
    if(!bb199_active)return;
    elapsed=(uint32_t)(now-bb199_start)/FM1_TICKS_PER_US/1000u;
    if(fm1_in.notes || fm1_in.buttons || elapsed>=3000u){
        bb199_stop();bb903_mark_full();return;
    }
    for(i=0u;i<FM1_NENC;i++)if(fm1_in.enc_steps[i]){
        bb199_stop();bb903_mark_full();return;
    }
    if(bb903_dirty_mask || bb903_prepared || !bb903_lcd_ready())return;
    frame=elapsed/110u;if(frame>8u)frame=8u;
    if(frame!=bb199_frame){bb199_frame=(uint8_t)frame;bb903_mark_full();return;}
    if(frame==8u && !bb199_pos && !bb199_ding)bb199_ding=1u;
}
