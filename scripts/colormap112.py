"""Minecraft 1.12's grass and foliage colormaps, as the few pixels the presets need."""
import os
import struct

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')

# Colours of Minecraft's 1.12 grass and foliage colormaps at the climates the preset needs: (kind, x, y) -> RGB.
# Set COLORMAPS_112 to a folder with colormap-{grass,foliage}-1.12.rgb (256x256 RGB) to add missing ones.
LOOKUP_FILE = os.path.join(DATA, 'colormap-lookups-1.12.tsv')
LOOKUP = {}
if os.path.exists(LOOKUP_FILE):
    with open(LOOKUP_FILE, encoding='utf-8') as lookup:
        LOOKUP = {(r[0], int(r[1])): int(r[2], 16) for r in (line.split('\t') for line in lookup)}


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def colormap(kind, temp, rain):
    """ColorizerGrass/ColorizerFoliage: temperature and rainfall clamped to 0..1, rainfall times temperature."""
    t = f32(min(max(temp, 0.0), 1.0))
    h = f32(min(max(rain, 0.0), 1.0)) * t
    return pixel(kind, int((1.0 - h) * 255.0) << 8 | int((1.0 - t) * 255.0))


def pixel(kind, k):
    if (kind, k) not in LOOKUP:
        folder = os.environ.get('COLORMAPS_112')
        if not folder:
            raise SystemExit(f'colormap {kind} pixel {k} is not in {LOOKUP_FILE}: set COLORMAPS_112')
        with open(os.path.join(folder, f'colormap-{kind}-1.12.rgb'), 'rb') as f:
            px = f.read()[k * 3:k * 3 + 3]
        LOOKUP[(kind, k)] = px[0] << 16 | px[1] << 8 | px[2]
        with open(LOOKUP_FILE, 'a', encoding='utf-8') as f:
            f.write(f'{kind}\t{k}\t{LOOKUP[(kind, k)]:06X}\n')
    return LOOKUP[(kind, k)]
