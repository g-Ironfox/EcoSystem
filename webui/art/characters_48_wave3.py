"""Third resident collection: four original ACGN silhouettes on a native 32x48 grid."""
from __future__ import annotations

import json
from PIL import Image, ImageDraw
from characters import DIRECTIONS, Pixels, font, CREAM, CREAM_SHADE, GOLD, INK

CHARACTERS_03 = [
    dict(id='yuejian', name='月见', role='月帽见习生', subtitle='把星图折好，再去街角买一杯热牛奶',
         description='偏向一侧的弯尖月帽、银丁香长发和靛蓝短披风，组成上宽下收的剪影。黄铜月牙与腰侧珊瑚色小书相互呼应，奶油领结让深色衣服有一个明亮的中心。',
         hair='#b6aad1', hair_light='#e2d8e8', hair_shadow='#7c739f',
         cloth='#59658b', light='#8998b6', dark='#414b6c', accent='#dfb976', eye='#b4915e', skin='#f3d0b1',
         traits=['弯尖月帽 / 银丁香长发 / 靛蓝短披风', '黄铜月牙 / 奶油领结 / 珊瑚色星图书']),
    dict(id='feiyu', name='绯羽', role='风铃社少女', subtitle='她跑过时，发带比风先转过街角',
         description='珊瑚红高双马尾向两侧扬开，薄荷色发带和深蓝水手领各自占据清楚的位置。奶油短上衣搭配朱莓百褶裙，前襟的大蝴蝶结把轻快的颜色聚在脸下。',
         hair='#c8797f', hair_light='#efa99c', hair_shadow='#935c70',
         cloth='#be6b77', light='#e99998', dark='#865267', accent='#7ea99a', eye='#779c8a', skin='#f4cdb3',
         traits=['高双马尾 / 薄荷发带 / 深蓝水手领', '前襟大蝴蝶结 / 朱莓百褶裙 / 奶油长袜']),
    dict(id='youbai', name='柚白', role='兔耳采药人', subtitle='兔耳先听见了草丛里的动静',
         description='一竖一斜的长兔耳、奶油白蓬发和翡翠绿斗篷，构成上轻下圆的形状。粉色耳内与莓色眼睛呼应，胸前黄铜铃和侧边草药袋给柔软的服装留下两处清楚的小细节。',
         hair='#e1d7bd', hair_light='#fff0d5', hair_shadow='#b3a993',
         cloth='#79a38e', light='#b0c9a4', dark='#50766c', accent='#d8a2a5', eye='#aa758b', skin='#f4d4bb',
         traits=['一竖一斜长兔耳 / 奶油蓬发 / 翡翠斗篷', '粉色耳内 / 黄铜铃 / 侧边草药袋']),
    dict(id='canglin', name='苍凛', role='晴空旅行者', subtitle='披巾还带着山口清晨的风',
         description='墨蓝碎发间露出一束浅青挑染，奶油色单肩披巾与另一侧的长围巾形成不对称。长外套的双开衩、赭金腰带和卷起的地图，给修长的剪影留出旅行的痕迹。',
         hair='#4e647e', hair_light='#a6c6cb', hair_shadow='#394a63',
         cloth='#5e7d91', light='#96b5bc', dark='#40596e', accent='#cba16b', eye='#ba935b', skin='#edc5aa',
         traits=['墨蓝碎发 / 浅青挑染 / 奶油单肩披巾', '双开衩长外套 / 长围巾 / 赭金腰带与地图卷']),
]


def boots(p, c, frame, side):
    for x, lift in ((12 if side else 10, frame == 3), (19, frame == 1)):
        foot = 45 - 2 * int(lift)
        sock = CREAM if c['id'] in ('feiyu', 'youbai') else c['dark']
        p.rect((x, 37, x+3, foot), sock)
        p.rect((x-1, foot-2, x+4, foot+1), INK)
        p.rect((x, foot-2, x+3, foot), '#8e6f64' if c['id'] in ('feiyu', 'youbai') else c['dark'])
        p.line([(x, foot-2), (x+2, foot-2)], CREAM_SHADE if c['id'] in ('feiyu', 'youbai') else c['accent'])
        if c['id'] == 'feiyu':
            p.line([(x, 39), (x+3, 39)], '#d5c6b1')


