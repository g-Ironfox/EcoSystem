from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'snapshots'/'iterations';OUT.mkdir(parents=True,exist_ok=True)
INK='#514b56'; CREAM='#f3e5c5'; CSH='#c8b999'; SKIN='#f1cdb2'; SSK='#cb9a8a'; BLUSH='#dc9d94'; PAPER='#f3eddf'
PALETTES=[
 dict(h='#597e83',hl='#a9c7bd',hd='#3e5c68',cloth='#547c83',light='#9dbbb4',dark='#405f67',a='#d19a78',eye='#4c828c',sock='#d8d0b7'),
 dict(h='#9c744e',hl='#e3c794',hd='#695548',cloth='#87976b',light='#b8c28e',dark='#5d6d56',a='#d28d70',eye='#798657',sock='#eee0c4'),
 dict(h='#685564',hl='#ad8990',hd='#453d50',cloth='#aa8069',light='#d0a78b',dark='#645052',a='#bd765e',eye='#96747c',sock='#816c60'),
 dict(h='#667b69',hl='#b0c19a',hd='#475950',cloth='#748d79',light='#adbd98',dark='#50665b',a='#cd9d9a',eye='#78927b',sock='#d6d0b8'),
]
class Pixel:
 def __init__(self):self.im=Image.new('RGBA',(32,48));self.d=ImageDraw.Draw(self.im)
 def r(self,b,c):self.d.rectangle(b,fill=c)
 def poly(self,pts,c):self.d.polygon(pts,fill=c)
 def line(self,pts,c):self.d.line(pts,fill=c,width=1)
 def dot(self,x,y,c):self.d.point((x,y),fill=c)

def face(p,c,style):
 # 12x12 face, softened jaw, slight individuality in gaze
 p.poly([(11,10),(12,9),(20,9),(22,11),(22,17),(20,20),(17,21),(13,20),(10,17),(10,12)],INK)
 p.poly([(12,10),(20,10),(21,12),(21,17),(19,19),(16,20),(13,19),(11,17),(11,12)],SKIN)
 p.line([(12,11),(16,10)],'#ffe0bd')
 eyes={'open':(12,18),'soft':(12,18),'focused':(13,18),'shy':(12,18)}[style]
 for x in eyes:
  if style=='shy': p.line([(x,14),(x+2,14)],c['hd']);continue
  p.r((x,14,x+2,17),CREAM);p.r((x+1,15,x+2,17),c['eye']);p.dot(x+2,15,INK);p.dot(x+1,14,CREAM)
 p.dot(11,18,BLUSH);p.dot(21,18,BLUSH)
 if style=='focused':p.dot(17,19,'#a76f6f')
 else:p.line([(16,19),(17,19)],'#a76f6f')

def legs(p,c,mode):
 coords={'balanced':[(10,36,12,43),(19,36,21,43)],'step':[(9,36,11,43),(19,36,21,42)],'wide':[(9,36,11,43),(21,36,23,43)],'close':[(12,36,14,43),(18,36,20,43)]}[mode]
 for x1,y1,x2,y2 in coords:
  p.r((x1,y1,x2,y2),c['sock']);p.r((x1-1,y2,x2+1,y2+2),INK);p.r((x1,y2,x2,y2), '#9b7862')

def head(p,c,kind,face_style):
 # head silhouettes, genuinely distinct at native resolution
 if kind=='tide':
  p.poly([(7,11),(8,7),(12,4),(17,3),(22,5),(25,9),(25,15),(23,20),(19,22),(11,21),(8,18),(6,15)],c['hd'])
  p.poly([(8,10),(10,7),(14,5),(19,5),(23,8),(24,13),(22,17),(19,20),(11,19),(8,16)],c['h'])
 elif kind=='grain':
  p.poly([(8,11),(9,7),(13,5),(18,5),(22,7),(24,11),(23,18),(20,21),(11,21),(8,18)],c['hd'])
  p.poly([(9,10),(11,7),(15,6),(20,7),(22,10),(22,16),(19,19),(12,19),(9,16)],c['h'])
  p.poly([(13,5),(13,3),(15,2),(17,3),(17,5)],c['hd']);p.poly([(14,4),(15,3),(16,4)],c['hl']);p.poly([(22,11),(25,12),(26,16),(24,19),(22,17)],c['hd']);p.line([(23,13),(25,16),(23,17)],c['hl'])
 elif kind=='wood':
  p.poly([(8,11),(8,8),(11,5),(13,6),(15,3),(17,5),(21,4),(24,8),(24,14),(22,18),(19,21),(11,20),(8,17)],c['hd'])
  p.poly([(9,10),(12,7),(14,8),(16,5),(18,7),(21,6),(23,10),(22,16),(19,19),(12,19),(9,16)],c['h'])
 elif kind=='herb':
  # hooded, pentagonal silhouette not another animal ear or broad hat
  p.poly([(6,12),(8,6),(13,3),(19,4),(24,8),(26,14),(23,20),(20,23),(10,22),(7,19),(5,15)],c['hd'])
  p.poly([(8,12),(10,7),(14,5),(19,6),(22,9),(24,14),(21,18),(19,20),(11,20),(8,17)],c['h'])
 face(p,c,face_style)
 # layered fringe silhouettes cover top of forehead and establish hair flow
 if kind=='tide':
  p.poly([(8,11),(10,7),(14,5),(18,5),(22,7),(24,11),(21,10),(19,13),(17,10),(14,13),(12,10),(9,14)],c['h']);p.line([(10,8),(14,6),(17,6)],c['hl']);p.poly([(22,13),(25,14),(26,18),(24,22),(22,20),(23,17)],c['hd']);p.line([(24,15),(25,18),(23,20)],c['hl']);p.line([(7,15),(7,18),(8,19)],c['hl'])
 elif kind=='grain':
  p.poly([(9,11),(11,7),(15,6),(20,7),(22,10),(21,13),(19,10),(16,12),(14,10),(11,13)],c['h']);p.line([(11,8),(14,7),(17,7)],c['hl'])
 elif kind=='wood':
  p.poly([(8,11),(11,7),(14,8),(16,5),(18,7),(21,6),(23,10),(20,10),(19,13),(16,10),(13,13),(11,10),(9,14)],c['h']);p.line([(11,8),(14,8)],c['hl'])
 else:
  p.poly([(7,12),(9,7),(14,5),(19,6),(22,9),(24,14),(21,12),(19,10),(17,13),(15,10),(12,13),(10,10),(8,15)],c['h']);p.line([(10,8),(13,7),(15,8)],c['hl'])

