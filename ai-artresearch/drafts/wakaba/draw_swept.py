from PIL import Image
from pathlib import Path
out=Path(__file__).parent
old=Image.open(out/'wakaba-tucked.png').convert('RGBA')
im=old.copy()
ink=old.getpixel((7,19))
shadow=old.getpixel((8,20))
for y,left,right in [(21,9,23),(22,11,21),(23,12,20),(24,12,20)]:
 for x in range(7,26):
  if x<left or x>right:im.putpixel((x,y),(0,0,0,0))
  elif x in (left,right):im.putpixel((x,y),ink)
for x in (8,24): im.putpixel((x,19),shadow)
assert all(old.getpixel((x,y))==im.getpixel((x,y)) for y in range(48) for x in range(32) if not (19<=y<=24 and (7<=x<=12 or 20<=x<=25)))
im.save(out/'wakaba-swept.png')
board=Image.new('RGB',(532,424),'#f4eedf')
for i,a in enumerate((old,im)):
 big=a.resize((224,336),0)
 board.paste(big,(21+266*i,18),big)
 board.paste(a,(117+266*i,368),a)
board.save(out/'swept-compare.png')
