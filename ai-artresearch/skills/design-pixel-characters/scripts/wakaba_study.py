"""Reproduce Wakaba's cheek edit and isolate one mouth pixel."""
import argparse
from pathlib import Path
from PIL import Image

ASSETS = Path(__file__).resolve().parents[1] / 'assets'


def read(name):
    with Image.open(ASSETS / f'wakaba-{name}.png') as source:
        assert source.size == (32, 48)
        return source.convert('RGBA')


def changes(a, b):
    return {(x, y) for y in range(48) for x in range(32)
            if a.getpixel((x, y)) != b.getpixel((x, y))}


def strip(images, box, scale):
    w, h = box[2] - box[0], box[3] - box[1]
    step = (w + 2) * scale
    board = Image.new('RGB', (len(images) * step, h * scale + 68), '#f4eedf')
    for i, image in enumerate(images):
        enlarged = image.crop(box).resize((w * scale, h * scale), Image.Resampling.NEAREST)
        board.paste(enlarged, (i * step + scale, 8), enlarged)
        board.paste(image, (i * step + (step - 32) // 2, h * scale + 14), image)
    return board


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    slim = read('swept')
    face = slim.copy()
    palette = {'I': slim.getpixel((7, 19)), 'A': slim.getpixel((11, 21)),
               'K': slim.getpixel((12, 21))}
    for y, start, row in [(21, 8, 'IAKK'), (22, 9, 'IAKK'), (23, 10, 'IAA')]:
        for x, key in enumerate(row, start):
            for column in (x, 32 - x):
                face.putpixel((column, y), palette[key])
    delta = changes(slim, face)
    assert len(delta) == 22 and not changes(face, read('cheeks'))
    face.save(out / 'restored.png')
    smile = face.copy()
    smile.putpixel((18, 20), face.getpixel((17, 21)))
    assert changes(face, smile) == {(18, 20)}
    smile.save(out / 'mouth.png')
    mask = Image.new('RGBA', face.size)
    for xy in delta:
        mask.putpixel(xy, (183, 55, 80, 255))
    strip([face, smile], (3, 9, 29, 27), 10).save(out / 'mouth-study.png')
    strip([read('tucked'), slim, face, mask], (3, 9, 29, 27), 6).save(out / 'cheek-study.png')
    strip([read('fine'), read('mid'), face, read('center')], (0, 2, 32, 40), 5).save(out / 'braid-study.png')
    print('Cheeks: 22 matching edits. Mouth: 1 edit at (18, 20).')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    main(parser.parse_args().out)