def render(i):
 c=PALETTES[i];p=Pixel()
 configs=[('step','tide','soft'),('balanced','grain','shy'),('wide','wood','focused'),('close','herb','soft')]
 mode,kind,expr=configs[i]
 legs(p,c,mode)
 if i==0:
  # recovered glass float on a rope; weather-slick short shoulder mantle, offset weight
  p.poly([(10,22),(19,21),(22,23),(23,29),(21,35),(10,36),(7,32),(8,25)],INK)
  p.poly([(11,23),(18,22),(21,24),(21,32),(19,34),(11,34),(9,31),(10,25)],c['cloth'])
  p.poly([(10,24),(14,24),(17,30),(12,33),(9,30)],CREAM);p.line([(15,24),(19,30)],c['light'])
  p.r((7,26,10,30),c['light']);p.r((7,29,9,31),SKIN);p.r((20,25,22,28),c['light'])
  # diagonal sling, ending in a clearly glass, bead-like float
  p.line([(18,23),(21,27),(23,30)],'#d9c18c');p.r((22,30,27,36),'#8d7965');p.r((23,31,26,35),'#c9ded1');p.r((23,31,24,32),'#fff4dc');p.dot(25,33,'#f6f0dc');p.line([(23,35),(26,34)],'#91b4b2')
  p.poly([(13,22),(17,22),(19,25),(15,26),(12,24)],CREAM);p.line([(15,25),(15,29)],c['dark']);p.dot(16,28,c['a']);p.r((10,33,12,34),CSH)
 elif i==1:
  # compact gathered jacket, skirt made from reused seed-sack cloth
  p.poly([(11,22),(20,22),(22,25),(22,33),(20,36),(11,36),(9,33),(9,25)],INK)
  p.poly([(12,23),(19,23),(21,26),(20,32),(18,34),(12,34),(10,32),(10,26)],c['cloth'])
  p.poly([(10,29),(21,29),(22,35),(19,36),(11,35),(9,33)],'#b9a47b');p.line([(11,31),(14,34),(18,35)],CREAM);p.line([(19,31),(20,34)],CSH)
  p.poly([(13,23),(17,23),(18,26),(15,28),(12,26)],CREAM);p.line([(15,27),(15,29)],c['dark']);p.dot(16,27,c['a']);p.r((10,31,12,32),c['light'])
  p.r((8,25,10,31),c['light']);p.r((8,30,10,32),SKIN);p.r((21,26,23,30),c['light']);p.r((23,29,24,31),SKIN)
  # folded paper seed packet on one shoulder; sprout pokes from its torn seam
  p.poly([(23,23),(26,21),(28,24),(27,29),(24,31),(22,29)],'#c9b58b');p.line([(23,24),(26,25),(24,29)],'#927a5c');p.line([(25,22),(26,19)],c['dark']);p.poly([(26,20),(27,18),(28,20)],c['light'])
 elif i==2:
  # asymmetric repair smock, one oversized sleeve, legible patched apron panel
  p.poly([(11,21),(20,22),(23,26),(22,34),(19,36),(10,35),(8,31),(9,25)],INK)
  p.poly([(12,23),(19,23),(21,27),(20,32),(18,34),(11,33),(10,30),(10,26)],c['cloth'])
  p.poly([(10,29),(18,29),(19,35),(14,36),(9,33)],'#b99572');p.r((12,31,15,34),'#e6d2ac');p.line([(12,31),(15,34)],INK);p.line([(15,31),(12,34)],c['a'])
  p.poly([(20,24),(24,23),(26,27),(27,31),(24,33),(21,31)],c['light']);p.r((25,30,27,32),SKIN)
  p.r((8,25,10,29),c['light']);p.r((7,29,9,31),SKIN)
  # a wood offcut tied behind hip gives an angular counterweight
  p.poly([(23,32),(26,31),(28,38),(25,39),(23,35)],'#927553');p.line([(24,33),(26,37)],'#dac092');p.dot(26,34,c['a'])
  p.poly([(13,22),(17,22),(18,25),(15,27),(12,25)],CREAM);p.line([(15,26),(15,29)],c['dark']);p.dot(16,26,c['a']);p.r((11,33,13,34),c['light'])
 elif i==3:
  # narrow hooded coat, offset sachet satchel, and legible folded direction slip
  p.poly([(10,22),(20,22),(23,26),(22,35),(19,37),(11,36),(8,32),(9,26)],INK)
  p.poly([(11,23),(19,23),(21,27),(20,33),(18,35),(12,34),(10,31),(10,27)],c['cloth'])
  p.poly([(12,25),(18,25),(19,30),(16,33),(12,31)],'#99aa88');p.line([(12,31),(16,32),(18,30)],CREAM)
  p.r((6,31,10,37),'#88745c');p.r((7,32,9,36),'#c4a878');p.dot(8,33,c['light'])
  p.poly([(22,23),(26,22),(27,28),(24,30),(22,28)],'#efe0c1');p.line([(23,24),(25,23)],'#887960');p.line([(23,26),(25,25)],'#887960');p.line([(24,27),(26,26)],c['a'])
  p.r((8,26,10,29),c['light']);p.r((8,29,10,31),SKIN);p.r((21,28,23,31),SKIN)
 # shared collar and closure form a quiet world-language anchor, not repeated badges
 if i in (0,1,3):p.poly([(14,22),(16,22),(18,25),(15,26),(13,24)],CREAM)
 # no standardized prominent hair accessories; costume detail belongs to each character
 head(p,c,kind,expr)
 # controlled highlight breakups; avoid speckle and over-decoration
 p.r((14,37,17,37),CSH)
 return p.im

