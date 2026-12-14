"""Standalone wave-05 character study: 木棠, the sign painter.
Drawn directly on a native 32x48 grid; independent anatomy and direction poses.
Run: python webui/art/characters_48_wave5.py (from repository root).
"""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image, ImageDraw
from characters import DIRECTIONS, font

OUT = Path(__file__).resolve().parents[1] / 'frontend' / 'public' / 'art' / 'characters' / '48' / 'wave-05'
SIZE = (32, 48)
INK = '#514c52'
C = {
    'skin':'#f3d0b1', 'skin_hi':'#ffe2c3', 'skin_sh':'#c99682',
    'hair_sh':'#5b4b53', 'hair':'#8a625e', 'hair_hi':'#c48b70',
    'coat_sh':'#46565b', 'coat':'#657a78', 'coat_hi':'#9aab91',
    'cream':'#f5e7c8', 'cream_sh':'#cbbb9e',
    'wood_sh':'#684b42', 'wood':'#a86f4e', 'wood_hi':'#d4a66b',
    'old_paint':'#67898a', 'cinnabar':'#cc715e', 'gold':'#dfbb7c',
    'trouser':'#56545b', 'boot':'#514c52', 'eye':'#806d59',
}

def canvas():
    im = Image.new('RGBA', SIZE, (0,0,0,0))
    return im, ImageDraw.Draw(im)

def R(d, box, key): d.rectangle(box, fill=C.get(key,key))
def P(d, points, key): d.polygon(points, fill=C.get(key,key))
def L(d, points, key, width=1): d.line(points, fill=C.get(key,key), width=width)
def D(d, xy, key): d.point(xy, fill=C.get(key,key))

def sign_back(d, direction, frame):
    """Weathered sign panel; face is visible from behind, only its edge from the front."""
    sway = 1 if frame == 1 else (-1 if frame == 3 else 0)
    if direction == 'up':
        P(d,[(7,12+sway),(17,7+sway),(26,25+sway),(16,30+sway)],'wood_sh')
        P(d,[(8,12+sway),(17,9+sway),(24,24+sway),(16,27+sway)],'wood')
        L(d,[(10,14+sway),(17,12+sway),(22,23+sway)],'wood_hi')
        # The sign's old painted-over shop name survives only as little color bars.
        P(d,[(11,17+sway),(19,14+sway),(21,18+sway),(13,21+sway)],'old_paint')
        L(d,[(13,18+sway),(16,17+sway),(18,19+sway)],'cream')
        D(d,(9,13+sway),'gold'); D(d,(22,24+sway),'gold')
        # Double strap, rather than a cape, ties the rigid board to her body.
        L(d,[(10,17+sway),(16,25),(20,34)],'cream_sh')
        L(d,[(20,14+sway),(16,23),(12,35)],'wood_hi')
    elif direction == 'down':
        # From the front the board turns almost edge-on behind her left shoulder.
        P(d,[(4,13+sway),(10,10+sway),(14,22+sway),(9,25+sway)],'wood_sh')
        P(d,[(6,13+sway),(9,12+sway),(12,21+sway),(9,22+sway)],'wood')
        L(d,[(8,14+sway),(10,20+sway)],'wood_hi')
        D(d,(7,15+sway),'old_paint')
    else:
        # Side view deliberately shows the thin, chipped edge; not a mirrored front.
        x0 = 3 if direction == 'right' else 22
        P(d,[(x0,12+sway),(x0+5,10+sway),(x0+8,27+sway),(x0+3,29+sway)],'wood_sh')
        P(d,[(x0+1,13+sway),(x0+4,12+sway),(x0+6,25+sway),(x0+3,26+sway)],'wood')
        L(d,[(x0+2,14+sway),(x0+4,23+sway)],'wood_hi')
        D(d,(x0+3,16+sway),'old_paint')

