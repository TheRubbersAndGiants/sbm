import os
import sys
import lzma
from PIL import Image


def convert_sbm_to_png(filepath):
    if not os.path.exists(filepath):
        print(f"Error: File '{filepath}' not found.")
        sys.exit(1)
        
    ext = os.path.splitext(filepath)[1].lower()
    if ext != '.sbm':
        print("Error: Input file must be a compressed .sbm file.")
        sys.exit(1)

    with open(filepath, 'rb') as f:
        compressed_data = f.read()
        
    try:
        raw_bytes = lzma.decompress(compressed_data)
    except Exception:
        print("Error: Failed to decompress file. File might be corrupted.")
        sys.exit(1)

    try:
        header_end = raw_bytes.index(b'!')
    except ValueError:
        print("Syntax Error: Invalid file structure. Missing header terminator '!'")
        sys.exit(1)
        
    header = raw_bytes[:header_end].decode('utf-8')
    pixel_bytes = raw_bytes[header_end + 1:]
    
    if header.startswith('sbm'):
        try:
            width = int(header[3:])
        except ValueError:
            print("Syntax Error: Invalid width value in sbm header.")
            sys.exit(1)
    else:
        print("Syntax Error: Unknown file header identifier.")
        sys.exit(1)

    bytes_per_pixel = 4
    if len(pixel_bytes) % bytes_per_pixel != 0:
        print("Error: Pixel byte stream length is mismatched for RGBA format.")
        sys.exit(1)
        
    total_pixels = len(pixel_bytes) // bytes_per_pixel
    if total_pixels % width != 0:
        print("Error: Decompressed pixel grid size does not match the header width.")
        sys.exit(1)
        
    height = total_pixels // width

    # Create an RGBA image using Pillow
    img = Image.new('RGBA', (width, height))
    pixels = []
    for idx in range(total_pixels):
        offset = idx * bytes_per_pixel
        r = pixel_bytes[offset]
        g = pixel_bytes[offset + 1]
        b = pixel_bytes[offset + 2]
        a = pixel_bytes[offset + 3]
        pixels.append((r, g, b, a))

    img.putdata(pixels)
    output_png_path = os.path.splitext(filepath)[0] + '.png'
    try:
        img.save(output_png_path, 'PNG')
    except Exception:
        print("Error: Failed to write PNG file. Ensure you have write permissions and sufficient disk space.")
        sys.exit(1)
        
    print(f"[SUCCESS] Successfully converted {os.path.basename(filepath)} to {os.path.basename(output_png_path)}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python sbm2png.py <filename.sbm>")
        sys.exit(1)
        
    convert_sbm_to_png(sys.argv[1])
