from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from farm_residents import CREAM, SKIN, Pixels, face

INK = '#424457'
HAIR = '#435268'
COAT = '#688ea5'
COAT_SHADOW = '#4e728e'
MITTEN = '#e6b288'
CLAY = '#aa634f'
WRAP_BOX = (20, 31, 27, 33)


def draw(stages=None):
    p = Pixels(48)
    poly, rect, line = p.poly, p.rect, p.line

    def capture(label):
        if stages is not None:
            stages.append((label, p.image.copy()))

    for x in (11, 18):
        rect((x, 36, x+3, 43), '#67667e')
        rect((x-1, 42, x+4, 46), INK)
        rect((x, 43, x+3, 45), '#8e746b')
    capture('腿与鞋')
    # A mid-thigh winter coat, with a loose scarf trailing away from the pot.
    poly([(11,22),(20,22),(23,24),(24,28),(28,31),(26,35),(23,35),
          (24,39),(21,41),(10,41),(8,39),(9,34),(7,35),(5,32),(7,26)], INK)
    poly([(11,23),(20,23),(22,25),(23,29),(27,31),(25,34),(22,34),
          (23,39),(20,40),(10,40),(9,38),(10,32),(7,34),(6,32),(8,27)], COAT)
    poly([(10,35),(12,36),(20,36),(22,38),(22,39),(20,40),(10,40),(9,38)], COAT_SHADOW)
    line([(15,29),(15,37)], COAT_SHADOW)
    capture('外套')
    poly([(12,23),(16,24),(21,23),(21,26),(19,27),(15,27),(10,29),
          (8,33),(4,33),(5,30),(7,28),(10,26),(11,24)], '#a89d87')
    poly([(12,24),(16,25),(20,24),(20,26),(15,26),(10,28),(7,32),(5,32),
          (6,30),(9,28),(12,26)], CREAM)
    rect((7,33,9,35), MITTEN)
    capture('围巾与手')
    # Terracotta hot-water pot with a short neck and one cloth grip band.
    rect((21,25,24,27), INK)
    rect((20,25,25,25), '#ddaa72')
    poly([(21,27),(24,27),(27,29),(28,32),(27,35),(25,37),(20,37),
          (18,34),(18,31),(19,29)], INK)
    poly([(21,28),(24,28),(26,30),(27,32),(26,35),(24,36),(20,36),
          (19,34),(19,31)], CLAY)
    line([(20,30),(21,29),(23,29)], '#d58a61')
    rect((20,31,26,32), '#eecc92')
    poly([(25,32),(27,32),(27,34),(26,35),(24,35),(24,33)], MITTEN)
    capture('暖壶与握姿')
    # Earmuff band and a short, lopsided bob.
    poly([(8,11),(9,7),(12,4),(18,3),(22,4),(25,7),(26,12),(25,18),
          (23,22),(19,23),(11,23),(7,20),(7,14)], INK)
    poly([(9,11),(10,8),(13,5),(18,4),(22,5),(24,8),(25,13),(24,18),
          (21,22),(11,22),(8,19)], HAIR)
    face(p, INK, '#73888f', glance=1)
    capture('头与五官')
    poly([(8,12),(10,8),(14,6),(19,5),(23,7),(25,10),(24,15),(22,14),
          (20,10),(17,12),(13,11),(11,15),(9,17),(8,16)], HAIR)
    line([(8,12),(9,8),(12,5),(17,4),(21,5),(24,7),(25,11)], '#bf8a73')
    line([(11,9),(14,8),(17,7)], '#73879a')
    poly([(24,12),(26,12),(27,14),(27,18),(25,20),(23,19),(23,14)], INK)
    poly([(24,13),(26,14),(26,18),(25,19),(24,18)], '#d59478')
    line([(25,14),(25,17)], '#eabb97')
    capture('刘海与耳罩')
    return p.image


def revise(base):
    # Select the exposed cloth pixels within the grip area.
    old_band = (238, 204, 146, 255)
    new_band = (119, 159, 151, 255)
    edited = base.copy()
    left, top, right, bottom = WRAP_BOX
    allowed = {(x, y) for y in range(top, bottom) for x in range(left, right)
               if base.getpixel((x, y)) == old_band}
    for xy in allowed:
        edited.putpixel(xy, new_band)
    actual = {(x, y) for y in range(base.height) for x in range(base.width)
              if base.getpixel((x, y)) != edited.getpixel((x, y))}
    assert actual == allowed and len(actual) == 12
    assert base.getchannel('A').tobytes() == edited.getchannel('A').tobytes()
    return edited


def save_layer_preview():
    stages = []
    draw(stages)
    board = Image.new('RGB', (792, 288), '#f4efe3')
    labels = ImageDraw.Draw(board)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 15)
    for index, (label, sprite) in enumerate(stages):
        x = index * 132 + 66
        large = sprite.resize((128, 192), Image.Resampling.NEAREST)
        board.paste(large, (x - 64, 12), large)
        board.paste(sprite, (x - 16, 213), sprite)
        labels.text((x, 264), label, anchor='mt', font=font, fill=INK)
    board.save(OUT / 'trial-layers.png')


if __name__ == '__main__':
    if '--layers' in sys.argv:
        save_layer_preview()
        sys.exit(0)

    base_image = draw()
    assert base_image.mode == 'RGBA' and base_image.size == (32, 48)
    assert base_image.getbbox() == (4, 3, 29, 47)
    base_path = OUT / 'kiriha.png'
    base_image.save(base_path)
    with Image.open(base_path) as saved_base:
        edited_image = revise(saved_base)
    edited_image.save(OUT / 'kiriha-revised.png')

    paper = '#f4efe3'
    lineup = Image.new('RGB', (640, 330), paper)
    draw_board = ImageDraw.Draw(lineup)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 16)
    for x, label, sprite in ((20,'\u53c2\u7167 \u00b7 \u690e\u5948', Image.open(OUT.parent/'shiina.png')),
                             (174,'\u53c2\u7167 \u00b7 \u68a8\u7ec7', Image.open(OUT.parent/'riori.png')),
                             (328,'\u96fe\u7fbd \u00b7 \u521d\u7a3f', base_image),
                             (482,'\u96fe\u7fbd \u00b7 \u6362\u5e03\u5e26', edited_image)):
        large = sprite.resize((128, 192), Image.Resampling.NEAREST)
        lineup.paste(large, (x, 30), large)
        lineup.paste(sprite, (x+48, 237), sprite)
        draw_board.text((x+64, 296), label, anchor='mt', font=font, fill=INK)
    lineup.save(OUT / 'trial-preview.png')
