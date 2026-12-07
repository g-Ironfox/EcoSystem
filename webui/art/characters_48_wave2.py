"""Second resident collection. Native 32x48 pixel paths in the existing art system."""
from PIL import Image, ImageDraw
import json
from characters import DIRECTIONS, Pixels, font, CREAM, CREAM_SHADE, GOLD, INK

CHARACTERS_02=[
 dict(id='lisui',name='栗穗',subtitle='新烤的香气，沿小路散开',
      description='麦金色盘发藏在奶油头巾下，砖红长围裙收成细腰，蓬松袖口露出浅色衬衣。小面包篮与围裙上的麦穗绣线呼应。',
      hair='#c09a62',hair_light='#edce91',hair_shadow='#886c51',cloth='#b77565',light='#e2a58a',dark='#80584f',accent='#96ad89',eye='#8a8d5c',skin='#f2ceb0'),
 dict(id='chengyu',name='澄雨',subtitle='听见雨落在叶子上',
      description='墨绿短发藏在麦黄色兜帽里，直身雨衣配灰蓝卷边与深色短靴。衣襟只留三枚纽扣，合拢的小伞成为一道细长的轮廓。',
      hair='#56827a',hair_light='#9ab7a0',hair_shadow='#3d5e5e',cloth='#d5b770',light='#f2d99a',dark='#9a8056',accent='#6b9299',eye='#718d8a',skin='#edc6a9'),
 dict(id='feixian',name='绯弦',subtitle='风在琴弦上停了一会儿',
      description='低束的绯棕长发、宽袖浅衬衣与灰蓝马甲，把轮廓拉得轻而修长。细领结与梨形小弦琴，给安静的衣服留下一处节奏。',
      hair='#936873',hair_light='#c89a91',hair_shadow='#624e61',cloth='#697e91',light='#a3b3bc',dark='#48576d',accent='#d4af75',eye='#94734e',skin='#ddb090'),
 dict(id='lingsha',name='铃砂',subtitle='把手边的小事慢慢做完',
      description='浅灰卷发、细圆眼镜、交叠的青瓷色工作衫与宽裤。暖陶色束带收住袖口和腰线，侧边的画笔布卷显出温和的手工气息。',
      hair='#c4c3b8',hair_light='#eee4cc',hair_shadow='#8e9295',cloth='#6d9994',light='#a6c0af',dark='#4b706d',accent='#bd8868',eye='#7a8992',skin='#f1cdb1'),
]


def star_leaf(p,x,y):
    p.poly([(x,y+2),(x-2,y),(x-2,y-2),(x,y-1),(x+1,y+1),(x+3,y-1),(x+3,y+1)],'#b9c794')
    p.dot(x+1,y+2,GOLD)


