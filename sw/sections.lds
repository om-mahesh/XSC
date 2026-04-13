/* Linker script for PicoRV32 standalone BRAM 8KB */
OUTPUT_FORMAT("elf32-littleriscv", "elf32-littleriscv", "elf32-littleriscv")
OUTPUT_ARCH(riscv)
ENTRY(_start)

MEMORY
{
    mem : ORIGIN = 0x00000000, LENGTH = 8192
}

PHDRS
{
    text_phdr PT_LOAD;
}

SECTIONS
{
    .text :
    {
        . = ALIGN(4);
        *(.text)
        *(.text.*)
        . = ALIGN(4);
    } > mem :text_phdr

    .rodata :
    {
        . = ALIGN(4);
        *(.rodata)
        *(.rodata.*)
        . = ALIGN(4);
    } > mem :text_phdr

    .data :
    {
        . = ALIGN(4);
        *(.data)
        *(.data.*)
        . = ALIGN(4);
    } > mem :text_phdr

    .bss :
    {
        . = ALIGN(4);
        *(.bss)
        *(.bss.*)
        *(COMMON)
        . = ALIGN(4);
    } > mem :text_phdr

    /DISCARD/ :
    {
        *(.eh_frame)
        *(.comment)
    }
}
