# Xiaomi POCO F4 (`munch`)

| | |
| --- | --- |
| Device | Xiaomi POCO F4 |
| SoC | Snapdragon 870 (sm8250, kona); `soc.dtsi` |
| State | The loader runs under this package's UEFI and answers over USB (2026-12-05). No Darwin build has run yet. |

Nothing in the procedure writes to the phone's storage. It is started with `fastboot boot` and runs
from RAM; a reboot brings Android back. It needs an unlocked bootloader.

## State

| What | Feature / boot argument | State |
| --- | --- | --- |
| UEFI (`uefi/`, Mu-Silicium) | `uefi { }` | Seen on the phone, 2026-12-05: starts `loader.efi` from the payload |
| Loader: display | `loader { }` | Seen, 2026-12-05: 1080x2400 at `0x9c000000`, platform munch |
| Loader: USB link | — | Seen, 2026-12-05: `fastboot devices` lists `xnuloader`, `getvar version` answers 0.5 |
| Boot to the home screen | — | Not tried: no XNU build yet |
| Touch | `touch { }` (FT3658U) | Values written, not seen |
| Buttons | `buttons-pmic` / `buttons=1` | Values written, not seen |
| CPU frequency | `cpufreq { }` (OSM) | Values written, not seen |
| Brightness | `backlight { }` / `backlight=` | Values written, not seen |
| Temperature | `thermal { }` / `thermal=` | Values written, not seen |
| RTC | `rtc { }` | Values written, not seen |
| GPU (Adreno 650) | — | No driver yet: to be written for the A650 after Linux msm/a6xx |
| Sound, Wi-Fi, modem, battery | — | No driver yet |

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
