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
 for x in (12,19):
  r((x,33,x+2,43),ink);r((x,36,x+2,42),blue);r((x-1,43,x+3,46),ink);r((x,43,x+2,45),'#ad6855');r((x,43,x+2,43),gold)
 side([(16,23),(12,23),(10,25),(8,32),(8,34),(11,34),(11,37),(16,37)],ink)
 side([(16,24),(12,24),(10,28),(9,32),(11,32),(12,29),(12,36),(16,36)],'#c17850')
 for x in (9,22):r((x,33,x+2,33),cream);r((x,34,x+1,36),skin)
 r((12,26,21,34),apricot);r((16,27,17,36),cream);r((12,35,21,35),rust)
 g([(11,21),(22,21),(23,24),(20,26),(14,27),(10,24)],ink)
 g([(11,22),(22,22),(22,24),(16,26),(11,24)],'#853c50');l([(12,23),(17,24),(21,23)],'#df7162')
 g([(12,24),(14,25),(13,31),(10,30)],'#a94951');l([(11,29),(13,30)],gold)
 # high bun, ribbon, bob
 g([(14,7),(14,3),(17,0),(21,0),(24,3),(23,8),(20,10)],ink);g([(15,6),(15,3),(18,1),(21,1),(23,3),(22,7)],hair);l([(17,4),(19,3),(21,3)],shine)
 g([(8,13),(10,9),(14,6),(21,6),(25,9),(26,14),(25,20),(24,25),(22,21),(12,21),(9,25),(8,19)],ink)
 g([(9,14),(11,10),(15,7),(21,7),(25,11),(25,15),(23,22),(21,19),(12,20),(10,22),(9,18)],hair)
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
  x,y=[(24,8),(17,24),(20,32)][v];sign=-1 if back else 1
  if back:x=33-x
  def pt(a,b):return (x+a*sign,y+b)
  g([pt(0,0),pt(2,-2),pt(4,-2),pt(3,0)],'#95b665')
  for dx,dy in [(-2,3),(2,4)]:
   l([pt(0,0),pt(dx,dy)],'#765042');a,b=pt(dx,dy);r((a-1,b,a+1,b+2),dark);r((a-1,b,a+1,b+1),red);t(a-1,b,'#ffb592')
 return p.image

im=draw('down',0,0);im.save(out/'slim.png');b=Image.new('RGB',(72,52),'#f4eedf');old=Image.open(out/'outfits/1-sheet.png').crop((0,0,32,48));b.paste(old,(2,2),old);b.paste(im,(38,2),im);b.resize((504,364),Image.Resampling.NEAREST).save(out/'slim-preview.png')
