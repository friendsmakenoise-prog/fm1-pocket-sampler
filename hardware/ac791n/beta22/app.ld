/* FM-1 B-Boy Hardware Beta 2.2 linker map.
 *
 * Keep the exact STOCK V15 app slot:
 *   physical flash app.bin 0x04120..0x920DB (0x8DFBC bytes)
 *   XIP address             0x02000120..0x0208E0DB
 *
 * The only extra execution region is RAMTEXT. It is not additional flash;
 * its bytes are stored inside app.bin and copied to 0x01C00000 at boot. This
 * is required for the tiny NOR flash driver while XIP is temporarily off.
 */
MEMORY
{
    XIP     (rx)  : ORIGIN = 0x02000120, LENGTH = 0x8DFBC
    RAMTEXT (rwx) : ORIGIN = 0x01C00000, LENGTH = 0x6000
    RAM     (rwx) : ORIGIN = 0x01C08000, LENGTH = 96K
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

    .ram_text : {
        _rt_start = .;
        KEEP(*(.ram_text*))
        . = ALIGN(4);
        _rt_end = .;
    } > RAMTEXT AT > XIP
    _rt_load = LOADADDR(.ram_text);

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

    _ustack_top = 0x01C7A000;
    _sstack_top = 0x01C7C000;

    /DISCARD/ : { *(.comment) *(.note*) }
}
