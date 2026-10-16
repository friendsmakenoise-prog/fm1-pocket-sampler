/* Beta 7.2.1 late music bridge. This include is deliberately positioned after
 * FM and Bass printed-arp arrays. No NOR access and no persistent writes.
 * BBP1 section 8: version(1), countFM(u16), countBass(u16), userCount(u8),
 * chord intervals(6 signed bytes), FM (tickLE,key,gate,midi)xN,
 * bass (tickLE,key,gate)xN. All sizes checked before writing RAM snapshot.
 */
static const char BB721_MARKER[] __attribute__((used))="BBOY COMPLETE MUSICAL ARP 721";
_Static_assert(sizeof(bb49_print_event_t)==4u && sizeof(bb687_event_t)==4u,"ARP event ABI changed");
_Static_assert(BB49_PRINT_MAX==256u && BB687_CAP==256u && sizeof(bb62_print_midi)==256u,
 "ARP performance geometry changed");
#define BB721_HEAD 12u
static uint16_t bb721_u16read(const uint8_t *p){return (uint16_t)p[0]|((uint16_t)p[1]<<8u);}
static void bb721_u16write(uint8_t *p,uint16_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8u);}
static int bb721_pack_arp(uint8_t *dst,size_t cap)
{
    uint32_t a=bb49_print_count,b=bb687_count,i;
    size_t bytes=BB721_HEAD+5u*a+4u*b,at=BB721_HEAD;
    if(a>BB49_PRINT_MAX || b>BB687_CAP || bb49_user_count>6u ||
       bytes>cap || bytes>UINT16_MAX)return -1;
    dst[0]=1u;bb721_u16write(dst+1u,(uint16_t)a);
    bb721_u16write(dst+3u,(uint16_t)b);dst[5]=bb49_user_count;
    for(i=0;i<6u;i++)dst[6u+i]=(uint8_t)bb49_user_intervals[i];
    for(i=0u;i<a;i++){
        bb721_u16write(dst+at,bb49_print[i].tick);dst[at+2u]=bb49_print[i].key;
        dst[at+3u]=bb49_print[i].gate;dst[at+4u]=bb62_print_midi[i];at+=5u;
    }
    for(i=0u;i<b;i++){
        bb721_u16write(dst+at,bb687_ev[i].tick);dst[at+2u]=bb687_ev[i].key;
        dst[at+3u]=bb687_ev[i].gate;at+=4u;
    }
    return (int)bytes;
}
static int bb721_valid_arp(const uint8_t *src,size_t size)
{
    uint32_t a,b,i;size_t at=BB721_HEAD;
    if(size<BB721_HEAD || src[0]!=1u)return 0;
    a=bb721_u16read(src+1u);b=bb721_u16read(src+3u);
    if(a>BB49_PRINT_MAX || b>BB687_CAP || size!=BB721_HEAD+5u*a+4u*b ||
       src[5]>6u)return 0;
    for(i=0u;i<6u;i++)if((int8_t)src[6u+i]<-26 || (int8_t)src[6u+i]>26)return 0;
    for(i=0u;i<a;i++){
        if(src[at+2u]>=BB49_NOTES || !src[at+3u] || src[at+4u]>127u)return 0;
        at+=5u;
    }
    for(i=0u;i<b;i++){
        if(src[at+2u]>=27u || !src[at+3u])return 0;
        at+=4u;
    }
    return at==size;
}
static void bb721_load_arp(const uint8_t *src,size_t size)
{
    uint32_t i;size_t at=BB721_HEAD;
    (void)size; /* valid_arp called BEFORE applying any musical state. */
    bb49_print_count=bb721_u16read(src+1u);bb687_count=bb721_u16read(src+3u);
    bb49_user_count=src[5];
    for(i=0u;i<6u;i++)bb49_user_intervals[i]=(int8_t)src[6u+i];
    for(i=0u;i<bb49_print_count;i++){
        bb49_print[i].tick=bb721_u16read(src+at);bb49_print[i].key=src[at+2u];
        bb49_print[i].gate=src[at+3u];bb62_print_midi[i]=src[at+4u];at+=5u;
    }
    for(i=0u;i<bb687_count;i++){
        bb687_ev[i].tick=bb721_u16read(src+at);bb687_ev[i].key=src[at+2u];
        bb687_ev[i].gate=src[at+3u];at+=4u;
    }
    bb49_print_undo_valid=0u;bb49_print_undo_count=0u;bb687_undo_count=0u;
}
static void bb721_clear_arp(void)
{
    static const int8_t defaults[6]={0,3,7,10,0,0};
    uint32_t i;bb49_print_count=0u;bb687_count=0u;
    bb49_print_undo_valid=0u;bb49_print_undo_count=0u;bb687_undo_count=0u;
    if(bb49_user_count>6u)bb49_user_count=4u;
    for(i=0;i<6u;i++)bb49_user_intervals[i]=defaults[i];
}
