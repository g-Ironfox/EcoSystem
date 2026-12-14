from pathlib import Path
from PIL import Image,ImageDraw
out=Path(__file__).parent
front=Image.open(out/'wakaba-mid.png').convert('RGBA')
back=front.copy()
d=ImageDraw.Draw(back)
r=d.rectangle;g=d.polygon;l=d.line
I='#493c4c';H='#ba724b';S='#86494a';F='#f3bc72';M='#fff3cd';G='#527f71';V='#86af79';B='#395964';Y='#efb950';O='#cc753d'
r((0,0,31,24),(0,0,0,0));r((0,25,7,38),(0,0,0,0))
r((12,25,20,34),Y);r((10,25,22,26),I)
g([(10,25),(22,25),(21,28),(18,30),(14,30),(11,28)],O)
g([(10,25),(22,25),(20,28),(17,29),(15,29),(12,28)],M)
for x in (10,17):r((x+1,43,x+3,44),B)
# Hair gathered towards her right ear.
g([(6,12),(26,12),(25,21),(21,24),(11,24),(7,20)],I)
g([(7,12),(25,12),(24,20),(21,23),(11,23),(8,20)],S)
g([(8,13),(24,13),(24,19),(19,21),(13,22),(9,19)],H)
l([(13,22),(20,21),(24,19)],S)
# Folded scarf with ivory hem.
g([(6,10),(10,6),(13,3),(18,3),(23,5),(26,9),(26,15),(17,20),(14,20),(6,15)],I)
g([(7,10),(11,6),(13,4),(18,4),(22,6),(25,9),(25,14),(17,19),(14,19),(7,14)],G)
g([(9,10),(11,7),(14,5),(18,5),(21,7),(15,6)],V)
l([(7,13),(14,17),(17,17),(25,13)],M)
# Preserve the exact tie and interwoven locks from the approved view.
for y in range(17,39):
 for x in range(1,8 if y>20 else 9):
  if front.getpixel((x,y))[3]:back.putpixel((32-x,y),front.getpixel((x,y)))
for y in range(8,15):
 for x in range(21,29):
  c=front.getpixel((x,y))
  if c[3] and (x>=26 or c[:3] in [(255,243,205),(239,185,80),(134,175,121)]):back.putpixel((32-x,y),c)
assert back.getbbox()[3]==47
back.save(out/'wakaba-back.png')
b=Image.new('RGB',(532,424),'#f4eedf')
for i,a in enumerate((front,back)):
 big=a.resize((224,336),0);b.paste(big,(21+266*i,18),big);b.paste(a,(117+266*i,368),a)
b.save(out/'front-back.png')
