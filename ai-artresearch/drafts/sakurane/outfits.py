from pathlib import Path
import sys
from PIL import Image,ImageDraw
out=Path(__file__).resolve().parent
skill=out.parents[1]/'skills/design-pixel-characters'
sys.path.insert(0,str(skill/'scripts'))
from pixel_canvas import Pixels
ink='#493e51';hair='#477577';shine='#81aba0';skin='#f5cbb0';cream='#fff0ce';red='#dd5159';dark='#953e50';blue='#565878';gold='#efb16c'
def draw(direction,step,v):
 p=Pixels();r=p.rect;g=p.poly;l=p.line;t=p.dot;back=direction=='up'
 def side(pts,c):
  g(pts,c);g([(33-x,y) for x,y in pts],c)
 apricot='#eaa15f';rust='#aa5e49';navy='#4b5169';sky='#8296ac';jade='#53877e'
 for i,x in enumerate((11,19)):
  y=46-2*(step==1+2*i);r((x,36,x+3,y-3),skin);r((x,y-5,x+3,y-3),cream)
  r((x-1,y-2,x+4,y),ink);r((x,y-2,x+3,y-1),'#aa665b')
  if v==1:r((x,39,x+3,y-2),rust);r((x,39,x+3,40),gold)
 # lower garment
 if v==0:
  side([(11,31),(16,31),(16,36),(15,39),(10,39),(9,36)],ink)
  side([(12,32),(16,32),(15,37),(10,37)],blue);r((11,38,14,38),sky);r((19,38,22,38),sky)
 elif v==1:
  side([(11,29),(16,30),(16,35),(15,41),(10,41),(9,38)],ink)
  side([(12,30),(16,31),(14,40),(11,40),(10,37)],sky)
  r((11,39,14,40),navy);r((19,39,22,40),navy)
 else:
  side([(11,31),(16,32),(16,35),(15,42),(9,42),(9,37)],ink)
  side([(12,32),(16,32),(14,41),(10,41),(10,37)],'#ad715d')
  r((10,40,14,41),gold);r((19,40,23,41),gold)
 for x in (6,24):r((x,31,x+2,34),skin)
 if v==0:
  # cropped orchard jacket, rolled cuffs
  side([(16,22),(11,22),(8,24),(5,30),(5,32),(9,32),(10,30),(10,33),(16,33)],ink)
  side([(16,23),(11,23),(9,25),(6,30),(9,30),(11,27),(11,32),(16,32)],apricot)
  r((6,30,9,31),cream);r((24,30,27,31),cream);r((11,32,22,32),rust)
  if not back:
   g([(13,23),(20,23),(18,27),(18,32),(15,32),(15,27)],cream);l([(12,24),(14,26)],rust);l([(21,24),(19,26)],rust)
  else:g([(11,23),(22,23),(20,26),(13,26)],rust)
 elif v==1:
  side([(16,22),(11,22),(8,24),(5,29),(6,31),(9,31),(10,29),(11,32),(16,32)],ink)
  side([(16,23),(11,23),(9,25),(6,29),(9,29),(11,27),(12,31),(16,31)],cream)
  r((11,31,22,32),navy);r((6,30,9,30),gold);r((24,30,27,30),gold)
  g([(11,23),(22,23),(20,25),(16,27),(12,25)],jade)
 else:
  side([(16,22),(10,22),(7,25),(5,30),(6,32),(9,32),(10,29),(10,34),(16,34)],ink)
  side([(16,23),(11,23),(8,26),(6,30),(9,30),(11,27),(11,33),(16,33)],cream)
  g([(10,23),(23,23),(25,26),(21,28),(16,30),(11,28),(8,26)],jade);r((11,32,22,33),navy)
  if not back:l([(14,23),(17,26),(19,23)],cream)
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
 l([(11,12),(13,10),(16,9)],shine)
 l([(16,6),(21,6),(24,8)],gold)
 if back: p.image.paste(p.image.crop((1,0,32,23)).transpose(Image.Transpose.FLIP_LEFT_RIGHT),(1,0))
 if v!=1 or not back:
  x,y=[(25,8),(17,24),(20,32)][v];sign=-1 if back else 1
  if back:x=33-x
  def pt(a,b):return (x+a*sign,y+b)
  g([pt(0,0),pt(2,-2),pt(4,-2),pt(3,0)],'#95b665')
  for dx,dy in [(-2,3),(2,4)]:
   l([pt(0,0),pt(dx,dy)],'#765042');a,b=pt(dx,dy);r((a-1,b,a+1,b+2),dark);r((a-1,b,a+1,b+1),red);t(a-1,b,'#ffb592')
 return p.image
out=out/'outfits';out.mkdir(exist_ok=True)
board=Image.new('RGB',(108,52),'#f4eedf')
for v in range(3):
 sheet=Image.new('RGBA',(128,192));frames=[]
 for j,d in enumerate(('down','left','right','up')):
  for i in range(4):sheet.paste(draw(d,i,v),(32*i,48*j))
 sheet.save(out/f'{v+1}-sheet.png');im=draw('down',0,v);board.paste(im,(2+36*v,2),im)
 for i in range(4):
  b=Image.new('RGB',(144,52),'#f4eedf')
  for j in range(4):
   im=sheet.crop((32*i,48*j,32*i+32,48*j+48));b.paste(im,(2+36*j,2),im)
  frames.append(b.resize((720,260),Image.Resampling.NEAREST))
 frames[0].save(out/f'{v+1}.gif',save_all=True,append_images=frames[1:],duration=180,loop=0)
board.resize((756,364),Image.Resampling.NEAREST).save(out/'compare.png')

