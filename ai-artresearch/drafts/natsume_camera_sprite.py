from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1] / 'webui/art'))
from characters import Pixels

INK = '#49475d'
HAIR_EDGE = '#6c4d58'
HAIR = '#a8776c'
HAIR_LIGHT = '#d69b7d'
SKIN = '#f6cfb6'
SKIN_SHADE = '#d6a18f'
LILAC = '#b49ecb'
LILAC_SHADE = '#8d7ba7'
CREAM = '#f6eddc'
SKIRT = '#617195'
SKIRT_DARK = '#506083'
MINT = '#78bab1'


def draw():
    sprite = Pixels(48)
    poly, rect, line, dot = sprite.poly, sprite.rect, sprite.line, sprite.dot

    # Legs and low sneakers. Each shoe sits directly under its sock.
    rect((11,37,14,43), SKIN)
    rect((18,37,21,43), SKIN)
    line([(14,38),(14,41)], SKIN_SHADE)
    line([(18,38),(18,41)], SKIN_SHADE)
    rect((11,42,14,44), CREAM)
    rect((18,42,21,44), CREAM)
    poly([(11,43),(14,43),(15,45),(15,46),(9,46),(9,45)], INK)
    poly([(18,43),(21,43),(23,45),(23,46),(17,46),(17,45)], INK)
    line([(10,45),(14,45)], '#cc899b')
    line([(18,45),(22,45)], '#cc899b')

    # A small denim A-line, with one broad shaded fold.
    poly([(12,31),(20,31),(23,38),(21,39),(10,39),(9,38)], INK)
    poly([(12,32),(19,32),(22,38),(10,38)], SKIRT)
    poly([(18,34),(20,34),(21,38),(18,38)], SKIRT_DARK)

    # Open cardigan, cut with a low cuff on the raised arm.
    poly([(12,22),(20,22),(23,24),(25,29),(25,33),(23,35),(21,34),
          (20,33),(12,33),(10,32),(8,32),(6,30),(6,26),(8,25),(9,26)], INK)
    poly([(12,23),(20,23),(22,25),(24,29),(24,33),(23,34),(22,33),
          (21,31),(20,32),(12,32),(11,30),(9,31),(7,29),(7,27),(9,27)], LILAC)
    poly([(13,22),(18,22),(19,25),(18,31),(14,31),(13,26)], CREAM)
    rect((14,22,18,23), SKIN)
    line([(8,30),(9,31),(11,30)], LILAC_SHADE)
    line([(12,32),(14,32)], LILAC_SHADE)
    line([(18,32),(20,32)], LILAC_SHADE)
    rect((23,33,24,35), SKIN)
    dot(23,33,SKIN_SHADE)

    # Grip and pocket camera. The wrist loop is a single connected little shape.
    rect((6,24,8,27), SKIN)
    line([(4,25),(3,26),(3,27),(4,28),(5,28),(6,27)], INK)
    poly([(4,20),(5,19),(8,19),(9,20),(11,20),(11,25),(3,25),(3,20)], INK)
    rect((4,21,10,24), MINT)
    rect((6,21,8,24), INK)
    rect((7,22,8,23), '#839fba')
    dot(4,21,CREAM)
    dot(7,22,CREAM)
    rect((9,24,10,25), SKIN)

    # A turned-out bob, with the near temple clipped back.
    poly([(8,9),(11,6),(15,4),(20,4),(24,6),(26,10),(26,17),(27,20),
          (24,22),(21,21),(18,23),(12,23),(8,21),(6,20),(8,16),(7,12)], HAIR_EDGE)
    poly([(9,9),(12,7),(16,5),(20,5),(23,7),(25,10),(25,17),(26,20),
          (24,21),(22,20),(18,22),(12,22),(9,20),(8,20),(9,17),(8,12)], HAIR)
    poly([(10,13),(12,10),(21,10),(24,14),(24,17),(22,20),(18,22),
          (13,22),(10,20),(9,17)], SKIN_SHADE)
    poly([(11,13),(13,11),(20,11),(23,14),(23,17),(21,20),(18,21),
          (13,21),(11,19),(10,16)], SKIN)
    poly([(8,11),(10,8),(13,6),(18,5),(22,6),(25,9),(25,14),(24,16),
          (22,13),(21,10),(19,12),(16,13),(14,11),(13,13),(10,14),(9,17)], HAIR_EDGE)
    poly([(9,11),(11,8),(14,7),(18,6),(22,7),(24,9),(24,13),
          (22,11),(21,9),(19,11),(16,12),(14,10),(12,12),(10,13)], HAIR)
    line([(11,9),(14,8),(18,7)], HAIR_LIGHT)
    line([(22,10),(24,10)], '#f5cf84')
    for x in (12,19):
        line([(x,14),(x+2,14)], HAIR_EDGE)
        rect((x,15,x+2,17), CREAM)
        rect((x,15,x+1,17), '#8a777f')
        dot(x,16,INK)
    dot(11,18,'#e8a397')
    dot(22,18,'#e8a397')
    line([(14,19),(16,19),(17,18)], '#a36570')
    return sprite.image


if __name__ == '__main__':
    image = draw()
    assert image.size == (32, 48) and image.mode == 'RGBA'
    image.save(OUT / 'natsume-camera.png')
    preview = Image.new('RGB', (344, 464), '#f2eff5')
    paint = ImageDraw.Draw(preview)
    paint.text((172, 12), '\u590f\u82bd', anchor='mt', fill=INK,
               font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 20))
    large = image.resize((288, 432), Image.Resampling.NEAREST)
    preview.paste(large, (28, 27), large)
    preview.save(OUT / 'natsume-camera-preview.png')
