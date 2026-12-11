"""Exact FM835 B228 opt-in boot self-test only."""
import hashlib
PARENT_SHA="b9ca3e7cf90f34d06c5e859f50e6fe3732a815512befc3a1a2fb4eb0120078c7"
def refine(s):
    if hashlib.sha256(s.encode()).hexdigest()!=PARENT_SHA:raise RuntimeError("STOP B228 exact FM835 source")
    edits=[
        ("void fm1_cstart(void)\n{\n    uint32_t *s,*d;",
         '''extern int b228_hold(void);
extern unsigned b228_selftest(void);
static const char b228_marker[] __attribute__((used))="B228 CORE1 BOOT TEST ONLY";
static void b228_boot_optin(uint8_t cold)
{
    uint32_t t0,seen=0,total=0,result;
    if(!cold)return;
    t0=fm1_ticks();
    while((uint32_t)(fm1_ticks()-t0)<100000u*FM1_TICKS_PER_US){
        fm1_input_scan();total++;
        if(bb145_irq_in.buttons&(1u<<FM1_BTN_OCT_DOWN))return;
        if(bb145_irq_in.buttons&(1u<<FM1_BTN_OCT_UP))seen++;
        fm1_wdt_feed();
    }
    if(!total || seen*4u<=total*3u)return;
    /* SLOOP documents these as stock V15 levels; never raise them here. */
    {uint32_t errors=fm1_p33_timeouts;
     uint8_t vdc=fm1_p33_read(0x06u)&7u;
     uint8_t sys=fm1_p33_read(0x09u)&15u;
     if(errors!=fm1_p33_timeouts || vdc!=7u || sys!=15u)result=6u;
     else result=b228_selftest();}
    lcd_fill(0,0,240,240,BB_BLACK);
    draw_text(24,32,"CORE 1 BOOT TEST",BB_WHITE,2);
    if(result==1u)draw_text(24,90,"PASS - HELD",BB_GREEN,2);
    else if(result==2u)draw_text(24,90,"TIMEOUT - HELD",BB_RED,1);
    else if(result==3u)draw_text(24,90,"BAD RESULT - HELD",BB_RED,1);
    else if(result==4u)draw_text(24,90,"SKIP - PROTECTED",BB_YELLOW,1);
    else if(result==6u)draw_text(24,90,"SKIP - SUPPLY",BB_YELLOW,1);
    else draw_text(24,90,"STOP - HOLD FAILED",BB_RED,1);
    lcd_sync();
    if(result==5u)for(;;){} /* watchdog reset; do not start normal firmware */
    draw_text(24,140,"RELEASE OCT+",BB_WHITE,1);
    lcd_sync();
    for(uint32_t i=0;i<150u;i++){fm1_wdt_feed();fm1_delay_ms(10u);}
}
void fm1_cstart(void)
{
    uint32_t *s,*d;
    uint8_t b228_cold;
    if(!b228_hold())for(;;){} /* before BSS; fail closed */'''),
        ("    fm1_reset_reason();\n    fm1_wdt_arm(0x0Du);",
         "    fm1_reset_reason();\n    b228_cold=(uint8_t)((fm1_boot.p3_rst&1u) && !(fm1_boot.p3_rst&0x7cu) && !(fm1_boot.rst_src&0x20u));\n    fm1_wdt_arm(0x0Du);"),
        ("    lcd_init();\n    fm1_input_init();\n\n    flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;",
         "    lcd_init();\n    fm1_input_init();\n    b228_boot_optin(b228_cold);\n\n    flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;")
    ]
    for old,new in edits:
        if s.count(old)!=1:raise RuntimeError("STOP B228 anchor "+old[:80])
        s=s.replace(old,new,1)
    return s
