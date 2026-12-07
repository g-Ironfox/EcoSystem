"""Original ACGN-inspired additions to the existing Little Acre pixel-art source.
All game frames are native 32x32 RGBA; studies use 32x48 with the same strokes.
Run via generate_assets.py. No interpolation, antialiasing or external art.
"""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import json

CHARACTERS = [
    dict(id='xinghe', name='杏禾', subtitle='把春天穿在身上',
         description='杏棕短发、嫩叶发夹、鼠尾草绿衬衣与奶油白围裙。腰间的陶色细带和花篮，让温暖的颜色聚在身体中段。',
         hair='#b97e62', hair_light='#edbc8c', hair_shadow='#80584f',
         cloth='#7e9b78', light='#b0c39a', dark='#536e5d', accent='#d88870', eye='#7d9360'),
    dict(id='xiling', name='汐铃', subtitle='风会把信带到哪里',
         description='雾蓝侧马尾、麦黄色发带、短外套和浅色领巾。长短不对称的头发与斜挎邮包，构成轻快的斜线。',
         hair='#6f96a7', hair_light='#afd0d0', hair_shadow='#4d667f',
         cloth='#618d9a', light='#a1c2be', dark='#465f76', accent='#dfb96f', eye='#638f94'),
    dict(id='shuoye', name='朔野', subtitle='旧东西也有明亮的一面',
         description='深栗碎发、额前黄铜护目镜、琥珀色工装夹克。深色内搭留出安静的中心，袋口与卷袖集中表现手工质感。',
         hair='#635260', hair_light='#a18483', hair_shadow='#413e50',
         cloth='#c1965e', light='#e8c78b', dark='#8c694d', accent='#719a95', eye='#b28958'),
    dict(id='xingtai', name='星苔', subtitle='口袋里藏着一小片夜空',
         description='灰紫双辫、鼠尾草绿短披肩、奶油白裙摆和黄铜星扣。柔软的钟形外轮廓，与几处清楚的星形亮点相互呼应。',
         hair='#a596b6', hair_light='#d9c9d7', hair_shadow='#746c90',
         cloth='#7a947d', light='#afc0a0', dark='#526c65', accent='#e3c17d', eye='#8d77a5'),
]
INK='#514c52'; SKIN='#f3d0b1'; SKIN_LIGHT='#ffe4c5'; SKIN_SHADOW='#cf9d89'
CREAM='#f5e7c8'; CREAM_SHADE='#cbbb9e'; GOLD='#dfbb7c'
DIRECTIONS=('down','left','right','up')

class Pixels:
    """Place every line on the target grid rather than resizing the study image."""
    def __init__(self, height, flip=False):
        self.image=Image.new('RGBA',(32,height)); self.d=ImageDraw.Draw(self.image)
        self.height=height; self.flip=flip
    def xy(self,x,y):
        return (31-x if self.flip else x, round(y*(self.height-1)/47))
    def rect(self,box,c):
        a=self.xy(box[0],box[1]);b=self.xy(box[2],box[3])
        self.d.rectangle((min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])),fill=c)
    def poly(self,points,c): self.d.polygon([self.xy(x,y) for x,y in points],fill=c)
    def line(self,points,c,width=1): self.d.line([self.xy(x,y) for x,y in points],fill=c,width=width)
    def dot(self,x,y,c):self.d.point(self.xy(x,y),fill=c)


def star(p,x,y,c):
    p.poly([(x,y-2),(x+1,y-1),(x+3,y),(x+1,y+1),(x,y+3),(x-1,y+1),(x-3,y),(x-1,y-1)],c)
    p.dot(x,y,CREAM)


