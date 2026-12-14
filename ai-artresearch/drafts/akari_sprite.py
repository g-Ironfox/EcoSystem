from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'webui/art'))
from characters import Pixels, INK, CREAM
from characters_48_wave3 import face

OUT = Path(__file__).resolve().parent
HAIR = '#566779'
HAIR_DARK = '#3a465d'
HAIR_LIGHT = '#7d929b'
OCHRE = '#c49a58'
OCHRE_SHADE = '#a77c4f'
PLUM = '#715e73'
PLUM_DARK = '#5c4e64'
SKIN = '#ecbea1'


def draw():
    sprite = Pixels(48)
    poly, rect, line, dot = sprite.poly, sprite.rect, sprite.line, sprite.dot
    # Straight, split work trousers and low waterproof boots.
    poly([(10,33),(21,33),(22,43),(17,43),(16,38),(15,43),(10,43)], INK)
    poly([(11,34),(20,34),(21,42),(18,42),(16,37),(15,37),(14,42),(11,42)], PLUM)
    line([(20,37),(20,42)], PLUM_DARK)
    for left in (9, 17):
        rect((left,43,left+5,46), INK)
        rect((left+1,43,left+4,45), '#82716c')
        line([(left+1,45),(left+4,45)], '#6f5b5a')
    # The silhouette is one continuous coat shape, with a lifted lantern arm.
    poly([(11,22),(20,22),(23,24),(24,26),(26,25),(28,27),(26,31),
          (22,31),(22,34),(19,36),(10,35),(9,32),(7,33),(6,31),(8,25)], INK)
    poly([(11,23),(20,23),(22,25),(23,28),(26,26),(27,27),(25,30),
          (21,30),(21,34),(19,35),(10,34),(10,30),(8,32),(7,31),(9,26)], OCHRE)
    poly([(10,31),(12,32),(20,32),(21,31),(21,34),(19,35),(10,34)], OCHRE_SHADE)
    poly([(11,23),(13,22),(16,24),(19,22),(21,23),(19,26),(15,26),(12,25)], PLUM_DARK)
    rect((15,25,16,25), CREAM)
    rect((7,32,9,34), SKIN)
    # The hand spans the top of the handle, above the lamp's square glass.
    line([(26,29),(26,31),(28,31),(28,28),(27,27),(26,28)], INK)
    rect((26,26,28,28), SKIN)
    rect((25,31,29,31), PLUM_DARK)
    rect((24,32,30,37), INK)
    rect((25,33,29,36), '#d6a35c')
    rect((26,33,28,36), '#f7d592')
    rect((27,34,27,35), '#fff0c6')
    rect((25,37,29,38), PLUM_DARK)
    # A compact bob with a long side-swept lock, clear of the eyes.
    poly([(8,9),(10,6),(14,4),(20,4),(23,6),(25,10),(25,17),(24,21),
          (21,23),(18,22),(11,23),(7,21),(7,13)], HAIR_DARK)
    poly([(9,9),(11,7),(15,5),(20,5),(23,7),(24,11),(24,17),(22,20),
          (20,21),(11,22),(8,20),(8,13)], HAIR)
    face(sprite, dict(skin=SKIN, eye='#958166', hair_shadow=HAIR_DARK), False, 0)
    poly([(8,10),(10,7),(14,5),(20,5),(23,7),(24,10),(24,15),(22,13),
          (20,10),(17,12),(14,13),(11,13),(10,16),(10,19),(8,20)], HAIR_DARK)
    poly([(9,10),(11,7),(15,5),(20,6),(22,7),(20,8),(17,10),(14,11),
          (11,11),(10,14),(9,15)], HAIR)
    line([(11,9),(13,7),(16,6),(19,6)], HAIR_LIGHT)
    return sprite.image


if __name__ == '__main__':
    image = draw()
    assert image.size == (32, 48) and image.mode == 'RGBA'
    image.save(OUT / 'akari.png')
    board = Image.new('RGB', (352, 472), '#f3ecdc')
    paint = ImageDraw.Draw(board)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 22)
    paint.text((176, 18), '\u706f\u91cc', font=font, fill='#514952', anchor='mt')
    enlarged = image.resize((288, 432), Image.Resampling.NEAREST)
    board.paste(enlarged, (32, 36), enlarged)
    board.save(OUT / 'akari-preview.png')
