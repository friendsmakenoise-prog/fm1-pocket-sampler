/* B248 emulator-only, independent address space. */
ENTRY(_start)
SECTIONS
{
 .text 0x02000120 : { KEEP(*(.text.crt0)) *(.text*) *(.rodata*) . = ALIGN(4); }
 .bss 0x01c1d7e0 (NOLOAD) : { *(.bss.b229_diag) }
 .report 0x01c1e500 (NOLOAD) : { KEEP(*(.bss.b247_report)) }
 .state 0x01c20000 (NOLOAD) : { *(.bss*) *(.sbss*) *(COMMON) . = ALIGN(4); _state_end = .; }
 _ustack_top = 0x01c7a000;
 _sstack_top = 0x01c7c000;
 /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