def face(p, c, side, frame, offset=0):
    def pts(values):
        return [(x, y+offset) for x, y in values]
    p.poly(pts([(11,10),(21,10),(24,13),(23,19),(20,22),(13,22),(10,19),(9,14)]), '#cc9e8b')
    p.poly(pts([(11,11),(20,11),(23,13),(22,18),(19,21),(14,21),(11,18),(10,14)]), c['skin'])
    p.line(pts([(12,12),(20,12)]), '#ffe1c3')
    # Eyes and expression remain frontal while the body faces left/right.
    eyes = (12, 19)
    for x in eyes:
        if frame == 2:
            p.line(pts([(x,16),(x+2,16)]), c['hair_shadow'])
            continue
        p.rect((x,14+offset,x+2,18+offset), CREAM)
        p.rect((x+1,15+offset,x+2,18+offset), c['eye'])
        p.line(pts([(x,14),(x+2,14)]), c['hair_shadow'])
        p.dot(x+2,16+offset,INK)
        p.dot(x+1,15+offset,'#fff6e0')
    p.dot(11,19+offset,'#e5aaa0'); p.dot(22,19+offset,'#e5aaa0')
    p.line(pts([(16,21),(18,21)]),'#ac7a76')

def witch(p, c, back, side, frame):
    r, poly, line = p.rect, p.poly, p.line
    # Long hair remains visible below the hat, around both sides of the cape.
    poly([(7,9),(24,9),(26,15),(25,27),(27,31),(22,30),(20,24),(11,25),(8,30),(5,28),(7,20)],c['hair_shadow'])
    poly([(8,11),(23,11),(24,17),(23,27),(25,29),(22,28),(21,23),(10,24),(8,28),(7,27)],c['hair'])
    poly([(11,23),(22,23),(24,33),(24,40),(19,41),(16,40),(10,41),(9,38)],c['dark'])
    poly([(12,25),(20,25),(22,34),(22,39),(18,39),(16,38),(11,39)],c['cloth'])
    line([(13,35),(12,39)],c['light']); line([(20,35),(21,38)],c['light'])
    poly([(10,23),(16,25),(22,23),(26,30),(22,33),(18,29),(15,31),(10,31),(6,29)],c['dark'])
    poly([(10,24),(16,26),(22,24),(24,29),(21,31),(18,28),(15,29),(9,29),(8,28)],c['cloth'])
    line([(8,28),(13,29)],c['light']); line([(21,29),(24,29)],c['light'])
    if not back:
        poly([(11,24),(16,25),(21,24),(19,28),(16,27),(13,28)],CREAM)
        r((15,26,17,28),GOLD)
        line([(12,29),(13,34),(22,34)],CREAM_SHADE)
        r((23,31,28,38),'#8c6574'); r((23,31,27,37),'#bc8491')
        line([(24,32),(24,36)],CREAM); r((26,33,28,34),GOLD)
    else:
        line([(11,26),(16,29),(22,26)],c['light'])
        p.dot(16,28,GOLD)
    for x in ((10,23) if side else (7,23)):
        r((x,31,x+2,33),c['skin'])
    poly([(8,10),(10,7),(21,6),(25,11),(24,20),(21,23),(10,22),(7,18)],c['hair_shadow'])
    if not back:
        face(p,c,side,frame)
        poly([(8,10),(11,8),(21,8),(24,11),(22,14),(19,11),(17,14),(14,11),(11,15),(9,14)],c['hair'])
        line([(10,10),(13,9),(16,10)],c['hair_light'])
        line([(8,17),(8,25),(7,27)],c['hair_light'])
        line([(24,17),(23,25),(24,27)],c['hair_light'])
    else:
        poly([(9,10),(12,7),(21,8),(24,12),(23,21),(20,25),(11,25),(8,22)],c['hair'])
        line([(11,12),(11,21),(13,24)],c['hair_light'])
        line([(21,13),(21,22)],c['hair_shadow'])
    # A bent tip and horizontal brim read as a hat even at native scale.
    poly([(7,9),(10,5),(16,1),(25,2),(22,5),(24,9)],c['dark'])
    poly([(10,8),(12,5),(17,2),(23,2),(20,4),(22,8)],c['cloth'])
    line([(12,6),(16,3),(20,3)],c['light'])
    r((9,8,23,9),GOLD)
    poly([(4,9),(9,8),(23,9),(28,10),(29,12),(23,13),(9,12),(2,11)],c['dark'])
    poly([(5,10),(12,9),(23,10),(27,11),(23,12),(10,11)],c['cloth'])
    line([(5,10),(9,10)],c['light'])
    poly([(17,4),(19,3),(18,4),(18,6),(20,7),(18,7),(16,6)],GOLD)