def render_new(c,direction='down',frame=0):
    p=Pixels(48,flip=direction=='left');r=p.rect;poly=p.poly;line=p.line;dot=p.dot
    back=direction=='up';side=direction in ('left','right');cid=c['id']
    hair=c['hair'];hl=c['hair_light'];hs=c['hair_shadow']
    cloth=c['cloth'];light=c['light'];dark=c['dark'];accent=c['accent'];skin=c['skin']
    skin_s='#bd9481' if cid=='feixian' else '#c99d88'
    # The same boot baseline as the first collection, including moving frames.
    for x,lift in ((10,frame==3),(19,frame==1)):
        foot=45-2*int(lift)
        r((x,37,x+3,foot),'#6c7077' if cid in ('chengyu','feixian') else CREAM_SHADE)
        if cid=='lisui':r((x,40,x+3,43),CREAM)
        if cid=='lingsha':r((x-1,37,x+4,43),'#c9c6ac');line([(x,39),(x,42)],'#eee2c3')
        r((x-1,foot-2,x+4,foot+1),INK)
        r((x,foot-2,x+3,foot),'#64767b' if cid=='chengyu' else '#9f7c64')
        line([(x,foot-2),(x+2,foot-2)],'#a7b4a2' if cid=='chengyu' else '#d9b88b')
    # Rear hair and outer silhouettes come before the shoulders.
    if cid=='feixian':
        poly([(20,12),(24,14),(25,20),(24,26),(26,31),(24,33),(20,30),(20,20)],hs)
        poly([(22,16),(23,18),(23,27),(24,30),(22,28)],hair)
        line([(23,20),(23,25)],hl)
    if cid=='lisui':
        poly([(22,10),(26,10),(28,14),(27,20),(24,22),(21,19)],hs)
        poly([(24,12),(26,13),(26,18),(24,20),(22,17)],hair)
        line([(24,13),(25,16),(24,18)],hl)
    if cid=='chengyu':
        # Tall hood joins the collar, rather than floating over the head.
        poly([(6,9),(9,3),(14,1),(21,2),(25,6),(27,12),(26,23),(22,26),(10,26),(5,21)],dark)
        poly([(7,9),(10,4),(15,2),(21,3),(24,7),(25,13),(24,23),(10,24),(6,20)],cloth)
        line([(9,8),(11,5),(15,4),(20,4)],light)
    # Independent garment cuts: gathered pinafore, straight coat, open vest, wrap.
    if cid=='lisui':
        poly([(10,22),(22,22),(25,25),(26,30),(23,32),(10,32),(6,30),(7,25)],INK)
        poly([(10,23),(22,23),(24,25),(25,29),(22,30),(9,30),(7,28),(8,25)],CREAM)
        r((8,28,11,30),'#c9bea4');r((22,28,25,30),'#c9bea4')
        poly([(12,26),(20,26),(23,39),(25,41),(21,42),(17,41),(12,42),(8,41),(11,34)],dark)
        poly([(13,26),(19,26),(22,38),(23,40),(19,40),(15,41),(10,40),(12,34)],cloth)
        line([(12,35),(11,39)],light);line([(20,35),(21,39)],'#9c655a')
        for x in (12,19):r((x,23,x+1,29),cloth)
        r((10,30,23,31),CREAM);line([(11,30),(21,30)],'#fff1d4')
        if not back:
            r((14,34,19,38),dark);r((14,34,18,37),light)
            line([(16,35),(16,37)],CREAM);dot(15,35,CREAM);dot(17,36,CREAM)
            # Basket has a curved handle, two loaves and a quiet woven face.
            line([(3,33),(3,30),(5,29),(8,30),(9,33)],'#8c7156')
            poly([(2,33),(10,33),(9,39),(4,39)],'#84664b')
            r((3,33,9,37),'#c9a474');line([(4,35),(8,35)],'#f0cc91')
            poly([(3,32),(4,30),(6,30),(7,33)],'#e1bb79');dot(4,31,CREAM)
            poly([(7,33),(7,31),(9,31),(10,33)],'#d3a66c')
        else:
            r((12,26,20,29),CREAM)
            line([(12,24),(20,29)],cloth);line([(20,24),(12,29)],cloth)
            poly([(14,31),(16,32),(14,34),(12,33)],CREAM)
            poly([(17,32),(20,31),(20,34),(18,34)],CREAM)
    elif cid=='chengyu':
        poly([(10,22),(22,22),(25,26),(25,33),(22,34),(24,40),(9,40),(10,34),(6,32),(7,26)],INK)
        poly([(10,23),(22,23),(24,27),(23,32),(21,33),(22,38),(11,39),(12,33),(8,31),(8,27)],cloth)
        line([(10,25),(9,29)],light);line([(12,38),(21,38)],light)
        r((7,29,11,31),accent);r((22,29,25,31),accent)
        if not back:
            poly([(11,23),(16,25),(21,23),(19,28),(16,27),(13,28)],accent)
            line([(16,27),(16,37)],dark)
            for y in (29,33,36):dot(18,y,CREAM)
            line([(11,33),(14,33),(14,35)],dark)
            # Folded umbrella: long narrow silhouette and warm hooked handle.
            line([(27,29),(28,27),(30,28),(29,31)],'#836c56')
            poly([(28,30),(30,33),(30,42),(28,44),(26,42),(27,33)],'#495c70')
            line([(28,32),(28,41)],'#86a1a2');r((27,35,30,36),accent)
        else:
            poly([(10,23),(22,23),(22,27),(17,29),(11,27)],accent)
            line([(13,29),(13,36)],light)
    elif cid=='feixian':
        poly([(10,22),(22,22),(25,26),(26,31),(23,34),(21,33),(11,33),(8,34),(5,31),(7,25)],INK)
        poly([(10,23),(22,23),(24,26),(25,30),(23,32),(20,31),(11,31),(8,32),(6,30),(8,26)],CREAM)
        line([(7,28),(8,30),(10,30)],'#d5c3ab');r((6,31,10,32),CREAM_SHADE)
        r((22,31,25,32),CREAM_SHADE)
        poly([(11,23),(15,24),(19,24),(22,23),(22,36),(19,39),(16,37),(12,39),(10,36)],dark)
        poly([(11,24),(14,25),(14,35),(11,37)],cloth)
        poly([(19,25),(21,24),(21,36),(18,37),(17,35)],cloth)
        r((15,25,17,35),CREAM);line([(13,26),(12,33)],light)
        r((10,38,22,40),'#77737b');line([(16,39),(16,43)],'#555969')
        if not back:
            poly([(12,23),(16,25),(20,23),(18,28),(16,26),(14,28)],CREAM)
            r((15,25,17,26),hs);line([(16,26),(14,30)],hair)
            line([(22,24),(24,33)],'#b7986b')
            # A five-pixel neck, pear-shaped sound box and a one-pixel string.
            poly([(25,28),(27,28),(27,33),(29,35),(29,39),(27,42),(23,41),(21,38),(22,35),(25,33)],'#775447')
            poly([(24,35),(27,34),(28,36),(28,39),(26,41),(23,39),(23,36)],'#d1a879')
            r((25,28,26,35),'#a57b53');line([(26,28),(26,39)],CREAM_SHADE)
            r((24,36,26,38),'#76584a');dot(25,37,'#453f45');dot(27,39,CREAM)
        else:
            r((12,24,20,36),cloth);line([(16,26),(16,35)],dark)
            line([(11,34),(20,34)],light)
    else:
        poly([(10,22),(22,22),(26,26),(25,33),(21,35),(22,38),(10,38),(10,34),(6,32),(6,26)],INK)
        poly([(10,23),(22,23),(25,26),(24,31),(21,33),(21,36),(11,37),(12,33),(7,31),(7,26)],cloth)
        poly([(11,23),(16,26),(20,23),(21,25),(13,31),(11,29)],light)
        line([(20,25),(12,32)],CREAM)
        r((6,29,10,31),CREAM_SHADE);r((22,29,25,31),CREAM_SHADE)
        r((10,33,22,35),accent);line([(11,33),(21,33)],'#e0b38b')
        if not back:
            poly([(21,34),(24,34),(25,38),(22,40),(21,37)],'#946b59')
            r((24,33,29,39),'#b0aa86');line([(25,34),(25,38)],CREAM)
            for x,h in ((25,29),(27,28),(29,30)):
                line([(x,h),(x,35)],'#87664d');dot(x,h,'#5b766b')
        else:
            r((11,25,21,30),cloth);line([(13,25),(13,31)],light)
            poly([(16,34),(19,35),(16,37),(14,35)],accent)
    # Hands are small independent planes, not details painted onto garments.
    for x in (7,23):
        r((x,32,x+2,34),skin_s);r((x,32,x+1,33),skin)
    # Each hairstyle has its own perimeter and parting.
    shape=[(7,9),(9,5),(14,2),(21,3),(25,7),(26,12),(24,20),(20,23),(11,22),(7,18)]
    if cid=='lisui':shape=[(7,9),(10,5),(15,3),(22,5),(25,10),(24,20),(20,23),(11,22),(7,18)]
    if cid=='chengyu':shape=[(9,10),(12,6),(19,5),(23,9),(24,15),(22,22),(12,23),(9,19)]
    if cid=='feixian':shape=[(6,9),(8,5),(14,2),(21,3),(25,7),(25,17),(23,20),(10,21),(6,17)]
    if cid=='lingsha':shape=[(6,10),(7,7),(10,7),(10,4),(14,4),(16,2),(21,3),(22,5),(25,6),(25,10),(27,12),(25,17),(24,20),(21,23),(10,22),(7,19),(7,15),(5,13)]
    poly(shape,hs)
    poly([(9,10),(10,6),(15,4),(20,4),(23,8),(24,13),(22,19),(11,20),(8,16)],hair)
    if not back:
        poly([(11,10),(21,10),(24,13),(23,18),(20,22),(14,22),(10,19),(9,14)],skin_s)
        poly([(11,10),(20,10),(23,13),(22,18),(19,21),(14,21),(11,18),(10,14)],skin)
        line([(12,12),(20,12)],'#ffe0be' if cid!='feixian' else '#edc4a1')
        # Faces stay frontal in every direction; only the body turns.
        for x in (12,19):
            r((x,13,x+2,17),CREAM);r((x+1,14,x+2,17),c['eye'])
            line([(x,13),(x+2,13)],hs);r((x+2,15,x+2,16),INK);dot(x+1,14,'#fff3dd')
        dot(11,18,'#e2a59b');dot(22,18,'#e2a59b')
        line([(16,20),(18,20)],'#ad7974')
    if back:
        poly([(9,8),(12,5),(20,5),(24,10),(23,18),(20,22),(11,21),(8,17)],hair)
        poly([(11,7),(14,5),(19,5),(16,8),(12,9)],hl)
        line([(11,12),(12,18),(15,20)],hs);line([(21,9),(22,16)],hs)
    else:
        if cid=='lisui':
            poly([(8,10),(10,6),(15,4),(21,6),(24,11),(22,14),(20,11),(16,12),(14,10),(11,14),(10,11),(8,15)],hair)
            line([(10,8),(13,6),(17,6)],hl)
            line([(8,14),(9,17)],hl)
        elif cid=='chengyu':
            poly([(10,10),(12,7),(19,6),(22,9),(23,13),(20,12),(18,10),(16,13),(13,11),(11,15)],hair)
            line([(12,9),(15,7),(19,7)],hl)
        elif cid=='feixian':
            poly([(7,10),(10,5),(16,3),(22,5),(25,9),(22,12),(20,10),(18,8),(16,10),(14,13),(12,11),(9,16),(8,13)],hair)
            poly([(10,7),(14,5),(18,5),(15,7),(12,8)],hl)
            line([(23,10),(23,16)],hl)
        else:
            poly([(7,10),(9,7),(13,6),(14,4),(19,4),(22,7),(24,9),(25,13),(23,13),(21,10),(18,12),(17,9),(14,11),(11,10),(10,14),(8,13)],hair)
            line([(10,8),(13,7),(14,8)],hl)
            line([(17,6),(20,6),(21,8)],hl)
            line([(8,16),(10,18)],hl)
    # The headwear is structural: a tied scarf, an actual hood, or spectacles.
    if cid=='lisui':
        poly([(7,9),(8,5),(12,2),(19,2),(23,5),(24,8),(20,7),(17,5),(13,5),(10,8)],'#cbbd9f')
        poly([(8,7),(10,4),(13,3),(19,3),(22,6),(19,6),(16,4),(13,5),(10,8)],CREAM)
        if back:
            r((10,9,22,14),CREAM)
            poly([(14,15),(17,17),(14,20),(12,18)],CREAM)
            poly([(17,17),(20,15),(22,18),(19,20)],CREAM)
        else:
            poly([(7,10),(10,10),(10,13),(8,12)],accent)
    elif cid=='chengyu':
        if back:
            poly([(7,9),(10,4),(15,2),(21,3),(24,7),(25,13),(24,21),(19,25),(12,23),(8,19)],cloth)
            line([(10,7),(13,4),(20,4)],light)
            line([(21,8),(22,16),(19,21)],dark)
        else:
            line([(8,10),(10,6),(14,4),(20,4),(23,8)],light)
            line([(9,11),(9,19),(12,22)],'#eed093')
            line([(24,12),(24,19),(22,22)],dark)
    elif cid=='feixian':
        r((23,19,25,20),accent);line([(25,20),(27,23)],'#ddbf87')
        if not back:dot(23,18,GOLD)
    else:
        if not back:
            # Four-pixel lenses leave the iris visible inside each thin frame.
            # Keep both glasses lenses and the bridge visible in every
            # direction so side-facing bodies still have a frontal face.
            for x in (11,19):
                line([(x,14),(x+3,14),(x+3,18),(x+2,19),(x,18),(x,14)],'#8b7965')
                dot(x,14,CREAM)
            line([(15,16),(18,16)],'#8b7965')
        star_leaf(p,24,9)
    # Leg lifts and a one-pixel torso bob are separate, so contact feet do not slide.
    if frame in (1,3):
        upper=p.image.crop((0,0,32,39))
        ImageDraw.Draw(p.image).rectangle((0,0,31,38),fill=(0,0,0,0))
        p.image.alpha_composite(upper,(0,1))
    return p.image


