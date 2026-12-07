"""Original 32px plank-wall modules for the farm's closed perimeter.

Run from the project root: python webui/art/generate_wood_wall.py
The 32x48 front panels, side module and four corner caps share central
posts. Corner boards end at those posts, without overlapping side segments.
"""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend/src/assets/wood-wall.png"
PREVIEW = ROOT / "frontend/public/art/wood-wall.png"


def panel(variant=0):
    im = Image.new("RGBA", (32, 48))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 43, 31, 47), fill=(53, 65, 39, 65))
    shades = ("#b98c5b", "#aa794d", "#bf9462", "#b18455")
    # Solid vertical boards, with irregular tops and narrow dark joints.
    for i, x in enumerate(range(0, 32, 8)):
        top = (9, 8, 10, 9)[(i + variant) % 4]
        d.rectangle((x, top, x + 7, 43), fill="#755138")
        d.rectangle((x + 1, top, x + 6, 41), fill=shades[(i + variant) % 4])
        d.line((x + 1, top + 1, x + 5, top + 1), fill="#d5b17c")
        d.line((x + 2, top + 3, x + 2, 39), fill="#c59a65")
        d.line((x + 5, top + 7, x + 5, 36), fill="#96683f")
        knot_y = 24 + (i + variant) % 3
        d.rectangle((x + 3, knot_y, x + 4, knot_y + 2), fill="#8b603e")
        d.point((x + 3, knot_y), fill="#d2a46c")
    # Two continuous support rails join across every horizontal tile seam.
    for y in (17, 33):
        d.rectangle((0, y, 31, y + 5), fill="#795238")
        d.rectangle((0, y + 1, 31, y + 3), fill="#a57448")
        d.line((0, y, 31, y), fill="#cfaa72")
        for x in (4, 26):
            d.point((x, y + 2), fill="#554a3c")
    # The central squared post is also the junction at each map corner.
    d.rectangle((12, 5, 19, 45), fill="#705037")
    d.rectangle((13, 5, 17, 43), fill="#b48a58")
    d.line((13, 7, 13, 41), fill="#e0bc83")
    d.line((17, 10, 17, 42), fill="#997044")
    d.rectangle((11, 4, 20, 8), fill="#87613f")
    d.rectangle((12, 4, 19, 5), fill="#dfbc84")
    d.line((12, 8, 19, 8), fill="#6e4b35")
    for y in (19, 35):
        d.rectangle((15, y, 16, y + 1), fill="#594d3d")
        d.point((15, y), fill="#d4ba8a")
    return im


def side_panel():
    im = Image.new("RGBA", (32, 48))
    d = ImageDraw.Draw(im)
    d.rectangle((20, 0, 24, 47), fill=(53, 65, 39, 65))
    # Match the front post thickness. The game uses the lower 32px only,
    # so consecutive side segments meet edge-to-edge instead of overlapping.
    d.rectangle((12, 0, 19, 47), fill="#795238")
    d.rectangle((13, 0, 17, 47), fill="#b18455")
    d.line((13, 0, 13, 47), fill="#d2ad76")
    d.line((18, 0, 18, 47), fill="#90633e")
    for y in range(0, 48, 8):
        d.line((13, y, 17, y), fill="#80603e")
        d.line((13, y + 1, 17, y + 1), fill="#dbb77e")
    d.rectangle((11, 40, 20, 46), fill="#705037")
    d.rectangle((12, 40, 19, 44), fill="#bc945f")
    d.line((12, 40, 19, 40), fill="#e0bc83")
    d.rectangle((14, 42, 17, 43), fill="#b08654")
    return im


def corner_panel(east=False, south=False):
    im = panel(int(east))
    d = ImageDraw.Draw(im)
    # The outer half of each front panel ends flush at the corner post.
    # Preserve the post cap, but remove the boards/rails projecting outside.
    if east:
        d.rectangle((21, 0, 31, 47), fill=(0, 0, 0, 0))
    else:
        d.rectangle((0, 0, 10, 47), fill=(0, 0, 0, 0))
    if south:
        # A short stem meets the side wall above the cap; never draw a
        # second side-wall post over the front of this corner column.
        d.rectangle((12, 0, 19, 3), fill="#795238")
        d.rectangle((13, 0, 17, 3), fill="#b18455")
        d.line((13, 0, 13, 3), fill="#d2ad76")
    else:
        # Finish the northern post down to the exact start of the side wall.
        d.rectangle((12, 44, 19, 47), fill="#705037")
        d.rectangle((13, 44, 17, 47), fill="#b48a58")
        d.line((13, 44, 13, 47), fill="#e0bc83")
    return im


def wall_frames():
    # Frame order is shared with FarmScene.drawBoundary().
    return (panel(), panel(1), side_panel(),
            corner_panel(), corner_panel(east=True),
            corner_panel(south=True), corner_panel(east=True, south=True))


def write_assets():
    frames = wall_frames()
    sheet = Image.new("RGBA", (32 * len(frames), 48))
    for i, frame in enumerate(frames):
        sheet.alpha_composite(frame, (i * 32, 0))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    PREVIEW.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT, optimize=True)
    sheet.save(PREVIEW, optimize=True)
    print(f"Saved {OUT}")


if __name__ == "__main__":
    write_assets()
