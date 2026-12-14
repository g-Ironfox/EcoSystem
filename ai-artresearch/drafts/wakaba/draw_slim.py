from pathlib import Path
from PIL import Image,ImageColor
out=Path(__file__).parent
old=Image.open(out/'wakaba-fine.png').convert('RGBA')
im=old.copy()
colors={k:ImageColor.getcolor('#'+v,'RGBA') for k,v in zip('IHSFGV','493c4c ba724b 86494a f3bc72 527f71 86af79'.split())}
colors['.']=(0,0,0,0)
# Side hair sweeps out from under the kerchief. Rows start at x=1.
rows=['.....IHHH','....IFHH','....IFHSH','...IHHSSH','...IHHSSI','..ISHHSI','..IFHSII','..IHHI.','..ISHI.','..ISHI.','.IFHI..','.IHSI...','..IHHI.','..ISHI','.IHHI.','.IFSI.','..ISHI.','..IHI..','..VGG.','..GGG.','..IHI.','.IHSI.','.ISI..','.I...','....']
for y,row in enumerate(rows,14):
 for x,k in enumerate(row,1):im.putpixel((x,y),colors[k])
for y in range(48):
 for x in range(32):
  if im.getpixel((x,y))!=old.getpixel((x,y)):
   assert 1<=x<=9 and 14<=y<=38 and old.getpixel((x,y)) in colors.values()
im.save(out/'wakaba-slim.png')
b=Image.new('RGB',(532,424),'#f4eedf')
for i,a in enumerate((old,im)):
 big=a.resize((224,336),0);b.paste(big,(21+266*i,18),big);b.paste(a,(117+266*i,368),a)
b.save(out/'slim-compare.png')





