import os
import sys
import json
import struct
import zlib
import lzma

MAGIC = b"SBM\x02"

PRESETS = {
    'r': 'ff0000ff', 'g': '00ff00ff', 'l': '000000ff', 'w': 'ffffffff',
    'x': '00000000', 'o': 'ffa500ff', 'y': 'ffff00ff', 'p': '800080ff',
    'i': '4b0082ff', 't': '00ffffff', 'h': 'a52a2aff', 'u': '000080ff',
    'v': 'ee82eeff',
}

NAMED_COLORS = {
    'red': 'ff0000ff',
    'green': '00ff00ff',
    'blue': '0000ffff',
    'black': '000000ff',
    'white': 'ffffffff',
    'transparent': '00000000',
    'orange': 'ffa500ff',
    'yellow': 'ffff00ff',
    'purple': '800080ff',
    'indigo': '4b0082ff',
    'teal': '00ffffff',
    'brown': 'a52a2aff',
    'navy': '000080ff',
    'violet': 'ee82eeff',
    'lavender': 'e6e6faff',
    'beige': 'f5f5dcff',
}

DEFAULT_FPS = 4


def clamp(value):
    return max(0, min(255, value))


def apply_math(hex_str, operator, channel, amount):
    r = int(hex_str[0:2], 16)
    g = int(hex_str[2:4], 16)
    b = int(hex_str[4:6], 16)
    a = hex_str[6:8]

    def op(v):
        return clamp(v + amount) if operator == '+' else clamp(v - amount)

    if channel == 'r':
        r = op(r)
    elif channel == 'g':
        g = op(g)
    elif channel == 'b':
        b = op(b)
    else:
        r, g, b = op(r), op(g), op(b)

    return f"{r:02x}{g:02x}{b:02x}{a}"


def normalize_hex(value, allow_short=False):
    v = value.strip().lower()
    if v.startswith('#'):
        v = v[1:]
    if len(v) == 6 and all(c in '0123456789abcdef' for c in v):
        return v + 'ff'
    if len(v) == 8 and all(c in '0123456789abcdef' for c in v):
        return v
    if allow_short and len(v) == 3 and all(c in '0123456789abcdef' for c in v):
        return ''.join(c * 2 for c in v) + 'ff'
    return None


def is_hex_color(token):
    v = token.lower()
    if v.startswith('#'):
        v = v[1:]
    return len(v) in (6, 8) and all(c in '0123456789abcdef' for c in v)


def resolve_base_color(raw_base, palette, custom_hex_val, index, token):
    key = raw_base.lower()
    if key in PRESETS:
        return PRESETS[key]
    if key in NAMED_COLORS:
        return NAMED_COLORS[key]
    if key in palette:
        return palette[key]
    if key == 's':
        if custom_hex_val:
            return custom_hex_val
        return "000000ff"
    hx = normalize_hex(raw_base)
    if hx:
        return hx
    print(f"Syntax Error at pixel {index + 1}: Invalid token '{token}'.")
    sys.exit(1)


def resolve_token(token, index, custom_hex_val=None, palette=None):
    if palette is None:
        palette = {}
    base = token.strip()
    if not base:
        print(f"Syntax Error at pixel {index + 1}: Empty token.")
        sys.exit(1)

    force_solid = False

    # preserve legacy special-case for 6-char hex + x (e.g. ff0000x)
    if base.lower().endswith('x') and len(base) == 7 and is_hex_color(base[:-1]):
        # legacy behavior: treat as 6-char hex with ff alpha
        base = base[:-1] + "ff"
    elif base.lower().endswith('x') and len(base) > 1 and not base.lower().startswith('s') and '+' not in base and '-' not in base:
        # could be named color or preset with solid suffix (redx, rx)
        # only strip if the part before x resolves as a color name/preset/palette/hex
        candidate = base[:-1]
        if (candidate.lower() in PRESETS or candidate.lower() in NAMED_COLORS or candidate.lower() in palette or is_hex_color(candidate)):
            base = candidate
            force_solid = True
        # else leave it alone (might be a weird hex-like thing) and let resolver fail naturally

    operator = None
    channel = None
    amount = 0

    # split math on + or - (only first occurrence)
    math_part = None
    raw_base = base
    if '+' in base:
        operator = '+'
        parts = base.split('+', 1)
        raw_base = parts[0]
        math_part = parts[1]
    elif '-' in base[1:]:  # allow leading '-'? not needed; but avoid breaking
        # find first '-' not at position 0
        pos = base.find('-', 1)
        if pos != -1:
            operator = '-'
            raw_base = base[:pos]
            math_part = base[pos + 1:]
    elif base.startswith('-'):
        # unlikely, but keep safe
        raw_base = base

    if math_part is not None:
        if math_part == '':
            print(f"Syntax Error at pixel {index + 1}: Invalid math in token '{token}'.")
            sys.exit(1)
        if math_part[0].lower() in ['r', 'g', 'b'] and len(math_part) > 1:
            channel = math_part[0].lower()
            amt_str = math_part[1:]
        else:
            channel = None
            amt_str = math_part
        try:
            amount = int(amt_str, 10)
        except ValueError:
            print(f"Syntax Error at pixel {index + 1}: Invalid math amount in token '{token}'.")
            sys.exit(1)

    hex_val = resolve_base_color(raw_base, palette, custom_hex_val, index, token)

    if operator:
        hex_val = apply_math(hex_val, operator, channel, amount)

    if force_solid:
        hex_val = hex_val[:6] + "ff"

    return hex_val.lower()


def _split_math_suffix(token):
    # returns (base_part, math_suffix_including_op_or_empty)
    if '+' in token:
        i = token.index('+')
        return token[:i], token[i:]
    # minus but not at start
    for i in range(1, len(token)):
        if token[i] == '-':
            return token[:i], token[i:]
    return token, ''


def expand_rle_token(token):
    """Expand a single token that may contain RLE syntax. Returns list of tokens."""
    t = token.strip()
    if not t:
        return []

    # star form: N*color or color*N
    if '*' in t:
        left, right = t.split('*', 1)
        left = left.strip()
        right = right.strip()
        if left.isdigit() and right:
            return [right] * int(left)
        if right.isdigit() and left:
            return [left] * int(right)
        # maybe malformed; fall through to normal
        return [t]

    # shorthand Ncolor (e.g. 4r, 12red) - only when not a hex color
    if not is_hex_color(t):
        m = None
        # digits followed by something that starts with a letter or '#'
        i = 0
        while i < len(t) and t[i].isdigit():
            i += 1
        if i > 0 and i < len(t):
            count_str = t[:i]
            rest = t[i:]
            # avoid interpreting things that look odd; rest must look like a color token start
            # (letter, #) not another digit
            if rest[0].isalpha() or rest[0] == '#':
                # but avoid "0ff000"? no, is_hex_color would have caught 6/8 hex.
                # Also avoid cases where rest is just 'x' or something meaningless? let resolver handle.
                try:
                    count = int(count_str, 10)
                    return [rest] * count
                except ValueError:
                    pass
    return [t]


def expand_tokens(tokens):
    out = []
    for tok in tokens:
        out.extend(expand_rle_token(tok))
    return out


def parse_palette_directive(rest, palette):
    # rest like: "skin=ffcc99 hair=553300"
    parts = rest.strip().split()
    for part in parts:
        if '=' not in part:
            continue
        name, value = part.split('=', 1)
        name = name.strip().lower()
        hx = normalize_hex(value.strip())
        if not name or not hx:
            print(f"Syntax Error: Invalid @palette entry '{part}'. Expected name=hex.")
            sys.exit(1)
        palette[name] = hx


def parse_anim_directive(rest):
    # format: <name> <f1,f2,...> [fps]
    parts = rest.strip().split()
    if len(parts) < 2:
        print("Syntax Error: @anim expects: @anim <name> <frame1,frame2,...> [fps]")
        sys.exit(1)
    name = parts[0].strip()
    frames = [f.strip() for f in parts[1].split(',') if f.strip()]
    fps = None
    if len(parts) >= 3:
        try:
            fps = float(parts[2])
        except ValueError:
            print(f"Syntax Error: Invalid fps '{parts[2]}' in @anim.")
            sys.exit(1)
    if not frames:
        print(f"Syntax Error: @anim '{name}' has no frames.")
        sys.exit(1)
    return name, {"frames": frames, **({"fps": fps} if fps is not None else {})}


def _new_doc(width, source_path=None):
    return {
        "width": width,
        "height": 0,
        "fps": None,
        "meta": {},
        "layers": [],
        "frames": [],
        "animations": {},
        "frame_layers": {},  # frame -> layer -> [pixels]
        "source_path": source_path,
    }


def _ensure_frame(doc, name):
    if name not in doc["frame_layers"]:
        doc["frame_layers"][name] = {}
        doc["frames"].append(name)
    return name


def _ensure_layer(doc, name):
    if name not in doc["layers"]:
        doc["layers"].append(name)
    return name