def twin_tail(p,c,back,side,frame):
    r,poly,line=p.rect,p.poly,p.line
    sway = 1 if frame == 1 else -1 if frame == 3 else 0
    for x,sign in ((5,-1),(25,1)):
        poly([(x,8),(x+sign*2,10),(x+sign*3,18),(x+sign*2+sway,27),(x+sign*3+sway,31),
              (x+sign+sway,32),(x-sign+sway,27),(x-sign,17),(x-sign,11)],c['hair_shadow'])
        poly([(x,10),(x+sign,13),(x+sign,22),(x+sway,28),(x+sign+sway,30),
              (x-sign+sway,27),(x-sign,17)],c['hair'])
        line([(x,13),(x,21),(x+sway,26)],c['hair_light'])
    poly([(9,23),(22,23),(25,26),(24,33),(21,35),(10,35),(7,31),(7,26)],INK)
    poly([(10,24),(21,24),(24,27),(23,32),(10,33),(8,30),(8,27)],CREAM)
    r((7,28,10,30),c['accent']); r((22,28,25,30),c['accent'])
    poly([(11,33),(22,33),(25,40),(19,41),(16,40),(12,41),(8,40)],c['dark'])
    poly([(12,33),(21,33),(23,39),(18,39),(16,38),(12,39),(10,39)],c['cloth'])
    for x in (12,16,20):
        line([(x,35),(x if x==16 else x+(-1 if x<16 else 1),39)],c['light'])
    line([(10,40),(14,40)],CREAM_SHADE);line([(18,40),(23,40)],CREAM_SHADE)
    navy='#4b6679'
    if back:
        poly([(10,23),(22,23),(22,29),(11,29)],navy)
        line([(12,24),(12,27),(20,27),(20,24)],CREAM)
    else:
        poly([(10,23),(15,26),(16,30),(12,28),(9,24)],navy)
        poly([(22,23),(18,26),(16,30),(20,28),(23,24)],navy)
        line([(11,24),(14,27)],CREAM);line([(21,24),(18,27)],CREAM)
        poly([(12,28),(15,28),(16,30),(14,32),(11,31)],c['cloth'])
        poly([(20,28),(17,28),(16,30),(18,32),(21,31)],c['cloth'])
        r((15,29,17,30),GOLD)
    r((10,33,22,34),c['accent'])
    for x in (7,23):r((x,31,x+2,33),c['skin'])
    shape=[(7,8),(10,4),(15,2),(21,3),(25,7),(26,13),(24,20),(21,23),(10,22),(7,18)]
    poly(shape,c['hair_shadow'])
    poly([(9,9),(11,5),(16,3),(21,4),(24,8),(24,17),(22,20),(10,20),(8,16)],c['hair'])
    if not back:
        face(p,c,side,frame)
        poly([(8,10),(11,5),(16,4),(22,6),(25,11),(22,13),(20,10),(18,13),(16,10),(13,14),(11,11),(9,15)],c['hair'])
        line([(10,8),(13,6),(17,6)],c['hair_light'])
        line([(22,9),(23,11)],c['hair_light'])
    else:
        poly([(9,10),(11,6),(17,4),(22,6),(24,11),(23,20),(20,23),(11,22),(8,18)],c['hair'])
        line([(11,8),(15,6),(19,6)],c['hair_light'])
        line([(12,13),(12,19)],c['hair_shadow'])
    for x in (5,25):
        poly([(x,9),(x-2,7),(x-3,9),(x-1,12),(x,11),(x+2,12),(x+3,9),(x+2,7)],c['accent'])
        r((x-1,9,x,11),GOLD)
        line([(x+1,12),(x+2,15)],c['accent'])


