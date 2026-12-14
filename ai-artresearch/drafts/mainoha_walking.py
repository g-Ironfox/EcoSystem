"""麦乃四方向四帧步行动画草稿；运行后输出 spritesheet、方向预览和 GIF。"""
from pathlib import Path
import sys
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from farm_residents import mainoha

W, H = 32, 48
DIRECTIONS = ("down", "left", "right", "up")
PAPER = "#f2ecdd"
INK = "#514151"


def recolor_back(image):
    """盖住正脸，以原有红棕发色画出后脑勺和两束辫子。"""
    im = image.copy()
    d = ImageDraw.Draw(im)
    # 后脑轮廓压住脸和耳侧，只留下帽檐、衣服和麦穗。
    d.polygon([(8,12),(10,10),(22,10),(25,13),(25,21),(23,24),
               (22,28),(19,30),(17,28),(14,30),(11,28),(10,24),(8,21)], fill=INK)
    d.polygon([(9,13),(11,11),(21,11),(24,14),(24,21),(22,24),
               (21,27),(19,28),(17,26),(15,28),(12,27),(11,23),(9,21)], fill="#a55a52")
    d.line([(12,14),(15,12),(18,12)], fill="#dd9469", width=1)
    # 帽子的背面仍有草黄色帽冠；正面帽带改为背后的细带。
    d.line([(8,12),(24,12)], fill="#c69b55", width=1)
    # 背面右手在画面右侧。只镜像麦穗，保留双袖、发辫和腿的原始位置。
    wheat_colors = {(121,85,67), (235,203,131), (198,155,85)}
    for y in range(16, 37):
        for x in range(8):
            color = image.getpixel((x, y))
            if color[:3] in wheat_colors:
                im.putpixel((x, y), (0,0,0,0))
                im.putpixel((31-x, y), color)
    d.rectangle((5,31,6,32), fill=(0,0,0,0))
    d.rectangle((7,34,9,34), fill='#f5cbb0')
    d.rectangle((23,34,24,34), fill=(0,0,0,0))
    d.rectangle((23,31,26,32), fill='#f5cbb0')
    return im


def gaze_front(image, toward):
    """保持正面角色完全不变，只把两只虹膜移向同一侧。"""
    im = image.copy()
    d = ImageDraw.Draw(im)
    sclera = "#fae9c9"
    iris = "#8d7957"
    # 两眼各占三列：虹膜保留两列宽，不让横向视线退化成白眼。
    # 顶部深色眼线保持不动；瞳孔点贴近视线方向，眼白仍留一列呼吸空间。
    iris_offset = 1 if toward == "right" else 0
    for x in (12, 19):
        d.rectangle((x, 15, x+2, 17), fill=sclera)
        d.rectangle((x+iris_offset, 15, x+iris_offset+1, 17), fill=iris)
        pupil_x = x+1 if toward == "center" else (x if toward == "left" else x+2)
        d.point((pupil_x, 15), fill=INK)
    return im

def make_direction(direction):
    front = mainoha(wheat=True)
    if direction == "down":
        return gaze_front(front, "center")
    if direction == "up":
        return recolor_back(front)
    return gaze_front(front, direction)



def shift_screen_right_leg(image):
    """Move the leg on the right side of the sprite one pixel left."""
    im = image.copy()
    box = (17, 40, 24, 48)
    leg = im.crop(box)
    im.paste((0, 0, 0, 0), box)
    im.alpha_composite(leg, (16, 40))
    return im

def walk_frame(base, frame):
    """四帧循环：中立、左脚抬起、中立、右脚抬起；脚不横向摆动。"""
    if frame in (0, 2):
        return base.copy()
    im = base.copy()
    # 与项目角色帧一致：身体和站立脚不动，另一只脚沿原 x 轴向上抬两像素。
    left = frame == 1
    x0 = 9 if left else 17
    box = (x0, 40, x0 + 7, 48)
    leg = im.crop(box)
    im.paste((0, 0, 0, 0), box)
    im.alpha_composite(leg, (x0, 38))
    # Restore the original shorts/tunic pixels over the lifted leg so the leg
    # remains behind the garment, as it is in the neutral pose.
    garment = base.crop((0, 32, W, 40))
    im.paste(garment, (0, 32), garment)
    return im

def main():
    out = HERE / "mainoha-walk"
    out.mkdir(exist_ok=True)
    sheet = Image.new("RGBA", (W*4,H*4), (0,0,0,0))
    directions = []
    for row, direction in enumerate(DIRECTIONS):
        base = shift_screen_right_leg(make_direction(direction))
        directions.append(base)
        for frame in range(4):
            pose = walk_frame(base,frame)
            pose.save(out / f"{direction}-{frame}.png")
            sheet.alpha_composite(pose,(frame*W,row*H))
    sheet.save(out/"mainoha-walk-sheet.png")
    board = Image.new("RGB",(640,468),PAPER)
    draw = ImageDraw.Draw(board)
    labels = ("FRONT", "LEFT", "RIGHT", "BACK")
    for row, (direction,label) in enumerate(zip(DIRECTIONS,labels)):
        draw.text((14,row*112+38),label,fill=INK)
        for frame in range(4):
            pose=Image.open(out/f"{direction}-{frame}.png")
            pose=pose.resize((64,96),Image.Resampling.NEAREST)
            board.paste(pose,(144+frame*112,row*112+4),pose)
    board.save(out/"mainoha-walk-preview.png")
    seq=[]
    for frame in (0,1,0,3):
        im=walk_frame(directions[0],frame).resize((128,192),Image.Resampling.NEAREST)
        seq.append(im.convert("P",palette=Image.Palette.ADAPTIVE,colors=64))
    seq[0].save(out/"mainoha-walk.gif",save_all=True,append_images=seq[1:],duration=180,loop=0,disposal=2)
    print(out)

if __name__ == "__main__":
    main()
