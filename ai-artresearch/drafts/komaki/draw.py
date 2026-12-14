from pathlib import Path
import sys,subprocess
from PIL import Image, ImageDraw,ImageFont
out=Path(__file__).resolve().parent
skill=out.parents[1]/'skills/design-pixel-characters'
sys.path.insert(0,str(skill/'scripts'))
from pixel_canvas import Pixels
I='#463c4e';milk='#fff1d5';shadow='#ccb4a4';coal='#564b60';rose='#cd5a50';coral='#ef9480';skin='#f6cdb1';teal='#517579';deep='#36505b';brass='#edaf48'
def draw(d='down',step=0):
 p=Pixels();g=p.poly;r=p.rect;l=p.line;t=p.dot;back=d=='up'
 for k,x in enumerate((11,18)):
  y=46-2*(step==1+k*2);r((x,36,x+3,y-3),skin);r((x,y-5,x+3,y),I);r((x,y-5,x+3,y-5),'#e5ab79');r((x-1,y-2,x+4,y),I);r((x,y-3,x+3,y-1),'#9c6256')
 # work breeches
 g([(11,29),(21,29),(23,36),(22,39),(17,39),(16,36),(15,39),(10,39),(9,36)],I)
 g([(12,30),(20,30),(22,36),(21,38),(18,38),(16,35),(14,38),(11,38),(10,36)],teal)
 for x in (10,17):r((x,37,x+5,38),deep);r((x+1,37,x+4,37),'#769799')
 # linen blouse and fitted waistcoat
 g([(11,22),(21,22),(24,25),(25,30),(24,32),(21,31),(21,33),(11,33),(11,31),(8,32),(7,30),(8,25)],I)
 for x in (8,21):
  r((x,26,x+3,30),milk);r((x,30,x+3,30),shadow);r((x if x==8 else 22,31,x+2 if x==8 else 24,33),skin)
 g([(9,26),(11,23),(21,23),(23,26),(20,29),(12,29)],milk)
 r((11,26,21,32),deep);r((12,26,20,31),teal);r((11,32,21,32),'#915648')
 if not back:
  g([(11,23),(21,23),(19,26),(16,28),(12,26)],'#923e47');g([(11,23),(21,23),(16,26)],rose)
  r((15,27,17,29),brass);r((14,29,18,29),'#ffcf65');t(16,30,I);t(15,27,milk)
 else:g([(11,23),(21,23),(17,26),(14,26)],rose)
 # loose champagne bob
 g([(6,14),(8,9),(12,5),(16,5),(18,3),(19,5),(22,6),(25,10),(26,16),(25,20),(26,23),(21,24),(17,22),(11,24),(6,23),(7,20)],I)
 g([(7,14),(9,10),(12,6),(21,6),(24,10),(25,16),(24,20),(25,22),(20,23),(16,21),(10,23),(7,22),(8,20)],shadow)
 g([(7,16),(10,9),(14,6),(20,6),(24,11),(24,19),(21,21),(10,20)],milk)
 if not back:
  g([(9,14),(14,10),(22,12),(23,18),(20,22),(13,22),(9,19)],'#d89483');g([(10,14),(16,10),(22,13),(22,18),(19,21),(13,21),(10,18)],skin)
  for x in (11,18):
   r((x,14,x+2,17),milk);a=x+int(d=='right');r((a,15,a+1,17),teal);r((x,14,x+2,14),I);t(x+{'down':1,'left':0,'right':2}[d],15,I)
  t(10,18,coral);t(22,18,coral);l([(15,19),(17,19)],'#a35456');t(16,20,coral)
  g([(8,16),(10,10),(14,7),(21,8),(23,14),(19,12),(17,10),(16,14),(14,12),(10,15)],milk)
  g([(19,6),(22,7),(24,11),(24,17),(23,19),(21,13),(19,11),(18,9)],coal);l([(21,9),(22,10)],'#857284')
 else:
  g([(21,7),(18,6),(17,9),(20,13),(22,19),(24,16),(23,10)],coal);l([(12,19),(14,21),(19,21),(22,19)],shadow)
 for x in (8,24):t(x,25,milk);t(x,24,I)
 if not back:
  for x in (11,18):l([(x,14),(x+2,14)],I)
  l([(7,14),(8,18),(8,21)],shadow)
 # small horns and folded ears
 for x in (9,21):
  g([(x,8),(x,4),(x+1,2),(x+3,6),(x+3,8)],I);r((x+1,5,x+1,7),brass);t(x+2,7,brass)
 g([(8,10),(5,9),(3,10),(4,14),(6,15),(9,13)],I);g([(8,11),(4,10),(4,11),(5,13),(6,14)],milk);l([(4,12),(6,13)],coral)
 g([(23,11),(27,9),(29,10),(28,13),(26,15),(24,14)],I);g([(24,12),(27,10),(28,11),(27,13),(25,14)],coal);l([(26,13),(28,11)],coral)
 l([(3,10),(3,12),(5,14),(7,14)],I);l([(4,10),(6,10)],I);l([(29,10),(29,12),(27,14)],I)
 if back:p.image.paste(p.image.crop((1,0,32,24)).transpose(Image.Transpose.FLIP_LEFT_RIGHT),(1,0))
 for x in (8,24):l([(x,24),(x,27)],I)
 return p.image
im=draw();im.save(out/'komaki.png');board=Image.new('RGB',(40,54),'#f4eedf');board.paste(im,(4,3),im);board.resize((320,432),Image.Resampling.NEAREST).save(out/'preview.png')
subprocess.run([sys.executable,str(skill/'scripts/compare_balance.py'),str(skill/'assets/sakurane.png'),str(out/'komaki.png'),str(skill/'assets/mainoha-down.png'),'--out',str(out/'balance.png')],check=True)

sheet=Image.new('RGBA',(128,192));frames=[]
for i in range(4):
 b=Image.new('RGB',(144,52),'#f4eedf')
 for j,d in enumerate(('down','left','right','up')):
  im=draw(d,i);assert im.getbbox()[3]==47;sheet.paste(im,(i*32,j*48));b.paste(im,(j*36+2,2),im)
 frames.append(b.resize((576,208),Image.Resampling.NEAREST))
sheet.save(out/'sheet.png');frames[0].save(out/'views.png');frames[0].save(out/'walk.gif',save_all=True,append_images=frames[1:],duration=160,loop=0)