def draw_head(d, direction, frame):
    bob = 1 if frame in (1,3) else 0
    if direction == 'up':
        # Cropped bob, nape and low off-centre tie; no face on the back view.
        P(d,[(10,10+bob),(12,7+bob),(18,7+bob),(22,10+bob),(23,17+bob),(21,22+bob),(16,24+bob),(10,21+bob),(8,16+bob)],'hair_sh')
        P(d,[(11,10+bob),(13,8+bob),(18,8+bob),(21,11+bob),(21,17+bob),(18,20+bob),(12,19+bob),(10,16+bob)],'hair')
        L(d,[(13,10+bob),(17,9+bob),(20,12+bob)],'hair_hi')
        P(d,[(9,17+bob),(12,18+bob),(12,22+bob),(10,24+bob),(8,22+bob)],'hair_sh')
        D(d,(10,21+bob),'cinnabar')
        return
    if direction in ('left','right'):
        # One-eye profile; face and fringe turn with the body.
        x = 14 if direction == 'left' else 9
        P(d,[(x,11+bob),(x+5,8+bob),(x+10,10+bob),(x+11,15+bob),(x+9,20+bob),(x+4,22+bob),(x,19+bob)],'skin_sh')
        P(d,[(x+1,11+bob),(x+5,9+bob),(x+9,11+bob),(x+9,17+bob),(x+6,20+bob),(x+2,18+bob)],'skin')
        eye_x = 16 if direction == 'left' else 11
        D(d,(eye_x,15+bob),'eye'); D(d,(eye_x+1,15+bob),'cream')
        P(d,[(x-1,12+bob),(x+1,8+bob),(x+5,7+bob),(x+9,9+bob),(x+11,12+bob),(x+8,12+bob),(x+6,10+bob),(x+4,13+bob),(x,15+bob)],'hair')
        L(d,[(x+3,9+bob),(x+6,9+bob)],'hair_hi')
        # Low tie peeks behind the far side of the bob.
        bx = 24 if direction == 'left' else 4
        P(d,[(bx,17+bob),(bx+3,18+bob),(bx+3,22+bob),(bx,24+bob),(bx-1,21+bob)],'hair_sh')
        D(d,(bx+1,21+bob),'cinnabar')
        return
    # Front view: soft, broken bob, slightly off-centre part and readable eyes.
    P(d,[(9,11+bob),(11,8+bob),(14,7+bob),(19,8+bob),(22,11+bob),(23,16+bob),(21,21+bob),(16,23+bob),(10,21+bob),(8,16+bob)],'skin_sh')
    P(d,[(10,11+bob),(12,9+bob),(18,9+bob),(21,11+bob),(21,17+bob),(19,20+bob),(12,20+bob),(10,17+bob)],'skin')
    L(d,[(12,11+bob),(18,10+bob)],'skin_hi')
    # Eyes sit at distinct pixels, with a calm, attentive expression.
    for x in (12,18):
        R(d,(x,14+bob,x+1,17+bob),'eye')
        D(d,(x,14+bob),'cream')
    D(d,(16,19+bob),'skin_sh')
    P(d,[(8,13+bob),(9,9+bob),(13,7+bob),(18,8+bob),(22,10+bob),(24,14+bob),(22,13+bob),(20,11+bob),(18,13+bob),(15,11+bob),(12,14+bob),(10,17+bob),(8,17+bob)],'hair_sh')
    P(d,[(9,12+bob),(12,9+bob),(16,9+bob),(19,10+bob),(22,13+bob),(20,12+bob),(18,14+bob),(16,12+bob),(13,14+bob),(11,16+bob),(9,16+bob)],'hair')
    L(d,[(12,10+bob),(15,9+bob),(17,10+bob)],'hair_hi')
    # Low tie sits behind the left ear, never used as the main silhouette device.
    P(d,[(8,16+bob),(10,17+bob),(10,21+bob),(8,23+bob),(6,21+bob)],'hair_sh')
    D(d,(8,21+bob),'cinnabar')

