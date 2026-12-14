"""Draw Nao at native size and export the clothing stages."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw


def draw():
    stages = []

    # Stockings and boots
    im = Image.new('RGBA', (32, 48))
    d = ImageDraw.Draw(im)
    r = d.rectangle
    g = d.polygon
    l = d.line
    t = d.point
    I = '#463947'
    H = '#985945'
    S = '#774348'
    K = '#facfb0'
    W = '#fff1d1'
    B = '#496780'
    D = '#354862'
    R = '#ce5049'
    A = '#973c42'
    Y = '#ffc76b'
    for x in [10, 17]:
        r((x + 1, 37, x + 4, 44), I)
        r((x + 1, 39, x + 4, 41), W)
        r((x, 44, x + 5, 46), I)
        r((x + 1, 42, x + 4, 45), '#905149')
        r((x + 1, 42, x + 4, 42), '#cf8556')
    stages.append(im.copy())

    # Culottes cover the legs
    for x in [10, 17]:
        r((x, 33, x + 5, 39), I)
        r((x + 1, 34, x + 4, 38), B)
        r((x + 1, 38, x + 4, 38), D)
    r((11, 32, 21, 36), B)
    r((16, 36, 16, 38), I)
    stages.append(im.copy())

    # Shirt, cuffs and vest
    g([(12, 23), (20, 23), (24, 27), (24, 33), (21, 33), (21, 34), (11, 34), (11, 33), (8, 33), (8, 27)], I)
    for x in [9, 21]:
        r((x, 27, x + 2, 31), W)
        r((x, 31, x + 2, 31), '#e3b184')
        r((x, 33, x + 2, 35), K)
    r((11, 25, 21, 33), B)
    r((11, 33, 21, 34), D)
    r((11, 31, 11, 33), I)
    r((21, 31, 21, 33), I)
    g([(11, 25), (21, 25), (16, 29)], W)
    r((15, 26, 17, 27), R)
    stages.append(im.copy())

    # Strap and bag
    for x in range(10, 22):
        y = 25 + (x - 10) * 4 // 5
        r((x, y, x, y + 1), '#874b3f')
        t((x, y), '#d18c55')
    r((19, 32, 25, 37), I)
    r((20, 33, 24, 36), '#b35f3e')
    r((20, 33, 24, 35), W)
    l([(20, 33), (22, 35), (24, 33)], '#cd8959')
    stages.append(im.copy())

    # Hair and face
    g([(7, 11), (24, 10), (25, 19), (27, 22), (24, 22), (25, 24), (21, 25), (11, 25), (7, 24), (8, 22), (5, 22), (7, 19)], I)
    g([(8, 12), (23, 11), (24, 20), (25, 21), (22, 21), (23, 23), (20, 24), (12, 24), (9, 23), (10, 21), (7, 21), (8, 19)], S)
    g([(9, 14), (22, 12), (23, 19), (19, 23), (13, 23), (9, 19)], '#d98e77')
    g([(10, 14), (22, 13), (22, 19), (19, 22), (13, 22), (10, 19)], K)
    g([(8, 18), (8, 10), (23, 10), (23, 18), (20, 13), (21, 15), (17, 13), (14, 15), (15, 12), (10, 16), (10, 19)], H)
    for x in (11, 18):
        r((x, 16, x + 2, 18), W)
        r((x + 1, 16, x + 2, 18), '#4b817c')
        r((x, 15, x + 2, 15), I)
        r((x + 1, 16, x + 2, 16), D)
    r((10, 19, 11, 19), '#ed9680')
    r((21, 19, 22, 19), '#ed9680')
    r((15, 20, 17, 20), '#ad5856')
    stages.append(im.copy())

    # Post cap
    g([(6, 8), (9, 5), (15, 3), (21, 3), (25, 6), (25, 9), (23, 11), (9, 11), (6, 10)], I)
    g([(7, 8), (10, 6), (16, 4), (21, 4), (24, 6), (24, 8), (22, 10), (8, 10)], R)
    l([(10, 7), (15, 5), (18, 5)], '#f48865')
    r((8, 9, 23, 10), A)
    r((7, 10, 23, 11), I)
    r((6, 11, 19, 12), I)
    r((7, 11, 18, 11), R)
    r((19, 7, 21, 9), Y)
    t((20, 8), W)
    stages.append(im.copy())
    return stages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    stages = draw()
    stages[-1].save(out / 'nao.png')
    board = Image.new('RGB', (5 * 26, 28), '#f4eedf')
    for i, stage in enumerate(stages[:4] + stages[-1:]):
        crop = stage.crop((4, 21, 29, 48))
        board.paste(crop, (26*i, 0), crop)
    board.resize((780, 168), Image.Resampling.NEAREST).save(out / 'nao-layers.png')


if __name__ == '__main__':
    main()
