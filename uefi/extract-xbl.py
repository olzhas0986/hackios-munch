#!/usr/bin/env python3
"""Take the vendor's UEFI drivers out of munch's xbl, for munchPkg to build with.

usage: uefi/extract-xbl.py XBL.img --layout REFERENCE_DIR -o OUT_DIR

XBL.img is the phone's xbl partition (or the xbl.img of its ROM: payload.bin has it). Its ELF
carries the stock UEFI as a firmware volume at 0x9FC00000; inside is a compressed volume with the
DXE drivers and the raw resources (uefiplat.cfg, panel files ...).

munchPkg's Include/*.inc name each driver by its place in Mu-Silicium's Binaries tree
(Binaries/munch/QcomPkg/Drivers/ClockDxe/ClockDxe.inf ...). REFERENCE_DIR is another kona
phone's directory there (Mu-Silicium/Binaries/alioth): a driver of munch's xbl goes where the
reference keeps the driver with the same FILE_GUID, and gets an .inf written from munch's own
data. Drivers the reference does not have are listed and left out.

The output holds the vendor's executables: it is never committed (Mu-Silicium/Binaries/munch).
Needs the Python package uefi_firmware.
"""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

from uefi_firmware.uefi import FirmwareVolume

UEFI_BASE = 0x9FC00000

# EFI_FV_FILETYPE -> MODULE_TYPE of the .inf
MODULE_TYPES = {0x05: 'DXE_CORE', 0x07: 'DXE_DRIVER', 0x09: 'UEFI_APPLICATION', 0x0B: 'DXE_DRIVER'}
# section types
PE32, TE, DXE_DEPEX, UI, RAW, FV_IMAGE = 0x10, 0x12, 0x13, 0x15, 0x19, 0x17


def uefi_volume(xbl):
    """The bytes of the ELF segment loaded at UEFI_BASE."""
    if xbl[:4] != b'\x7fELF' or xbl[4] != 2:
        raise SystemExit('extract-xbl: not a 64-bit ELF')
    phoff, = struct.unpack_from('<Q', xbl, 0x20)
    phentsize, phnum = struct.unpack_from('<HH', xbl, 0x36)
    for i in range(phnum):
        _, _, offset, _, paddr, filesz, _, _ = struct.unpack_from('<IIQQQQQQ', xbl, phoff + i * phentsize)
        if paddr == UEFI_BASE and filesz:
            return xbl[offset:offset + filesz]
    raise SystemExit(f'extract-xbl: no segment at {UEFI_BASE:#x}')


def files(node):
    """Every firmware file below node, at any depth of nested volumes and sections."""
    for child in getattr(node, 'firmware_filesystems', None) or []:
        yield from files(child)
    for child in getattr(node, 'files', None) or []:
        yield child
        yield from files(child)
    for child in getattr(node, 'sections', None) or []:
        yield from files(child)
    for child in getattr(node, 'subsections', None) or []:
        yield from files(child)
    if isinstance(node, FirmwareVolume):
        return
    for child in getattr(node, 'objects', None) or []:
        yield from files(child)


def sections(firmware_file):
    """{type: data} of a file's leaf sections (the first of each type)."""
    found = {}

    def walk(node):
        for child in getattr(node, 'sections', None) or []:
            if child.type in (PE32, TE, DXE_DEPEX, UI, RAW) and child.type not in found:
                found[child.type] = bytes(child.data)
            walk(child)
        for child in getattr(node, 'subsections', None) or []:
            walk(child)
    walk(firmware_file)
    return found


def reference_layout(directory):
    """{FILE_GUID (lower): path of the .inf relative to directory}."""
    layout = {}
    for inf in Path(directory).rglob('*.inf'):
        match = re.search(r'FILE_GUID\s*=\s*([0-9A-Fa-f-]{36})', inf.read_text(errors='replace'))
        if match:
            layout[match.group(1).lower()] = inf.relative_to(directory)
    return layout


def inf_text(name, guid, module_type, have_depex, efi_name):
    """An .inf for one binary driver, in the form of Mu-Silicium's Binaries tree."""
    if module_type == 'DXE_DRIVER' and not have_depex:
        module_type = 'UEFI_DRIVER'      # a driver model driver: no dependency expression, started by binding
    lines = ['# Written by uefi/extract-xbl.py from munch\'s xbl; the binary is the vendor\'s, unchanged.',
             '[Defines]',
             '  INF_VERSION                    = 0x0001001B',
             f'  BASE_NAME                      = {name}',
             f'  FILE_GUID                      = {guid.upper()}',
             f'  MODULE_TYPE                    = {module_type}',
             '  VERSION_STRING                 = 1.0',
             '  ENTRY_POINT                    = EfiEntry',
             '',
             '[Binaries.AARCH64]']
    if have_depex:
        lines.append(f'  DXE_DEPEX|{name}.depex|*')
    lines.append(f'  PE32|{efi_name}|*')
    if have_depex:
        lines += ['', '[Depex]', '  TRUE']
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('xbl', type=Path)
    parser.add_argument('--layout', type=Path, required=True, help='a reference Binaries/<phone> directory')
    parser.add_argument('-o', '--output', type=Path, required=True)
    options = parser.parse_args()

    xbl = options.xbl.read_bytes()
    volume = FirmwareVolume(uefi_volume(xbl))
    if not volume.valid_header or not volume.process():
        raise SystemExit('extract-xbl: the UEFI volume does not parse')
    layout = reference_layout(options.layout)

    out = options.output
    out.mkdir(parents=True, exist_ok=True)
    manifest = {'xbl_sha256': hashlib.sha256(xbl).hexdigest(), 'modules': [], 'raw': [], 'left_out': []}
    seen = set()
    for firmware_file in files(volume):
        guid = (firmware_file.guid_label or '').lower()
        if not guid or guid in seen or guid == 'ffffffff-ffff-ffff-ffff-ffffffffffff':
            continue
        found = sections(firmware_file)
        name = found.get(UI, b'').decode('utf-16-le', 'replace').rstrip('\0')
        if RAW in found and PE32 not in found and TE not in found and name:
            seen.add(guid)
            if '/' in name or name in ('.', '..'):
                raise SystemExit(f'extract-xbl: unsafe resource name {name!r}')
            path = out / 'RawFiles' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(found[RAW])
            manifest['raw'].append({'name': name, 'guid': guid, 'sha256': hashlib.sha256(found[RAW]).hexdigest()})
            continue
        image = found.get(PE32) or found.get(TE)
        module_type = MODULE_TYPES.get(firmware_file.type)
        if image is None or module_type is None:
            continue
        seen.add(guid)
        where = layout.get(guid)
        if where is None:
            manifest['left_out'].append({'name': name, 'guid': guid})
            continue
        directory = out / where.parent
        directory.mkdir(parents=True, exist_ok=True)
        base = where.stem
        efi = f'{base}.efi'
        (directory / efi).write_bytes(image)
        if DXE_DEPEX in found:
            (directory / f'{base}.depex').write_bytes(found[DXE_DEPEX])
        (directory / where.name).write_text(inf_text(base, guid, module_type, DXE_DEPEX in found, efi))
        manifest['modules'].append({'inf': str(where), 'name': name, 'guid': guid,
                                    'sha256': hashlib.sha256(image).hexdigest()})

    (out / 'manifest.json').write_text(json.dumps(manifest, indent=1) + '\n')
    print(f'{len(manifest["modules"])} drivers, {len(manifest["raw"])} resources to {out}')
    for module in manifest['left_out']:
        print(f'  left out (not in the reference): {module["name"] or "?"} {module["guid"]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
