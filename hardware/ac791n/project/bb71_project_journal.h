/* Beta 7.1 Stage E: offline journal format / reader ONLY.
 * NO device flash operations, USB transport, GPIO or storage allocation.
 * Ownership of all potential storage locations is UNPROVEN.
 */
#ifndef BB71_PROJECT_JOURNAL_H
#define BB71_PROJECT_JOURNAL_H
#include "bb71_project_format.h"
#define BB71J_SLOT_SIZE 8192u
#define BB71J_ERASE_SIZE 4096u
#define BB71J_PAGE_SIZE 256u
#define BB71J_META_OFF 7936u
#define BB71J_MAX_PROJECT BB71J_META_OFF
#define BB71J_COMMIT_OFF 8188u
#define BB71J_COMMIT_LENGTH 4u
/* The commit marker must be programmed LAST, by a separate, verified operation.
 * Never assemble an already-committed fixture and blindly program it in one call.
 */
#define BB71J_OK 0
#define BB71J_INVALID -1
#define BB71J_BANK_MISMATCH -2
#define BB71J_FULL -3
int bb71j_make_fixture(uint8_t *output,
                       const uint8_t *project, size_t n,
                       const uint8_t *bank_sha256);
int bb71j_validate(const uint8_t *slot,
                   const uint8_t *expected_bank,
                   bb71_metadata *project_meta);
int bb71j_select(const uint8_t *slot_a,
                 const uint8_t *slot_b,
                 const uint8_t *expected_bank, int *winner);
#endif
