"""Standalone 32px farm machinery and straw sprites, drawn without antialiasing.
Run from the repository root: python webui/art/generate_thresher.py
"""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1] / "frontend"


def thresher():
    image = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(image)
    # Ground shadow, wooden feet and an olive-green steel drum.
    d.ellipse((3, 24, 30, 30), fill="#40553955")
    d.rectangle((6, 22, 9, 28), fill="#674b36")
    d.rectangle((21, 22, 24, 28), fill="#674b36")
    d.line((7, 23, 7, 27), fill="#b18a55")
    d.line((22, 23, 22, 27), fill="#b18a55")
    d.polygon([(4, 12), (20, 9), (27, 14), (27, 23), (10, 26), (4, 22)], fill="#484c38")
    d.polygon([(5, 13), (20, 11), (25, 14), (10, 17)], fill="#9aab6d")
    d.polygon([(5, 15), (10, 18), (10, 24), (5, 21)], fill="#65754c")
    d.polygon([(11, 18), (25, 15), (25, 22), (11, 24)], fill="#7d8e59")
    d.line((12, 19, 23, 17), fill="#b2bd7e")
    d.line((12, 22, 17, 21), fill="#536344")
    # Raised feed hopper with a dark opening and several golden ears.
    d.polygon([(3, 9), (14, 6), (21, 9), (19, 15), (8, 17), (4, 14)], fill="#65523b")
    d.polygon([(4, 9), (14, 7), (20, 9), (9, 12)], fill="#d3ae71")
    d.polygon([(6, 10), (14, 8), (18, 9), (9, 11)], fill="#4e4735")
    d.polygon([(5, 11), (9, 13), (18, 11), (17, 14), (8, 15)], fill="#ae8856")
    for x, y in [(8, 2), (12, 1), (16, 3)]:
        d.line((x, y + 2, x - 1, 10), fill="#e6c779")
        d.line((x - 2, y + 1, x, y + 3, x + 2, y), fill="#e3b454")
        d.point((x, y), fill="#f6d88e")
    # Cast-iron flywheel and wooden crank, readable at 1x scale.
    d.ellipse((20, 13, 30, 23), fill="#414b3c")
    d.ellipse((22, 15, 28, 21), fill="#c3bd96")
    d.ellipse((23, 16, 27, 20), fill="#687458")
    d.line((25, 15, 25, 21), fill="#454d3b")
    d.line((22, 18, 28, 18), fill="#454d3b")
    d.rectangle((25, 18, 30, 19), fill="#524a36")
    d.rectangle((29, 17, 31, 20), fill="#c69b61")
    # Discharge chute and a few stalks.
    d.polygon([(10, 23), (17, 22), (19, 26), (11, 28)], fill="#c3a271")
    d.line((11, 24, 17, 23), fill="#f0d59c")
    d.line((14, 26, 20, 28), fill="#d5b86c")
    d.line((15, 27, 22, 27), fill="#e4c781")
    return image


def straw():
    image = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(image)
    d.ellipse((4, 24, 28, 29), fill="#51453630")
    d.polygon([(3, 22), (6, 13), (22, 5), (27, 9), (28, 17), (11, 27)], fill="#8f6b3d")
    d.polygon([(4, 21), (7, 14), (22, 6), (26, 9), (26, 16), (10, 25)], fill="#d7b569")
    for x, y in [(6, 19), (7, 22), (10, 23), (6, 16), (12, 23)]:
        d.line((x, y, x + 16, y - 11), fill="#f2d795")
    d.line((11, 12, 17, 21), fill="#795b3f", width=3)
    d.line((12, 12, 18, 20), fill="#ab7d4c")
    d.line((15, 17, 20, 22), fill="#795b3f")
    return image


if __name__ == "__main__":
    for name, image in [("thresher", thresher()), ("icon-straw", straw())]:
        for folder in [ROOT / "src/assets", ROOT / "public/art"]:
            folder.mkdir(parents=True, exist_ok=True)
            image.save(folder / f"{name}.png", optimize=True)
    print("Generated standalone thresher and straw sprites.")