def rabbit(p,c,back,side,frame):
    r,poly,line=p.rect,p.poly,p.line
    # Ear shapes are independent of the head; one tip leans to the right.
    poly([(8,11),(7,4),(8,1),(11,1),(13,8),(13,12)],c['hair_shadow'])
    poly([(9,10),(8,4),(9,2),(10,3),(12,10)],c['hair_light'])
    line([(10,4),(11,9)],c['accent'])
    poly([(19,10),(21,3),(24,1),(26,2),(25,7),(23,12)],c['hair_shadow'])
    poly([(21,10),(22,4),(24,2),(25,3),(24,7),(22,11)],c['hair_light'])
    line([(23,4),(22,9)],c['accent'])
    poly([(8,13),(11,9),(21,8),(25,12),(25,22),(27,27),(23,28),(20,25),(11,26),(7,29),(5,26),(7,20)],c['hair_shadow'])
    poly([(9,13),(12,10),(21,10),(24,13),(23,23),(25,26),(22,26),(20,23),(11,24),(8,27),(7,25)],c['hair'])
    poly([(11,26),(22,26),(24,39),(21,41),(12,41),(9,39)],CREAM_SHADE)
    poly([(12,27),(21,27),(22,39),(17,40),(11,39)],CREAM)
    poly([(10,24),(21,24),(25,27),(27,36),(24,39),(18,38),(15,39),(9,38),(5,36),(7,28)],c['dark'])
    poly([(10,25),(20,25),(24,28),(25,35),(23,37),(18,36),(15,37),(9,36),(7,35),(9,28)],c['cloth'])
    poly([(10,24),(16,26),(21,24),(24,27),(18,30),(15,29),(10,30),(7,27)],c['light'])
    line([(8,34),(11,35),(15,36)],c['light']);line([(21,35),(24,34)],c['light'])
    for x in (6,24):r((x,33,x+2,35),c['skin'])
    if not back:
        r((15,28,18,31),GOLD);line([(16,28),(17,28)],CREAM);r((16,31,17,32),c['dark'])
        # A low leather herb pouch, with two leaf clusters above the rim.
        r((3,32,9,38),'#90765c');r((4,33,8,37),'#b59770')
        line([(5,34),(6,28),(8,26)],c['dark'])
        poly([(6,29),(3,27),(3,29),(5,31)],c['light'])
        poly([(7,28),(8,25),(10,25),(9,28)],'#aec08a')
        line([(9,28),(12,31),(15,29)],CREAM_SHADE)
    else:
        line([(10,28),(16,31),(23,28)],c['dark'])
        poly([(15,34),(19,34),(22,37),(20,40),(16,40),(13,38),(13,36)],c['hair_shadow'])
        poly([(16,35),(19,35),(21,37),(19,39),(16,39),(14,37)],c['hair_light'])
    poly([(8,13),(11,9),(21,8),(25,12),(24,21),(21,25),(11,24),(8,20)],c['hair_shadow'])
    if not back:
        face(p,c,side,frame,offset=2)
        poly([(8,13),(11,9),(16,9),(22,10),(25,14),(22,16),(20,13),(18,16),(15,13),(13,16),(10,14),(9,18)],c['hair'])
        line([(11,11),(15,10),(19,11)],c['hair_light'])
        line([(8,18),(9,23),(8,25)],c['hair_light'])
        line([(24,18),(23,24),(24,25)],c['hair_light'])
    else:
        poly([(9,13),(12,10),(21,10),(24,14),(23,23),(20,26),(16,25),(12,27),(8,24)],c['hair'])
        line([(11,13),(11,21),(10,24)],c['hair_light'])
        line([(19,12),(22,14),(22,21)],c['hair_light'])
    # Small flower clip at one ear root.
    for x,y in ((24,12),(26,12),(25,11),(25,13)):p.dot(x,y,c['accent'])
    p.dot(25,12,CREAM)