def _store_pixels(doc, frame, layer, pixels):
    _ensure_frame(doc, frame)
    _ensure_layer(doc, layer)
    doc["frame_layers"].setdefault(frame, {}).setdefault(layer, []).extend(pixels)


def _current_frame(doc, current):
    if current is None:
        return _ensure_frame(doc, "default")
    return current


def _current_layer(doc, current):
    if current is None:
        return _ensure_layer(doc, "base")
    return current



def parse_sbm_text(text, source_path=None):
    if text.startswith('\ufeff'):
        text = text.lstrip('\ufeff')

    import re
    m = re.search(r'sbm\s*(\d+)\s*!', text, re.IGNORECASE)
    if not m:
        if not text.strip().lower().startswith('sbm') or '!' not in text:
            print("Syntax Error: Missing or invalid header. Expected 'sbm[width]!'.")
            sys.exit(1)
        print("Syntax Error: Width must be a valid integer.")
        sys.exit(1)

    try:
        width = int(m.group(1))
    except ValueError:
        print("Syntax Error: Width must be a valid integer.")
        sys.exit(1)
    if width <= 0:
        print("Syntax Error: Width must be a positive integer.")
        sys.exit(1)

    body = text[m.end():]
    doc = _new_doc(width, source_path)
    palette = {}
    custom_hex_val = None

    body_has_nl = ('\n' in body) or ('\r' in body)
    body_has_at = '@' in body

    # Pre-scan for resolution-affecting directives (@palette, @custom) and custom slot usage.
    lines = body.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    uses_custom = _doc_uses_custom_slot_textually(body)
    for raw_line in lines:
        line = raw_line.strip()
        if not line.startswith('@'):
            continue
        m2 = re.match(r'^@([A-Za-z_][A-Za-z0-9_-]*)\s*(.*)$', line)
        if not m2:
            continue
        dname = m2.group(1).lower()
        rest = m2.group(2).strip()
        if dname == 'palette':
            parse_palette_directive(rest, palette)
        elif dname == 'custom':
            hx = normalize_hex(rest)
            if not hx:
                print(f"Syntax Error: Invalid @custom hex '{rest}'.")
                sys.exit(1)
            custom_hex_val = hx

    if uses_custom and custom_hex_val is None:
        custom_hex_val = _load_custom_hex(source_path, None)
        if custom_hex_val is None:
            print("Syntax Error: Custom slot 's' was used, but no @custom directive or 'hex.txt' was found.")
            sys.exit(1)

    # Single-line legacy fast path (no directives, no newlines)
    if not body_has_nl and not body_has_at:
        raw = body.strip().replace(' ', '')
        tokens = [t for t in raw.split(',') if t]
        tokens = expand_tokens(tokens)
        base_index = 0
        resolved = []
        for i, tok in enumerate(tokens):
            resolved.append(resolve_token(tok, base_index + i, custom_hex_val=custom_hex_val, palette=palette))
        _store_pixels(doc, _ensure_frame(doc, 'default'), _ensure_layer(doc, 'base'), resolved)
        _finalize_doc(doc)
        return doc

    # Line-based parsing
    cur_frame = None
    cur_layer = None

    def resolve_and_store(token_list, frame, layer):
        if not token_list:
            return
        frame = _current_frame(doc, frame)
        layer = _current_layer(doc, layer)
        resolved = []
        base_index = sum(len(v) for fr in doc["frame_layers"].values() for v in fr.values())
        for i, tok in enumerate(token_list):
            resolved.append(resolve_token(tok, base_index + i, custom_hex_val=custom_hex_val, palette=palette))
        _store_pixels(doc, frame, layer, resolved)

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith('//'):
            continue

        if line.startswith('@'):
            m2 = re.match(r'^@([A-Za-z_][A-Za-z0-9_-]*)\s*(.*)$', line)
            if not m2:
                print(f"Syntax Error: Invalid directive '{line}'.")
                sys.exit(1)
            dname = m2.group(1).lower()
            rest = m2.group(2).strip()

            if dname == 'title':
                doc['meta']['title'] = rest
            elif dname == 'author':
                doc['meta']['author'] = rest
            elif dname == 'fps':
                try:
                    doc['fps'] = float(rest)
                except ValueError:
                    print(f"Syntax Error: Invalid @fps value '{rest}'.")
                    sys.exit(1)
            elif dname == 'pivot':
                doc['meta']['pivot'] = _parse_point(rest, '@pivot', 2)
            elif dname == 'hitbox':
                doc['meta']['hitbox'] = _parse_point(rest, '@hitbox', 4)
            elif dname == 'tags':
                tags = [t.strip() for t in rest.split(',') if t.strip()]
                doc['meta']['tags'] = tags
            elif dname == 'custom':
                hx = normalize_hex(rest)
                if not hx:
                    print(f"Syntax Error: Invalid @custom hex '{rest}'.")
                    sys.exit(1)
                custom_hex_val = hx
                doc['meta']['custom'] = hx
            elif dname == 'palette':
                parse_palette_directive(rest, palette)
                doc.setdefault('meta', {}).setdefault('palette', {})
                for k, v in palette.items():
                    doc['meta']['palette'][k] = v
            elif dname == 'layer':
                name = rest.strip() or 'base'
                cur_layer = _ensure_layer(doc, name)
                if cur_frame is None:
                    cur_frame = _ensure_frame(doc, 'default')
                _ensure_frame(doc, cur_frame)
                doc['frame_layers'][cur_frame].setdefault(cur_layer, [])
            elif dname == 'frame':
                name = rest.strip() or 'default'
                cur_frame = _ensure_frame(doc, name)
                cur_layer = None
                doc['frame_layers'].setdefault(cur_frame, {})
            elif dname == 'anim':
                aname, adef = parse_anim_directive(rest)
                doc['animations'][aname] = adef
            else:
                doc.setdefault('meta', {}).setdefault('extra', {})[dname] = rest
            continue

        # repeat row syntax: repeat N: <tokens>
        rm = re.match(r'^repeat\s+(\d+)\s*:\s*(.*)$', line, re.IGNORECASE)
        if rm:
            count = int(rm.group(1))
            payload = rm.group(2).strip()
            row_tokens = _tokenize_pixel_line(payload)
            row_tokens = expand_tokens(row_tokens)
            if not row_tokens:
                continue
            for _ in range(count):
                resolve_and_store(list(row_tokens), cur_frame, cur_layer)
            continue

        # pixel row
        row_tokens = _tokenize_pixel_line(line)
        row_tokens = expand_tokens(row_tokens)
        if row_tokens:
            resolve_and_store(row_tokens, cur_frame, cur_layer)

    _finalize_doc(doc)
    return doc
