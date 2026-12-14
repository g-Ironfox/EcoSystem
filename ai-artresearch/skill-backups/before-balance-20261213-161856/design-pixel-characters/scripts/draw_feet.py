"""Draw the first layer of the character from the beginner tutorial."""
import argparse
from pathlib import Path

from pixel_canvas import Pixels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='Output PNG path')
    args = parser.parse_args()
    canvas = Pixels()
    for x in (11, 18):
        canvas.rect((x, 36, x + 3, 43), '#67667e')
        canvas.rect((x - 1, 42, x + 4, 46), '#424457')
        canvas.rect((x, 43, x + 3, 45), '#8e746b')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    canvas.image.save(args.out)


if __name__ == '__main__':
    main()
