/**
  Start the HakiOS loader from the payload the boot shim left in RAM.

  The payload is an XNUP container (arch/arm64/boot/mkpayload.py of the
  kernel): "XNUP", the size of what follows, then entries of a 16-byte
  name, a 32-bit size, 32 bits of zero and the data, padded to 16 bytes.
  The shim copies it to HAKIOS_PAYLOAD_BASE. Every driver is connected before
  the loader starts, so that it finds the storage's Block I/O.

  SPDX-License-Identifier: BSD-2-Clause-Patent
**/

#include <Library/BaseLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/UefiBootManagerLib.h>
#include <Library/UefiLib.h>

#include "HakiOS.h"

#define HAKIOS_PAYLOAD_BASE   0xF0000000ULL
#define HAKIOS_PAYLOAD_SIZE   0x04000000ULL
#define HAKIOS_PAYLOAD_MAGIC  0x50554E58      // "XNUP"

typedef struct {
  CHAR8   Name[16];
  UINT32  Size;
  UINT32  Reserved;
} XNUP_ENTRY;

VOID
HakiOSStartLoader (VOID)
{
  CONST UINT32  *Header = (CONST UINT32 *)(UINTN)HAKIOS_PAYLOAD_BASE;
  CONST UINT8   *Cursor;
  CONST UINT8   *End;
  EFI_HANDLE    Image;
  EFI_STATUS    Status;

  if (Header[0] != HAKIOS_PAYLOAD_MAGIC || Header[1] > HAKIOS_PAYLOAD_SIZE - 8) {
    Print (L"HakiOS: no payload at 0x%lx\n", HAKIOS_PAYLOAD_BASE);
    return;
  }

  Cursor = (CONST UINT8 *)(Header + 2);
  End    = Cursor + Header[1];
  while ((UINTN)(End - Cursor) >= sizeof (XNUP_ENTRY)) {
    CONST XNUP_ENTRY  *Entry  = (CONST XNUP_ENTRY *)Cursor;
    UINT64            Padded = ((UINT64)Entry->Size + 15) & ~15ULL;

    if (Entry->Name[0] == '\0' || Padded > (UINT64)(End - Cursor) - sizeof (XNUP_ENTRY)) {
      break;
    }

    if (AsciiStrnCmp (Entry->Name, "loader.efi", sizeof (Entry->Name)) == 0) {
      // The drivers that bind to a controller (UFS's partitions, ...) are only connected on request:
      // the loader finds no block device without this
      EfiBootManagerConnectAll ();
      Status = gBS->LoadImage (FALSE, gImageHandle, NULL, (VOID *)(Entry + 1), Entry->Size, &Image);
      if (EFI_ERROR (Status)) {
        Print (L"HakiOS: loader.efi does not load: %r\n", Status);
        return;
      }

      Status = gBS->StartImage (Image, NULL, NULL);
      Print (L"HakiOS: loader.efi returned: %r\n", Status);
      return;
    }

    Cursor += sizeof (XNUP_ENTRY) + (UINTN)Padded;
  }

  Print (L"HakiOS: the payload has no loader.efi\n");
}
