from pathlib import Path
from PIL import Image,ImageDraw
root=Path(__file__).parent
front=Image.open(root/'sayo.png').convert('RGBA')
yawn=Image.open(root/'yawn-waist-ink.png').convert('RGBA')
ink='#43394f'; hair='#46496b'; low='#34344e'; skin='#f9cfaf'; rose='#dc927e'; cream='#fff0cd'; wool='#e5b687'; teal='#61858a'; gold='#ffc561'
clear=(0,0,0,0)
def back():
    im=front.copy();d=ImageDraw.Draw(im)
    for y in range(9,25):
        for x in range(6,28):
            if im.getpixel((x,y))[3]:d.point((x,y),hair)
    d.polygon([(7,17),(11,20),(16,21),(22,20),(25,17),(24,21),(26,22),(21,22),(20,24),(11,24),(10,21),(6,21)],low)
    d.line([(24,8),(25,9),(26,12),(26,15),(25,19),(24,20),(26,22),(22,22),(20,24),(11,24),(9,21),(6,21),(7,19),(6,14),(8,9)],ink)
    d.line([(11,25),(21,25)],teal);d.rectangle((12,26,20,33),cream);d.line([(12,26),(15,27),(18,27),(20,26)],wool)
    for x in (10,17):d.rectangle((x+1,43,x+4,43),'#804857')
    for x,y in [(7,10),(8,10),(7,11),(7,12),(8,13),(9,13)]:d.point((x,y),gold)
    return im

def gaze(offset):
    im=front.copy();d=ImageDraw.Draw(im)
    for x in (11,18):
        d.rectangle((x,17,x+2,19),cream)
        a=x+offset
        d.rectangle((a,17,a+1,19),teal)
        d.rectangle((a,17,a+1,17),low)
        d.point((a+offset,18),'#3e5669')
        d.point((a+1-offset,19),'#91b3a7')
        d.point((x+2-2*offset,19),skin)
    return im

def preview(row,z=5):
    p=Image.new('RGB',(36*len(row)+4,52),'#f4eedf')
    for j,a in enumerate(row):p.paste(a,(4+36*j,2),a)
    return p.resize((p.width*z,p.height*z),0)
poses=[front,gaze(0),gaze(1),back()]
preview(poses).save(root/'poses-soft.png')

def stride(pose,i):
    im=pose.copy()
    if i in (1,3):
        x=10 if i==1 else 17
        im.paste(clear,(x,39,x+6,47))
        im.paste(pose.crop((x,41,x+6,47)),(x,39))
        im.paste(pose.crop((x,39,x+6,40)),(x,38))
    return im

def motion(stage):
    if stage==0:return front.copy()
    if stage==4:return yawn.copy()
    im=front.copy();d=ImageDraw.Draw(im)
    for x in (11,18):
        d.rectangle((x,16,x+3,19),skin)
        if stage<3:
            im.paste(front.crop((x,17,x+3,19)),(x,18))
            d.line([(x,17),(x+3,17)],ink)
        else:im.paste(yawn.crop((x,16,x+4,20)),(x,16))
    if stage==1:return im
    im.paste(yawn.crop((7,32,13,37)),(7,32))
    d.rectangle((8,29,12,31),cream)
    if stage==2:
        d.polygon([(8,28),(11,28),(14,30),(14,33),(10,34),(7,33),(7,29)],ink)
        d.rectangle((8,29,12,32),cream);d.rectangle((11,29,13,31),wool)
        d.rectangle((13,28,16,30),rose);d.rectangle((13,28,15,29),skin)
    if stage==3:
        d.rectangle((8,32,12,33),clear);d.rectangle((11,32,13,33),cream);d.point((10,33),ink)
        d.rectangle((15,20,17,20),skin);d.rectangle((16,20,17,21),'#ad555c')
        d.polygon([(8,28),(12,26),(15,29),(12,32),(8,33),(7,31)],ink)
        d.polygon([(8,29),(12,27),(14,29),(11,31),(8,32)],cream)
        d.line([(11,27),(13,29)],wool,2)
        d.rectangle((13,25,16,27),rose);d.rectangle((13,24,15,26),skin)
    return im

def sheet(rows,name):
    out=Image.new('RGBA',(32*len(rows[0]),48*len(rows)))
    for y,row in enumerate(rows):
        for x,f in enumerate(row):out.paste(f,(32*x,48*y))
    out.save(root/name)
    check=Image.open(root/name)
    for y,row in enumerate(rows):
        for x,f in enumerate(row):assert check.crop((32*x,48*y,32*x+32,48*y+48)).tobytes()==f.tobytes()

def animate(frames,ms,name):
    frames[0].save(root/name,save_all=True,append_images=frames[1:],duration=ms,loop=0,disposal=2,optimize=False)
    gif=Image.open(root/name);assert gif.n_frames==len(frames)
    for i,f in enumerate(frames):
        gif.seek(i);assert gif.info['duration']==ms[i] and gif.convert('RGB').tobytes()==f.tobytes()
walk=[[stride(p,i) for i in range(4)] for p in poses]
for j,row in enumerate(walk):
    for i,im in enumerate(row):
        assert im.getbbox()[3]==47
        if j in (1,2):
            delta={(x,y) for x in range(32) for y in range(48) if im.getpixel((x,y))!=walk[0][i].getpixel((x,y))}
            assert delta and all(17<=y<=19 and (11<=x<=13 or 18<=x<=20) for x,y in delta)
        for leg,x in enumerate((10,17)):
            assert im.crop((x,38,x+6,47)).getbbox()[3]==9-2*(i==leg*2+1)
idle=[motion(i) for i in [0,1,2,3,4,3,2,1]]
sheet(walk,'sayo-walk-soft.png')
animate([preview(col) for col in zip(*walk)],[160]*4,'sayo-walk-soft.gif')
old=Image.open(root/'sayo-walk.png');new=Image.open(root/'sayo-walk-soft.png')
board=Image.new('RGB',(540,348),'#f4eedf')
for j,src in enumerate([old,new]):
 for k,y in enumerate([48,96]):
  spr=src.crop((0,y,32,y+48));board.paste(spr,(119+270*k,140+j*174),spr)
  part=spr.crop((4,7,28,25)).resize((168,126),0);board.paste(part,(51+270*k,10+j*174),part)
board.save(root/'eyes-compare.png')
for y in range(192):
 for x in range(128):
  if old.getpixel((x,y))!=new.getpixel((x,y)):
   assert y//48 in (1,2) and 17<=y%48<=19 and x%32 in (11,12,13,18,19,20)
