/* SPDX-License-Identifier: GPL-3.0-only */
extern int b251_quiet(void),b228_hold(void);
extern void b250_audio_fault(void) __attribute__((noreturn));
void __attribute__((noinline,used)) b254_flash_guard(void)
{
    if(!b251_quiet() || !b228_hold())b250_audio_fault();
}
