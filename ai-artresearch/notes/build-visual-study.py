from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import json, hashlib

ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parent
OUT=ROOT/'snapshots'
OUT.mkdir(exist_ok=True)
FONT=Path('C:/Windows/Fonts/msyh.ttc')
def font(size):
    return ImageFont.truetype(str(FONT), size)
def txt(d,xy,text,size=18,fill='#4e4a51'):
    d.text(xy,text,font=font(size),fill=fill)
def contain_rgba(path,size):
    im=Image.open(path).convert('RGBA')
    im.thumbnail(size,Image.Resampling.LANCZOS)
    return im

# Existing assets only: no sprite generation, recoloring or renderer modification.
ids=[('yuejian','月见'),('feiyu','绯羽'),('youbai','柚白'),('canglin','苍凛')]
canvas=Image.new('RGB',(1280,1130),'#f5f0e5');d=ImageDraw.Draw(canvas)
txt(d,(28,20),'现有资产检查：头饰差异以外，还能读出什么？',27)
txt(d,(28,62),'原图、灰度、实心剪影与四向；仅定位信息，不作为辨识率结论。',17)
labels=[('原图 5×',115),('灰度 5×',390),('剪影 5×',665),('四向 2×',950)]
for label,y in labels:txt(d,(24,y),label,17)
records=[]
for i,(cid,name) in enumerate(ids):
    x=180+i*270
    txt(d,(x,88),name,20)
    im=Image.open(REPO/f'webui/frontend/public/art/characters/48/wave-03/{cid}.png').convert('RGBA')
    a=im.getchannel('A')
    gray=ImageOps.grayscale(im).convert('RGBA');gray.putalpha(a)
    silhouette=Image.new('RGBA',im.size,'#383742');silhouette.putalpha(a)
    for j,img in enumerate([im,gray,silhouette]):
        big=img.resize((160,240),Image.Resampling.NEAREST)
        canvas.paste(big,(x,132+j*275),big)
    views=Image.open(REPO/f'webui/frontend/public/art/characters/48/wave-03/{cid}-views.png').convert('RGBA')
    views=views.resize((256,96),Image.Resampling.NEAREST)
    canvas.paste(views,(x-25,978),views)
    txt(d,(x-20,1080),'方向以原 views 文件排列为准',12)
    records.append({'id':cid,'name':name,'native_size':list(im.size),'alpha_bbox':list(a.getbbox()),'sha256':hashlib.sha256(im.tobytes()).hexdigest()})
canvas.save(OUT/'visual-audit-wave03.png')
(ROOT/'notes'/'visual-audit-wave03.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')

# A research contact sheet. Official illustrations are not pixel-sprite examples.
refs=[
('星布谷地｜云果','starvalley/xingbuguodi-character-01.webp','环境分担生活信息；不直接缩成小人'),
('明日方舟 TV｜阿米娅','arknights-anime/arknights-anime-amiya.png','宽外层／亮内层；点色集中'),
('明日方舟 TV｜诗怀雅','arknights-anime/arknights-anime-swire.png','个人体量与共同服装结构'),
('玉子市场｜常盘绿','tamako/tamako-midori.png','袖口、腰线与手臂姿态'),
('玉子市场｜牧野神奈','tamako/tamako-kanna.png','穿法改变身体中段的形状'),
('玉子市场｜朝雾史织','tamako/tamako-shiori.png','外层、发型、眼镜与收拢姿态'),
]
board=Image.new('RGB',(1440,1580),'#f5f0e5');b=ImageDraw.Draw(board)
txt(b,(24,18),'官方参考观察板｜研究设计作用，不抽取造型模板',27)
txt(b,(24,60),'下方短句是本项目研究判断，不是作者意图。完整来源见 references/visual-source-index.json。',16)
for k,(title,path,caption) in enumerate(refs):
    x=24+(k%3)*472;y=105+(k//3)*725
    b.rounded_rectangle((x,y,x+450,y+700),radius=10,fill='#fffaf1',outline='#d6cebd')
    txt(b,(x+16,y+14),title,20)
    img=contain_rgba(ROOT/'references'/path,(420,585))
    board.paste(img,(x+(450-img.width)//2,y+54+(585-img.height)//2),img)
    txt(b,(x+14,y+654),caption,15)
board.save(OUT/'official-visual-reference-board.png')
print(json.dumps({'created':['snapshots/visual-audit-wave03.png','snapshots/official-visual-reference-board.png','notes/visual-audit-wave03.json'],'reference_count':len(refs),'source_assets_modified':False},ensure_ascii=False))