def traveler(p,c,back,side,frame):
    r,poly,line=p.rect,p.poly,p.line
    # The scarf is behind the shoulders, leaving its negative space readable.
    poly([(21,22),(25,22),(27,25),(26,30),(29,32),(26,34),(23,30),(23,26)],c['dark'])
    poly([(22,23),(24,23),(25,26),(24,29),(27,32),(25,31),(24,28)],c['light'])
    poly([(10,22),(21,22),(24,25),(25,32),(23,35),(25,41),(19,40),(17,34),(14,35),(12,41),(8,40),(10,33),(7,30),(7,26)],c['dark'])
    poly([(11,23),(20,23),(23,26),(23,32),(21,34),(23,39),(20,38),(18,32),(13,33),(11,39),(10,39),(12,31),(9,29),(9,26)],c['cloth'])
    if not back:
        poly([(13,24),(18,24),(20,33),(14,33)],CREAM)
        line([(18,26),(20,32)],c['light'])
        line([(11,29),(22,34)],c['accent'])
        r((12,33,23,35),'#8e6c52');r((13,33,22,34),c['accent']);r((17,33,19,34),GOLD)
        # A rolled map rather than a large weapon: the long shape balances the cape.
        poly([(25,32),(28,32),(29,39),(25,40),(24,34)],CREAM_SHADE)
        r((25,33,27,38),CREAM);r((25,35,28,36),c['accent'])
    else:
        line([(13,25),(14,32),(12,38)],c['light'])
        line([(20,27),(20,33),(23,38)],c['dark'])
        line([(11,33),(22,33)],c['accent'])
    r((22,29,25,31),c['light'])
    for x in (7,23):r((x,31,x+2,33),c['skin'])
    # Single-shoulder ivory cloth, visibly different from the symmetrical capes.
    if back:
        poly([(8,23),(18,23),(17,28),(12,33),(6,31),(7,26)],CREAM_SHADE)
        poly([(9,24),(16,24),(15,28),(11,31),(8,30)],CREAM)
    else:
        poly([(10,22),(16,23),(15,28),(11,32),(5,30),(7,24)],CREAM_SHADE)
        poly([(10,23),(14,24),(13,28),(10,30),(7,29),(8,25)],CREAM)
        line([(8,29),(11,30),(13,28)],c['accent'])
    r((13,24,15,25),GOLD)
    poly([(12,22),(20,22),(22,24),(18,27),(14,26),(11,24)],c['light'])
    line([(13,24),(18,25),(20,24)],c['cloth'])
    shape=[(6,10),(8,7),(7,5),(12,5),(15,2),(18,3),(20,1),(21,5),(25,6),(24,9),(27,11),(25,14),(25,19),(22,23),(10,22),(7,18)]
    poly(shape,c['hair_shadow'])
    poly([(8,10),(10,7),(14,6),(16,3),(19,5),(21,4),(22,7),(24,8),(23,11),(25,13),(23,19),(11,20),(8,16)],c['hair'])
    if not back:
        face(p,c,side,frame)
        poly([(8,11),(11,7),(15,5),(20,6),(23,9),(24,13),(21,12),(20,10),(18,14),(16,11),(12,15),(12,11),(9,16)],c['hair'])
        poly([(10,9),(14,6),(16,6),(13,9),(11,12)],c['hair_light'])
        line([(22,12),(23,17)],c['hair_light'])
    else:
        poly([(9,11),(11,7),(15,5),(21,6),(24,10),(23,19),(20,23),(11,22),(8,18)],c['hair'])
        poly([(11,9),(14,6),(16,6),(14,9),(12,12)],c['hair_light'])
        line([(12,15),(13,20)],c['hair_shadow'])
        line([(21,11),(22,17)],c['hair_shadow'])