NAMES=['澄汐','霁禾','木棠','青蘅']
HOOKS=['替河边拾来的东西留一盏灯','只把没人认领的种子种进路边','修别人舍不得丢的东西，不修自己的门','把方向写在纸签上，免得别人开口问']
OBJECTS=['斜挎的玻璃浮子','裂口种袋与新芽','拼缝围裙、木榫碎片','折角纸签与药草小包']

def main():
 W,H=1460,950;board=Image.new('RGB',(W,H),PAPER);d=ImageDraw.Draw(board)
 ftitle=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',30);fname=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',27);fsmall=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',16);fmini=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',14)
 d.text((38,24),'小镇住民 · 角色试作 / 03',font=ftitle,fill=INK)
 d.text((40,69),'从四种不同的日常动作起笔；名字沿用小镇熟悉的诗意语感。',font=fsmall,fill='#81796d')
 for i,name in enumerate(NAMES):
  x=26+i*356;d.rounded_rectangle((x,117,x+338,866),radius=12,fill='#fbf8f0',outline='#d9cfbd',width=2)
  d.text((x+18,136),name,font=fname,fill=INK)
  d.text((x+20,178),['拾回','留種','修補','留箋'][i],font=fsmall,fill=PALETTES[i]['dark'])
  sprite=render(i);large=sprite.resize((192,288),Image.Resampling.NEAREST)
  d.ellipse((x+88,494,x+248,511),fill='#d9d9c6');board.paste(large,(x+73,216),large)
  # focused five-color swatches
  c=PALETTES[i]
  for j,col in enumerate([c['hd'],c['h'],c['cloth'],c['light'],c['a']]):d.rounded_rectangle((x+20+j*58,535,x+64+j*58,561),radius=4,fill=col)
  d.text((x+18,591),HOOKS[i],font=fmini,fill='#625c57')
  d.text((x+18,621),OBJECTS[i],font=fmini,fill='#82796d')
  d.line((x+18,663,x+320,663),fill='#ded6c8')
  alpha=sprite.getchannel('A');sil=Image.new('RGBA',(32,48),INK);sil.putalpha(alpha);sil=sil.resize((128,192),Image.Resampling.NEAREST);board.paste(sil,(x+20,679),sil)
  d.text((x+167,703),'轮廓检查',font=fsmall,fill=INK)
  d.text((x+167,741),['长发偏摆 + 低垂浮子','束发与垂落种袋','短发偏锋 + 重袖木片','折角兜帽 + 纸签侧袋'][i],font=fmini,fill='#81796d')
  d.text((x+167,802),'原生 32 × 48',font=fmini,fill='#958c7e')
 d.text((38,900),'共用：柔和暗边、奶油色与暖旧材料。差异：衣物体量、手势、落点与小物的使用方式。',font=fsmall,fill=INK)
 board.save(ROOT/'snapshots'/'prototype-lineup-v2.png')
 # individual native sprites in private iteration folder for precise review
 for i,name in enumerate(NAMES):render(i).save(OUT/f'v2-{name}.png')
 print('saved v2 board and four native sprites')
if __name__=='__main__':main()

