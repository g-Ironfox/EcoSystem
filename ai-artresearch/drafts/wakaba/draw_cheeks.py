from pathlib import Path
from PIL import Image
out=Path(__file__).parent
old=Image.open(out/'wakaba-swept.png').convert('RGBA')
im=old.copy()
colors={'I':old.getpixel((7,19)),'A':old.getpixel((11,21)),'K':old.getpixel((12,21))}
for y,left,row in [(21,8,'IAKK'),(22,9,'IAKK'),(23,10,'IAAA'),(24,12,'I')]:
 for x,key in enumerate(row,left):
  for xx in (x,32-x):im.putpixel((xx,y),colors[key])
assert all(im.getpixel((x,y))==old.getpixel((x,y)) for y in range(48) for x in range(32) if not (21<=y<=23 and (8<=x<=13 or 19<=x<=24)))
im.save(out/'wakaba-cheeks.png')
board=Image.new('RGB',(532,424),'#f4eedf')
for i,a in enumerate((old,im)):
 big=a.resize((224,336),0)
 board.paste(big,(21+266*i,18),big)
 board.paste(a,(117+266*i,368),a)
board.save(out/'cheeks-compare.png')
