"""Compare native 32x48 poses without rescaling their relative proportions."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw


def compare(paths, out):
    images = []
    for path in paths:
        with Image.open(path) as source:
            img = source.convert('RGBA')
        alpha = img.getchannel('A')
        if img.size != (32, 48) or alpha.getextrema() != (0, 255):
            raise ValueError(f'{path}: expected a transparent 32x48 sprite')
        images.append((img, alpha.getbbox()[3]))
    baseline = max(bottom for _, bottom in images)
    board = Image.new('RGB', (184 * len(images), 526), '#f4eedf')
    draw = ImageDraw.Draw(board)
    for i, (img, bottom) in enumerate(images):
        center = 92 + i * 184
        draw.text((center, 15), f'{i+1}   y={bottom-1}', anchor='mt', fill='#493e51')
        dy = baseline - bottom
        board.paste(img, (center-16, 35+dy), img)
        large = img.resize((128, 192), Image.Resampling.NEAREST)
        board.paste(large, (center-64, 101+4*dy), large)
        board.paste('#493e51', (center-64, 315+4*dy, center+64, 507+4*dy), large.getchannel('A'))
    for origin, scale in [(35,1), (101,4), (315,4)]:
        y = origin + baseline * scale
        draw.line((16,y,board.width-16,y), fill='#d6cdbf')
    out.parent.mkdir(parents=True, exist_ok=True)
    board.save(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('images', nargs='+', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve() in [path.resolve() for path in args.images]:
        parser.error('Choose an output path different from the input sprites.')
    compare(args.images, args.out)