def draw_body(d, direction, frame):
    bob = 1 if frame in (1,3) else 0
    leg_lift = (2 if frame == 1 else 0, 2 if frame == 3 else 0)
    if direction == 'up':
        # trousers and turned-in work shoes
        for x,lift in ((10,leg_lift[0]),(19,leg_lift[1])):
            R(d,(x,37+bob,x+3,44-lift),'trouser')
            P(d,[(x-1,43-lift),(x+3,43-lift),(x+5,46-lift),(x-1,46-lift)],'boot')
        P(d,[(8,23+bob),(23,23+bob),(24,34+bob),(21,38+bob),(10,38+bob),(7,34+bob)],'coat_sh')
        P(d,[(9,24+bob),(22,24+bob),(22,34+bob),(20,36+bob),(11,36+bob),(9,33+bob)],'coat')
        # Strap anchors and repairer’s short smock hem.
        L(d,[(10,26+bob),(15,32+bob),(21,27+bob)],'cream_sh')
        L(d,[(12,30+bob),(15,33+bob),(18,30+bob)],'wood_hi')
        R(d,(12,36+bob,19,37+bob),'cream_sh')
        return
    if direction in ('left','right'):
        is_right = direction == 'right'
        # Side-on torso narrows, with the board carried behind the shoulder.
        for x,lift in ((11,leg_lift[0]),(17,leg_lift[1])):
            R(d,(x,37+bob,x+3,44-lift),'trouser')
            P(d,[(x-1,43-lift),(x+3,43-lift),(x+4,46-lift),(x-1,46-lift)],'boot')
        P(d,[(11,23+bob),(19,22+bob),(22,26+bob),(21,35+bob),(18,38+bob),(10,37+bob),(9,30+bob)],'coat_sh')
        P(d,[(12,24+bob),(18,24+bob),(20,27+bob),(19,34+bob),(17,36+bob),(11,35+bob)],'coat')
        R(d,(11,29+bob,13,32+bob),'coat_hi')
        L(d,[(12,25+bob),(17,30+bob)],'cream_sh')
        # A working arm reaches toward the direction of travel; sleeve angle changes by side.
        if is_right:
            P(d,[(18,27+bob),(22,28+bob),(25,32+bob),(23,34+bob),(19,32+bob)],'coat_sh')
            L(d,[(23,33+bob),(26,36+bob)],'skin')
            L(d,[(26,36+bob),(28,31+bob)],'wood_sh')
            D(d,(28,30+bob),'cinnabar')
        else:
            P(d,[(12,27+bob),(9,28+bob),(7,32+bob),(9,34+bob),(13,32+bob)],'coat_sh')
            L(d,[(8,33+bob),(6,36+bob)],'skin')
            L(d,[(6,36+bob),(4,31+bob)],'wood_sh')
            D(d,(4,30+bob),'cinnabar')
        # Brush case and paint pot sit at the hip, not as generic carpenter tools.
        R(d,(15,34+bob,19,37+bob),'wood_sh'); D(d,(17,35+bob),'gold')
        return
    # Front: a forward-leaning smock, not the old broad-shouldered worker body.
    for x,lift in ((10,leg_lift[0]),(19,leg_lift[1])):
        R(d,(x,37+bob,x+3,44-lift),'trouser')
        P(d,[(x-1,43-lift),(x+4,43-lift),(x+5,46-lift),(x-1,46-lift)],'boot')
        L(d,[(x,45-lift),(x+2,45-lift)],'wood_hi')
    P(d,[(9,23+bob),(21,23+bob),(24,26+bob),(22,37+bob),(19,39+bob),(9,37+bob),(7,29+bob)],'coat_sh')
    P(d,[(10,24+bob),(20,24+bob),(22,27+bob),(20,35+bob),(18,37+bob),(10,35+bob),(9,29+bob)],'coat')
    # A high split collar frames the face without repeating the existing sailor/bow look.
    P(d,[(11,23+bob),(15,26+bob),(18,23+bob),(17,28+bob),(14,29+bob)],'cream')
    L(d,[(14,29+bob),(15,34+bob)],'cream_sh')
    # Seam follows the slanted sign strap; one arm gathers the strap, the other holds a brush.
    L(d,[(20,24+bob),(17,30+bob),(12,36+bob)],'wood_hi')
    P(d,[(8,27+bob),(10,28+bob),(9,34+bob),(7,35+bob),(6,31+bob)],'coat_sh')
    P(d,[(20,27+bob),(23,27+bob),(25,31+bob),(24,34+bob),(21,32+bob)],'coat_sh')
    L(d,[(23,33+bob),(24,36+bob)],'skin')
    # Brush, three crisp pixels; brush tip points away from body.
    L(d,[(24,36+bob),(27,29+bob)],'wood_sh')
    D(d,(27,28+bob),'cinnabar'); D(d,(26,30+bob),'gold')
    # Lapped oversmock panels and a pocket for spare chalk.
    P(d,[(11,30+bob),(16,31+bob),(16,37+bob),(11,36+bob)],'coat_hi')
    R(d,(12,32+bob,14,34+bob),'cream_sh')
    D(d,(13,32+bob),'cream')
    R(d,(18,33+bob,21,37+bob),'wood_sh'); R(d,(19,34+bob,20,35+bob),'cinnabar')
    # Chalk-colored dashes are paint smudges, not a mandatory weathering gimmick.
    D(d,(8,33+bob),'cream_sh'); D(d,(21,31+bob),'cream_sh')