def _parse_point(rest, name, expected):
    parts = [p.strip() for p in rest.split(',') if p.strip()]
    if len(parts) != expected:
        print(f"Syntax Error: {name} expects {expected} comma-separated values.")
        sys.exit(1)
    try:
        vals = [float(p) if '.' in p else int(p) for p in parts]
    except ValueError:
        print(f"Syntax Error: {name} has invalid numeric values.")
        sys.exit(1)
    return vals


def _tokenize_pixel_line(line):
    # split on commas and whitespace
    # but keep tokens like "red+g22" intact
    raw = line.replace(',', ' ').strip()
    if not raw:
        return []
    return [t for t in raw.split() if t]


def _token_uses_custom(token):
    t = token.strip().lower()
    if not t:
        return False
    # strip RLE prefix/suffix
    if '*' in t:
        left, right = t.split('*', 1)
        if left.strip().isdigit():
            t = right.strip()
        elif right.strip().isdigit():
            t = left.strip()
    else:
        # shorthand Ncolor
        i = 0
        while i < len(t) and t[i].isdigit():
            i += 1
        if i > 0 and i < len(t) and (t[i].isalpha() or t[i] == '#') and not is_hex_color(t):
            t = t[i:]
    # now check base
    base, _ = _split_math_suffix(t)
    base = base.strip().lower()
    if base.endswith('x') and len(base) > 1 and not base.startswith('s') and '+' not in base and '-' not in base:
        cand = base[:-1]
        if (cand in PRESETS or cand in NAMED_COLORS or is_hex_color(cand)):
            base = cand
    return base == 's'


def _doc_uses_custom_slot_textually(text):
    # conservative textual scan
    import re
    # look for token 's' or 's+...' or 's-...' or 's*...' or '4*s' or 's*4' as a token
    # This is a heuristic; false positives are harmless (we'll just try loading hex.txt).
    for tok in re.findall(r'[A-Za-z0-9_#\+\-\*\.]+', text):
        if _token_uses_custom(tok):
            return True
    return False


def _load_custom_hex(source_path, inline_custom):
    if inline_custom:
        return inline_custom
    if not source_path:
        return None
    dir_name = os.path.dirname(os.path.abspath(source_path))
    hex_file_path = os.path.join(dir_name, 'hex.txt')
    if not os.path.exists(hex_file_path):
        return None
    with open(hex_file_path, 'r') as hf:
        custom_hex_val = hf.read().strip()
    hx = normalize_hex(custom_hex_val)
    if not hx:
        print("Syntax Error: 'hex.txt' must contain a valid 8-character RGBA hex string.")
        sys.exit(1)
    return hx


