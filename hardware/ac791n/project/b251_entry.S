/* SPDX-License-Identifier: GPL-3.0-only
 * B229 entry, with appended detached batch. Same stack geometry.
 * Original B242 BSS ends at 0x01c1d8e0 (32 modulo 64).
 * Explicit local padding avoids changing prior section alignment.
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
    .section .bss.b251_diag,"aw",@nobits
    .balign 8
    .space 32
    .globl b228_mb
b228_mb:
    .space 128
    .globl b228_stack
b228_stack:
    .space 2816
b228_ustack_top:
    .space 256
    .globl b228_stack_top
b228_stack_top:
    .globl b251_batch
b251_batch:
    .space 2696
