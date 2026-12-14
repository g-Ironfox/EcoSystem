from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1] / 'webui/art'))
from characters import Pixels

CREAM = '#fae9c9'
SKIN = '#f5cbb0'
SKIN_SHADOW = '#daa48d'


def face(p, ink, eye, *, glance=0, smile=0):
    p.poly([(10,11),(21,11),(24,14),(23,19),(20,22),(13,22),(10,19),(9,15)], SKIN_SHADOW)
    p.poly([(11,12),(21,12),(23,14),(22,18),(19,21),(13,21),(11,19),(10,15)], SKIN)
    for x in (12, 19):
        p.rect((x,14,x+2,17), CREAM)
        p.rect((x+glance,15,x+1+glance,17), eye)
        p.dot(x+glance,15,ink)
        p.line([(x,14),(x+2,14)], ink)
    p.dot(11,18,'#e4a08f')
    p.dot(22,18,'#e4a08f')
    p.line([(15,19),(17,19)], '#a76264')
    if smile:
        p.dot(16,20,'#dc8e82')


def mainoha(*, wheat=False):
    p = Pixels(48)
    poly, r, line = p.poly, p.rect, p.line
    ink, hair, light = '#514151','#a55a52','#dd9469'
    gold, straw, sage = '#c69b55','#ebcb83','#7c9d77'
    # Two low braids behind the shoulders.
    poly([(8,12),(24,12),(24,23),(25,28),(22,30),(19,27),(12,26),(10,30),(7,28),(8,23)], ink)
    poly([(9,19),(12,22),(11,27),(9,28),(8,27)], hair)
    poly([(21,20),(23,23),(24,27),(22,28),(21,26)], hair)
    for x in (10,19):
        r((x,37,x+3,43), SKIN)
        r((x,41,x+3,43), CREAM)
        poly([(x,43),(x+3,43),(x+4,45),(x+4,46),(x-1,46),(x-1,44)], ink)
        r((x,44,x+3,45),'#976958')
    # Gathered work shorts and a short green tabard over rolled linen sleeves.
    poly([(10,32),(21,32),(22,37),(21,39),(17,39),(16,36),(14,39),(10,39),(9,37)], ink)
    poly([(11,34),(20,34),(21,37),(20,38),(18,38),(16,35),(13,38),(10,37)], '#666582')
    poly([(11,22),(20,22),(23,24),(25,30),(23,33),(20,32),(21,35),(10,35),(9,32),(6,31),(7,25)], ink)
    poly([(11,23),(20,23),(22,25),(24,30),(22,32),(20,30),(20,34),(11,34),(10,30),(7,30),(8,26)], CREAM)
    poly([(12,23),(15,25),(18,25),(20,23),(20,31),(21,34),(11,34),(12,29)], sage)
    line([(11,33),(19,33)], '#597958')
    r((7,31,9,33), SKIN)
    r((23,31,25,34), SKIN)
    if wheat:
        # A narrow wheat head with alternating grains on a single stem.
        line([(3,18),(4,27),(7,36)], '#795543')
        poly([(3,16),(4,20),(6,19),(6,22),(5,24),(6,24),(6,26),
              (5,28),(3,27),(2,24),(3,24),(1,21),(1,19),(3,21)], '#795543')
        poly([(3,17),(4,22),(5,20),(5,22),(4,24),(5,24),(5,26),
              (4,27),(3,25),(4,25),(2,21),(2,20),(4,23)], straw)
        line([(4,29),(7,36)], gold)
        r((5,31,7,32), SKIN)
    else:
        # A folded seed envelope showing one green seed through its parted flap.
        poly([(5,27),(9,26),(12,28),(12,32),(7,34),(5,32)], ink)
        poly([(6,28),(9,27),(11,28),(11,31),(7,33),(6,31)], straw)
        line([(6,28),(8,30),(11,28)], '#a57b50')
        p.dot(8,29,'#638556')
        r((6,31,7,32), SKIN)
    face(p,ink,'#8d7957',smile=1)
    poly([(9,10),(12,8),(20,8),(24,11),(24,15),(22,14),(20,11),(17,13),(15,11),(11,14),(9,16)],hair)
    p.dot(11,12,light)
    # Broad brim, square crown and a single sage hatband.
    poly([(9,9),(10,5),(13,3),(20,3),(23,5),(24,9),(28,10),(28,12),(24,13),(8,13),(4,12),(4,10)],ink)
    poly([(10,9),(11,5),(14,4),(20,4),(22,6),(23,9),(27,10),(27,11),(23,12),(8,12),(5,11),(5,10)],straw)
    r((10,8,23,9), '#6d8d6f')
    line([(8,11),(24,11)],gold)
    return p.image


