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


def stone_mill():
    image = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(image)
    d.ellipse((2, 24, 30, 30), fill="#51453645")
    # Squat hand mill on a timber plinth.
    d.rectangle((5, 22, 27, 26), fill="#704f37")
    d.rectangle((7, 22, 25, 23), fill="#c29356")
    d.polygon([(5, 21), (7, 15), (11, 11), (21, 11), (26, 16), (27, 21), (23, 24), (9, 24)], fill="#77796b")
    d.polygon([(7, 17), (11, 12), (21, 12), (25, 17), (22, 20), (10, 20)], fill="#b3b4a0")
    d.polygon([(10, 17), (13, 14), (19, 14), (22, 17), (19, 19), (13, 19)], fill="#686e62")
    d.line((9, 17, 12, 14, 19, 14), fill="#dedbc1")
    d.ellipse((17, 9, 22, 14), fill="#8d7150")
    d.ellipse((18, 10, 21, 13), fill="#d4b47b")
    d.line((21, 11, 28, 6), fill="#684d35", width=2)
    d.rectangle((26, 4, 30, 7), fill="#c39c62")
    # Small flour drawer and a visible pale flour pile.
    d.rectangle((11, 21, 21, 25), fill="#815f3f")
    d.rectangle((12, 22, 20, 24), fill="#d2ae70")
    d.ellipse((14, 19, 19, 22), fill="#f4e9cb")
    d.point((16, 19), fill="#fff8e8")
    return image


def flour_icon():
    image = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(image)
    d.ellipse((5, 24, 27, 29), fill="#51453635")
    d.polygon([(7, 11), (22, 11), (25, 15), (24, 25), (8, 25), (6, 20)], fill="#ceb980")
    d.polygon([(8, 12), (21, 12), (23, 16), (22, 23), (9, 23)], fill="#f0e4c2")
    d.line((8, 14, 13, 17, 22, 15), fill="#aa946b", width=2)
    d.line((9, 21, 22, 20), fill="#fff7df")
    d.ellipse((12, 7, 20, 13), fill="#f7edcf")
    d.point((14, 5), fill="#eee0b9")
    d.point((21, 10), fill="#fff8e8")
    return image


def prep_board():
    image = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(image)
    d.ellipse((2, 25, 30, 30), fill="#51453645")
    # A small kitchen work surface with a broad cutting board and rolling pin.
    d.rectangle((6, 19, 9, 28), fill="#725039")
    d.rectangle((23, 19, 26, 28), fill="#725039")
    d.line((7, 21, 7, 27), fill="#b78955")
    d.line((24, 21, 24, 27), fill="#b78955")
    d.polygon([(3, 11), (23, 7), (29, 12), (29, 20), (9, 24), (3, 20)], fill="#76503a")
    d.polygon([(4, 11), (23, 8), (28, 12), (9, 17)], fill="#d3ac70")
    d.polygon([(4, 13), (9, 18), (28, 14), (28, 19), (9, 22), (4, 19)], fill="#ac7a49")
    d.line((10, 19, 26, 16), fill="#e0b879")
    d.polygon([(7, 11), (21, 9), (25, 12), (11, 15)], fill="#f0ce8c")
    d.line((9, 12, 21, 10), fill="#d0a365")
    d.ellipse((13, 10, 20, 14), fill="#fff0d1")
    d.line((10, 8, 24, 6), fill="#805337", width=2)
    d.line((13, 7, 21, 6), fill="#d5a164", width=3)
    d.point((11, 12), fill="#fff8e6")
    d.point((22, 12), fill="#f8edcc")
    return image


def oven():
    image = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(image)
    d.ellipse((2, 25, 30, 30), fill="#51453645")
    # Brick oven, stone arch, chimney, and a warm fire beneath the baking shelf.
    d.rectangle((22, 3, 27, 13), fill="#775349")
    d.rectangle((21, 2, 28, 4), fill="#c69c78")
    d.polygon([(4, 14), (8, 9), (13, 7), (22, 8), (28, 14), (28, 26), (4, 26)], fill="#8c5945")
    d.line((7, 12, 25, 12), fill="#c89065")
    d.line((5, 17, 27, 17), fill="#c89065")
    d.line((5, 22, 27, 22), fill="#c89065")
    d.line((12, 8, 12, 12), fill="#c89065")
    d.line((21, 9, 21, 12), fill="#c89065")
    d.pieslice((8, 12, 24, 29), 180, 360, fill="#d2b287")
    d.rectangle((8, 20, 24, 25), fill="#d2b287")
    d.pieslice((11, 15, 21, 27), 180, 360, fill="#48382d")
    d.rectangle((11, 21, 21, 25), fill="#48382d")
    d.rectangle((11, 21, 21, 22), fill="#aa7648")
    d.ellipse((13, 18, 20, 21), fill="#e7bd70")
    d.line((15, 18, 15, 19), fill="#ab7345")
    d.line((18, 18, 18, 19), fill="#ab7345")
    d.polygon([(12, 25), (14, 22), (16, 24), (18, 22), (20, 25)], fill="#e5a04a")
    d.point((15, 24), fill="#ffe19a")
    d.rectangle((3, 26, 29, 28), fill="#716858")
    d.line((4, 26, 28, 26), fill="#b7aa87")
    return image


def dough_icon():
    image = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(image)
    d.ellipse((4, 24, 28, 29), fill="#51453635")
    d.ellipse((5, 17, 27, 27), fill="#ac8559")
    d.ellipse((7, 18, 25, 25), fill="#d6b37a")
    d.ellipse((7, 9, 25, 24), fill="#cbb487")
    d.ellipse((8, 8, 24, 22), fill="#f2dfb4")
    d.arc((10, 10, 22, 20), 180, 275, fill="#fff1d3", width=2)
    d.arc((12, 11, 22, 21), 20, 110, fill="#d6bd8b")
    d.point((7, 22), fill="#fff3d7")
    d.point((24, 23), fill="#fff3d7")
    return image


def bread_icon():
    image = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(image)
    d.ellipse((3, 24, 29, 29), fill="#51453635")
    d.rounded_rectangle((4, 11, 28, 26), radius=6, fill="#956136")
    d.rounded_rectangle((4, 8, 28, 23), radius=6, fill="#ca8d45")
    d.rounded_rectangle((6, 9, 26, 20), radius=5, fill="#e4b466")
    d.line((7, 12, 9, 10, 24, 10), fill="#f6d18a")
    for x in (10, 16, 22):
        d.line((x, 12, x - 2, 17), fill="#9d6336", width=2)
        d.line((x + 1, 12, x - 1, 16), fill="#f9dfa1")
    d.line((7, 22, 24, 22), fill="#ad733c")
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
    for name, image in [("thresher", thresher()), ("stone-mill", stone_mill()), ("icon-straw", straw()), ("icon-flour", flour_icon()), ("prep-board", prep_board()), ("oven", oven()), ("icon-dough", dough_icon()), ("icon-bread", bread_icon())]:
        for folder in [ROOT / "src/assets", ROOT / "public/art"]:
            folder.mkdir(parents=True, exist_ok=True)
            image.save(folder / f"{name}.png", optimize=True)
    print("Generated farm processing machines and item sprites.")
