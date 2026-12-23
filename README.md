# X-Pro1 manual-lens distortion correction unlock

Unlocks **lens distortion correction for manual (non-CPU) lenses** on the Fujifilm
X-Pro1 (firmware 3.82). Stock firmware greys out `MOUNT ADAPTOR SETTING` and
`LENS DISTORTION CORRECTION` whenever the attached lens has no CPU contacts —
which is always, for manual XF glass. This patch removes that gate and lets you
assign per-focal-length distortion profiles to manual lenses; correction is
applied per shot (JPEG and the RAW-conversion path).

**Camera-verified 2026-12-23** on X-Pro1 / Ver3.82: menu rows un-greyed,
per-shot JPEG correction visible, distortion menu entries present.

## How it works (summary)

- The firmware gates those menu rows on a per-lens "adapter present" flag —
  a 3-bit slot keyed on focal length (21/24/28/35 mm), written only by the
  CPU-lens auto-detect path, so manual lenses never set it.
- The patch forces the gate's ten read sites to report "adapter present"
  (11 poked words total, including the EXIF version marker).
- Full reverse-engineering story: [`REPORT-distortion-unlock.md`](REPORT-distortion-unlock.md).
- Poked-word table: [`docs/flag_pokes.json`](docs/flag_pokes.json).

## Safety

- **SD dual-boot only.** Patches live in RAM, applied by the card loader at
  boot. Pull the battery (or normal-boot) and everything reverts. Flash is
  never touched.
- Community rule from the dual-boot tooling this builds on: *DO NOT FLASH
  CUSTOM FIRMWARE TO YOUR CAMERA WITHOUT DUAL BOOTING FIRST.*
- No Fujifilm firmware is redistributed. This repo contains analysis and a
  build script only — you assemble the card from files you own.

## Boot combo

1. FAT32 SD card (≤32 GB), `ffsys.bin` + `ffboot.bin` at the root.
2. Battery out/in → hold **Fn** + press the **rear command dial** → power on.
3. Green menu accent = card code ran. EXIF reads Ver3.89.

## Build your own card

Prerequisites (none shipped here):

- Official `FPUPDATE.DAT` for X-Pro1 3.82 (your own copy).
- An existing chain-boot SD card — its loader stub (`sd_loader_stub.bin`) is
  embedded in the built `ffboot.bin`.
- The `classic_chrome` engine from
  [rjcalow/fujifilm-x100t-repo](https://github.com/rjcalow/fujifilm-x100t-repo)
  (`re/` directory) — place its `engine` package at `$XPRO1_SRC/ccpkg/classic_chrome/`.
  Not vendored here: that repo carries no license file, so use it as a
  dependency, credit it, don't copy it.

Then:

```sh
export XPRO1_SRC=/path/to/working-dir   # contains FPUPDATE.DAT, chain_crumbs.bin,
                                        # sd_loader_stub.bin, ccpkg/
./venv/bin/python build/build_du_card.py FPUPDATE.DAT chain_crumbs.bin OUT
```

(venv needs: capstone, keystone-engine.) The builder self-verifies: poked-word
counts, stub CRC, card size limits, and prints sha256 of the outputs.

## Layout

```
README.md                      this file
REPORT-distortion-unlock.md     full RE report (gate, pokes, verification history)
docs/flag_pokes.json            the 11 poked words (blob/RAM/orig/new)
build/build_du_card.py          card builder (distortion unlock + EXIF marker)
```

## Credits

- RE chain engine and SD dual-boot methodology: rjcalow/fujifilm-x100t-repo
  (`classic_chrome` engine, `re/` tooling).
- Fujifilm X-Pro1 firmware analysis by zhangqizq-ai (this repo's author), Dec 2026.

## Legal

For education and interoperability research on hardware you own. No firmware
binaries are distributed. Use at your own risk — SD dual-booting is
reversible; flashing is not.