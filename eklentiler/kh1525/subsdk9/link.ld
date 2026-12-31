OUTPUT_FORMAT("elf64-littleaarch64", "elf64-littleaarch64", "elf64-littleaarch64")
OUTPUT_ARCH(aarch64)
ENTRY(_start)

PHDRS {
    text   PT_LOAD FLAGS(5); /* R-X */
    rodata PT_LOAD FLAGS(4); /* R-- */
    data   PT_LOAD FLAGS(6); /* RW- */
    dyn    PT_DYNAMIC;
}

SECTIONS {
    . = 0;
    .text : {
        KEEP(*(.text.crt0))
        *(.text .text.*)
    } :text

    . = ALIGN(0x1000);
    .rodata : {
        *(.rodata .rodata.*)
    } :rodata

    .hash     : { *(.hash) } :rodata
    .dynsym   : { *(.dynsym) } :rodata
    .dynstr   : { *(.dynstr) } :rodata
    .rela.dyn : { *(.rela.dyn) } :rodata

    . = ALIGN(0x1000);
    .dynamic : {
        _DYNAMIC = .;
        *(.dynamic)
    } :data :dyn

    .got : { *(.got .got.plt) } :data
    .data : { *(.data .data.*) } :data

    . = ALIGN(8);
    __bss_start = .;
    .bss : {
        *(.bss .bss.*)
        *(COMMON)
    } :data
    __bss_end = .;

    /DISCARD/ : { *(.comment) *(.note.*) *(.eh_frame*) }
}