def _finalize_doc(doc):
    # Ensure at least one frame/layer exists
    if not doc['frames']:
        _ensure_frame(doc, 'default')
    if not doc['layers']:
        _ensure_layer(doc, 'base')

    width = doc['width']

    # Fill missing frame/layer entries with empty, validate sizes
    for frame in doc['frames']:
        doc['frame_layers'].setdefault(frame, {})
        for layer in doc['layers']:
            doc['frame_layers'][frame].setdefault(layer, [])

    # Determine height from the maximum pixel count among all frame/layer pixel lists
    max_pixels = 0
    for frame in doc['frames']:
        for layer in doc['layers']:
            max_pixels = max(max_pixels, len(doc['frame_layers'][frame][layer]))

    if max_pixels == 0:
        print("Syntax Error: No pixel data found.")
        sys.exit(1)
    if max_pixels % width != 0:
        print(f"Syntax Error: Grid mismatch. Total pixel count ({max_pixels}) is not divisible by the defined width ({width}).")
        sys.exit(1)

    height = max_pixels // width
    doc['height'] = height
    expected = width * height

    # Pad missing layers/frames with transparent pixels
    transparent = '00000000'
    for frame in doc['frames']:
        for layer in doc['layers']:
            pixels = doc['frame_layers'][frame][layer]
            if len(pixels) == 0:
                doc['frame_layers'][frame][layer] = [transparent] * expected
            elif len(pixels) != expected:
                print(f"Syntax Error: Grid mismatch in frame '{frame}' layer '{layer}'. Pixel count ({len(pixels)}) does not match {expected} ({width}x{height}).")
                sys.exit(1)

    # normalize fps
    if doc.get('fps') is not None:
        try:
            fps = float(doc['fps'])
            if fps <= 0:
                raise ValueError()
            doc['fps'] = fps
        except Exception:
            print("Syntax Error: @fps must be a positive number.")
            sys.exit(1)

    # clean meta palette if empty
    if not doc.get('meta'):
        doc['meta'] = {}
    return doc


def resolve_source_path(filename):
    """Resolve a source text file path.
    - If filename is provided: accept explicit path, or name, or name.txt
    - If filename is None/empty: prefer image.txt then .txt
    """
    if filename:
        # explicit path as-is
        if os.path.isfile(filename):
            return filename
        # try adding .txt
        if not filename.lower().endswith('.txt'):
            cand = filename + '.txt'
            if os.path.isfile(cand):
                return cand
        # if they passed image.txt explicitly but missing, fall through to error
        print(f"Error: File '{filename}' not found.")
        sys.exit(1)

    # no filename: prefer image.txt then .txt
    if os.path.isfile('image.txt'):
        return 'image.txt'
    if os.path.isfile('.txt'):
        return '.txt'
    print("Error: No input file found. Looked for 'image.txt' and '.txt'.")
    sys.exit(1)


def parse_sbm_file(filename=None):
    """Backwards-compatible helper: returns (width, flat_pixels, filepath)."""
    filepath = resolve_source_path(filename)
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()
    doc = parse_sbm_text(text, source_path=filepath)
    # flatten default/first frame composited
    pixels = composite_frame(doc, doc['frames'][0])
    return doc['width'], pixels, filepath


def load_sbm_source(filename=None):
    filepath = resolve_source_path(filename)
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()
    doc = parse_sbm_text(text, source_path=filepath)
    return doc, filepath


def composite_frame(doc, frame_name):
    width = doc['width']
    height = doc['height']
    size = width * height
    out = [0, 0, 0, 0] * size  # flat RGBA ints
    # but easier to work per pixel; use list of tuples/strings
    # We'll composite as RGBA tuples
    result = [(0, 0, 0, 0)] * size
    frame = doc['frame_layers'].get(frame_name)
    if frame is None:
        # try first frame
        frame = doc['frame_layers'][doc['frames'][0]]
    for layer_name in doc['layers']:
        pixels = frame.get(layer_name)
        if not pixels:
            continue
        for i in range(size):
            hx = pixels[i]
            sr, sg, sb, sa = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), int(hx[6:8], 16)
            dr, dg, db, da = result[i]
            sa_f = sa / 255.0
            da_f = da / 255.0
            oa = sa_f + da_f * (1.0 - sa_f)
            if oa <= 0:
                result[i] = (0, 0, 0, 0)
                continue
            rr = int(round((sr * sa_f + dr * da_f * (1.0 - sa_f)) / oa))
            gg = int(round((sg * sa_f + dg * da_f * (1.0 - sa_f)) / oa))
            bb = int(round((sb * sa_f + db * da_f * (1.0 - sa_f)) / oa))
            aa = int(round(oa * 255))
            result[i] = (clamp(rr), clamp(gg), clamp(bb), clamp(aa))
    # return as hex strings for compat
    return [f"{r:02x}{g:02x}{b:02x}{a:02x}" for (r, g, b, a) in result]


