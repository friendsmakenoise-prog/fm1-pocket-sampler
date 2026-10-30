/* Stage AV: unified A/B/C BBX1 protocol, exact existing 0x7D 42 42 02 wire
 * format; no hardware write permission lives in this module. */
#ifndef BBAV_BBX1_ABC_H
#define BBAV_BBX1_ABC_H
#include "bbau_onecopy_tx.h"
#include "bba_bbx1.h" /* existing BBX1 reply/status wire contract */
typedef struct {
 bbau_upload upload;
 uint32_t last_ms;
 uint16_t nonce;
 uint8_t started,verified,slot;
} bbav_bbx1;
int bbav_bbx1_receive(bbav_bbx1 *s,const bbau_io *io,const uint8_t *p,uint32_t n,
 uint32_t ms,int idle,int blank,int backup_attested,int explicit_replace_anyway,
 bba_reply *reply);
#endif
