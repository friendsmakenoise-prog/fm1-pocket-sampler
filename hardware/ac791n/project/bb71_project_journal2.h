/* Beta71 Stage I — host-only redesigned nonvolatile journal fixture.
 * NO flash access, NO physical allocation, NO hardware build.
 * Two 8-KiB logical slots. Each has a 64-byte header at slot start and
 * two untouched 256-byte pages at sector-end - 256 (OTA-record guard).
 * Total usable project record: 8192 - 64 - 2*256 = 7616 bytes.
 */
#ifndef BB71_PROJECT_JOURNAL2_H
#define BB71_PROJECT_JOURNAL2_H
#include "bb71_project_format.h"
#define BB71J2_SLOT_SIZE 8192u
#define BB71J2_SECTOR 4096u
#define BB71J2_PAGE 256u
#define BB71J2_HEADER_SIZE 64u
#define BB71J2_FIRST_CAP (4096u-256u-64u)
#define BB71J2_SECOND_CAP (4096u-256u)
#define BB71J2_MAX_PROJECT (BB71J2_FIRST_CAP+BB71J2_SECOND_CAP)
#define BB71J2_COMMIT_OFFSET 60u
#define BB71J2_OK 0
#define BB71J2_INVALID -1
#define BB71J2_BANK_MISMATCH -2
#define BB71J2_FULL -3
/* OFFLINE ONLY: prepare an UNCOMMITTED image; creates no hardware writes. */
int bb71j2_prepare(uint8_t *slot, const uint8_t *project, size_t len, const uint8_t *bank);
/* OFFLINE ONLY: simulate a final 4-byte commit, never call on actual flash. */
int bb71j2_fixture_commit(uint8_t *slot);
/* Caller supplies 7616-byte scratch to avoid large transient stack allocations. */
int bb71j2_validate(const uint8_t *slot, const uint8_t *bank,
                    uint8_t *scratch, size_t scratch_capacity, bb71_metadata *result);
int bb71j2_select(const uint8_t *a, const uint8_t *b, const uint8_t *bank,
                  uint8_t *scratch, size_t capacity, int *winner);
#endif
