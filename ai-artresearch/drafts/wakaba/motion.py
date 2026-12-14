from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
SIZE = (32, 48)
CLEAR = (0, 0, 0, 0)
PAPER = '#f4eedf'
CREAM = '#fff3cd'
IRIS = '#527f71'
PUPIL = '#395964'
SKIN = '#facfb0'
INK = '#493c4c'
EYES = (11, 18)
BOOTS = (10, 17)


def load(name):
    with Image.open(ROOT / name) as source:
        return source.convert('RGBA')


def gaze(front, right):
    image = front.copy()
    draw = ImageDraw.Draw(image)
    for x in EYES:
        draw.rectangle((x, 17, x + 2, 19), CREAM)
        start = x + int(right)
        draw.rectangle((start, 17, start + 1, 19), IRIS)
        draw.point((start + int(right), 17), PUPIL)
        draw.point((x if right else x + 2, 19), SKIN)
    return image


def lift_boot(pose, x, height):
    image = pose.copy()
    boot = pose.crop((x, 40, x + 6, 47))
    image.paste(CLEAR, (x, 40, x + 6, 47))
    # The cuff at y=39 still covers the top of the lifted boot.
    visible = boot.crop((0, height, 6, 7))
    image.paste(visible, (x, 40))
    return image


def inspect_boot(front, dip, lift):
    image = lift_boot(front, BOOTS[1], 1) if lift else front.copy()
    head = front.crop((0, 0, 32, 25))
    draw = ImageDraw.Draw(head)
    for x in EYES:
        draw.rectangle((x, 17, x + 2, 19), SKIN)
        draw.line((x, 17, x + 2, 17), INK)
        draw.rectangle((x + 1, 18, x + 2, 19), IRIS)
        draw.point((x + 1, 19), PUPIL)
        draw.point((x, 18), CREAM)
    image.paste(CLEAR, (0, 0, 32, 25))
    image.alpha_composite(head, (0, dip))
    return image


def save_sheet(rows, filename):
    sheet = Image.new('RGBA', (32 * len(rows[0]), 48 * len(rows)))
    for row, frames in enumerate(rows):
        for col, frame in enumerate(frames):
            sheet.paste(frame, (32 * col, 48 * row))
    sheet.save(ROOT / filename)
    with Image.open(ROOT / filename) as saved:
        for row, frames in enumerate(rows):
            for col, frame in enumerate(frames):
                assert saved.crop((32 * col, 48 * row, 32 * (col + 1), 48 * (row + 1))).tobytes() == frame.tobytes()


def preview_row(frames, zoom):
    board = Image.new('RGB', (36 * len(frames) + 4, 52), PAPER)
    for index, frame in enumerate(frames):
        board.paste(frame, (4 + index * 36, 2), frame)
    return board.resize((board.width * zoom, board.height * zoom), Image.Resampling.NEAREST)


def save_animation(frames, durations, filename):
    frames[0].save(ROOT / filename, save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, disposal=2, optimize=False)
    with Image.open(ROOT / filename) as saved:
        assert saved.n_frames == len(frames)
        for index, frame in enumerate(frames):
            saved.seek(index)
            assert saved.info['duration'] == durations[index]
            assert saved.convert('RGB').tobytes() == frame.tobytes()


def main():
    front = load('wakaba-cheeks.png')
    back = load('wakaba-center.png')
    poses = [front, gaze(front, False), gaze(front, True), back]
    walk = [[pose, lift_boot(pose, BOOTS[0], 2), pose, lift_boot(pose, BOOTS[1], 2)] for pose in poses]
    eye_area = {(x + dx, y) for x in EYES for dx in range(3) for y in range(17, 20)}
    for row in walk:
        for index, frame in enumerate(row):
            assert frame.size == SIZE and frame.getbbox()[3] == 47
            assert frame.crop((0, 0, 32, 40)).tobytes() == row[0].crop((0, 0, 32, 40)).tobytes()
            for side, x in enumerate(BOOTS):
                assert frame.crop((x, 40, x + 6, 47)).getbbox()[3] == (5 if index == side * 2 + 1 else 7)
    for row in walk[1:3]:
        for straight, sideways in zip(walk[0], row):
            delta = {(x, y) for y in range(48) for x in range(32)
                     if straight.getpixel((x, y)) != sideways.getpixel((x, y))}
            assert delta and delta <= eye_area

    glance = inspect_boot(front, 0, False)
    lean = inspect_boot(front, 1, False)
    tilt_toe = inspect_boot(front, 2, True)
    idle = [front, glance, lean, tilt_toe, lean, glance]
    save_sheet(walk, 'wakaba-walk.png')
    save_sheet([idle], 'wakaba-idle.png')
    preview_row(poses, 5).save(ROOT / 'wakaba-directions.png')
    preview_row(idle[:4], 5).save(ROOT / 'wakaba-idle-poses.png')
    save_animation([preview_row(list(column), 5) for column in zip(*walk)], [160] * 4, 'wakaba-walk.gif')
    save_animation([preview_row([frame], 6) for frame in idle], [1500, 180, 130, 760, 160, 240], 'wakaba-idle.gif')


if __name__ == '__main__':
    main()
