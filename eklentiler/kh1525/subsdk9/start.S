/* KH1525 subsdk9 NSO başlangıç ve svcQueryMemory assembly modülü */
.section .text.crt0, "ax"
.global _start
.global _mod0_start
.global svc_query_memory
.global __khdl_self_base

_start:
    b       _start_real             /* +0x00: 0x14000002 (b +8) — SDK 20 rtld uyumlu */
    .word   _mod0_start - _start    /* +0x04: 0x10 */

_start_real:
    ret                             /* +0x08 */
    .word   0                       /* +0x0C */

.align 4
_mod0_start:
    .ascii  "MOD0"
    .word   _DYNAMIC - _mod0_start
    .word   __bss_start - _mod0_start
    .word   __bss_end - _mod0_start
    .word   0               /* eh_frame_hdr_start */
    .word   0               /* eh_frame_hdr_end */
    .word   __rtld_module - _mod0_start

/* uint64_t svc_query_memory(void* mem_info_out, uint32_t* page_info_out, uint64_t addr) */
/* AArch64 Horizon SVC #0x06: X0=mem_info_out, X1=addr -> returns X0=Result, X1=page_info */
.align 4
svc_query_memory:
    mov     x9, x1          /* page_info_out */
    mov     x1, x2          /* addr */
    svc     #0x06
    cbz     x9, 1f
    str     w1, [x9]
1:
    ret

/* Kendi modülümüzün taban adresini döndürür */
.align 4
__khdl_self_base:
    adrp    x0, _start
    add     x0, x0, :lo12:_start
    ret

.section .bss.rtld, "aw", %nobits
.align 8
__rtld_module:
    .space  0x200