def suzusui():
    p = Pixels(48)
    poly, r, line = p.poly, p.rect, p.line
    ink, white, shade = '#54495e','#e7dbce','#b5a6bc'
    teal, deep, coral = '#75aaa7','#4d777e','#d77e77'
    # One raised lamb ear and one folded out to the side.
    poly([(9,9),(5,5),(3,5),(4,9),(7,13),(10,13),(22,11),(25,7),(28,7),(28,10),(25,14),(22,14)],ink)
    poly([(5,6),(8,9),(8,11),(6,10)],white)
    poly([(24,10),(27,8),(26,11),(24,12)],white)
    p.dot(6,9,coral)
    p.dot(25,11,coral)
    for x in (10,19):
        r((x,37,x+3,45),'#a99cad')
        r((x-1,43,x+4,46),ink)
        r((x,44,x+3,45),'#7f6b74')
    poly([(11,30),(21,30),(22,39),(17,40),(16,37),(14,40),(10,39)],ink)
    poly([(12,32),(20,32),(21,38),(18,39),(16,36),(13,38),(11,38)],'#777092')
    # Capelet over a narrow tunic with a neck tie.
    poly([(10,22),(21,22),(23,25),(25,30),(22,33),(20,32),(20,36),(11,36),(11,32),(8,34),(6,31),(8,25)],ink)
    poly([(11,23),(20,23),(22,25),(24,30),(22,32),(20,30),(19,35),(12,35),(12,30),(8,33),(7,31),(9,26)],teal)
    poly([(9,29),(12,28),(16,29),(20,28),(23,29),(21,31),(17,31),(16,30),(12,31),(8,32)],deep)
    poly([(12,23),(16,24),(20,23),(18,26),(15,27),(13,25)],CREAM)
    r((15,25,17,26),coral)
    r((8,32,10,34),SKIN)
    r((22,31,24,33),SKIN)
    # A clapperless bell carried on a loop, with a visibly dark open mouth.
    line([(24,32),(25,29),(27,29),(27,33)],ink)
    poly([(25,32),(28,32),(29,36),(30,37),(29,39),(24,39),(23,37)],ink)
    poly([(26,33),(27,33),(28,36),(29,37),(24,37),(25,36)],'#e4b76a')
    line([(25,38),(28,38)],'#a57659')
    p.dot(26,34,CREAM)
    # Rounded, woolly hair silhouette and low fringe curls.
    poly([(7,12),(7,9),(10,7),(11,5),(15,4),(18,5),(20,4),(24,6),(26,9),(26,16),(24,20),(21,22),(11,22),(8,19)],ink)
    poly([(8,12),(8,10),(11,8),(12,6),(15,5),(18,6),(20,5),(23,7),(25,10),(25,15),(23,19),(21,21),(11,21),(9,18)],shade)
    face(p,ink,'#6a9699',glance=1)
    poly([(8,11),(11,9),(12,7),(15,6),(18,7),(21,6),(24,8),(25,11),(24,14),(22,15),(20,12),(17,14),(15,12),(13,14),(11,12),(9,16)],white)
    p.dot(14,8,CREAM)
    return p.image


