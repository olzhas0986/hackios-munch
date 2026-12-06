# Xiaomi POCO F4 (`munch`)

| | |
| --- | --- |
| Device | Xiaomi POCO F4 |
| SoC | Snapdragon 870 (sm8250, kona); `soc.dtsi` |
| State | iOS 27.2 runs to the home screen from the phone's own `darwin` partition, with touch, the keys and seven cores (2026-12-06); the GPU draws its first picture (2026-12-06). |

It is started with `fastboot boot` and runs from RAM; a reboot brings Android back. It needs an unlocked
bootloader. The system's volume is on a partition of its own, `darwin` (16 GB taken from Android's
`arch_root`), written from Android over adb with `darwin/tools/darwin-write.py`; nothing else on the phone's
storage is written.

## State

| What | Feature / boot argument | State |
| --- | --- | --- |
| UEFI (`uefi/`, Mu-Silicium) | `uefi { }` | Seen on the phone, 2026-12-05: starts `loader.efi` from the payload |
| Loader: display | `loader { }` | Seen, 2026-12-05: 1080x2400 at `0x9c000000`, platform munch |
| Loader: USB link | — | Seen, 2026-12-05: `fastboot devices` lists `xnuloader`, `getvar version` answers 0.5 |
| Boot to the home screen | `root_apfs=ufs_darwin` | Seen, 2026-12-06: iOS 27.2 from `darwin` to SpringBoard, `bootcpu=7 cpus=7` (core 0 is the loader's) |
| Storage | `ufs=2`, `ufs_write=1` | Seen, 2026-12-06: the kernel's own UFS driver reads `darwin` and writes it, read back the same |
| Touch | `touch-ft3658u` / `touchscreen=1` | Used in iOS, 2026-12-06: ten contacts |
| Buttons | `buttons-pmic` / `buttons=1` | Used in iOS, 2026-12-06 |
| CPU frequency | `cpufreq { }` (OSM) | Values written, not seen |
| Brightness | `backlight { }` / `backlight=1` | Seen, 2026-12-06: DCS through the DSI controller, in iOS |
| Temperature | `thermal { }` / `thermal=` | Seen, 2026-12-06: read only, not holding the cores back |
| RTC | `rtc { }` | Values written, not seen |
| GPU (Adreno 650) | `gpu-a660`, `gpu { }` / `adreno=22` | Seen, 2026-12-06: all 22 steps, a picture drawn by the GPU on the panel; not yet used by iOS |
| Battery | `battery-uefi` / `battery=1` | Not working: the UEFI's charger drivers report nothing (0 %) |
| Sound, Wi-Fi, modem | — | No driver yet |

`tools/boards.py status munch` on the main branch lists every feature with what it still needs.

## Where the values come from

- `board.dts`, `soc.dtsi`: the phone's live device tree (Android's, read from the phone) and Linux's
  `sm8250.dtsi` / `sm8250-xiaomi-munch.dts`; each commit says which node a value is from.
- `uefi/munchPkg`: Mu-Silicium's `aliothPkg` (POCO F3, the same SoC) at Mu-Silicium `42fe563`, with the
  memory map and configuration of `uefiplat.cfg` from munch's own xbl and the no-map regions of its
  device tree. `uefi/README.md` says how to build it.

## What a boot needs besides this package

- The UEFI build, made from this package's `uefi/` and the vendor's drivers taken out of the phone's own
  xbl (`uefi/extract-xbl.py`). The drivers are the vendor's and are not published, so the build is not
  either: anyone with the phone or its ROM can make it with `uefi/README.md`.
- The device tree ABL is given with the image (`firmware/munch/uefi/device-tree.dtb`): the phone's own.
- For XNU: Apple's files (IPSW), never in this repository.

## Notes

- U-Boot was the first UEFI tried (the owner's U-Boot with hakios-uefi's patch). The loader ran under it,
  but Windows refused its USB device (code 10), so this package carries its own Mu-Silicium port instead.
- `munchPkg` leaves out FeatureEnablerDxe (an earlier Mu-Silicium attempt on munch stopped there) and the
  subsystem loaders (PILDxe, PILProxyDxe, SPSSDxe), and builds no ACPI tables.
- The vendor's drivers are used unpatched. Alioth patches some (TzDxe, UsbConfigDxe ...); if something
  hangs, those are the first to look at.
