from pathlib import Path
from PIL import Image,ImageDraw
import subprocess,sys
out=Path(__file__).resolve().parent
skill=out.parents[1]/'skills/design-pixel-characters'
im=Image.new('RGBA',(32,48));d=ImageDraw.Draw(im);r=d.rectangle;g=d.polygon;l=d.line;t=d.point
I='#493c4c';H='#ba724b';S='#86494a';F='#f3bc72';M='#fff3cd';K='#facfb0';A='#df9278';G='#527f71';V='#86af79';B='#395964';Y='#efb950';O='#cc753d'
# boots, folded trousers
for x in (10,17):
 r((x,34,x+5,39),I);r((x+1,40,x+4,45),I);r((x,44,x+5,46),I);r((x+1,35,x+4,39),'#73627a');r((x+1,41,x+4,45),B);r((x+1,40,x+4,41),G);r((x+1,43,x+2,43),'#74998c')
# Low braid, overlapping sections from the nape to the tie.
braid = [
 '....III',
 '...ISHH',
 '..IFHHSS',
 '.IFHHSSI',
 '.IFHSHI',
 '..ISHHFI',
 '.ISHHFI',
 'IFHHSI',
 'IFHSHI',
 '.ISHHI',
 '.IHHI',
 '..ISHI',
 '..IHSI',
 '..VVGG',
 '..GGGG',
 '..IHSI',
 '.IHHSI',
 '.IHSI',
 '.II',
]
for y,row in enumerate(braid,20):
 for x,key in enumerate(row.replace(' ',''),1):
  if key!='.':t((x,y),dict(I=I,H=H,S=S,F=F,G=G,V=V)[key])
# ochre rain jacket
g([(12,23),(20,23),(24,27),(24,33),(22,33),(22,36),(10,36),(10,33),(8,33),(8,28)],I)
for x in (9,21):
 r((x,28,x+2,32),Y);r((x,31,x+2,32),O);r((x,33,x+2,35),K)
r((11,26,21,35),Y);r((11,31,11,33),I);r((21,31,21,33),I);r((11,35,21,35),O)
for y in [30,33]:t((16,y),S)
l([(12,32),(13,33)],O);l([(20,32),(19,33)],O)
g([(10,24),(22,24),(22,26),(16,29),(10,26)],M);g([(12,24),(20,24),(16,27)],G)
# hair and cheek
g([(6,12),(8,8),(13,5),(20,5),(24,9),(26,14),(25,21),(22,24),(10,24),(7,21)],I)
g([(7,13),(12,8),(22,9),(25,14),(24,21),(21,23),(10,23),(8,20)],S)
g([(9,14),(16,10),(23,14),(23,19),(19,23),(13,23),(9,19)],A)
g([(10,14),(16,11),(22,14),(22,19),(19,22),(13,22),(10,19)],K)
g([(8,19),(8,11),(16,7),(23,10),(24,19),(21,15),(19,12),(20,15),(15,12),(12,15),(12,13)],H)
for x in (11,18):
 r((x,16,x+2,19),M);r((x,16,x+2,16),I);a=x+int(x==11);r((a,17,a+1,19),G);r((a,17,a+1,17),B)
r((9,20,10,20),'#f09278');r((22,20,23,20),'#f09278');r((15,21,17,21),'#ac5355')
# green triangular kerchief, pear flower clasp
g([(7,13),(6,9),(9,6),(14,3),(19,3),(24,6),(27,11),(26,18),(22,12),(15,9)],I)
g([(7,11),(8,8),(14,4),(19,4),(23,6),(26,11),(25,14),(22,11),(15,8)],G)
g([(8,10),(10,7),(14,4),(19,4),(22,6),(16,6)],V)
l([(8,12),(14,9),(17,9),(22,12)],M)
g([(23,12),(25,8),(28,8),(27,11)],V)
for x,y in [(23,10),(21,12),(25,12),(22,14),(24,14)]:r((x-1,y-1,x,y),M)
r((22,11,23,12),Y)

old=Image.open(out/'wakaba-braid.png').convert('RGBA')
assert all(old.getpixel((x,y))==im.getpixel((x,y)) for x in range(32) for y in range(48) if not (1<=x<=9 and 20<=y<=38))
assert all(im.getpixel((7,y))[3]==0 for y in range(27,35))
im.save(out/'wakaba-fine.png')
board=Image.new('RGB',(532,424),'#f4eedf')
for i,img in enumerate((old,im)):
 board.paste(img,(117+266*i,368),img)
 big=img.resize((224,336),0);board.paste(big,(21+266*i,18),big)
board.save(out/'fine-compare.png')

