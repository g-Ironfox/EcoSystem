from pathlib import Path
from PIL import Image, ImageDraw
out=Path(__file__).resolve().parent
assets=out.parents[1]/'skills/design-pixel-characters/assets'
ink='#43394f'; hair='#46496b'; low='#34344e'; glint='#74739b'; skin='#f9cfaf'; rose='#dc927e'; cream='#fff0cd'; wool='#e5b687'; pants='#8c6380'; hem='#674e6a'; gold='#ffc561'; red='#bd5359'; teal='#61858a'
def draw(yawn):
    im=Image.new('RGBA',(32,48));d=ImageDraw.Draw(im);r=d.rectangle;g=d.polygon;l=d.line;t=d.point
    for x in (10,17):
        r((x,43,x+5,46),ink);r((x+1,42,x+4,45),'#975755');r((x+1,42,x+4,42),wool)
        r((x,34,x+5,41),ink);r((x+1,35,x+4,40),pants);r((x+1,39,x+4,40),hem)
    r((11,33,21,36),pants);r((16,36,16,39),ink)
    # Lined cardigan and turned cuffs
    g([(11,23),(21,23),(24,27),(24,34),(21,34),(21,35),(11,35),(11,34),(8,34),(8,27)],ink)
    r((9,27,23,32),cream);r((12,25,20,34),cream);r((12,34,20,34),wool)
    for x in (9,21):
        r((x,32,x+2,33),wool);r((x,34,x+2,35),skin)
    for x in (11,21):r((x,30,x,34),ink)
    g([(12,24),(20,24),(16,30)],teal);l([(16,30),(16,33)],wool);t((17,32),red)
    # Cropped hair and a loose lock
    g([(6,14),(8,9),(13,5),(20,5),(25,9),(27,15),(25,20),(26,23),(22,22),(21,24),(10,24),(9,21),(5,22),(7,18)],ink)
    g([(7,14),(9,9),(14,6),(19,6),(24,9),(26,15),(24,19),(25,22),(21,20),(20,23),(11,23),(9,19),(7,21)],hair)
    g([(9,13),(23,12),(23,20),(20,23),(12,23),(9,20)],rose)
    g([(10,13),(22,13),(22,20),(19,22),(13,22),(10,20)],skin)
    g([(8,18),(9,11),(15,7),(22,9),(24,14),(23,18),(20,13),(19,14),(16,11),(17,15),(13,12),(10,16),(10,18)],hair)
    l([(14,6),(12,4),(10,4),(9,5)],ink);l([(15,5),(17,3),(20,3)],hair)
    l([(10,10),(13,8),(15,8)],glint);r((18,8,19,8),glint)
    for x in (11,18):
        if yawn:l([(x,17),(x+1,18),(x+3,18)],ink)
        else:
            r((x,16,x+3,16),ink);r((x,17,x+2,19),cream);a=x+int(x==11);r((a,17,a+1,19),teal);r((a,17,a+1,17),low)
    for x in (10,21):r((x,20,x+1,20),'#ef9386')
    r((15,20,17,21 if yawn else 20),'#ad555c')
    r((6,21,8,21),ink);r((24,21,25,22),ink);r((25,23,26,23),(0,0,0,0));r((5,22,5,22),(0,0,0,0))
    # A crescent pin at the temple
    for y,row in enumerate(['..yy.','.y...','yy...','yy..y','.yyy.'],9):
        for x,c in enumerate(row,21):
            if c=='y':t((x,y),gold)
    if yawn:
        r((8,31,11,35),(0,0,0,0));g([(8,27),(11,25),(15,27),(11,32),(8,32),(7,29)],ink)
        g([(8,28),(11,26),(14,27),(10,31),(8,30)],cream)
        g([(10,24),(13,23),(15,26),(13,28),(10,26)],ink)
        l([(11,25),(13,27)],wool,2)
        r((13,22,15,25),rose);r((13,22,15,24),skin);r((14,21,16,23),skin);t((16,23),rose)
        l([(12,24),(12,22),(14,21),(16,21),(17,22),(16,24),(14,25)],rose)
        r((13,22,16,23),skin);r((14,21,16,21),skin);r((15,19,17,20),'#ad555c');t((15,19),skin)
        r((11,32,11,35),ink)
        r((15,19,17,21),skin);r((16,20,17,21),'#ad555c');l([(12,22),(13,21),(15,21),(15,23),(14,24)],rose);r((13,22,14,23),skin)
    assert im.getbbox()[3]==47
    return im
idle=draw(False); sleepy=draw(True)
idle.save(out/'sayo.png');sleepy.save(out/'yawn.png')
def board(name,images,z):
    canvas=Image.new('RGB',(38*z*len(images),50*z+58),'#f4eedf')
    for j,im in enumerate(images):
        big=im.resize((32*z,48*z),0);canvas.paste(big,((38*j+3)*z,z),big);canvas.paste(im,((38*j+19)*z-16,50*z+4),im)
    canvas.save(out/name)
board('preview.png',[idle,sleepy],7)
board('lineup.png',[Image.open(assets/'wakaba-cheeks.png'),idle,Image.open(assets/'nao.png')],5)


