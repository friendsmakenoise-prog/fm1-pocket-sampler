/* SPDX-License-Identifier: GPL-3.0-only
 * Adapted from SLOOP firmware/hal/fm1_cpu1.S, Copyright (C) 2026
 * Charles Vestal (X0X commit 00bff73), after Kerem Kilic (Melodee).
 * Fixed boot test, independent stack, no runtime dispatch.
 */
    .section .text.b228_entry,"ax",@progbits
    .balign 4
    .globl b228_entry
b228_entry:
    cli
    icfg = 0
    usp = b228_ustack_top
    sp = b228_stack_top
    ssp = b228_stack_top
    reti = b228_worker
    rti
    .section .bss.b228_stack,"aw",@nobits
    .balign 8
    .globl b228_stack
b228_stack:
    .space 2816
b228_ustack_top:
    .space 256
    .globl b228_stack_top
b228_stack_top:
