/* B257: boot-only read-only diagnostic, included into exact B254 main.
 * No core release, rail write, clock write, storage operation or new globals. */
#ifdef B250_REVIEW_PARALLEL
static void b257_hex(char *dst,uint32_t v,unsigned n)
{
    for(unsigned i=0;i<n;i++){
        unsigned digit=(v>>((n-i-1u)*4u))&15u;
        dst[i]=(char)(digit<10u?'0'+digit:'A'+digit-10u);
    }
    dst[n]=0;
}
static unsigned b257_read_rail(unsigned addr,uint8_t *dst)
{
    uint32_t before=fm1_p33_timeouts;
    if((addr!=6u && addr!=9u) || (FM1_P33_CON&0x103u))return 0;
    *dst=fm1_p33_read(addr);
    return before==fm1_p33_timeouts;
}
static __attribute__((noinline,used)) void b257_diagnostic(void)
{
    uint8_t rail[4]={0,0,0,0};
    uint32_t valid=0,errors,clk,core,t,err0;
    char a[6],b[6],mask[2],err[9],clock[9],ctl[9];
    /* Invoked once after recovery veto, before original show_normal/audio/Timer5. */
    if(bb_audio_started || bb145_t5_running || b250_get_link()!=0)b250_audio_fault();
    __asm__ volatile("cli" ::: "memory");
    b254_flash_guard();
    err0=fm1_p33_timeouts;
    for(unsigned i=0;i<4;i++)if(b257_read_rail((i&1u)?9u:6u,&rail[i]))valid|=1u<<i;
    errors=fm1_p33_timeouts-err0;
    clk=*(volatile uint32_t *)(uintptr_t)0x10008u;
    core=*(volatile uint32_t *)(uintptr_t)0x1eee004u;
    if((core&0xau)!=2u)b250_audio_fault();
    __asm__ volatile("csync\n\tsti" ::: "memory");
    b257_hex(a,rail[0],2);a[2]=' ';b257_hex(a+3,rail[2],2);
    b257_hex(b,rail[1],2);b[2]=' ';b257_hex(b+3,rail[3],2);
    b257_hex(mask,valid,1);b257_hex(err,errors,8);
    b257_hex(clock,clk,8);b257_hex(ctl,core,8);
    for(unsigned strip=0;strip<BB903_STRIPS;strip++){
        uint32_t sy=strip*BB903_STRIP_H;
        uint16_t *px=bb903_strip[0];
        for(unsigned j=0;j<240u*BB903_STRIP_H;j++)px[j]=0;
        bb903_text(px,sy,8,8,"B-BOY B257",0x07ffu,2);
        bb903_text(px,sy,8,32,"CPU1 HELD",0x07e0u,2);
        bb903_text(px,sy,8,59,"P33 06",0xffffu,2);
        bb903_text(px,sy,136,59,a,0xffe0u,2);
        bb903_text(px,sy,8,81,"P33 09",0xffffu,2);
        bb903_text(px,sy,136,81,b,0xffe0u,2);
        bb903_text(px,sy,8,104,"VALID MASK",0xffffu,1);
        bb903_text(px,sy,136,104,mask,0xffffu,2);
        bb903_text(px,sy,8,126,"P33 ERRORS",0xffffu,1);
        bb903_text(px,sy,136,126,err,0xffffu,1);
        bb903_text(px,sy,8,146,"CLOCK",0xffffu,1);
        bb903_text(px,sy,136,146,clock,0xffffu,1);
        bb903_text(px,sy,8,166,"CORE CONTROL",0xffffu,1);
        bb903_text(px,sy,136,166,ctl,0xffffu,1);
        bb903_text(px,sy,8,186,valid!=15u?"READ INVALID":(rail[0]==rail[2]&&rail[1]==rail[3]?"READS MATCH":"READS DIFFER"),
                   valid==15u&&rail[0]==rail[2]&&rail[1]==rail[3]?0x07e0u:0xffe0u,2);
        bb903_text(px,sy,8,212,"READ ONLY / NO CORE RELEASE",0x07ffu,1);
        lcd_blit(0u,sy,240u,BB903_STRIP_H,px);lcd_sync();fm1_wdt_feed();
    }
    /* Ten seconds nominal; bounded inner wait even if timer stalls.
       No USB service, storage operation or key action during this screen. */
    for(unsigned i=0;i<1000u;i++){
        unsigned j;t=fm1_ticks();
        for(j=0;j<1000000u;j++)if((uint32_t)(fm1_ticks()-t)>=10000u*FM1_TICKS_PER_US)break;
        if(j==1000000u)break;
        fm1_wdt_feed();
    }
    if((*(volatile uint32_t *)(uintptr_t)0x1eee004u&0xau)!=2u)b250_audio_fault();
    /* Existing startup next redraws the original screen and starts audio. */
}
#endif
