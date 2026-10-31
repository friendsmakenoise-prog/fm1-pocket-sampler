/* FM805 experimental LINK-ONLY read-only playback mapping.
 * ALL source A/B/C bytes are REMOVED from the linked application.
 * Do not flash unless sample provisioning, hardware plaintext-XIP validation,
 * flash ownership and AUDIO ISR timing have been verified.
 */
#define STAGEBF805_LINK_ONLY_MARKER "STAGEBF805-LINK-ONLY-ABC-ONECOPY"
static const char stagebf805_marker[] __attribute__((used))=STAGEBF805_LINK_ONLY_MARKER;
static uint8_t stagebf_slot_ready[3];
static uint32_t stagebf_u32(const volatile uint8_t *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8u)|((uint32_t)p[2]<<16u)|((uint32_t)p[3]<<24u);}
static uint32_t stagebf_crc_xip(const volatile uint8_t *p,uint32_t count){uint32_t c=~0u,i,j;
 for(i=0u;i<count;i++){c^=p[i];for(j=0u;j<8u;j++)c=(c>>1u)^(0xedb88320u&(0u-(c&1u)));}return ~c;}
static void stagebf_scan_boot_slots(void){uint32_t i,off,hc,ac;
 for(i=0u;i<3u;i++){
  const volatile uint8_t *base;
  off=0xA0000u+i*0x13000u;
  base=(const volatile uint8_t *)(uintptr_t)FM1_XIP(off);
  stagebf_slot_ready[i]=0u;
  if(base[0]!='B'||base[1]!='B'||base[2]!='F'||base[3]!='1')continue;
  if(stagebf_u32(base+4)!=1u||stagebf_u32(base+8)!=i||
     stagebf_u32(base+12)!=14400u||stagebf_u32(base+16)!=76800u)continue;
  hc=stagebf_crc_xip(base+4,20u);
  if(hc!=stagebf_u32(base+24))continue;
  ac=stagebf_crc_xip(base+1024u,76800u);
  if(ac!=stagebf_u32(base+20))continue;
  stagebf_slot_ready[i]=1u;
 }
}
