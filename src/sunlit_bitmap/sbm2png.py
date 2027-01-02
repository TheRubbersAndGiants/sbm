import os
import sys

from PIL import Image

# Allow running both as a package module and as a direct script.
try:
    from .sbm import load_sbm_binary, composite_frame, doc_to_flat_rgba
except Exception:
    _HERE = os.path.dirname(os.path.abspath(__file__))
    if _HERE not in sys.path:
        sys.path.insert(0, _HERE)
    from sbm import load_sbm_binary, composite_frame, doc_to_flat_rgba


def _frame_to_image(doc, frame_name, layer_name=None):
    w = doc['width']
    h = doc['height']
    if layer_name:
        raw = doc_to_flat_rgba(doc, frame_name, layer_name)
    else:
        # composited
        pixels = composite_frame(doc, frame_name)
        raw = bytearray(w * h * 4)
        for i, hx in enumerate(pixels):
            o = i * 4
            raw[o] = int(hx[0:2], 16)
            raw[o + 1] = int(hx[2:4], 16)
            raw[o + 2] = int(hx[4:6], 16)
            raw[o + 3] = int(hx[6:8], 16)
        raw = bytes(raw)
    img = Image.frombytes('RGBA', (w, h), raw)
    return img


def _save_png(img, path):
    try:
        img.save(path, 'PNG')
    except Exception as e:
        print(f"Error: Failed to write PNG file '{path}': {e}")
        sys.exit(1)


def convert_sbm_to_png(filepath, frame=None, layer=None, strip=False, gif=False):
    if not os.path.exists(filepath):
        print(f"Error: File '{filepath}' not found.")
        sys.exit(1)

    ext = os.path.splitext(filepath)[1].lower()
    if ext != '.sbm':
        print("Error: Input file must be a compressed .sbm file.")
        sys.exit(1)

    doc = load_sbm_binary(filepath)
    frames = doc['frames']
    layers = doc['layers']

    if frame and frame not in frames:
        print(f"Error: Frame '{frame}' not found. Available frames: {frames}")
        sys.exit(1)
    if layer and layer not in layers:
        print(f"Error: Layer '{layer}' not found. Available layers: {layers}")
        sys.exit(1)

    base = os.path.splitext(filepath)[0]

    if gif:
        # Export animation as GIF
        target_frames = frames
        # If a specific animation name matches, we could support it, but CLI only gives --frame/--strip/--gif.
        # If --frame is given with --gif, treat as single-frame gif (or just export that frame) - but better use all frames.
        # We'll use all frames in order unless --frame is specified, in which case just that frame.
        if frame:
            target_frames = [frame]
        imgs = []
        for fr in target_frames:
            im = _frame_to_image(doc, fr, layer)
            # GIF needs palette mode; preserve transparency via disposal
            imgs.append(im.convert('RGBA'))
        if not imgs:
            print("Error: No frames to export.")
            sys.exit(1)
        fps = doc.get('fps') or 4
        try:
            fps = float(fps)
        except Exception:
            fps = 4
        if fps <= 0:
            fps = 4
        duration = int(round(1000 / fps))
        out_path = base + '.gif'
        try:
            # Convert to paletted with transparency
            gif_frames = []
            for im in imgs:
                alpha = im.split()[-1]
                p = im.convert('RGB').convert('P', palette=Image.ADAPTIVE, colors=255)
                # set transparent pixels
                mask = Image.eval(alpha, lambda a: 255 if a <= 0 else 0)
                p.paste(255, mask)
                p.info['transparency'] = 255
                gif_frames.append(p)
            gif_frames[0].save(
                out_path,
                save_all=True,
                append_images=gif_frames[1:],
                duration=duration,
                loop=0,
                disposal=2,
                transparency=255,
                optimize=False,
            )
        except Exception as e:
            print(f"Error: Failed to write GIF file '{out_path}': {e}")
            sys.exit(1)
        print(f"[SUCCESS] Successfully converted {os.path.basename(filepath)} to {os.path.basename(out_path)}")
        return

    if strip:
        # horizontal strip of all frames
        target_frames = frames if not frame else [frame]
        imgs = [_frame_to_image(doc, fr, layer) for fr in target_frames]
        w = doc['width']
        h = doc['height']
        strip_img = Image.new('RGBA', (w * len(imgs), h), (0, 0, 0, 0))
        for i, im in enumerate(imgs):
            strip_img.paste(im, (i * w, 0))
        out_path = base + '.strip.png' if len(frames) > 1 else base + '.png'
        _save_png(strip_img, out_path)
        print(f"[SUCCESS] Successfully converted {os.path.basename(filepath)} to {os.path.basename(out_path)}")
        return

    # Default: single frame
    target_frame = frame or frames[0]
    img = _frame_to_image(doc, target_frame, layer)
    suffix = ''
    if frame and len(frames) > 1:
        suffix = f'.{frame}'
    if layer and len(layers) > 1:
        suffix += f'.{layer}'
    out_path = base + suffix + '.png'
    _save_png(img, out_path)
    print(f"[SUCCESS] Successfully converted {os.path.basename(filepath)} to {os.path.basename(out_path)}")


def _usage():
    print("Usage:")
    print("  sbm2png <file.sbm> [--frame <name>] [--layer <name>] [--strip] [--gif]")
    print("  Options:")
    print("    --frame <name>   Export a specific frame")
    print("    --layer <name>   Export a specific layer (default: composited)")
    print("    --strip          Export all frames as a horizontal strip PNG")
    print("    --gif            Export frames as an animated GIF")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ('-h', '--help', 'help'):
        _usage()
        if not argv:
            sys.exit(1)
        return

    positional = []
    frame = None
    layer = None
    strip = False
    gif = False

    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--frame':
            i += 1
            if i >= len(argv):
                print("Error: --frame requires a value.")
                sys.exit(1)
            frame = argv[i]
        elif a == '--layer':
            i += 1
            if i >= len(argv):
                print("Error: --layer requires a value.")
                sys.exit(1)
            layer = argv[i]
        elif a == '--strip':
            strip = True
        elif a == '--gif':
            gif = True
        elif a.startswith('--'):
            print(f"Unknown option: {a}")
            sys.exit(1)
        else:
            positional.append(a)
        i += 1

    if not positional:
        print("Error: Missing input .sbm file.")
        _usage()
        sys.exit(1)

    convert_sbm_to_png(positional[0], frame=frame, layer=layer, strip=strip, gif=gif)


if __name__ == '__main__':
    main()