def render(c,direction='down',frame=0,height=32,*,pixel_factory=Pixels,face_renderer=None,detail_renderer=None):
    p=pixel_factory(height,flip=direction=='left'); r=p.rect;poly=p.poly;line=p.line;dot=p.dot
    back=direction=='up';side=direction in ('left','right')
    ci=c['id'];h=c['hair'];hl=c['hair_light'];hs=c['hair_shadow']
    cloth=c['cloth'];light=c['light'];dark=c['dark'];accent=c['accent']
    # Feet stay anchored at y=46 in the 48px study and y=30 in the game frame.
    for x,lift in [(10,frame==3),(19,frame==1)]:
        y=45-int(lift)*2
        r((x,38,x+3,y),'#666574' if ci in ('shuoye','xiling') else CREAM_SHADE)
        if ci in ('xinghe','xingtai'):r((x,40,x+3,43),CREAM)
        r((x-1,y-1,x+4,y+1),INK);r((x,y-1,x+3,y),'#9a7564')
        line([(x,y-1),(x+2,y-1)],'#d2ae86')
    # Hair behind shoulders gives each character a distinct silhouette.
    if ci=='xiling':
        poly([(23,7),(27,8),(28,12),(28,21),(30,24),(26,24),(23,21),(23,14)],hs)
        poly([(24,9),(26,10),(26,20),(28,22),(25,21)],h)
        line([(25,11),(25,18)],hl)
    if ci=='xingtai':
        for x in (6,24):
            poly([(x,15),(x+3,16),(x+2,27),(x+4,30),(x+1,31),(x-1,27)],hs)
            for y in (18,22,26):poly([(x,y),(x+2,y+1),(x+1,y+3),(x-1,y+2)],h)
            r((x-1,28,x+2,29),GOLD)
    # Clothing: four different cuts, sharing edge weight and cream highlights.
    if ci=='xinghe':
        poly([(10,22),(22,22),(25,26),(24,33),(21,35),(10,35),(7,31),(7,26)],INK)
        poly([(10,23),(22,23),(24,27),(22,33),(10,33),(8,30),(8,27)],cloth)
        r((8,26,11,29),light);r((21,26,24,29),light)
        poly([(12,27),(21,27),(24,40),(20,41),(16,40),(12,41),(9,40)],CREAM_SHADE)
        poly([(13,27),(20,27),(22,39),(17,39),(14,40),(11,39)],CREAM)
        r((12,24,13,29),CREAM);r((19,24,20,29),CREAM)
        r((10,30,23,31),accent)
        line([(14,34),(14,37),(18,37),(19,34)],'#bdc0a0')
        line([(15,35),(17,35)],cloth)
        if not back:
            # A small wicker basket keeps the side silhouette open.
            poly([(3,32),(9,32),(10,37),(8,39),(4,38)],'#8e6d51')
            r((4,33,8,36),'#dbb681');line([(4,34),(8,34)],'#f5d49b')
            line([(4,32),(4,30),(7,29),(9,31)],'#a17c58')
            dot(6,31,accent);dot(7,30,CREAM)
    elif ci=='xiling':
        poly([(10,22),(22,22),(25,26),(25,33),(22,34),(22,38),(9,38),(9,33),(7,31),(7,26)],INK)
        poly([(10,23),(22,23),(24,26),(23,34),(20,36),(11,35),(8,30),(8,27)],cloth)
        r((9,25,11,29),light);r((21,26,23,30),light)
        r((12,36,16,40),CREAM);r((18,36,21,40),CREAM_SHADE)
        line([(10,33),(16,34),(22,33)],light)
        if not back:
            poly([(11,23),(16,25),(21,23),(18,29),(15,28)],CREAM)
            poly([(16,25),(21,24),(19,30),(18,33),(16,29)],'#e9d7ae')
            line([(10,25),(23,35)],'#554f4b',2)
            line([(11,25),(23,34)],'#cfa875')
            r((22,32,28,39),'#765e50');r((23,33,27,37),'#c49a6b')
            r((22,32,28,34),accent);dot(25,35,CREAM)
        else:
            poly([(11,24),(21,24),(20,29),(12,29)],CREAM)
            line([(12,25),(20,25)],'#a3b9b1')
            line([(10,24),(23,35)],'#cfa875')
    elif ci=='shuoye':
        poly([(9,22),(23,22),(26,26),(25,34),(22,35),(23,40),(9,40),(10,35),(6,33),(7,26)],INK)
        poly([(9,23),(23,23),(25,27),(23,34),(21,35),(22,38),(10,38),(11,34),(8,32),(8,27)],cloth)
        r((13,24,19,36),'#576f70');r((14,25,17,34),'#7d9290')
        poly([(11,23),(14,24),(12,29),(10,27)],light)
        poly([(20,23),(18,25),(21,29),(23,27)],light)
        r((7,29,11,31),CREAM);r((22,29,25,31),CREAM)
        r((10,35,22,37),'#735d50');r((15,35,17,36),GOLD)
        line([(10,30),(12,30),(12,33),(10,33)],dark)
        line([(20,30),(22,30),(22,33),(20,33)],dark)
        line([(10,30),(12,30)],light);line([(20,30),(22,30)],light)
        if not back:poly([(22,36),(24,37),(24,41),(22,40),(21,42),(20,38)],'#c78070')
        if back:
            r((13,24,19,34),cloth);line([(15,25),(15,33)],light)
            line([(11,27),(21,27)],dark)
    else:
        # Bell-like cape, inset pale tunic and three large cloth planes.
        poly([(11,22),(21,22),(22,32),(24,40),(20,41),(16,40),(11,41),(8,39),(11,32)],CREAM_SHADE)
        poly([(12,25),(20,25),(21,33),(22,39),(17,39),(12,40),(10,38)],CREAM)
        line([(13,35),(12,38)],'#dbceae');line([(19,35),(20,38)],'#dbceae')
        poly([(10,21),(22,21),(25,26),(28,33),(24,34),(19,32),(16,34),(12,32),(7,34),(4,32),(8,25)],dark)
        poly([(11,22),(21,22),(24,26),(26,31),(22,31),(18,29),(16,32),(12,30),(7,32),(9,25)],cloth)
        poly([(10,24),(13,23),(11,29),(7,31)],light)
        line([(22,25),(25,31)],'#92ab8d')
        if back:
            poly([(12,22),(20,22),(21,26),(18,30),(14,29),(11,26)],light)
        else:
            poly([(12,22),(16,24),(20,22),(19,25),(16,26),(13,25)],CREAM)
            star(p,16,26,GOLD)
            line([(20,31),(24,36)],'#ac9471');r((23,35,27,40),'#6b7268')
            r((24,36,27,38),'#a4ac90');dot(25,37,GOLD)
    # Hands remain separate from hems and bags.
    for x in (7,23):
        r((x,31,x+2,34),SKIN_SHADOW);r((x,31,x+1,33),SKIN)
    # Main hair volume and the face plane, lit from upper left.
    shape=[(7,9),(9,4),(13,2),(20,2),(24,5),(26,10),(25,19),(23,22),(9,21),(6,17)]
    if ci=='shuoye':shape=[(5,9),(8,5),(8,2),(12,3),(15,0),(18,3),(23,2),(23,5),(26,7),(25,15),(23,21),(9,21),(7,16)]
    if ci=='xinghe':shape=[(6,9),(9,4),(14,2),(21,3),(24,6),(26,11),(26,20),(23,23),(20,20),(10,22),(6,19)]
    poly(shape,hs)
    poly([(8,10),(10,5),(15,3),(20,3),(23,6),(24,11),(23,18),(10,18),(8,15)],h)
    if face_renderer is not None:
        face_renderer(p,c,side,back)
    elif not back:
        poly([(11,10),(21,10),(24,13),(23,18),(20,22),(14,22),(10,19),(9,14)],SKIN_SHADOW)
        poly([(11,10),(20,10),(23,13),(22,18),(19,21),(14,21),(11,18),(10,14)],SKIN)
        line([(12,12),(20,12)],SKIN_LIGHT)
        # Faces stay frontal in every direction; only the body turns.
        for x in (12,19):
            # A light sclera, iris and one lit pixel make readable anime eyes.
            r((x,13,x+2,16),CREAM)
            r((x+1,14,x+2,17),c['eye'])
            line([(x,13),(x+2,13)],hs)
            dot(x+2,14,INK);dot(x+1,14,CREAM)
        dot(11,18,'#e4a59a');dot(22,18,'#e4a59a')
        line([(16,20),(18,20)],'#ae7870')
    # Hair panels and accessories are cut per character, rather than recolored.
    if back:
        poly([(9,7),(13,4),(21,5),(24,10),(23,18),(20,22),(11,21),(8,16)],h)
        poly([(10,7),(14,5),(18,5),(16,8),(11,9)],hl)
        line([(11,12),(12,18),(15,20)],hs)
        line([(21,9),(21,17)],hs)
    else:
        if ci=='xinghe':
            poly([(8,9),(11,5),(18,4),(22,6),(24,11),(23,14),(20,11),(17,9),(14,12),(11,11),(9,14)],h)
            poly([(10,7),(14,5),(18,5),(16,7),(12,8)],hl)
            line([(9,12),(8,17),(10,19)],'#d69d76')
        elif ci=='xiling':
            poly([(8,10),(11,5),(19,4),(23,7),(24,13),(21,12),(19,8),(17,11),(14,12),(12,15),(11,11),(9,14)],h)
            poly([(10,7),(13,5),(19,5),(17,7),(13,8)],hl)
            line([(9,11),(9,17)],hl)
        elif ci=='shuoye':
            poly([(7,10),(10,5),(14,6),(17,3),(22,5),(25,9),(22,9),(23,13),(19,10),(18,13),(15,10),(12,12),(10,11),(8,15)],h)
            line([(10,7),(13,6),(15,7)],hl);line([(18,6),(21,7)],hl)
        else:
            poly([(8,10),(10,5),(16,3),(22,5),(24,10),(23,14),(20,13),(18,10),(15,12),(13,10),(10,13),(9,17)],h)
            poly([(10,7),(13,5),(19,5),(17,7),(13,8)],hl)
            line([(23,10),(23,16)],hl)
    if ci=='xinghe':
        # Two folded leaves, one brass center: common plant motif.
        poly([(6,9),(5,5),(8,5),(10,8),(12,6),(13,9),(9,11)],'#577958')
        poly([(6,6),(8,6),(9,9),(7,8)],'#b9cf8f')
        poly([(10,9),(12,7),(12,9)],'#e2d99d');dot(9,10,GOLD)
    elif ci=='xiling':
        poly([(24,10),(27,8),(28,10),(26,12),(28,14),(26,15),(23,12)],accent)
        dot(25,11,CREAM)
        line([(26,15),(27,18)],'#f0dca4')
    elif ci=='shuoye':
        line([(8,8),(24,8)],'#997b58',2)
        for x in (10,18):
            r((x-1,6,x+4,10),'#4c4e55');r((x,6,x+3,9),GOLD)
            r((x+1,7,x+2,9),'#809f9d');dot(x+1,7,CREAM)
    else:
        if not side:star(p,23,10,GOLD)
        else:dot(24,11,GOLD)
    if detail_renderer is not None:
        detail_renderer(p,c,side,back)
    # Walk bob shifts the upper body while the independent feet stay grounded.
    if frame in (1,3):
        upper=p.image.crop((0,0,32,p.xy(0,39)[1]))
        cut=ImageDraw.Draw(p.image);cut.rectangle((0,0,31,upper.height-1),fill=(0,0,0,0))
        p.image.alpha_composite(upper,(0,1))
    return p.image


