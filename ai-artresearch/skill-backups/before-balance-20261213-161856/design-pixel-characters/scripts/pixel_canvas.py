"""Native 32 × 48 pixel drawing primitives. Requires Pillow."""
from PIL import Image, ImageDraw


class Pixels:
    """Draw on a transparent canvas using inclusive, zero-based coordinates."""

    def __init__(self):
        self.image = Image.new('RGBA', (32, 48))
        self._draw = ImageDraw.Draw(self.image)

    def rect(self, box, color):
        self._draw.rectangle(box, fill=color)

    def poly(self, points, color):
        self._draw.polygon(points, fill=color)

    def line(self, points, color, width=1):
        self._draw.line(points, fill=color, width=width)

    def dot(self, x, y, color):
        self._draw.point((x, y), fill=color)
