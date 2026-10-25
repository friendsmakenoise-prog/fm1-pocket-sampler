/* B-Boy Stage N: portable two-copy BBP1 journal, FM-1_785 development.
 * NOT CONNECTED TO FM-1 FLASH. NO physical ownership or writer authorisation.
 * Callbacks only; hardware bindings require separate explicit review.
 */
#ifndef BBN_JOURNAL_H
#define BBN_JOURNAL_H
#include <stddef.h>
#include <stdint.h>
#define BBN_SECTOR 4096u
#define BBN_PAGE 256u
#define BBN_SLOT 8192u
#define BBN_HEADER 64u
#define BBN_FIRST (BBN_SECTOR-BBN_PAGE-BBN_HEADER)
#define BBN_SECOND (BBN_SECTOR-BBN_PAGE)
#define BBN_CAP (BBN_FIRST+BBN_SECOND) /* 7616 */
#define BBN_REGION 16384u
#define BBN_BASE_UNASSIGNED UINT32_MAX

typedef struct {
    void *ctx;
    /* The integration layer, not this module, must prove and enforce ownership. */
    uint32_t base;
    int (*read)(void*,uint32_t,uint8_t*,size_t);
    int (*erase4k)(void*,uint32_t);
    int (*program)(void*,uint32_t,const uint8_t*,size_t);
} bbn_io;
/* Must deeply validate BBP1 contents, not just magic and CRC. */
typedef int (*bbn_validate)(const uint8_t*,size_t,const uint8_t[32],void*);

enum { BBN_OK=0, BBN_EMPTY=1, BBN_BAD=-1, BBN_IO=-2,
       BBN_CLAIM=-3, BBN_CAPACITY=-4, BBN_VERIFY=-5 };

/* Both operations refuse unassigned/zero/out-of-1MiB bases. A nonzero
 * address still requires proof of ownership before device I/O binding. */
int bbn_save(const bbn_io*,const uint8_t*,size_t,const uint8_t[32],
             bbn_validate,void*);
int bbn_load(const bbn_io*,uint8_t*,size_t,size_t*,const uint8_t[32],
             bbn_validate,void*);
#endif