def asaao():
    p = Pixels(48)
    poly, r, line = p.poly, p.rect, p.line
    ink, hair, highlight = '#364b61','#486881','#7391a6'
    blue, mid, yellow = '#7189ac','#536d94','#d9ad62'
    # Rolled trouser cuffs taper into squat waterproof boots.
    for x in (10,19):
        r((x,36,x+3,44),mid)
        r((x,40,x+3,41),'#9ea8b9')
        poly([(x,42),(x+3,42),(x+4,44),(x+4,46),(x-1,46),(x-1,44)],ink)
        r((x,43,x+3,45),'#63716c')
    poly([(10,29),(21,29),(22,37),(20,39),(17,39),(16,36),(14,39),(10,39),(9,37)],ink)
    poly([(11,31),(20,31),(21,37),(20,38),(18,38),(16,35),(13,38),(10,37)],blue)
    # Ochre undershirt and a bib, with the sides of the sleeves left open.
    poly([(11,22),(20,22),(23,24),(25,27),(25,32),(22,34),(20,32),(20,34),(11,34),(10,31),(8,33),(6,31),(7,25)],ink)
    poly([(11,23),(20,23),(22,25),(24,27),(24,31),(22,33),(19,30),(19,33),(11,33),(10,29),(8,32),(7,31),(8,26)],yellow)
    r((11,23,12,28),blue)
    r((18,23,19,28),blue)
    poly([(10,27),(20,27),(20,34),(11,34)],blue)
    line([(12,28),(18,28)],mid)
    r((13,30,17,32),'#97a8bc')
    r((7,31,9,33),SKIN)
    r((22,30,24,32),SKIN)
    # A handled irrigation pail cradles a little dew slime.
    line([(23,31),(24,28),(27,28),(29,32)],ink)
    poly([(23,32),(29,32),(29,38),(28,40),(24,40),(23,38)],ink)
    poly([(24,33),(28,33),(28,38),(27,39),(25,39),(24,37)],'#a66e59')
    line([(24,37),(28,37)],'#d69468')
    poly([(23,33),(24,31),(26,29),(28,31),(29,33),(28,34),(24,34)],'#558d92')
    poly([(24,32),(26,30),(28,32),(28,33),(24,33)],'#a8dbc5')
    p.dot(27,32,ink)
    # Short angular hair and a folded cloth tied behind the head.
    poly([(7,12),(8,8),(10,7),(10,5),(15,6),(17,3),(19,5),(22,5),(25,8),(26,13),(24,19),(21,22),(12,22),(8,19)],ink)
    poly([(8,12),(9,8),(12,7),(15,7),(17,5),(18,6),(22,6),(24,9),(25,13),(23,18),(21,21),(12,21),(9,18)],hair)
    face(p,ink,'#68859e',glance=1,smile=1)
    poly([(8,10),(11,7),(16,7),(18,5),(20,7),(23,7),(25,11),(24,15),(22,13),(20,10),(18,12),(16,10),(13,13),(11,12),(9,16)],hair)
    line([(11,9),(15,8),(17,7)],highlight)
    line([(8,12),(11,11),(14,11)],CREAM)
    poly([(8,12),(7,15),(5,14),(6,12)],CREAM)
    return p.image


if __name__ == '__main__':
    sprites = [
        ('mainoha', '\u9ea6\u4e43', '\u7559\u79cd\u89c1\u4e60\u751f', mainoha()),
        ('suzusui', '\u94c3\u7a57', '\u7f8a\u5708\u4ee3\u73ed', suzusui()),
        ('asaao', '\u6d45\u8475', '\u6c34\u6e20\u5b66\u5f92', asaao()),
    ]
    board = Image.new('RGB', (730, 376), '#f2eee1')
    paint = ImageDraw.Draw(board)
    heading = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 23)
    label = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 14)
    for x, (stem, name, role, sprite) in zip((121,365,609), sprites):
        assert sprite.mode == 'RGBA' and sprite.size == (32,48)
        assert sprite.getbbox()[3] == 47
        sprite.save(OUT / f'{stem}.png')
        large = sprite.resize((192,288), Image.Resampling.NEAREST)
        board.paste(large, (x-96,15), large)
        paint.text((x,317), name, font=heading, fill='#4c4553', anchor='mt')
        paint.text((x,350), role, font=label, fill='#615a58', anchor='mt')
    board.save(OUT / 'farm-residents-preview.png')
