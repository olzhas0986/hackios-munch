# The UEFI of munch

A Mu-Silicium platform package for the POCO F4, made to start the HakiOS loader:

- `munchPkg/`: the platform package (started from Mu-Silicium's `aliothPkg`). Its boot manager
  (`Library/BootManagerLib/HakiOS.c`) starts `loader.efi` from the XNUP payload at `0xF0000000`.
- `BootShim.S`: what ABL starts. It copies the payload that follows the FD to `0xF0000000`, then the FD to
  `0x9FC00000`.
- `extract-xbl.py`: takes the vendor's drivers out of the phone's xbl, for `Binaries/munch`.
- `munch.toml`: the device config for Mu-Silicium's `build_uefi.py`.

## Build

```sh
git clone https://github.com/Project-Silicium/Mu-Silicium.git && cd Mu-Silicium
git checkout 42fe563791e51bf5500c2e470ed294ca0c94b97c && git submodule update --init --recursive
python3 -m venv .venv && .venv/bin/pip install -r pip-requirements.txt uefi_firmware==1.16

# the package, its config, the phone's device tree
ln -s PATH/hackios-munch/uefi/munchPkg Platforms/Xiaomi/munchPkg
ln -s PATH/hackios-munch/uefi/munch.toml Resources/Configs/munch.toml
cp THE-PHONES-DTB Resources/DTBs/munch.dtb

# the vendor's drivers, from the phone's xbl (or the xbl.img in its ROM's payload.bin)
.venv/bin/python PATH/hackios-munch/uefi/extract-xbl.py xbl.img --layout Binaries/alioth -o Binaries/munch

PATH=$PWD/.venv/bin:$PATH python build_uefi.py -d munch -r RELEASE
```

The build needs Mu-Silicium's Linux packages (`setup_env.sh`), with `mono-devel` for its NuGet tools.
On WSL, mono takes over `.exe` files: start Windows programs as `/init ./fastboot.exe fastboot ...`.

## Into the kernel's checkout

`firmware/munch/uefi/` of the HakiOS checkout takes three files, which `arch/arm64/boot/mkboot.py` packs
with a payload:

```sh
cp Build/munchPkg/RELEASE_CLANGPDB/FV/SILICIUM_UEFI.fd   firmware/munch/uefi/
clang --target=aarch64-linux-gnu -c uefi/BootShim.S -DFD_BASE=0x9FC00000 -DFD_SIZE=0x300000 -o shim.o
llvm-objcopy -O binary shim.o firmware/munch/uefi/BootShim.bin
cp THE-PHONES-DTB firmware/munch/uefi/device-tree.dtb
```

Seen on the phone, 2026-12-05: xbl of crDroid 16 for munch (July 2026), the loader reaches
`usb: started` and answers `fastboot getvar version`.