def render(direction='down', frame=0):
    assert direction in DIRECTIONS and frame in range(4)
    image,d = canvas()
    sign_back(d,direction,frame)
    draw_body(d,direction,frame)
    draw_head(d,direction,frame)
    return image

CHARACTER = {
    'id':'mutang', 'name':'木棠', 'role':'旧招牌描字人',
    'subtitle':'褪色的店名不急着盖掉，她先把新字写在背面。',
    'description':'她沿街替小店描补招牌。斜背的旧木牌比她的身体更宽，边缘留着上一层蓝绿漆，反面才是刚描好的朱砂色小字；腰间的短笔、粉笔和颜料匣分别处理描线、定位与补色。她走路时会下意识扶住肩带，遇到旧字便停下来多看一会。',
    'palette':C,
    'traits':['斜背旧招牌 / 不对称短发结 / 微微前倾的步态','褪色蓝绿旧漆 / 朱砂新字 / 短笔与粉笔匣'],
}

def generate():
    OUT.mkdir(parents=True, exist_ok=True)
    sheet = Image.new('RGBA',(128,192),(0,0,0,0))
    views = Image.new('RGBA',(128,48),(0,0,0,0))
    for row,direction in enumerate(DIRECTIONS):
        for frame in range(4):
            im = render(direction,frame)
            sheet.alpha_composite(im,(frame*32,row*48))
            if frame == 0: views.alpha_composite(im,(row*32,0))
    sheet.save(OUT/'mutang-sheet.png', optimize=True)
    views.save(OUT/'mutang-views.png', optimize=True)
    render('down',0).save(OUT/'mutang.png', optimize=True)
    anim=[]
    for frame in (0,1,0,3):
        bg=Image.new('RGBA',SIZE,'#e8ead8'); bg.alpha_composite(render('down',frame))
        anim.append(bg.convert('RGB').resize((128,192),Image.Resampling.NEAREST))
    contact=Image.new('RGB',(512,192))
    for i,im in enumerate(anim): contact.paste(im,(i*128,0))
    pal=contact.quantize(colors=96)
    frames=[im.quantize(palette=pal,dither=Image.Dither.NONE) for im in anim]
    frames[0].save(OUT/'mutang-walk.gif',save_all=True,append_images=frames[1:],duration=160,loop=0,disposal=2,optimize=False)
    metadata={k:v for k,v in CHARACTER.items() if k!='palette'}
    metadata.update({'frameSize':[32,48],'origin':[0.5,1],'collection':'wave-05-study','assetBase':'wave-05/','sheet':'mutang-sheet.png','sheetSize':[128,192],'framePrefix':'resident-48-mutang-r1','directions':list(DIRECTIONS),'framesPerDirection':4,'walkSequence':[0,1,0,3],'runtimeIntegrated':False})
    (OUT/'characters.json').write_text(json.dumps([metadata],ensure_ascii=False,indent=2),encoding='utf-8')
    draw_board()
    print(f'Generated 木棠 study: {OUT}')

