from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1] / 'webui/art'))
from characters import Pixels

INK = '#3f435b'
HAIR_EDGE = '#794954'
HAIR = '#b56a57'
HAIR_LIGHT = '#eeaa72'
SKIN = '#f6ceb0'
SKIN_SHADE = '#dba28b'
BLUE = '#578ec4'
BLUE_SHADE = '#416998'
WHITE = '#f5f0de'
CORAL = '#ef837b'
SHORTS = '#555d80'


def draw():
    sprite = Pixels(48)
    poly, rect, line, dot = sprite.poly, sprite.rect, sprite.line, sprite.dot

    # Ponytail sits behind the cheek and kicks outward on one side.
    poly([(19,6),(23,4),(27,5),(29,8),(28,13),(28,17),(30,20),
          (26,20),(23,18),(22,14),(23,10),(20,9)], HAIR_EDGE)
    poly([(22,6),(26,6),(28,8),(27,12),(27,17),(28,19),
          (25,18),(24,15),(25,9),(22,8)], HAIR)
    line([(25,6),(27,8),(26,11)], HAIR_LIGHT)
    line([(22,5),(24,6)], CORAL, 2)

    # Bare calves, ankle socks and balanced low sneakers.
    rect((11,38,13,42), SKIN)
    rect((19,38,21,42), SKIN)
    dot(13,41,SKIN_SHADE)
    dot(19,41,SKIN_SHADE)
    rect((11,42,13,43), WHITE)
    rect((19,42,21,43), WHITE)
    for left in (9,18):
        poly([(left+1,43),(left+4,43),(left+5,45),(left+5,46),
              (left,46),(left,44)], INK)
        rect((left+1,44,left+4,44), WHITE)
        rect((left+1,45,left+4,45), CORAL)
    poly([(10,32),(21,32),(23,38),(22,39),(18,39),(16,36),
          (14,39),(9,39),(9,37)], INK)
    poly([(11,33),(20,33),(22,37),(21,38),(19,38),(16,35),
          (13,38),(10,38)], SHORTS)
    dot(10,37,WHITE)
    dot(21,37,WHITE)

    # A single jacket contour wraps both sleeves, with no arm-to-body seam.
    poly([(11,22),(20,22),(23,24),(24,27),(25,31),(23,33),(21,32),
          (21,34),(10,34),(10,30),(8,31),(5,29),(5,25),(8,24)], INK)
    poly([(11,23),(20,23),(22,25),(23,28),(24,31),(22,32),(20,30),
          (20,33),(11,33),(11,28),(8,30),(6,28),(6,26),(9,25)], BLUE)
    line([(11,33),(20,33)], BLUE_SHADE)
    poly([(9,25),(11,24),(12,26),(8,29),(7,28)], WHITE)
    poly([(20,24),(22,25),(24,30),(22,31),(21,28)], WHITE)
    rect((14,22,18,23), SKIN)
    poly([(13,23),(16,24),(19,23),(18,26),(14,26)], WHITE)
    line([(16,26),(16,31)], BLUE_SHADE)
    dot(16,26,WHITE)
    poly([(23,31),(24,31),(24,34),(22,34),(22,33)], SKIN)

    # The raised hand and the stopwatch share a small silhouette, with a square face.
    rect((5,23,7,26), SKIN)
    rect((4,20,6,20), INK)
    poly([(4,21),(6,21),(7,22),(7,24),(6,25),(4,25),(3,24),(3,22)], INK)
    rect((4,22,6,24), CORAL)
    rect((5,22,6,23), WHITE)

    # Round head, lifted fringe, clear paired eyes, and a small open smile.
    poly([(9,8),(13,5),(19,5),(23,7),(25,11),(24,18),(21,22),
          (12,22),(8,19),(7,14),(8,10)], HAIR_EDGE)
    poly([(10,8),(14,6),(19,6),(22,8),(23,12),(22,19),(20,21),
          (12,21),(9,18),(8,13)], HAIR)
    poly([(11,11),(21,11),(23,14),(23,17),(21,20),(19,22),(13,22),
          (10,20),(9,16)], SKIN_SHADE)
    poly([(11,12),(21,12),(22,14),(22,17),(20,20),(18,21),
          (13,21),(11,19),(10,16)], SKIN)
    poly([(9,10),(12,7),(18,6),(22,8),(23,11),(22,13),(20,10),
          (17,12),(13,13),(11,15),(9,16),(8,13)], HAIR_EDGE)
    poly([(10,9),(13,7),(18,7),(21,8),(19,10),(16,11),(12,12),
          (9,14),(9,12)], HAIR)
    line([(11,10),(14,8),(18,8)], HAIR_LIGHT)
    for x in (12,19):
        line([(x,14),(x+2,14)], HAIR_EDGE)
        rect((x,15,x+2,17), WHITE)
        rect((x+1,15,x+2,17), '#658b95')
        line([(x+2,15),(x+2,16)], INK)
    dot(11,18,'#e59689')
    dot(22,18,'#e59689')
    line([(15,19),(17,19)], '#ad6263')
    dot(16,20,'#e59689')
    return sprite.image


if __name__ == '__main__':
    image = draw()
    assert image.size == (32, 48) and image.mode == 'RGBA'
    image.save(OUT / 'natsume.png')
    preview = Image.new('RGB', (344, 465), '#f0f3eb')
    ImageDraw.Draw(preview).text((172, 12), '\u590f\u82bd', anchor='mt', fill=INK,
                                 font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 20))
    large = image.resize((288, 432), Image.Resampling.NEAREST)
    preview.paste(large, (28, 27), large)
    preview.save(OUT / 'natsume-preview.png')
