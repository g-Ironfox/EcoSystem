from pathlib import Path
from PIL import Image
out=Path(__file__).parent
old=Image.open(out/'yawn.png').convert('RGBA');new=old.copy()
ink=old.getpixel((11,33));wool=old.getpixel((12,34));cream=old.getpixel((12,33))
for y in (33,34,35):new.putpixel((10,y),ink)
new.putpixel((11,33),cream);new.putpixel((11,34),wool)
assert sum(a!=b for a,b in zip(old.getdata(),new.getdata()))==5
new.save(out/'yawn-waist.png')
b=Image.new('RGB',(532,398),'#f4eedf')
for j,a in enumerate((old,new)):
 p=a.resize((224,336),0);b.paste(p,(21+266*j,8),p);b.paste(a,(117+266*j,345),a)
b.save(out/'waist-compare.png')