def draw_board():
    paper='#f3ecdd'; ink='#514c52'; muted='#837a6b'
    board=Image.new('RGB',(1480,1030),paper); d=ImageDraw.Draw(board)
    f_title=font(30,True); f_sub=font(16); f_head=font(19,True); f_small=font(13)
    d.text((32,24),'木棠  /  旧招牌描字人',fill=ink,font=f_title)
    d.text((34,70),'wave-05 · 原生 32×48 · 独立重绘，不沿用 wave-04 木匠学徒基模',fill=muted,font=f_sub)
    # Main native-res sprite on a quiet stage.
    d.rounded_rectangle((30,116,405,744),radius=10,fill='#fbf6ea',outline='#d8cdb9')
    d.text((52,135),'角色正面',fill=ink,font=f_head)
    im=render('down',0).resize((320,480),Image.Resampling.NEAREST)
    board.paste(im,(72,190),im)
    d.text((70,690),'旧牌斜背 · 身体前倾 · 手中短笔',fill=muted,font=f_small)
    # Four directional views.
    d.rounded_rectangle((430,116,1448,423),radius=10,fill='#fbf6ea',outline='#d8cdb9')
    d.text((454,135),'四向轮廓 / 原生像素 × 4',fill=ink,font=f_head)
    for i,direction in enumerate(DIRECTIONS):
        im=render(direction,0).resize((128,192),Image.Resampling.NEAREST)
        x=485+i*225
        board.paste(im,(x,174),im)
        d.text((x+44,370),{'down':'前','left':'左','right':'右','up':'后'}[direction],fill=muted,font=f_small)
    # Native 4x4 sheet; this is source structure, not a decorative mock.
    d.rounded_rectangle((430,446,954,999),radius=10,fill='#fbf6ea',outline='#d8cdb9')
    d.text((454,464),'四方向 × 四帧 / 128×192 帧表',fill=ink,font=f_head)
    enlarged=sheet=Image.open(OUT/'mutang-sheet.png').resize((384,576),Image.Resampling.NEAREST)
    board.paste(enlarged,(500,510),enlarged)
    d.text((454,964),'顺序：前 / 左 / 右 / 后；每向 0—3 帧',fill=muted,font=f_small)
    # Story and intentionally compact palette.
    d.rounded_rectangle((980,446,1448,999),radius=10,fill='#fbf6ea',outline='#d8cdb9')
    d.text((1004,464),'细节为什么在这里',fill=ink,font=f_head)
    story=[
        '旧招牌斜背：不是职业徽章，',
        '是她正在搬运、修补的东西。',
        '',
        '旧漆只在牌背露一角；正面',
        '留给新字。前后视图因此讲',
        '的是同一块牌子的两段时间。',
        '',
        '肩带让重心偏斜，行走帧里',
        '她会扶带，轮廓与动作相扣。',
    ]
    y=510
    for line in story:
        d.text((1004,y),line,fill=muted,font=f_small); y+=27
    d.text((1004,788),'主色 / 木色 / 新漆',fill=ink,font=f_small)
    colors=[C[k] for k in ('coat','hair','wood','wood_hi','old_paint','cinnabar','cream','gold')]
    for i,color in enumerate(colors):
        x=1004+(i%4)*94; y=820+(i//4)*47
        d.rounded_rectangle((x,y,x+66,y+29),radius=3,fill=color)
    d.text((1004,925),'米白与墨线接入小镇；朱砂只作',fill=muted,font=f_small)
    d.text((1004,949),'新补字的焦点，不把整人染成红色。',fill=muted,font=f_small)
    board.save(OUT/'mutang-design-board.png')

if __name__ == '__main__': generate()
