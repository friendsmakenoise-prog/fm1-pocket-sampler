#include <stddef.h>
/* Standalone emulator overlay only. Volatile byte accesses prevent
 * loop-to-memcpy lowering and work with arbitrary alignment. */
__attribute__((noinline,used)) void *memcpy(void *dst, const void *src, size_t n)
{
    volatile unsigned char *d=(volatile unsigned char *)dst;
    const volatile unsigned char *s=(const volatile unsigned char *)src;
    for(size_t i=0;i<n;i++)d[i]=s[i];
    return dst;
}
