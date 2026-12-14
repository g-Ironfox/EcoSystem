from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
DIRECTIONS = ('down', 'left', 'right', 'up')
INK = '#493e51'
HAIR = '#365965'
CLOTH = '#63748d'
PAPER = '#f4eedf'


def back_pose(front):
    image = front.copy()
    draw = ImageDraw.Draw(image)
    # Replace the face and front clip with the back of the hair, below the bun.
    draw.rectangle((0, 7, 31, 21), fill=(0, 0, 0, 0))
    draw.polygon([(7,14),(9,10),(13,7),(20,7),(24,10),(25,15),
                  (24,20),(23,23),(20,24),(12,24),(9,22),(8,19)], fill=INK)
    draw.polygon([(8,14),(10,10),(14,8),(20,8),(23,10),(24,14),
                  (23,20),(22,22),(20,23),(12,23),(10,21),(9,18)], fill=HAIR)
    draw.rectangle((15, 7, 19, 7), fill='#b87655')
    draw.line([(10,13),(12,11),(15,10)], fill='#639095')
    draw.line([(11,20),(14,22),(20,22),(22,21)], fill='#2e4a58')
    # The clip is on her left temple, so it appears at screen left from behind.
    draw.polygon([(9,9),(7,7),(4,7),(6,9)], fill='#8eac73')
    for x, y in ((10,12), (6,13)):
        draw.line([(8,9),(x,y)], fill='#d39a56')
        draw.rectangle((x-1,y,x+1,y+2), fill='#953e50')
        draw.rectangle((x-1,y,x+1,y+1), fill='#dd5159')
        draw.point((x-1,y), fill='#ffc386')
    # Back of the scarf and jacket. Keep the cuffs and outer coat contour.
    draw.line([(12,24),(16,25),(20,24)], fill='#fff0ce', width=2)
    draw.rectangle((13,26,19,33), fill=CLOTH)
    draw.line([(12,27),(16,28),(20,27)], fill='#90a3b2')
    return image


def gaze(front, direction):
    image = front.copy()
    if direction in DIRECTIONS[:3]:
        draw = ImageDraw.Draw(image)
        for x in (12, 18):
            right = direction == 'right'
            start = x + int(right)
            draw.rectangle((x,16,x+2,17), fill='#fff0ce')
            draw.rectangle((start,16,start+1,17), fill='#956052')
            draw.point((x + {'left': 0, 'down': 1, 'right': 2}[direction], 16), fill=INK)
    return image


def stride(pose, frame):
    image = pose.copy()
    if frame in (1, 3):
        left, right = (10, 16) if frame == 1 else (17, 23)
        # Shorten the trouser leg at the cuff and lift the whole boot two pixels.
        boot = pose.crop((left, 43, right, 47))
        image.paste((0, 0, 0, 0), (left, 41, right, 47))
        image.paste(boot, (left, 41))
    return image


def main():
    with Image.open(ROOT / 'orchard.png') as source:
        front = source.convert('RGBA')
    poses = [gaze(front, direction) for direction in DIRECTIONS[:3]] + [back_pose(front)]
    rows = [[stride(pose, frame) for frame in range(4)] for pose in poses]
    sheet = Image.new('RGBA', (128, 192))
    for row, frames in enumerate(rows):
        for col, frame in enumerate(frames):
            sheet.paste(frame, (32*col, 48*row))
    sheet.save(ROOT / 'orchard-walk-sheet.png')

    board = Image.new('RGB', (660, 864), PAPER)
    labels = ImageDraw.Draw(board)
    for col in range(4):
        labels.text((135+144*col, 16), ('Idle', 'Step 1', 'Idle', 'Step 2')[col], fill=INK)
    for row, label in enumerate(('FRONT', 'LEFT', 'RIGHT', 'BACK')):
        labels.text((14, 115+205*row), label, fill=INK)
        for col, frame in enumerate(rows[row]):
            preview = frame.resize((128,192), Image.Resampling.NEAREST)
            board.paste(preview, (92+144*col, 36+205*row), preview)
    board.save(ROOT / 'orchard-walk-preview.png')

    animation = []
    for col in (0, 1, 0, 3):
        strip = Image.new('RGB', (148, 52), PAPER)
        for row, frames in enumerate(rows):
            frame = frames[col]
            strip.paste(frame, (4+36*row, 2), frame)
        animation.append(strip.resize((592, 208), Image.Resampling.NEAREST))
    animation[0].save(ROOT / 'orchard-walk.gif', save_all=True,
                      append_images=animation[1:], duration=160, loop=0)


if __name__ == '__main__':
    main()