def font(size,bold=False):
    for file in ([Path('C:/Windows/Fonts/msyhbd.ttc')] if bold else [])+[Path('C:/Windows/Fonts/msyh.ttc')]:
        if file.exists():return ImageFont.truetype(str(file),size)
    return ImageFont.load_default(size=size)


def generate_characters(assets, public):
    out=public/'characters';out.mkdir(parents=True,exist_ok=True)
    (out/'studies').mkdir(exist_ok=True)
    metadata=[]
    for c in CHARACTERS:
        sheet=Image.new('RGBA',(128,128));views=Image.new('RGBA',(128,32))
        study=render(c,height=48);study.save(out/'studies'/f"{c['id']}.png",optimize=True)
        for row,direction in enumerate(DIRECTIONS):
            for frame in range(4):
                image=render(c,direction,frame)
                assets[f"resident-{c['id']}-{direction}-{frame}"]=image
                sheet.alpha_composite(image,(frame*32,row*32))
                if frame==0:views.alpha_composite(image,(row*32,0))
        sheet.save(out/f"{c['id']}-sheet.png",optimize=True)
        views.save(out/f"{c['id']}-views.png",optimize=True)
        # All frames share one explicit palette, preventing GIF palette flicker.
        display=[]
        for frame in (0,1,0,3):
            image=Image.new('RGBA',(32,32),'#e9ead9')
            image.alpha_composite(render(c,'down',frame))
            display.append(image.convert('RGB').resize((128,128),Image.Resampling.NEAREST))
        shared=Image.new('RGB',(128*len(display),128))
        for i,image in enumerate(display):shared.paste(image,(i*128,0))
        palette=shared.quantize(colors=64)
        gif=[im.quantize(palette=palette,dither=Image.Dither.NONE) for im in display]
        gif[0].save(out/f"{c['id']}-walk.gif",save_all=True,append_images=gif[1:],duration=160,loop=0,disposal=2,optimize=False)
        metadata.append({**c,'frameSize':[32,32],'studySize':[32,48],'origin':[0.5,1],
                         'sheet':f"{c['id']}-sheet.png",'directions':list(DIRECTIONS),
                         'framesPerDirection':4,'walkSequence':[0,1,0,3]})
    (out/'characters.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    make_previews(assets,out,public)
    make_gallery(out,metadata)


def make_previews(assets,out,public):
    titlefont=font(29,True);namefont=font(24,True);bodyfont=font(15);smallfont=font(13)
    board=Image.new('RGB',(1280,1000),'#f1ead9');d=ImageDraw.Draw(board)
    d.text((36,25),'小镇住民 / 四位原创角色',font=titlefont,fill=INK)
    d.text((38,72),'同一片草地上的不同性格：发型、衣服形状与随身小物共同构成辨识度。',font=bodyfont,fill='#7b756a')
    for i,c in enumerate(CHARACTERS):
        x=28+i*310
        d.rounded_rectangle((x,120,x+294,863),radius=8,fill='#faf5e8',outline='#d7ccba')
        d.text((x+20,139),f"0{i+1}  {c['name']}",font=namefont,fill=INK)
        d.text((x+20,179),c['subtitle'],font=smallfont,fill=c['dark'])
        d.ellipse((x+64,435,x+228,455),fill='#d5dac1')
        study=render(c,height=48).resize((160,240),Image.Resampling.NEAREST)
        board.paste(study,(x+67,213),study)
        d.text((x+20,479),'细节稿 32×48 / 5倍显示',font=smallfont,fill='#8b816e')
        for j,col in enumerate((c['hair_shadow'],c['hair'],c['hair_light'],c['cloth'],c['accent'],CREAM)):
            d.rounded_rectangle((x+22+j*43,515,x+54+j*43,535),radius=3,fill=col)
        # Two lines of visual traits stay on the card; full rationale is in the notes.
        traits={
            'xinghe':['短发 · 叶片发夹 · 奶油色围裙','陶色细腰带 / 花篮 / 折叶刺绣'],
            'xiling':['侧马尾 · 麦黄发带 · 浅色领巾','雾蓝短外套 / 斜线肩带 / 邮包'],
            'shuoye':['碎发 · 黄铜护目镜 · 卷袖','琥珀工装 / 深色内搭 / 红棕手巾'],
            'xingtai':['双辫 · 星扣 · 鼠尾草绿披肩','钟形衣摆 / 灰紫发色 / 小册包'],
        }[c['id']]
        for j,text in enumerate(traits):d.text((x+19,564+j*25),text,font=smallfont,fill='#756e63')
        d.line((x+19,628,x+275,628),fill='#ded5c6')
        d.text((x+19,648),'游戏素材 32×32 / 四方向',font=bodyfont,fill=INK)
        for j,direction in enumerate(DIRECTIONS):
            im=render(c,direction).resize((64,64),Image.Resampling.NEAREST)
            board.paste(im,(x+18+j*65,690),im)
        d.text((x+19,783),'16帧 / 透明PNG / 脚底锚点一致',font=smallfont,fill='#8b816e')
        d.text((x+19,811),'帧序 0 → 1 → 0 → 3',font=smallfont,fill='#8b816e')
    d.text((38,899),'轮廓先被看见，材质随后出现。',font=namefont,fill=INK)
    d.text((39,944),'统一的奶油白、黄铜细节和柔和暗边，让不同发色与服装仍属于同一个田园世界。',font=bodyfont,fill='#7b756a')
    board.save(out/'lineup.png',optimize=True)
    # Same scene objects and base tiles as the game, composited at their real pixel scale.
    scene=Image.new('RGBA',(448,224),'#93b879')
    for y in range(7):
        for x in range(14):scene.alpha_composite(assets[f'grass-{(x*3+y*5)%8}'],(x*32,y*32))
    for y in (4,5):
        for x in range(14):scene.alpha_composite(assets['path-'+str(10+(4 if y==4 else 1))],(x*32,y*32))
    scene.alpha_composite(Image.open(public/'cottage.png'),(13,5))
    for tree,x,y in [('oak',174,12),('apple',346,11)]:scene.alpha_composite(Image.open(public/f'tree-{tree}.png'),(x,y))
    for x,y,name in [(145,85,'daisies'),(312,89,'poppies'),(295,100,'fence'),(328,100,'fence'),(366,108,'mailbox'),(19,105,'sunflowers'),(288,181,'bush'),(48,185,'rock')]:
        scene.alpha_composite(assets[name],(x,y))
    for x,c in zip((111,177,243,309),CHARACTERS):
        scene.alpha_composite(assets['shadow'],(x,149))
        scene.alpha_composite(render(c),(x,147))
    # The original farmer remains a scale reference on the left.
    scene.alpha_composite(assets['farmer-0-down-0'],(39,147))
    scene.resize((1344,672),Image.Resampling.NEAREST).convert('RGB').save(out/'in-world.png',optimize=True)


def make_gallery(out,characters):
    cards=[]
    for c in characters:
        cards.append(f'''<article><div class="study"><img src="studies/{c['id']}.png" width="160" height="240" alt="{c['name']}全身细节稿"></div><h2>{c['name']}</h2><h3>{c['subtitle']}</h3><p>{c['description']}</p><div class="samples"><img src="{c['id']}-walk.gif" width="128" height="128" alt="{c['name']}原生32像素行走预览"><div><span>原生游戏尺寸</span><img src="../tiles/resident-{c['id']}-down-0.png" width="32" height="32" alt="{c['name']}原尺寸"></div></div><img class="views" src="{c['id']}-views.png" width="256" height="64" alt="{c['name']}前左后右四方向"><a href="{c['id']}-sheet.png" download>保存透明 PNG 帧表 ↗</a></article>''')
    html='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>小镇住民 · Little Acre</title><style>
:root{font-family:system-ui,'Microsoft YaHei',sans-serif;color:#514c52;background:#f1ead9}*{box-sizing:border-box}body{margin:0}main{max-width:1320px;padding:36px 28px 64px;margin:auto}header{display:flex;justify-content:space-between;align-items:center;gap:20px}a{color:#526c65;text-underline-offset:5px}h1{font-size:32px;letter-spacing:.02em;margin:28px 0 10px}.intro{max-width:760px;line-height:1.9;color:#79746b}.eyebrow{font-size:11px;letter-spacing:.18em;color:#9c8b6f}img{image-rendering:pixelated;max-width:100%;object-fit:contain}.world{display:block;width:100%;height:auto;border:1px solid #c3c9a7;margin:30px 0 12px}.caption{color:#8b816e;font-size:13px;margin-bottom:32px}.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:18px}article{background:#faf5e8;border:1px solid #d7ccba;border-radius:8px;padding:16px}.study{display:flex;align-items:end;justify-content:center;height:268px;background:#e9ead9;border-radius:4px}h2{font-size:24px;margin:20px 0 5px}h3{font-weight:500;font-size:13px;color:#8c826c;margin:0}article p{font-size:13px;line-height:1.9;min-height:126px;color:#79746b}.samples{display:flex;align-items:center;justify-content:space-between;border-top:1px solid #ded5c6;padding-top:15px}.samples div{display:grid;gap:10px;justify-items:center;font-size:11px;color:#8b816e}.views{display:block;width:256px;height:auto;margin:16px auto}article a{font-size:12px}footer{margin-top:32px;border-top:1px solid #d7ccba;padding-top:20px;font-size:13px;line-height:1.9;color:#79746b}@media(max-width:1000px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}article p{min-height:75px}}@media(max-width:560px){main{padding:24px 16px}.grid{grid-template-columns:1fr}h1{font-size:26px}.world{min-height:190px;object-fit:cover;object-position:center}.study{height:260px}article p{min-height:0}}a:focus-visible{outline:3px solid #c1965e;outline-offset:4px}
</style><main><header><span class="eyebrow">LITTLE ACRE / RESIDENT STUDIES 01</span><a href="../index.html">返回素材图鉴</a></header><h1>同一个小镇，四种性格。</h1><p class="intro">沿用原来的俯视像素画风，把 ACGN 的表情、发型和服饰细节带进田园。先读出人物轮廓，再看见布料、发带和随身小物；奶油白、黄铜色与柔和暗边把四人连在一起。</p><img class="world" src="in-world.png" width="1344" height="672" alt="原有木屋和树木场景中的四位新角色"><p class="caption">实际 32×32 素材合成 · 左起为原农夫、杏禾、汐铃、朔野、星苔 · 3倍整数放大</p><div class="grid">'''+''.join(cards)+'''</div><footer>细节稿为 32×48，原生游戏帧为 32×32；两种尺寸分别落像素，没有用缩图替代游戏素材。每人提供四方向 × 四帧与透明 PNG 帧表。<br><a href="lineup.png">查看角色设定总览</a> · <a href="characters.json">查看素材索引</a></footer></main></html>'''
    (out/'index.html').write_text(html,encoding='utf-8')
