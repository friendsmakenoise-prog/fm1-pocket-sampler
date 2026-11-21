/* B171: out-of-line helpers shared by the THREE existing physical write
 * adapters. Must be included only after beta171_restore_auth_service.c
 * declares b170_restore_lease and the genuine physical HOME+SELECT HAL.
 * No NOR write or new permission grant is performed here.
 */
#ifndef B174_BEGIN_SHARED_H
#define B174_BEGIN_SHARED_H
static __attribute__((noinline,minsize)) uint32_t b171_begin_crc(const uint8_t *p){
    /* The original BEGIN format carries little-endian CRC bytes as nibbles.
     * All callers require an actual 20-byte BEGIN before this helper.
     * Existing receivers independently validate full packet framing. */
    return (uint32_t)((p[11]<<4u)|p[12]) |
           ((uint32_t)((p[13]<<4u)|p[14])<<8u) |
           ((uint32_t)((p[15]<<4u)|p[16])<<16u) |
           ((uint32_t)((p[17]<<4u)|p[18])<<24u);
}
static __attribute__((noinline,minsize)) uint8_t b171_begin_permission(
    uint8_t service,uint8_t slot,uint8_t op,uint32_t before_crc,
    uint32_t now,uint8_t idle,uint8_t home,uint8_t legacy_chord,
    uint8_t *lease_begin){
    if(!lease_begin)return 0u;
    *lease_begin=0u;
    if(b170_restore_lease.phase==B170_ARMED){
        uint8_t matched=(uint8_t)b170_probe(&b170_restore_lease,
            service,slot,op,before_crc,now,idle,home);
        *lease_begin=matched;
        if(!matched)b170_revoke(&b170_restore_lease);
        return matched;
    }
    if(b170_restore_lease.phase>=B170_PREPARE &&
       b170_restore_lease.phase<=B170_VERIFIED)
        return 0u; /* Any planned batch blocks legacy unrelated BEGIN. */
    return legacy_chord; /* No active batch: unchanged real-device consent. */
}
#endif