def generate_wave2(assets,public,originals,render_original):
    out=public/'characters'/'48'/'wave-02';out.mkdir(parents=True,exist_ok=True)
    metadata=[]
    for c in CHARACTERS_02:
        cid=c['id'];sheet=Image.new('RGBA',(128,192));views=Image.new('RGBA',(128,48))
        for row,direction in enumerate(DIRECTIONS):
            for frame in range(4):
                im=render_new(c,direction,frame)
                assets[f'resident-48-{cid}-{direction}-{frame}']=im
                sheet.alpha_composite(im,(frame*32,row*48))
                if frame==0:views.alpha_composite(im,(row*32,0))
        sheet.save(out/f'{cid}-sheet.png',optimize=True)
        views.save(out/f'{cid}-views.png',optimize=True)
        render_new(c).save(out/f'{cid}.png',optimize=True)
        steps=[]
        for frame in (0,1,0,3):
            bg=Image.new('RGBA',(32,48),'#e8ead8');bg.alpha_composite(render_new(c,'down',frame))
            steps.append(bg.convert('RGB').resize((128,192),Image.Resampling.NEAREST))
        contact=Image.new('RGB',(512,192))
        for j,im in enumerate(steps):contact.paste(im,(j*128,0))
        pal=contact.quantize(colors=64)
        steps=[im.quantize(palette=pal,dither=Image.Dither.NONE) for im in steps]
        steps[0].save(out/f'{cid}-walk.gif',save_all=True,append_images=steps[1:],duration=160,loop=0,disposal=2,optimize=False)
        metadata.append({**c,'frameSize':[32,48],'origin':[0.5,1],'collection':'wave-02',
            'assetBase':'wave-02/','sheet':f'{cid}-sheet.png','sheetSize':[128,192],
            'framePrefix':f'resident-48-{cid}','directions':list(DIRECTIONS),
            'framesPerDirection':4,'walkSequence':[0,1,0,3]})
    (out/'characters.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    draw_lineup(out,CHARACTERS_02,render_new)
    draw_world(out,assets,public,originals,render_original)
    draw_group(out.parent,originals,render_original)
    notes='# 小镇住民 · 第二组\n\n人物继续使用原生32×48，地面沿用32×32。所有帧的脚底对齐在第46行，锚点为底部中心。\n\n'
    for c in CHARACTERS_02:
        notes+=f"## {c['name']}\n\n{c['subtitle']}。{c['description']}\n\n"
    notes+='四位共用奶油白、黄铜细节和柔和暗边。栗穗把暖色放在围裙的纵向布面；澄雨用完整兜帽与直衣摆留下安静的大色块；绯弦通过马甲的竖线与琴身的弧线组织轻重；铃砂让眼镜的细线与宽裤的大形相互映衬。\n'
    (out/'design-notes.md').write_text(notes,encoding='utf-8')
    return metadata


def draw_lineup(out,characters,render_fn):
    bg='#f3ecdd';ink='#514c52';muted='#837a6b'
    im=Image.new('RGB',(1280,1040),bg);d=ImageDraw.Draw(im)
    d.text((36,26),'小镇住民 / 第二组 · 原生32×48',fill=ink,font=font(29,True))
    d.text((38,75),'不同的衣服形状与随身小物，让四种性格在同一片草地上相遇。',fill=muted,font=font(16))
    traits={
        'lisui':('奶油头巾 / 麦金盘发 / 砖红围裙','小面包篮 / 麦穗绣线 / 交叉肩带'),
        'chengyu':('完整兜帽 / 麦黄雨衣 / 灰蓝卷边','三枚纽扣 / 合拢的小伞 / 深色短靴'),
        'feixian':('绯棕长发 / 灰蓝马甲 / 宽袖衬衣','细领结 / 梨形小弦琴 / 黄铜耳饰'),
        'lingsha':('浅灰卷发 / 圆眼镜 / 交叠工作衫','青瓷绿 / 陶色束带 / 画笔布卷'),
    }
    for i,c in enumerate(characters):
        x=28+i*310
        d.rounded_rectangle((x,122,x+294,909),radius=8,fill='#fbf6ea',outline='#d8cdb9')
        d.text((x+20,140),c['name'],fill=ink,font=font(25,True))
        d.text((x+20,182),c['subtitle'],fill=c['dark'],font=font(13))
        d.ellipse((x+64,447,x+230,465),fill='#d4d9bf')
        character=render_fn(c).resize((160,240),Image.Resampling.NEAREST)
        im.paste(character,(x+67,221),character)
        for j,color in enumerate((c['hair_shadow'],c['hair'],c['hair_light'],c['cloth'],c['accent'],CREAM)):
            d.rounded_rectangle((x+21+j*43,503,x+52+j*43,523),radius=3,fill=color)
        for j,text in enumerate(traits[c['id']]):d.text((x+18,552+j*26),text,fill=muted,font=font(13))
        d.line((x+19,623,x+275,623),fill='#ded4c4')
        for j,direction in enumerate(DIRECTIONS):
            view=render_fn(c,direction).resize((64,96),Image.Resampling.NEAREST)
            im.paste(view,(x+18+j*65,650),view)
        d.text((x+19,774),'前 / 左 / 右 / 后',fill=muted,font=font(13))
        d.text((x+19,815),'32×48 RGBA · 四方向×四帧',fill=ink,font=font(14))
        d.text((x+19,852),'脚底锚点与第一组一致',fill=muted,font=font(13))
    d.text((38,947),'从轮廓认出人，再慢慢看见细节。',fill=ink,font=font(24,True))
    d.text((39,993),'奶油白、黄铜色、柔和暗边与暖色皮肤，连接不同的发色、布料与器物。',fill=muted,font=font(16))
    im.save(out/'lineup.png',optimize=True)


def draw_world(out,assets,public,originals,render_original):
    scene=Image.new('RGBA',(512,256),'#93b879')
    for y in range(8):
        for x in range(16):scene.alpha_composite(assets[f'grass-{(x*3+y*5)%8}'],(x*32,y*32))
    for y in (4,5):
        for x in range(16):scene.alpha_composite(assets[f'path-{14 if y==4 else 11}'],(x*32,y*32))
    scene.alpha_composite(Image.open(public/'cottage.png'),(13,0))
    for tree,x,y in [('oak',175,12),('apple',401,11)]:
        scene.alpha_composite(Image.open(public/f'tree-{tree}.png'),(x,y))
    for name,x,y in [('daisies',148,91),('fence',280,100),('fence',313,100),('mailbox',361,102),('sunflowers',20,100),('bush',416,201),('poppies',60,211),('rock',255,215)]:
        scene.alpha_composite(assets[name],(x,y))
    for x,c in zip((79,178,277,376),CHARACTERS_02):
        scene.alpha_composite(assets['shadow'],(x,149))
        scene.alpha_composite(render_new(c),(x,131))
    for x,c in zip((106,194,282,370),originals):
        scene.alpha_composite(assets['shadow'],(x,210))
        scene.alpha_composite(render_original(c),(x,192))
    scene.resize((1536,768),Image.Resampling.NEAREST).convert('RGB').save(out/'in-world.png',optimize=True)


def draw_group(out,originals,render_original):
    im=Image.new('RGB',(1280,720),'#f3ecdd');d=ImageDraw.Draw(im)
    d.text((36,24),'八位小镇住民 / 原生32×48',fill=INK,font=font(29,True))
    for group,(characters,render_fn) in enumerate(((originals,render_original),(CHARACTERS_02,render_new))):
        y=105+group*294
        for i,c in enumerate(characters):
            x=36+i*310
            d.rounded_rectangle((x,y,x+278,y+268),radius=7,fill='#fbf6ea',outline='#d8cdb9')
            character=render_fn(c).resize((128,192),Image.Resampling.NEAREST)
            im.paste(character,(x+73,y+14),character)
            d.text((x+20,y+224),c['name'],fill=INK,font=font(22,True))
            for j,color in enumerate((c['hair'],c['cloth'],c['accent'])):
                d.ellipse((x+155+j*28,y+232,x+171+j*28,y+248),fill=color)
    im.save(out/'lineup-all.png',optimize=True)
