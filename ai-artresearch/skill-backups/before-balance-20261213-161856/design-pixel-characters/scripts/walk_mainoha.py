"""Rebuild Mainoha from two poses or check an exported sheet against approved pixels."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
ROWS = ('down', 'left', 'right', 'up')


def pose(direction):
    side = 'up' if direction == 'up' else 'down'
    im = Image.open(ASSETS / f'mainoha-{side}.png').convert('RGBA')
    if direction in ('left', 'right'):
        draw = ImageDraw.Draw(im)
        for x in (12, 19):
            start = x + int(direction == 'right')
            draw.rectangle((x, 15, x+2, 17), '#fae9c9')
            draw.rectangle((start, 15, start+1, 17), '#8d7957')
            draw.point((x if direction == 'left' else x+2, 15), '#514151')
    return im


def build():
    sheet = Image.new('RGBA', (128, 192))
    for row, direction in enumerate(ROWS):
        base = pose(direction)
        for col in range(4):
            frame = base.copy()
            if col in (1, 3):
                x = 9 if col == 1 else 17
                frame.paste((0,0,0,0), (x,40,x+6,47))
                frame.paste(base.crop((x,42,x+6,47)), (x,40))
            sheet.paste(frame, (32*col,48*row))
    return sheet


def check(sheet):
    if sheet.mode != 'RGBA' or sheet.size != (128,192):
        raise SystemExit('Expected 128x192 RGBA')
    with Image.open(ASSETS / 'mainoha-sheet.png') as ref:
        for y in range(192):
            for x in range(128):
                if sheet.getpixel((x,y)) != ref.getpixel((x,y)):
                    raise SystemExit(f'{ROWS[y//48]} frame {x//32}: mismatch at ({x%32},{y%48})')
    print('16 frames match')


def export(out):
    sheet = build()
    check(sheet)
    out.mkdir(parents=True, exist_ok=True)
    sheet.save(out / 'sheet.png')
    frames = []
    for col in (0,1,0,3):
        board = Image.new('RGB',(128,48),'#f2eee1')
        for row in range(4):
            tile = sheet.crop((32*col,48*row,32*col+32,48*row+48))
            board.paste(tile,(32*row,0),tile)
        frames.append(board.resize((512,192),Image.Resampling.NEAREST))
    frames[0].save(out/'walk.gif',save_all=True,append_images=frames[1:],duration=160,loop=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check',type=Path)
    group.add_argument('--out',type=Path)
    args = parser.parse_args()
    if args.check:
        with Image.open(args.check) as image:
            check(image)
    else:
        export(args.out)
