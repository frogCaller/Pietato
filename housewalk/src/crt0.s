    .section .crt0, "ax"
    .global _start
    .arm
_start:
    b       rom_start
    .fill   156, 1, 0           @ Nintendo logo (filled in by tools/gbafix.py)
    .ascii  "HOUSEWALK\0\0\0"   @ title, 12 bytes
    .ascii  "HWLK"              @ game code
    .ascii  "00"                @ maker code
    .byte   0x96, 0, 0          @ fixed value, unit code, device type
    .fill   7, 1, 0
    .byte   2                   @ version (house format)
    .byte   0                   @ header complement (gbafix)
    .hword  0
rom_start:
    mov     r0, #0x12           @ IRQ mode stack
    msr     cpsr_c, r0
    ldr     sp, =0x03007FA0
    mov     r0, #0x1F           @ system mode stack
    msr     cpsr_c, r0
    ldr     sp, =0x03007F00
    ldr     r0, =__data_lma     @ copy .data to IWRAM
    ldr     r1, =__data_start
    ldr     r2, =__data_end
1:  cmp     r1, r2
    ldrlo   r3, [r0], #4
    strlo   r3, [r1], #4
    blo     1b
    ldr     r1, =__bss_start    @ zero .bss
    ldr     r2, =__bss_end
    mov     r3, #0
2:  cmp     r1, r2
    strlo   r3, [r1], #4
    blo     2b
    ldr     r3, =main
    mov     lr, pc
    bx      r3
3:  b       3b
    .pool
