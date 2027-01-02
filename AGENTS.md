# AGENTS.md (Sunlit Bitmap / sbm)

This repo contains the Sunlit Bitmap (SBM) reference tools: a tiny hand-writable bitmap text format and a compact binary `.sbm` format.

## Repo layout

- `src/sunlit_bitmap/` - Python package.
  - `sbm.py` - Core library + CLI (`sbm`). Parses/validates source, compiles to `.sbm`, views, prints info/web snippet.
  - `sbm2png.py` - Exporter CLI (`sbm2png`). Converts `.sbm` to PNG/GIF/strip; imports `sbm` cleanly as package or direct script.
  - `__init__.py` - Package exports/key helpers.
- `web/sbm.js` - Ultra-minimal browser runtime (no deps). Registers `<sunlit-bitmap>` and auto-upgrades `<img src="*.sbm">`.
- `icon/` - Official logo assets.
  - `icon.svg` - Vector logo (source of truth; isometric RGB/CMYK/Sunlit Gold design).
  - `icon.png` - Rendered logo PNG (512x512).
  - `icon.ico` - Multi-size Windows icon (16/32/48/64/128/256).
  - `icon.icns` - macOS icon bundle.
  - `icon.txt` / `icon.sbm` - Dogfooded 32x32 SBM source + compiled binary (v2 zlib).
- `install/` - Install scripts.
  - `install.sh` - macOS/Linux installer (finds `../src/sunlit_bitmap/` relative to `install/`).
  - `sbminstall.bat` - Windows installer (`%~dp0..\src\sunlit_bitmap\`).
- `README.md` - User-facing docs and examples.
- `pyproject.toml` - Packaging (`sunlit-bitmap`, src-layout, console scripts `sbm` / `sbm2png`).
- `LICENSE` - MIT.

Generated/obsolete wrapper files that should not exist in repo root: `sbm.bat`, `sbm2png.bat`.

## Source format (text)

- Header is required at top of file: `sbm<width>!` (e.g. `sbm8!`, or single-line `sbm1!r+g22`).
- Preferred default source filename is `image.txt`; fallback is `.txt`. Explicit paths are accepted.
- Optional directives (one per line, after header): `@title`, `@author`, `@fps`, `@pivot`, `@hitbox`, `@tags`, `@custom <hex>`, `@palette name=hex ...`.
- Sections: `@layer <name>`, `@frame <name>`, `@anim <name> <f1,f2,...> [fps]`.
- Tokens: preset letters (`r,g,l,w,x,o,y,p,i,t,h,u,v,s`), named colors (`red`, `green`, `blue`, etc.), hex (`RRGGBB` / `RRGGBBAA`), channel math (`r+g22`, `red+g22`), solid suffix (`redx`, `ff0000x`), RLE (`red*4`, `4*red`, `4r`), row repeat (`repeat 4: red*4`).
- `s` custom slot resolves to `@custom` if present, otherwise `hex.txt` in the source directory (legacy behavior).

## Binary formats

### v2 (current)

Layout (all little-endian where applicable):

1. Magic: `SBM\x02` (4 bytes)
2. Manifest length: `uint32` LE
3. Manifest: UTF-8 JSON (`width`, `height`, `fps`, `compression`, `meta`, `layers`, `frames`, `animations`)
4. Payload: compressed raw RGBA bytes for every frame x layer in manifest order

- Default compression: `zlib` (for browser `DecompressionStream('deflate')` compatibility in `web/sbm.js`).
- Optional compression: `lzma` (`sbm --make --lzma`).
- Payload layout: for each frame in `frames`, for each layer in `layers`, write `width*height*4` RGBA bytes.

### v1 (legacy, read-only support)

- File is `lzma`-compressed bytes.
- Decompressed payload begins with `sbm<width>!` followed by raw RGBA bytes.
- Python tools must auto-detect and read this format.

## Backwards-compatibility invariants (do not break)

- `sbm<width>!` header is required for text sources.
- Existing v1 single-line sources (`sbm4!r,g,r,g,...`) must compile and render the same.
- Existing `hex.txt` custom slot fallback must still work when `s` is used and no `@custom` is provided.
- Legacy v1 `.sbm` files (LZMA + `sbm<width>!` + RGBA) must be readable by `sbm2png.py` and `sbm --view/--info` code paths that load binaries.
- `sbm --make/--view/--check` with no filename must prefer `image.txt`, then fall back to `.txt`.
- `sbm2png.py` default behavior (`python sbm2png.py file.sbm` -> PNG) must keep working.
- `web/sbm.js` must remain dependency-free and support default v2 zlib `.sbm` files in browser.

## Test commands / smoke checks

Run from repo root:

```bash
python3 -m py_compile src/sunlit_bitmap/sbm.py src/sunlit_bitmap/sbm2png.py src/sunlit_bitmap/__init__.py
node --check web/sbm.js
bash -n install/install.sh

# Icon asset check
python3 src/sunlit_bitmap/sbm.py --info icon/icon.sbm

# Legacy single-line + hex math + custom slot fallback
mkdir -p /tmp/sbmtest && printf '88ccffff' > /tmp/sbmtest/hex.txt
printf 'sbm2!r+g22,s\nff0000ff,00ff00ff\n' > /tmp/sbmtest/.txt
python3 src/sunlit_bitmap/sbm.py --check /tmp/sbmtest/.txt
python3 src/sunlit_bitmap/sbm.py --make /tmp/sbmtest/.txt
python3 src/sunlit_bitmap/sbm2png.py /tmp/sbmtest/.sbm
python3 src/sunlit_bitmap/sbm.py --info /tmp/sbmtest/.sbm

# image.txt default resolution + named colors + RLE + repeat
cat > /tmp/sbmtest/image.txt <<'TXT'
sbm4!
@title Test
@fps 4
repeat 2: red*2 blue*2
repeat 2: green*4
TXT
(cd /tmp/sbmtest && python3 /path/to/repo/src/sunlit_bitmap/sbm.py --check && python3 /path/to/repo/src/sunlit_bitmap/sbm.py --make)

# layers / frames / anim / exports
cat > /tmp/sbmtest/anim.txt <<'TXT'
sbm2!
@fps 5
@frame a
red red
red red
@frame b
blue blue
blue blue
@anim ab a,b 5
TXT
python3 src/sunlit_bitmap/sbm.py --make /tmp/sbmtest/anim.txt
python3 src/sunlit_bitmap/sbm2png.py /tmp/sbmtest/anim.sbm --strip
python3 src/sunlit_bitmap/sbm2png.py /tmp/sbmtest/anim.sbm --gif
python3 src/sunlit_bitmap/sbm.py --web /tmp/sbmtest/anim.sbm

# legacy v1 binary read (created by old format) should still decode
python3 - <<'PY'
import lzma
raw=b'sbm1!'+bytes([255,0,0,255])
open('/tmp/sbmtest/v1.sbm','wb').write(lzma.compress(raw))
PY
python3 src/sunlit_bitmap/sbm2png.py /tmp/sbmtest/v1.sbm
```

When changing the format, parser, package layout, or icon assets, update README and this file to match.
