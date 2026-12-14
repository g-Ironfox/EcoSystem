from pathlib import Path
import sys
from PIL import Image,ImageDraw
out=Path(__file__).resolve().parent
skill=out.parents[1]/'skills/design-pixel-characters'
sys.path.insert(0,str(skill/'scripts'))
from pixel_canvas import Pixels
ink='#493e51';hair='#477577';shine='#81aba0';skin='#f5cbb0';cream='#fff0ce';red='#dd5159';dark='#953e50';blue='#565878';gold='#efb16c'
def draw(direction,step):
 p=Pixels();r=p.rect;g=p.poly;l=p.line;t=p.dot;back=direction=='up'
 for i,x in enumerate((11,19)):
  y=46-2*(step==1+2*i);r((x,36,x+3,y-3),skin);r((x,y-5,x+3,y-3),cream);r((x-1,y-2,x+4,y),ink);r((x,y-2,x+3,y-1),'#aa665b')
 # blouse and skirt
 g([(12,22),(21,22),(24,25),(25,31),(22,32),(25,38),(22,40),(11,40),(8,38),(11,31),(9,25)],ink)
 r((11,23,22,30),cream)
 g([(12,29),(21,29),(24,37),(21,39),(12,39),(9,37)],blue)
 for x in (12,20):r((x,23,x+1,30),blue)
 r((13,27,20,31),blue);r((11,36,22,36),'#8486a0');r((12,31,21,31),dark)
 if not back:
  for x in (13,20):t(x,28,gold)
  r((14,33,19,35),cream)
 else:
  r((13,23,20,29),cream);l([(13,23),(20,30)],blue,2);l([(20,23),(13,30)],blue,2)
 # right arm bent, left relaxed
 def arm(pts,c):g([(32-x if back else x,y) for x,y in pts],c)
 arm([(21,23),(24,24),(26,29),(25,32),(22,31),(21,27)],ink);arm([(22,24),(24,26),(25,30),(22,30)],cream);arm([(23,31),(25,31),(25,34),(23,34)],skin)
 arm([(11,23),(8,25),(7,21),(5,21),(5,28),(8,30),(11,28)],ink);arm([(11,24),(8,26),(7,23),(6,23),(6,27),(8,29),(11,27)],cream)
 # high bun, ribbon, bob
 g([(14,7),(14,4),(17,1),(22,1),(25,4),(24,8),(20,10)],ink);g([(15,6),(16,4),(18,2),(22,2),(24,4),(23,7)],hair);l([(17,4),(19,3),(21,3)],shine)
 g([(8,13),(10,9),(14,6),(21,6),(25,9),(27,14),(26,20),(27,22),(21,23),(12,23),(8,21)],ink)
 g([(9,14),(11,10),(15,7),(21,7),(25,11),(26,15),(25,20),(24,22),(11,21),(9,19)],hair)
 if not back:
  g([(10,15),(14,11),(22,12),(24,15),(23,19),(20,22),(14,22),(10,19)],'#d99683');g([(11,15),(15,11),(22,13),(23,15),(22,19),(20,21),(14,21),(11,18)],skin)
  g([(10,13),(14,9),(22,10),(24,15),(21,13),(19,11),(18,14),(16,12),(13,14),(10,16)],hair)
  for x in (12,19):
   r((x,14,x+2,14),ink);r((x,15,x+2,17),cream);a=x+(direction=='right');r((a,15,a+1,17),'#905353');t(x+{'left':0,'down':1,'right':2}[direction],15,ink)
  l([(16,19),(17,19)],dark);t(11,18,'#eb9780');t(22,18,'#eb9780')
 else:l([(11,19),(14,21),(21,21),(24,19)],'#355961')
 l([(11,12),(13,10),(16,9)],shine);l([(16,6),(21,6),(24,8)],red)
 g([(23,7),(26,5),(27,5),(26,8),(29,10),(25,10)],dark);l([(24,8),(26,6)],red);l([(25,9),(27,9)],red);t(24,8,gold)
 if back: p.image.paste(p.image.crop((1,0,32,23)).transpose(Image.Transpose.FLIP_LEFT_RIGHT),(1,0))
 # stems and fruit
 def X(x):return 32-x if back else x
 for x,y in [(3,24),(8,26)]:
  l([(X(6),19),(X(x),y-1)],'#65553f');x=X(x);g([(x-2,y),(x-1,y-1),(x+1,y-1),(x+2,y),(x+2,y+2),(x+1,y+3),(x-1,y+3),(x-2,y+2)],dark);r((x-1,y,x+1,y+2),red);t(x-1,y,'#ffb592')
 arm([(5,19),(7,19),(7,23),(5,23)],skin);arm([(5,18),(2,18),(1,16),(4,16)],'#83a156')
 return p.image
sheet=Image.new('RGBA',(128,192));frames=[]
for j,d in enumerate(('down','left','right','up')):
 for i in range(4):sheet.paste(draw(d,i),(32*i,48*j))
sheet.save(out/'sheet.png');draw('down',0).save(out/'sakurane.png')
for i in range(4):
 b=Image.new('RGB',(144,52),'#f4eedf')
 for j in range(4):
  im=sheet.crop((32*i,48*j,32*i+32,48*j+48));b.paste(im,(2+36*j,2),im)
 frames.append(b.resize((720,260),Image.Resampling.NEAREST))
frames[0].save(out/'views.png');frames[0].save(out/'walk.gif',save_all=True,append_images=frames[1:],duration=180,loop=0)

