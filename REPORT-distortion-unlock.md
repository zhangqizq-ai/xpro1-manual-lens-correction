# X-Pro1 3.82 — Distortion Correction for Any Manual Lens: Static Analysis & Patch

Status: **analysis complete, patch built & verified** (static). No camera contact. Reference build:
official 3.82, sha256 `709e26f6dd77e922660010628fb20937b269be871b188b8810eb2cb4d5d33236`.

## 1. How the feature is gated (stock)

The three correction rows (DISTORTION CORRECTION / COLOR SHADING / PERIPHERAL ILLUMINATION) on the
MOUNT ADAPTOR → LENS 1..6 page (setting 0xa7) are greyed unless a runtime flag says "correction-capable
adapter present":

- **Flag**: `_DAT_009cf838` (RAM). One byte-ish flag in the lens-state cluster at 0x9cf8xx.
- **UI gate**: `FUN_00f113f4` (blob2 0xf113f4): `if (flag == 0) grey rows 1,2,3`.
- **Flag meaning** (from all readers):
  - `FUN_007893c4` (blob1): `flag==1 → FUN_0077e204(1)` → work-UI slot 0x9cb744 = correction-UI on.
  - `FUN_0078a498` (blob1, shot prep): `flag!=0 → load 4 correction profiles` (FUN_00788a08/9c8/988/920).
  - `FUN_00ee5b5c`/`FUN_00eebce8`/`FUN_00eec028` (blob2): `flag==1 → func_0x0077eb80(0)` = "lens present"
    state (adapter counts as lens-present for shooting-without-lens logic).
  - `FUN_00eee8d4`/`FUN_00ef4884` (blob2): predicates — `setting 0xf4==1 && lensflag==0 && flag==0 → false`
    (block). flag=1 → allowed.
  - `FUN_00f24ecc` case 0xa6 (blob2, settings dispatcher): on adapter-setting change, reload profiles when flag set.
- **Flag writer**: single `str` in the whole image — setter stub at blob1 0x77ed5c
  (`movw r3,#0xc040; movt r3,#0x9c; movw r2,#0x37f8; str r0,[r3,r2]`). No static `bl` callers, no absolute
  pointers → dispatched via runtime-built table (loader fixups). Not needed for the patch: readers are patched.
- **Adapter setting** (0xa6): values 0–3 = preset adapters (fixed focal lengths 21/24/28/35 mm via
  `FUN_00788a1c`), 4/5 = custom (user focal length from settings 0xb0/0xb1, entered via 0xa9–0xab digit rows).
  `0xa6==4` ⇒ focal length lives in 0xb0, else 0xb1 (cases 0xa9–0xab of `FUN_00f24ecc`).

## 2. Per-lens distortion storage (already per-lens, no patch needed)

Six 3-bit fields, stride 0x12a: 0x9caf1e/1f/2e/2f/30/32 (bits 7..5), selected lens 0x9caf20.
Setter `FUN_00793814`, getter `FUN_0078fb50`. Values map through the 0xb2 conversion table
(array at blob1 0x78ba10) into work slot 0x9cb748 via `FUN_0079de40`.

## 3. The patch — force flag reads to 1

Every read of 0x9cf838 in blob1+blob2 is `ldr r3, [base, off]` (base built via `movw #0xc040` + `movt #0x9c`,
off `0x37f8`). Patch each to `mov r3, #1` (0xE3A03001). Modules 0x41–0x44 scanned: zero flag accesses.

| # | blob | RAM addr | file off | function | role |
|---|------|----------|----------|----------|------|
| 1 | b1 | 0x007894b0 | 0x00154b0 | FUN_007893c4 | state refresh → work-UI |
| 2 | b1 | 0x0078a4f0 | 0x00164f0 | FUN_0078a498 | shot-prep profile load |
| 3 | b2 | 0x00ee5b70 | 0x00d6ef0 | FUN_00ee5b5c | lens-state |
| 4 | b2 | 0x00eebd14 | 0x00dd094 | FUN_00eebce8 | lens-state |
| 5 | b2 | 0x00eec184 | 0x00dd504 | FUN_00eec028 | lens-state |
| 6 | b2 | 0x00eee958 | 0x00dfcd8 | FUN_00eee8d4 | predicate |
| 7 | b2 | 0x00ef4a44 | 0x00e5dc4 | FUN_00ef4884 | predicate |
| 8 | b2 | 0x00f11444 | 0x01027c4 | FUN_00f113f4 | **MENU GATE (rows 1–3)** |
| 9 | b2 | 0x00f122b8 | 0x0103638 | FUN_00f12184 | shooting-menu rules |
| 10| b2 | 0x00f24734 | 0x0115ab4 | FUN_00f22e00 | case 0xa6 profile reload |

All 10 verified against the official 3.82 blobs (exact expected words 0xe7933002 / 0xe7953003), patched,
and re-verified post-patch (`mov r3, #1` + following `cmp` behaves as intended at every site).
Artifacts: `blob1.patched.bin`, `blob2.patched.bin`, poke manifest `flag_pokes.json`.

## 4. Application paths

- **SD dual boot (recommended, reversible)**: RAM pokes at boot — apply the 10 pokes from `flag_pokes.json`
  via the SD-boot chain (rjcalow `build_sdboot.py` / fsimslot live-POKE mechanism). Flash untouched;
  battery removal clears. This matches the "never flash custom firmware" ethos.
- **Recompressed DAT (flashable)**: patch the decompressed streams, re-LZSS with `lzenc.py`, repackage with
  `fpupdate.py:pack()`. Round-trip of lzenc against the original compressed streams is UNTESTED — prefer
  the SD path until proven.

## 5. Usage notes after patching

- Menu: MOUNT ADAPTOR SETTING → custom (4/5), enter focal length via the digit rows (0xa9–0xab → 0xb0/0xb1);
  LENS 1..6 rows now editable per lens; distortion value per lens (0xb2 options 0–6).
- With 0xa6=0 (no adapter selected) the correction profile focal length defaults to 21 mm (0x15) — set a
  custom adapter + real focal length for correct amounts on other focal lengths.
- Correction applies to JPEG/in-camera processing; RAF stays uncorrected (standard Fujifilm behaviour).
- Lens-presence side effect: flag=1 makes the camera treat the mount as "lens present" (0x77eb80(0)) —
  shooting-without-lens guards relax; this is intended for manual glass.

## 6. Open items (not blocking)

- Flag writer's runtime dispatch table not located (loader-built; image has no static refs).
- Work-slot (0x9cb748/4c/54) consumer not found in blob1/blob2/mod41–44 — likely module 0x41 rendering
  or runtime; patch doesn't depend on it.
- lzenc round-trip test for a fully flashed DAT variant.
