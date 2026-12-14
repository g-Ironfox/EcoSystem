from PIL import Image
from pathlib import Path
out=Path(__file__).parent
# Tapered shadows between locks, starting under the crown.
locks=[[(14,10),(13,11),(12,11),(11,12),(10,13),(10,14),(9,15)],[(9,13),(8,14),(8,15),(8,16),(8,17),(9,16)],[(16,9),(17,10),(18,11),(19,11),(20,12)],[(21,14),(22,14),(23,15),(24,16),(24,17)]]
base=(70,73,107,255)
shade=(57,59,92,255)
board=Image.new('RGB',(576,448),'#f4eedf')
for j,(source,name) in enumerate([('yawn-waist-ink','yawn'),('sayo','sayo')]):
 a=Image.open(out/(source+'.png')).convert('RGBA');b=a.copy()
 for lock in locks:
  for p in lock:
   assert a.getpixel(p)==base,p
   b.putpixel(p,shade)
 b.save(out/(name+'-flow.png'))
 assert { (x,y) for x in range(32) for y in range(48) if a.getpixel((x,y))!=b.getpixel((x,y)) }==set(sum(locks,[]))
 if j==0:
  for i,sprite in enumerate([Image.open(out/'yawn-shadow.png'),b]):
   c=sprite.crop((4,2,28,25)).resize((264,253),0);board.paste(c,(12+i*288,6),c)
 for i,sprite in enumerate([Image.open(out/'yawn-flow.png'),b]):
  c=sprite.resize((96,144),0);board.paste(c,(96+i*288,260),c);board.paste(sprite,(128+i*288,398),sprite)
board.save(out/'flow-preview.png')
