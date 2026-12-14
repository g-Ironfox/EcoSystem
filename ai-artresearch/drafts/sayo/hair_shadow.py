from PIL import Image
rows={12:[14,15,18],13:[12,15,16,19],14:[11,16,19,22,23],15:[10,11,17,23,24],16:[9,10,24,25],17:[8,9,24,25],18:[8,9,23,24],19:[8,24],20:[7,8,24],21:[23]}
for src,dest in [('yawn-waist-ink','yawn-shadow'),('sayo','sayo-shadow')]:
 a=Image.open(src+'.png').convert('RGBA');b=a.copy()
 for y,xs in rows.items():
  for x in xs:
   if a.getpixel((x,y))==(70,73,107,255):b.putpixel((x,y),(52,52,78,255))
 b.save(dest+'.png'); print(dest,sum(a.getpixel((x,y))!=b.getpixel((x,y)) for x in range(32) for y in range(48)))
 if dest=='yawn-shadow':
  c=Image.new('RGB',(532,398),'#f4eedf')
  for j,i in enumerate((a,b)):
   p=i.resize((224,336),0);c.paste(p,(21+266*j,8),p);c.paste(i,(117+266*j,345),i)
  c.save('shadow-compare.png')