def render_wave3(c, direction='down', frame=0):
    p=Pixels(48, flip=direction=='left')
    back=direction=='up'; side=direction in ('left','right')
    boots(p,c,frame,side)
    {'yuejian':witch,'feiyu':twin_tail,'youbai':rabbit,'canglin':traveler}[c['id']](p,c,back,side,frame)
    # Alternate feet; frame 2 adds a blink/breath pose, also readable from behind.
    if frame in (1,2,3):
        upper=p.image.crop((0,0,32,39))
        ImageDraw.Draw(p.image).rectangle((0,0,31,38),fill=(0,0,0,0))
        p.image.alpha_composite(upper,(0,1))
    return p.image


def generate_wave3(assets, public, previous):
    out=public/'characters'/'48'/'wave-03'
    out.mkdir(parents=True,exist_ok=True)
    metadata=[]
    for c in CHARACTERS_03:
        cid=c['id']; sheet=Image.new('RGBA',(128,192)); views=Image.new('RGBA',(128,48))
        for row,direction in enumerate(DIRECTIONS):
            for frame in range(4):
                im=render_wave3(c,direction,frame)
                assets[f'resident-48-{cid}-{direction}-{frame}']=im
                sheet.alpha_composite(im,(frame*32,row*48))
                if frame==0:views.alpha_composite(im,(row*32,0))
        sheet.save(out/f'{cid}-sheet.png',optimize=True)
        views.save(out/f'{cid}-views.png',optimize=True)
        render_wave3(c).save(out/f'{cid}.png',optimize=True)
        steps=[]
        for frame in (0,1,0,3):
            bg=Image.new('RGBA',(32,48),'#e8ead8');bg.alpha_composite(render_wave3(c,'down',frame))
            steps.append(bg.convert('RGB').resize((128,192),Image.Resampling.NEAREST))
        palette=Image.new('RGB',(512,192))
        for j,im in enumerate(steps):palette.paste(im,(j*128,0))
        palette=palette.quantize(colors=96)
        steps=[im.quantize(palette=palette,dither=Image.Dither.NONE) for im in steps]
        steps[0].save(out/f'{cid}-walk.gif',save_all=True,append_images=steps[1:],duration=160,loop=0,disposal=2,optimize=False)
        metadata.append({**c,'frameSize':[32,48],'origin':[0.5,1],'collection':'wave-03',
            'assetBase':'wave-03/','sheet':f'{cid}-sheet.png','sheetSize':[128,192],
            'framePrefix':f'resident-48-{cid}','directions':list(DIRECTIONS),
            'framesPerDirection':4,'walkSequence':[0,1,0,3]})
    (out/'characters.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    draw_lineup(out)
    draw_world(out,assets,public)
    draw_twelve(out.parent,assets,previous+metadata)
    notes='# 小镇住民 · 第三组\n\n四位仍画在原生 32×48 网格上，脚底落在第 46 行。\n\n'
    notes+='这组把 ACGN 的角色语汇放进发型和衣服的大形：尖帽的横向展开、双马尾两侧的空气、兔耳的纵向延伸、单肩披巾的不对称。即使去掉名字、缩回游戏尺寸，也有不同的辨认线索。\n\n'
    for c in CHARACTERS_03:
        notes+=f"## {c['name']} · {c['role']}\n\n{c['subtitle']}。{c['description']}\n\n"
    notes+='配色从原小镇的奶油白、黄铜和柔和暗边继续展开。每人用一个主色组织衣服，用浅色领口把脸从衣服里托出来，再把醒目的亮色集中在发带、月牙、铃铛或围巾。四人脚底、面部比例、光源与暗边粗细相同，所以轮廓鲜明时仍能站在同一片草地上。\n'
    (out/'design-notes.md').write_text(notes,encoding='utf-8')
    return metadata


def draw_lineup(out):
    paper='#f3ecdd'; muted='#837a6b'
    board=Image.new('RGB',(1440,1100),paper);d=ImageDraw.Draw(board)
    d.text((38,26),'四位新住民 / ACGN 第三组',fill=INK,font=font(30,True))
    d.text((40,77),'弯尖月帽 · 高双马尾 · 长兔耳 · 单肩披巾     原生32×48，继续站在同一个小镇里。',fill=muted,font=font(16))
    for i,c in enumerate(CHARACTERS_03):
        x=28+i*352
        d.rounded_rectangle((x,124,x+330,1008),radius=8,fill='#fbf6ea',outline='#d8cdb9')
        d.text((x+20,144),c['name'],fill=INK,font=font(27,True))
        d.text((x+21,188),c['role'],fill=c['dark'],font=font(16))
        portrait=render_wave3(c).resize((192,288),Image.Resampling.NEAREST)
        d.ellipse((x+81,491,x+252,510),fill='#d6d9c2')
        board.paste(portrait,(x+68,226),portrait)
        for j,color in enumerate((c['hair_shadow'],c['hair'],c['hair_light'],c['cloth'],c['accent'],CREAM)):
            d.rounded_rectangle((x+22+j*48,548,x+57+j*48,570),radius=3,fill=color)
        for j,text in enumerate(c['traits']):d.text((x+18,602+j*28),text,fill=muted,font=font(13))
        d.line((x+20,680,x+310,680),fill='#ded4c4')
        for j,direction in enumerate(DIRECTIONS):
            view=render_wave3(c,direction).resize((64,96),Image.Resampling.NEAREST)
            board.paste(view,(x+28+j*70,708),view)
        d.text((x+23,829),'前 / 左 / 右 / 后 · 2倍整数放大',fill=muted,font=font(13))
        small=render_wave3(c)
        board.paste(small,(x+28,885),small)
        d.text((x+78,894),'← 原生32×48',fill=muted,font=font(14))
        d.text((x+22,965),'RGBA · 四方向×四帧 · 脚底锚点一致',fill=INK,font=font(13))
    d.text((40,1042),'奶油白、黄铜色与柔和暗边把四个人物连在一起。',fill=INK,font=font(19))
    board.save(out/'lineup.png',optimize=True)


def draw_world(out,assets,public):
    scene=Image.new('RGBA',(512,256),'#93b879')
    for y in range(8):
        for x in range(16):scene.alpha_composite(assets[f'grass-{(x*3+y*5)%8}'],(x*32,y*32))
    for y in (4,5):
        for x in range(16):scene.alpha_composite(assets[f'path-{14 if y==4 else 11}'],(x*32,y*32))
    scene.alpha_composite(Image.open(public/'cottage.png'),(13,0))
    scene.alpha_composite(Image.open(public/'tree-oak.png'),(190,8))
    scene.alpha_composite(Image.open(public/'tree-apple.png'),(401,11))
    for name,x,y in [('daisies',156,96),('sunflowers',27,101),('fence',301,101),('fence',333,101),('mailbox',362,98),('bush',416,202),('poppies',61,214),('rock',256,215)]:
        scene.alpha_composite(assets[name],(x,y))
    for x,c in zip((73,177,281,385),CHARACTERS_03):
        scene.alpha_composite(assets['shadow'],(x,151))
        scene.alpha_composite(render_wave3(c),(x,131))
    scene.resize((1536,768),Image.Resampling.NEAREST).convert('RGB').save(out/'in-world.png',optimize=True)


def draw_twelve(out,assets,characters):
    board=Image.new('RGB',(1280,1040),'#f3ecdd');d=ImageDraw.Draw(board)
    d.text((36,24),'十二位小镇住民 / 原生32×48',fill=INK,font=font(29,True))
    for i,c in enumerate(characters):
        x=28+(i%4)*310;y=96+(i//4)*306
        d.rounded_rectangle((x,y,x+292,y+282),radius=7,fill='#fbf6ea',outline='#d8cdb9')
        im=assets[f"resident-48-{c['id']}-down-0"].resize((128,192),Image.Resampling.NEAREST)
        board.paste(im,(x+82,y+10),im)
        d.text((x+20,y+228),c['name'],fill=INK,font=font(23,True))
        for j,color in enumerate((c['hair'],c['cloth'],c['accent'])):
            d.ellipse((x+166+j*28,y+237,x+182+j*28,y+253),fill=color)
    board.save(out/'lineup-twelve.png',optimize=True)
