from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1] / 'webui/art'))
from characters import Pixels

INK = '#484455'
HAIR_EDGE = '#504863'
HAIR = '#756889'
HAIR_LIGHT = '#a194b0'
SKIN = '#f6d2ba'
SHADOW = '#dca791'
MINT = '#9cc7b4'
MINT_SHADOW = '#79a796'
WHITE = '#f6eedc'
NAVY = '#535b7e'
ROSE = '#c96978'
GOLD = '#f2bc6d'


def draw(*, long_hair=False):
    sprite = Pixels(48)
    poly, rect, line, dot = sprite.poly, sprite.rect, sprite.line, sprite.dot

    if long_hair:
        hair_edge, hair, shine = '#232330', '#343545', '#5a5b70'
        # The back layer falls in two straight panels and frames the uniform.
        poly([(7,13),(8,9),(10,6),(14,4),(19,4),(23,6),(25,9),(26,14),
              (26,29),(27,34),(24,37),(21,37),(19,32),(11,32),(9,36),
              (6,36),(5,34),(6,30)], hair_edge)
        poly([(8,16),(11,17),(10,31),(8,35),(6,35),(7,29)], hair)
        poly([(22,12),(24,11),(25,15),(25,29),(26,34),(24,36),
              (22,36),(23,32)], hair)
        line([(25,22),(25,31),(26,33)], '#46485d')
    else:
        # Short bob with one tucked side and one longer outer corner.
        poly([(8,10),(10,6),(14,4),(19,4),(23,6),(25,10),(25,19),
              (27,23),(22,23),(20,22),(11,23),(7,22),(8,18)], HAIR_EDGE)
        poly([(9,9),(12,6),(15,5),(19,5),(23,7),(24,11),(24,18),
              (25,22),(22,22),(20,20),(11,21),(9,22)], HAIR)

    # Aligned loafers, ankle socks and a continuous leg silhouette.
    for x in (11, 19):
        rect((x,38,x+2,44), SKIN)
        rect((x,42,x+2,44), WHITE)
        rect((x-1,44,x+3,46), INK)
        line([(x,45),(x+2,45)], '#8e706e')
    poly([(11,31),(21,31),(23,38),(22,40),(10,40),(9,39)], INK)
    poly([(12,32),(20,32),(22,38),(21,39),(10,39)], NAVY)
    line([(13,36),(12,38)], '#6b7496')
    line([(19,36),(20,38)], '#6b7496')

    # A single outer line encloses the cardigan and sleeves.
    poly([(12,22),(19,22),(22,23),(24,26),(25,31),(24,34),(21,34),
          (21,35),(10,35),(10,33),(7,33),(6,31),(7,26),(9,24)], INK)
    poly([(12,23),(19,23),(22,24),(23,26),(24,31),(23,33),(21,32),
          (20,34),(11,34),(11,31),(9,32),(7,31),(8,26),(10,25)], MINT)
    line([(11,34),(20,34)], MINT_SHADOW)
    poly([(13,23),(15,22),(18,22),(20,23),(18,31),(14,31)], WHITE)
    poly([(14,25),(16,26),(19,25),(18,27),(17,27),(16,30),(15,29),(15,27)], ROSE)
    rect((22,34,24,35), SKIN)

    # A pocket cassette recorder held at chest height. Two pixels mark the reels.
    rect((5,27,6,31), SKIN)
    poly([(5,25),(10,25),(11,26),(11,30),(5,30),(4,29),(4,26)], INK)
    rect((5,26,10,29), GOLD)
    line([(6,27),(9,27)], '#a67762')
    dot(6,27,WHITE)
    dot(9,27,WHITE)
    rect((5,29,6,30), SKIN)
    dot(10,25,ROSE)

    # Face and fringe. Eyes glance toward the recorder.
    poly([(10,11),(21,11),(23,13),(24,17),(21,21),(18,22),
          (13,22),(10,20),(9,16)], SHADOW)
    poly([(11,12),(21,12),(23,14),(23,17),(20,20),(18,21),
          (13,21),(11,19),(10,16)], SKIN)
    if long_hair:
        # Flat fringe, with only a few small breaks between the ends.
        poly([(8,10),(10,7),(14,5),(19,5),(23,7),(25,10),(25,16),
              (23,16),(22,14),(20,14),(20,13),(18,14),(16,14),
              (16,13),(14,14),(12,14),(11,13),(10,16),(8,19)], hair_edge)
        poly([(9,10),(11,7),(15,5),(19,5),(23,7),(24,10),(23,12),
              (20,12),(19,13),(17,13),(16,12),(14,13),(11,12),(9,15)], hair)
        line([(11,9),(13,8),(18,7),(21,8)], shine)
        line([(22,10),(23,11)], WHITE)
        # Two narrow locks sit in front of the shoulders.
        poly([(8,14),(10,14),(10,20),(11,23),(10,25),(8,25),(8,20)], hair_edge)
        line([(9,17),(9,22),(10,24)], hair)
        poly([(23,13),(25,14),(25,27),(24,31),(22,32),(22,29),(23,25)], hair_edge)
        line([(24,17),(24,25),(23,29)], hair)
    else:
        poly([(9,9),(12,6),(17,5),(21,6),(24,9),(24,13),(22,14),
              (20,11),(18,13),(16,12),(13,14),(12,12),(10,16),(8,17)], HAIR_EDGE)
        poly([(10,9),(13,7),(17,6),(21,7),(23,9),(23,12),(20,10),
              (18,11),(15,11),(12,13),(10,14),(9,15)], HAIR)
        line([(11,9),(14,7),(17,7)], HAIR_LIGHT)
        line([(21,10),(22,11)], WHITE)

    for x in (12,19):
        line([(x,15),(x+2,15)], HAIR_EDGE)
        rect((x,16,x+2,18), WHITE)
        rect((x,16,x+1,18), '#797b9c')
        dot(x,17,INK)
    dot(11,19,'#e6a196')
    dot(22,19,'#e6a196')
    line([(16,20),(17,20)], '#ac6b75')
    return sprite.image


if __name__ == '__main__':
    long_hair = '--long-hair' in sys.argv
    image = draw(long_hair=long_hair)
    assert image.mode == 'RGBA' and image.size == (32, 48)
    basename = 'yuxi-long-hair' if long_hair else 'yuxi'
    image.save(OUT / f'{basename}.png')
    board = Image.new('RGB', (352, 447), '#f0f2ea')
    paint = ImageDraw.Draw(board)
    title_font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 23)
    paint.text((176, 17), '\u5915\u681e', fill=INK, font=title_font, anchor='mt')
    large = image.resize((256, 384), Image.Resampling.NEAREST)
    board.paste(large, (48, 41), large)
    board.save(OUT / f'{basename}-preview.png')
