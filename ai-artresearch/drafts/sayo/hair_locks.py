from pathlib import Path
from PIL import Image
out=Path(__file__).parent
locks=[[(9,12),(9,13),(9,14),(8,15),(9,15),(8,16),(8,17),(8,18)],[(12,10),(12,11),(12,12),(11,12),(11,13),(11,14)],[(16,9),(16,10),(16,11),(15,11),(15,12)],[(19,11),(19,12),(19,13),(18,13)],[(24,14),(24,15),(24,16),(25,16),(25,17)]]
points=set(sum(locks,[]))
board=Image.new('RGB',(576,426),'#f4eedf')
for j,(source,name) in enumerate([('yawn-waist-ink','yawn'),('sayo','sayo')]):
 a=Image.open(out/(source+'.png')).convert('RGBA');b=a.copy()
 for p in points:
  assert a.getpixel(p)==(70,73,107,255),p
  b.putpixel(p,(54,55,86,255))
 b.save(out/(name+'-locks.png'))
 assert {(x,y) for x in range(32) for y in range(48) if a.getpixel((x,y))!=b.getpixel((x,y))}==points
 if not j:
  for i,sprite in enumerate([Image.open(out/'yawn-flow.png'),b]):
   c=sprite.crop((4,2,28,25)).resize((264,253),0);board.paste(c,(12+i*288,6),c)
 for i,sprite in enumerate((Image.open(out/(name+'-flow.png')),b)):
  c=sprite.resize((96,144),0);board.paste(c,(48+i*288+j*96,266),c)
board.save(out/'locks-compare.png')
