from pathlib import Path
import sys, subprocess
from PIL import Image
out=Path(__file__).resolve().parent
skill=out.parents[1]/'skills/design-pixel-characters'
sys.path.insert(0,str(skill/'scripts'))
from pixel_canvas import Pixels
ink='#42394f'; hair='#796396'; light='#b596bd'; shade='#574968'; mint='#7faaa0';pine='#426569';milk='#ffedc9';skin='#f7ceaf';gold='#efa34f'
def draw(direction,step):
    p=Pixels();g=p.poly;r=p.rect;l=p.line;t=p.dot
    back=direction=='up'
    # Side ponytail tied above the right ear.
    g([(11,9),(8,6),(5,6),(2,9),(2,16),(3,21),(2,23),(5,23),(8,19),(9,13)],ink)
    g([(9,9),(7,7),(5,7),(3,10),(3,15),(5,19),(3,22),(7,19),(8,11)],hair)
    l([(4,12),(4,10),(6,8)],light)
    g([(5,17),(7,14),(7,19),(4,22)],shade)

    for i,x in enumerate((11,18)):
        y=46-2*(step==1+2*i)
        r((x,34,x+3,y),ink);r((x,36,x+3,y-3),shade)
        r((x-1,y-2,x+4,y),ink);r((x,y-4,x+3,y-1),'#a4644c');r((x,y-4,x+3,y-4),'#e2a46a')
    # Tailored shorts over stockings.
    r((11,30,21,34),ink);r((12,31,20,33),pine)
    for x in (10,17):
        r((x,33,x+5,36),ink);r((x+1,33,x+4,35),pine)
    for x in (8,21):
        r((x,26,x+3,32),ink);r((x+1,26,x+2,31),mint)
        r((x+1,32,x+2,34),skin)
    r((11,24,21,30),ink);r((12,25,20,29),mint)
    r((12,30,20,30),'#995950')
    if not back:t(16,30,gold)
    # Short capelet.
    g([(12,22),(20,22),(23,25),(23,27),(20,27),(16,26),(12,27),(9,27),(9,25)],ink)
    g([(12,23),(20,23),(22,25),(22,26),(19,26),(16,25),(13,26),(10,26),(10,25)],milk)
    if not back:
        g([(13,23),(19,23),(16,26)],pine);r((15,24,17,25),gold)
    else:g([(11,24),(21,24),(16,28)],milk)
    # Head and fringe.
    g([(7,12),(8,8),(12,4),(19,3),(24,6),(26,11),(25,19),(23,23),(10,23),(7,19)],ink)
    g([(8,13),(9,8),(13,5),(19,4),(23,7),(25,11),(24,18),(22,22),(11,22),(8,18)],hair)
    if not back:
        g([(9,14),(16,10),(23,13),(23,18),(20,22),(13,22),(10,19)],'#d99883')
        g([(10,14),(16,11),(22,13),(22,18),(19,21),(13,21),(11,18)],skin)
        g([(9,17),(9,10),(15,7),(21,8),(23,13),(23,17),(20,12),(16,14),(17,11),(13,13),(13,11)],hair)
        for x in (12,19):
            r((x,14,x+2,14),ink);r((x,15,x+2,17),milk)
            a=x+int(direction=='right' or (direction=='down' and x==12));r((a,15,a+1,17),'#996144');t(x+{'left':0,'down':1,'right':2}[direction],15,ink)
        t(11,18,'#ec9688');t(22,18,'#ec9688');l([(15,19),(17,19)],'#a8595f')
    else:
        g([(9,17),(13,20),(18,20),(24,16),(22,22),(11,22)],shade)
    l([(12,8),(15,6),(18,6)],light)
    # Twin leaves at the hair tie and a flower bud.
    def xy(x,y):return (x,y)
    for leaf in [[(9,9),(5,7),(4,5),(7,5)],[(9,9),(9,5),(11,2),(12,5)]]:
        g([xy(*pt) for pt in leaf],mint)
    x,y=xy(9,9);r((x-1,y-1,x+1,y+1),milk);t(x,y,gold)
    if back: r((13,24,19,26),milk)
    # Belt lantern on her left hip, with a bow handle and lit glass.
    x=6 if back else 26
    l([(11 if back else 21,30),(8 if back else 24,30),(x,32),(x,33)],ink)
    r((x-1,33,x+1,38),ink);r((x-2,34,x+2,37),ink)
    r((x-1,35,x+1,37),gold);r((x,35,x,36),'#fffac5')
    if back:
        p.image.paste(p.image.crop((1,0,32,24)).transpose(Image.Transpose.FLIP_LEFT_RIGHT),(1,0))
    return p.image
im=draw('down',0);im.save(out/'kotori.png')
subprocess.run([sys.executable,str(skill/'scripts/compare_balance.py'),str(skill/'assets/sakurane.png'),str(out/'kotori.png'),str(out.parent/'yoiha/yoiha.png'),'--out',str(out/'balance.png')],check=True)
frames=[];sheet=Image.new('RGBA',(128,192))
for i in range(4):
    panel=Image.new('RGB',(148,54),'#f4eedf')
    for j,d in enumerate(('down','left','right','up')):
        sprite=draw(d,i); assert sprite.getbbox()[3]==47
        sheet.paste(sprite,(32*i,48*j));panel.paste(sprite,(4+j*36,3),sprite)
    frames.append(panel.resize((740,270),Image.Resampling.NEAREST))
sheet.save(out/'sheet.png');frames[0].save(out/'poses.png');frames[0].save(out/'walk.gif',save_all=True,append_images=frames[1:],duration=160,loop=0)
b=Image.new('RGB',(40,54),'#f4eedf');b.paste(im,(4,3),im);b.resize((280,378),Image.Resampling.NEAREST).save(out/'preview.png')

old=Image.open(out.parent/'yoiha/yoiha.png')
comparison=Image.new('RGB',(76,54),'#f4eedf')
for x,portrait in [(4,old),(40,im)]:comparison.paste(portrait,(x,3),portrait)
comparison.resize((532,378),Image.Resampling.NEAREST).save(out/'compare.png')

