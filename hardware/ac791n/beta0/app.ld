/* FM-1 B-Boy Hardware Beta 0 linker map.
 *
 * The application is deliberately constrained to the STOCK V15 app slot:
 *   physical flash app.bin 0x04120..0x920DB (0x8DFBC bytes)
 *   XIP address             0x02000120..0x0208E0DB
 *
 * Keeping the stock slot means Beta 0 does not need to move VM/BTIF/USR at all.
 */
MEMORY
{
    XIP (rx)  : ORIGIN = 0x02000120, LENGTH = 0x8DFBC
    RAM (rwx) : ORIGIN = 0x01C08000, LENGTH = 96K
}
SECTIONS
{
    .text : {
        KEEP(*(.text.crt0))
        *(.text*)
        *(.rodata*)
        . = ALIGN(4);
        _etext = .;
    } > XIP

    .data : {
        . = ALIGN(4);
        _data_start = .;
        *(.data*)
        *(.sdata*)
        . = ALIGN(4);
        _data_end = .;
    } > RAM AT > XIP
    _data_load = LOADADDR(.data);

    .bss (NOLOAD) : {
        _bss_start = .;
        *(.bss*)
        *(.sbss*)
        *(COMMON)
        . = ALIGN(4);
        _bss_end = .;
    } > RAM

    /* Proven-safe stack window used by the AC791N FM-1 hardware reference. */
    _ustack_top = 0x01C7A000;
    _sstack_top = 0x01C7C000;

    /DISCARD/ : { *(.comment) *(.note*) }
}
