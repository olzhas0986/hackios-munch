/* SPDX-License-Identifier: BSD-2-Clause-Patent
 *
 * Boot shim for munch's Mu-Silicium UEFI, started by ABL as an arm64 Linux image.
 * The image is: this shim, the UEFI FD (FD_SIZE bytes), then an optional XNUP payload.
 * The payload goes to PAYLOAD_BASE first, then the FD to FD_BASE; both copies are
 * overlap-safe. Without a payload the first word at PAYLOAD_BASE is cleared, so the
 * boot manager finds nothing stale there. x0/x1 from ABL are kept for the UEFI.
 */
#ifndef PAYLOAD_BASE
#define PAYLOAD_BASE 0xF0000000
#endif
#ifndef PAYLOAD_MAX
#define PAYLOAD_MAX  0x04000000
#endif
#define XNUP 0x50554e58

.text
.global _start
_start:
  b     main                    /* code0/code1 */
  .long 0
  .quad FD_BASE                 /* text_offset: where the UEFI runs (mkboot.py checks it) */
  .quad FD_SIZE                 /* image_size: the size of the FD */
  .quad 0
  .quad 0, 0, 0
  .ascii "ARM\x64"
  .long 0

main:
  adr   x20, firmware
  /* The payload, if its header is sane. */
  ldr   x21, =FD_SIZE
  add   x2, x20, x21            /* source */
  ldr   w3, [x2]
  ldr   w4, =XNUP
  ldr   x5, =PAYLOAD_BASE
  cmp   w3, w4
  b.ne  no_payload
  ldr   w6, [x2, #4]
  ldr   x7, =PAYLOAD_MAX - 8
  cmp   x6, x7
  b.hi  no_payload
  add   x6, x6, #8 + 15
  and   x6, x6, #~15            /* bytes, a multiple of 16 */
  mov   x3, x5                  /* destination */
  mov   x4, x6
  bl    move
  b     uefi
no_payload:
  str   wzr, [x5]
uefi:
  mov   x2, x20
  ldr   x3, =FD_BASE
  mov   x4, x21
  bl    move
  dsb   sy
  ic    iallu
  dsb   sy
  isb
  ldr   x5, =FD_BASE
  br    x5

/* memmove(x3 = dst, x2 = src, x4 = bytes, a multiple of 16); uses x2-x4, x8-x9. */
move:
  cmp   x3, x2
  b.eq  2f
  b.lo  1f
  add   x8, x2, x4
  cmp   x3, x8
  b.hs  1f
  add   x2, x2, x4              /* destination above and overlapping: copy backwards */
  add   x3, x3, x4
0:
  ldp   x8, x9, [x2, #-16]!
  stp   x8, x9, [x3, #-16]!
  subs  x4, x4, #16
  b.ne  0b
  b     2f
1:
  cbz   x4, 2f
  ldp   x8, x9, [x2], #16
  stp   x8, x9, [x3], #16
  subs  x4, x4, #16
  b.ne  1b
2:
  ret

.ltorg
.balign 16
firmware:
