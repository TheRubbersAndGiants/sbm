<div align="center">
  <img src="./icon/icon.svg" width="112" alt="Sunlit Bitmap Logo" />
  <h1>Sunlit Bitmap (SBM)</h1>
  <p><strong>A tiny, hand-writable bitmap format &mdash; text you can type, pixels you can ship.</strong></p>
  <p>
    <img alt="v2.0.0" src="https://img.shields.io/badge/version-2.0.0-f59e0b?style=flat-square" />
    <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white" />
    <img alt="Zero-Dep Web Runtime" src="https://img.shields.io/badge/web_runtime-zero--dep-10b981?style=flat-square" />
    <img alt="MIT License" src="https://img.shields.io/badge/license-MIT-7d6b6b?style=flat-square" />
  </p>
</div>

---

SBM (Sunlit Bitmap) is a tiny, hand-writable bitmap format.

- **Source format (`.txt`)**: human-editable text (with a required `sbm<width>!` header).
- **Binary format (`.sbm`)**: a single compact file for runtime use.
  - **v2 (current):** `SBM\x02` + uint32 LE manifest length + UTF-8 JSON manifest + compressed raw RGBA payload (`zlib` by default, optional `lzma`).
  - **v1 (legacy, still supported):** `lzma`-compressed bytes containing `sbm<width>!` followed by raw RGBA.

Backwards compatibility is preserved for existing v1 `.txt`/`hex.txt` sources and legacy `sbm[width]!` `.sbm` binaries.

> **Icon assets:** this repo includes the official logo in [`icon/`](./icon/) as [`icon.svg`](./icon/icon.svg), [`icon.png`](./icon/icon.png), [`icon.ico`](./icon/icon.ico), [`icon.icns`](./icon/icon.icns), and a dogfooded SBM source/binary ([`icon.txt`](./icon/icon.txt) -> [`icon.sbm`](./icon/icon.sbm)). Preview it with `sbm --view icon/icon.txt`.

## Install

### pip (recommended)
```bash
pip install .
# or, from the repo:
pip install -e .
```

This installs the `sbm` and `sbm2png` commands (see `pyproject.toml`).

### macOS / Linux
```bash
./install/install.sh
```
Installs into `~/.local/bin` (wrappers) and `~/.local/lib/sunlit-bitmap`.

### Windows
Run `install\sbminstall.bat` (from the repo) or double-click it. It copies the scripts to `%LOCALAPPDATA%\sbm-tools` and adds them to your user PATH.

## Quick start

Create an `image.txt` (preferred) or `.txt` file:

```txt
sbm4!
@title Red/Green Checker
@fps 2
r, g, r, g
r, g, r, g
r, g, r, g
r, g, r, g
```

Then:

```bash
sbm --make          # reads image.txt (or .txt) and writes image.sbm
sbm --check         # validates the source
sbm --view          # previews the source (or pass a .sbm)
sbm --info image.sbm
sbm --web image.sbm
```

You can also pass an explicit source path:

```bash
sbm --make sprite.txt
sbm --view sprite.txt
sbm --check sprite.txt
```

## Source format (`image.txt` / `.txt`)

The header is required and must appear at the top:

```txt
sbm<width>!
```

Examples:

- Single-line: `sbm1!r+g22`
- Multi-line with metadata and rows:

```txt
sbm8!
@title Hero
@author You
@fps 6
r r r r r r r r
... (rows of tokens)
```

### Tokens (pixels)

Tokens can be separated by commas or whitespace.

- **Preset letters:** `r g l w x o y p i t h u v s`
  - `r` red, `g` green, `l` black, `w` white, `x` transparent
  - `o` orange, `y` yellow, `p` purple, `i` indigo, `t` teal
  - `h` brown, `u` navy, `v` violet, `s` custom slot
- **Named colors:** `red green blue black white transparent orange yellow purple indigo teal brown navy violet lavender beige`
- **Hex colors:** `ff0000`, `ff0000ff` (RGBA)
- **Channel math:** `r+g22`, `red+g22`, `blue-r10` (adjust r/g/b channel; no channel means apply to all RGB)
- **Solid alpha suffix:** `redx`, `ff0000x` (forces alpha to `ff`)
- **RLE repeats:** `red*4`, `4*red`, `r*4`, `4r`
- **Row repeat:** `repeat 4: red*4` (repeats the expanded row tokens 4 times)

Legacy single-line files like `sbm4!r,g,r,g,r,g,r,g,r,g,r,g,r,g,r,g` remain valid.

### Metadata directives (`@`)

Optional directives go after the header (one per line):

```txt
@title Hero
@author Jane
@fps 8
@pivot 4,4
@hitbox 1,1,6,7
@tags player,hero
@custom 88ccffff          # replaces hex.txt for the 's' custom slot
@palette skin=ffcc99 hair=553300
```

Supported:
- `@title`, `@author` (strings)
- `@fps <number>` (animation playback rate)
- `@pivot <x,y>`
- `@hitbox <x,y,w,h>`
- `@tags <a,b,c>`
- `@custom <hex>` (used for the `s` token; falls back to `hex.txt` if `@custom` is not present)
- `@palette name=hex ...` (named colors you can use as tokens)

### Layers

Use `@layer <name>` to define named layers. Layers are alpha-composited bottom-to-top in the order they appear.

```txt
sbm4!
@layer base
blue blue blue blue
blue blue blue blue
blue blue blue blue
blue blue blue blue
@layer highlight
transparent transparent transparent transparent
transparent yellow yellow transparent
transparent yellow yellow transparent
transparent transparent transparent transparent
```

### Frames & animations

Use `@frame <name>` to define frames. Use `@anim <name> <frame1,frame2,...> [fps]` to define animations.

```txt
sbm2!
@fps 4
@frame idle1
red red
red red
@frame idle2
green green
green green
@anim idle idle1,idle2 4
```

In `sbm --view`, if multiple frames exist they animate automatically at `@fps` (or the animation fps), and the window title includes `@title` when present.

## CLI

### `sbm` (compiler/viewer)

```bash
sbm --make [file.txt] [--lzma]   # compile source -> .sbm (default: image.txt, fallback .txt)
sbm --view [file.txt|file.sbm]   # view a source or compiled SBM
sbm --check [file.txt]           # validate source
sbm --info <file.sbm>            # print manifest info
sbm --web <file.sbm>             # print an HTML embed snippet
```

- Default compression is `zlib` (browser-friendly).
- `--lzma` writes a v2 `.sbm` with LZMA-compressed payload (smaller, but not natively decodable by `sbm.js`).

### `sbm2png` (exporter)

```bash
sbm2png <file.sbm> [--frame <name>] [--layer <name>] [--strip] [--gif]
```

Options:
- `--frame <name>` export a specific frame
- `--layer <name>` export a specific layer (default: composited frame)
- `--strip` export all frames as a horizontal strip PNG
- `--gif` export frames as an animated GIF

## Web embedding (`web/sbm.js`)

`web/sbm.js` is an ultra-minimal, dependency-free runtime (single file). It supports v2 `.sbm` files using zlib/deflate payloads (the default).

Add the script from the CDN and use either a custom element or a plain `<img>`:

```html
<script src="https://cdn.ontrag.fyi/sbm.js"></script>

<!-- Custom element -->
<sunlit-bitmap src="sprite.sbm" scale="4" anim="idle"></sunlit-bitmap>

<!-- Plain <img> (auto-upgraded to a crisp pixelated <canvas>) -->
<img src="sprite.sbm" data-scale="4" data-anim="idle" alt="sprite">
```

The runtime:
- registers `<sunlit-bitmap>`
- auto-upgrades `<img src="*.sbm">` tags (including ones added later via `MutationObserver`)
- renders to crisp pixelated `<canvas>` (`imageSmoothingEnabled = false`)
- plays animations from `@anim` / `@fps`
- exposes `window.SunlitBitmap = { render, parse, upgrade }`

## Notes

- `s` custom slot resolution order: `@custom` in the source, then `hex.txt` in the same directory (legacy fallback).
- Legacy v1 `.sbm` files (LZMA + `sbm<width>!` payload) are auto-detected by the Python tools.
- For browser playback, prefer the default v2 `zlib` build.

## License
MIT