def doc_to_flat_rgba(doc, frame_name, layer_name=None):
    """Return bytes of RGBA for a specific frame/layer (no compositing) or composited frame."""
    if layer_name is None:
        pixels = composite_frame(doc, frame_name)
    else:
        pixels = doc['frame_layers'][frame_name][layer_name]
    out = bytearray(len(pixels) * 4)
    for i, hx in enumerate(pixels):
        o = i * 4
        out[o] = int(hx[0:2], 16)
        out[o + 1] = int(hx[2:4], 16)
        out[o + 2] = int(hx[4:6], 16)
        out[o + 3] = int(hx[6:8], 16)
    return bytes(out)


def build_payload(doc):
    # Payload is concatenated raw RGBA for each frame in frames order, for each layer in layers order.
    # Each block is width*height*4 bytes.
    parts = []
    for frame in doc['frames']:
        for layer in doc['layers']:
            parts.append(doc_to_flat_rgba(doc, frame, layer))
    return b''.join(parts)


def encode_sbm(doc, compression='zlib'):
    payload = build_payload(doc)
    if compression == 'lzma':
        comp = lzma.compress(payload)
    else:
        compression = 'zlib'
        comp = zlib.compress(payload)

    manifest = {
        "width": doc['width'],
        "height": doc['height'],
        "fps": doc.get('fps') if doc.get('fps') is not None else None,
        "compression": compression,
        "meta": doc.get('meta', {}),
        "layers": doc['layers'],
        "frames": doc['frames'],
        "animations": doc.get('animations', {}),
    }
    # drop fps key only? no, prompt says manifest includes fps. keep it (can be null)
    man_bytes = json.dumps(manifest, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    return MAGIC + struct.pack('<I', len(man_bytes)) + man_bytes + comp


def decode_sbm_bytes(data, source_path=None):
    """Decode .sbm bytes (v2 or v1 legacy). Returns a doc."""
    if data.startswith(MAGIC):
        if len(data) < 8:
            print("Error: Invalid SBM v2 file (truncated header).")
            sys.exit(1)
        man_len = struct.unpack('<I', data[4:8])[0]
        man_start = 8
        man_end = man_start + man_len
        if man_end > len(data):
            print("Error: Invalid SBM v2 file (truncated manifest).")
            sys.exit(1)
        try:
            manifest = json.loads(data[man_start:man_end].decode('utf-8'))
        except Exception:
            print("Error: Invalid SBM v2 manifest JSON.")
            sys.exit(1)
        comp = data[man_end:]
        compression = manifest.get('compression', 'zlib')
        try:
            if compression == 'lzma':
                payload = lzma.decompress(comp)
            else:
                # zlib
                payload = zlib.decompress(comp)
        except Exception:
            print("Error: Failed to decompress SBM v2 payload.")
            sys.exit(1)
        return _doc_from_v2_manifest(manifest, payload, source_path)

    # Legacy v1: lzma-compressed raw bytes starting with "sbm<width>!"
    try:
        raw = lzma.decompress(data)
    except Exception:
        # maybe it's uncompressed legacy
        raw = data
    return _doc_from_v1_raw(raw, source_path)


def _doc_from_v2_manifest(manifest, payload, source_path=None):
    width = int(manifest['width'])
    height = int(manifest['height'])
    layers = list(manifest.get('layers') or ['base'])
    frames = list(manifest.get('frames') or ['default'])
    animations = manifest.get('animations') or {}
    meta = manifest.get('meta') or {}
    fps = manifest.get('fps', None)

    expected = width * height * 4 * len(frames) * len(layers)
    if len(payload) < expected:
        print("Error: SBM v2 payload is truncated or does not match manifest dimensions.")
        sys.exit(1)

    doc = _new_doc(width, source_path)
    doc['height'] = height
    doc['fps'] = fps
    doc['meta'] = meta
    doc['layers'] = layers
    doc['frames'] = frames
    doc['animations'] = animations
    doc['frame_layers'] = {f: {} for f in frames}

    off = 0
    size = width * height
    for frame in frames:
        for layer in layers:
            pixels = []
            for i in range(size):
                o = off + i * 4
                pixels.append(f"{payload[o]:02x}{payload[o+1]:02x}{payload[o+2]:02x}{payload[o+3]:02x}")
            doc['frame_layers'][frame][layer] = pixels
            off += size * 4
    return doc


def _doc_from_v1_raw(raw_bytes, source_path=None):
    try:
        header_end = raw_bytes.index(b'!')
    except ValueError:
        print("Syntax Error: Invalid file structure. Missing header terminator '!'.")
        sys.exit(1)
    header = raw_bytes[:header_end].decode('utf-8', errors='replace')
    pixel_bytes = raw_bytes[header_end + 1:]

    if not header.lower().startswith('sbm'):
        print("Syntax Error: Unknown file header identifier.")
        sys.exit(1)
    try:
        width = int(header[3:])
    except ValueError:
        print("Syntax Error: Invalid width value in sbm header.")
        sys.exit(1)
    if width <= 0:
        print("Syntax Error: Width must be a positive integer.")
        sys.exit(1)

    if len(pixel_bytes) % 4 != 0:
        print("Error: Pixel byte stream length is mismatched for RGBA format.")
        sys.exit(1)
    total_pixels = len(pixel_bytes) // 4
    if total_pixels % width != 0:
        print("Error: Decompressed pixel grid size does not match the header width.")
        sys.exit(1)
    height = total_pixels // width

    pixels = []
    for i in range(total_pixels):
        o = i * 4
        pixels.append(f"{pixel_bytes[o]:02x}{pixel_bytes[o+1]:02x}{pixel_bytes[o+2]:02x}{pixel_bytes[o+3]:02x}")

    doc = _new_doc(width, source_path)
    doc['height'] = height
    doc['layers'] = ['base']
    doc['frames'] = ['default']
    doc['frame_layers'] = {'default': {'base': pixels}}
    doc['meta'] = {}
    doc['animations'] = {}
    return doc


def load_sbm_binary(path):
    if not os.path.exists(path):
        print(f"Error: File '{path}' not found.")
        sys.exit(1)
    with open(path, 'rb') as f:
        data = f.read()
    return decode_sbm_bytes(data, source_path=path)


def make_sbm(filename=None, compression='zlib'):
    doc, filepath = load_sbm_source(filename)
    data = encode_sbm(doc, compression=compression)
    output_path = os.path.splitext(filepath)[0] + '.sbm'
    with open(output_path, 'wb') as out:
        out.write(data)
    print(f"[SUCCESS] Compiled down to compressed file: {os.path.basename(output_path)}")


def check_sbm(filename=None):
    doc, filepath = load_sbm_source(filename)
    # basic sanity already done; report
    print(f"[SUCCESS] {os.path.basename(filepath)} passed all validation checks!")
    print(f"  size: {doc['width']}x{doc['height']}  frames: {len(doc['frames'])}  layers: {len(doc['layers'])}  animations: {len(doc.get('animations', {}))}")


def info_sbm(path):
    doc = load_sbm_binary(path)
    print(f"SBM: {os.path.basename(path)}")
    print(f"  size: {doc['width']}x{doc['height']}")
    print(f"  fps: {doc.get('fps')}")
    print(f"  frames: {doc['frames']}")
    print(f"  layers: {doc['layers']}")
    print(f"  animations: {doc.get('animations', {})}")
    meta = doc.get('meta') or {}
    if meta:
        print(f"  meta: {json.dumps(meta, ensure_ascii=False)}")


def web_snippet(path):
    # Emit a ready-to-paste HTML snippet using cdn.ontrag.fyi/sbm.js
    name = os.path.basename(path)
    # prefer <sunlit-bitmap> for clarity; also works with <img>
    snippet = f'''<!-- Sunlit Bitmap (SBM) embed -->
<script src="https://cdn.ontrag.fyi/sbm.js"></script>
<sunlit-bitmap src="{name}" scale="4"></sunlit-bitmap>'''
    print(snippet)


def _composite_to_tk(doc, frame_name, scale, tk=None):
    if tk is None:
        import tkinter as tk
    # return list of row images? easier: draw rectangles; but for animation use PhotoImage
    pixels = composite_frame(doc, frame_name)
    w = doc['width']
    h = doc['height']
    # build a PPM-like image via PhotoImage (tk supports data in hex)
    # For speed/simplicity, use put with rows of colors.
    # PhotoImage expects colors like {#rrggbb ...} per row
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            hx = pixels[y * w + x]
            # composite over white for viewer background? legacy viewer did that
            r = int(hx[0:2], 16)
            g = int(hx[2:4], 16)
            b = int(hx[4:6], 16)
            a = int(hx[6:8], 16)
            if a < 255:
                af = a / 255.0
                r = int(round(r * af + 255 * (1 - af)))
                g = int(round(g * af + 255 * (1 - af)))
                b = int(round(b * af + 255 * (1 - af)))
            row.append(f"#{r:02x}{g:02x}{b:02x}")
        rows.append("{" + " ".join(row) + "}")
    data = " ".join(rows)
    img = tk.PhotoImage(width=w, height=h)
    img.put(data)
    if scale != 1:
        img = img.zoom(scale, scale)
    return img


def view_sbm(filename=None):
    # Accept either source (.txt) or compiled (.sbm)
    try:
        import tkinter as tk
    except Exception as e:
        print(f"Error: tkinter is not available in this Python environment: {e}")
        sys.exit(1)
    path = filename
    doc = None
    display_name = None
    if path and os.path.isfile(path) and path.lower().endswith('.sbm'):
        doc = load_sbm_binary(path)
        display_name = os.path.basename(path)
    else:
        # treat as source
        doc, filepath = load_sbm_source(path)
        display_name = os.path.basename(filepath)

    width = doc['width']
    height = doc['height']
    frames = doc['frames']
    title = (doc.get('meta') or {}).get('title')
    fps = doc.get('fps') or DEFAULT_FPS
    try:
        fps = float(fps)
    except Exception:
        fps = DEFAULT_FPS
    if fps <= 0:
        fps = DEFAULT_FPS

    scale = max(1, min(64, 512 // max(width, height) if max(width, height) > 0 else 20))
    # prefer legacy feel: 20px per pixel if reasonable
    scale = max(1, min(40, 20 if max(width, height) <= 64 else scale))

    window_width = width * scale
    window_height = height * scale

    root = tk.Tk()
    win_title = f"SBM Viewer - {display_name}"
    if title:
        win_title = f"{title} - {display_name}"
    root.title(win_title)
    root.resizable(False, False)

    canvas = tk.Canvas(root, width=window_width, height=window_height, bg="white", highlightthickness=0)
    canvas.pack()

    # Pre-render frames
    images = []
    for fr in frames:
        images.append(_composite_to_tk(doc, fr, scale, tk))

    if not images:
        print("Error: No frames to display.")
        sys.exit(1)

    img_item = canvas.create_image(0, 0, anchor='nw', image=images[0])
    state = {'i': 0}

    def tick():
        if len(images) <= 1:
            return
        state['i'] = (state['i'] + 1) % len(images)
        canvas.itemconfig(img_item, image=images[state['i']])
        root.after(int(1000 / fps), tick)

    if len(images) > 1:
        root.after(int(1000 / fps), tick)

    root.mainloop()


def _usage():
    print("Usage:")
    print("  sbm --make [file.txt] [--lzma]   Compile source to .sbm (default: image.txt, fallback .txt)")
    print("  sbm --view [file.txt|file.sbm]   View a source or compiled SBM")
    print("  sbm --check [file.txt]           Validate a source SBM text file")
    print("  sbm --info <file.sbm>            Show metadata for a compiled SBM")
    print("  sbm --web <file.sbm>             Print HTML snippet for embedding")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        _usage()
        sys.exit(1)

    command = argv[0]
    args = argv[1:]

    # parse flags
    compression = 'zlib'
    positional = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--lzma':
            compression = 'lzma'
        elif a == '--zlib':
            compression = 'zlib'
        elif a in ('-h', '--help'):
            _usage()
            return
        elif a.startswith('--'):
            # unknown flag; could be a filename in weird cases, but treat as error
            print(f"Unknown option: {a}")
            sys.exit(1)
        else:
            positional.append(a)
        i += 1

    target = positional[0] if positional else None

    if command == '--make':
        make_sbm(target, compression=compression)
    elif command == '--view':
        view_sbm(target)
    elif command == '--check':
        check_sbm(target)
    elif command == '--info':
        if not target:
            print("Error: --info requires a .sbm file path.")
            sys.exit(1)
        info_sbm(target)
    elif command == '--web':
        if not target:
            print("Error: --web requires a .sbm file path.")
            sys.exit(1)
        web_snippet(target)
    elif command in ('-h', '--help', 'help'):
        _usage()
    else:
        print(f"Unknown command: {command}")
        _usage()
        sys.exit(1)


if __name__ == '__main__':
    main()
