"""Paint authored coating variations into a Blender UV image without changing mesh data."""
import math
from numbers import Real


def _values(seq, size, label):
    vals = tuple(seq)
    if len(vals) != size or any(isinstance(v, bool) or not isinstance(v, Real) or
            not math.isfinite(v) or not 0 <= v <= 1 for v in vals):
        raise ValueError(f'{label} needs {size} finite values in [0, 1]')
    return vals


def paint_uv_polygons(image, marks):
    """Composite (UV outline, RGBA brush) marks, in order, over an image's RGB.

    The existing image alpha is retained. UV (0,0) is the bottom-left; outlines
    are filled by the even-odd rule with 2x2 pixel coverage. Provide color in
    Blender's pixel space (linear for color images, raw values for data maps).
    Use a unique UV island for an instance-specific mark. The caller owns
    packing/saving, material links and the choice of image and UV layout.
    """
    import numpy as np

    width, height = image.size
    if (image.source not in {'FILE', 'GENERATED'} or image.type not in {'IMAGE', 'UV_TEST'} or
            image.is_multiview or width < 1 or height < 1 or len(image.pixels) != 4*width*height):
        raise ValueError('expected a loaded single 2D RGBA pixel buffer')
    commands = []
    for outline, brush in marks:
        pts = tuple(_values(p, 2, 'UV') for p in outline)
        if len(set(pts)) < 3:
            raise ValueError('a UV outline needs three distinct points')
        commands.append((np.asarray(pts, dtype=np.float64) * (width, height),
                         _values(brush, 4, 'brush')))
    if not commands:
        return
    pixels = np.empty(4*width*height, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    rgb = pixels.reshape(height, width, 4)[:, :, :3]
    for pts, (r, g, b, alpha) in commands:
        if not alpha:
            continue
        x0, y0 = np.floor(pts.min(axis=0)).astype(int)
        x1, y1 = np.ceil(pts.max(axis=0)).astype(int)
        x = np.arange(x0, x1)[None, :]
        edges = [(ax, ay, bx, by) for (ax, ay), (bx, by) in zip(pts, np.roll(pts, 1, axis=0)) if ay != by]
        for row in range(y0, y1, 128):
            stop = min(row+128, y1)
            y = np.arange(row, stop)[:, None]
            coverage = np.zeros((stop-row, x1-x0), dtype=np.float32)
            for oy, ox in ((.25,.25), (.25,.75), (.75,.25), (.75,.75)):
                inside = np.zeros_like(coverage, dtype=bool)
                for ax, ay, bx, by in edges:
                    crosses = (ay > y+oy) != (by > y+oy)
                    inside ^= crosses & (x+ox < ax + (y+oy-ay)*(bx-ax)/(by-ay))
                coverage += inside
            factor = (coverage*(.25*alpha))[:, :, None]
            region = rgb[row:stop, x0:x1]
            region += factor * (np.asarray((r,g,b),dtype=np.float32) - region)
    image.pixels.foreach_set(pixels)
    image.update()
