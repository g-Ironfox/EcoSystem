"""Original Little Acre pixel art. Pillow only; no external art or antialiasing.
Run: python webui/art/generate_assets.py (from the repository root).
"""
from pathlib import Path
from PIL import Image, ImageDraw
import json
import random

ROOT = Path(__file__).resolve().parents[1] / 'frontend'
OUT = ROOT / 'src' / 'assets'
PUBLIC = ROOT / 'public' / 'art'
OUT.mkdir(parents=True, exist_ok=True)
PUBLIC.mkdir(parents=True, exist_ok=True)
(OUT / 'tiles').mkdir(exist_ok=True)
(PUBLIC / 'tiles').mkdir(exist_ok=True)
P = {
    'ink':'#514536', 'bark':'#775039', 'wood':'#ac754b', 'woodLight':'#d5a568',
    'cream':'#f7e9be', 'grass':'#93b879', 'grassDark':'#73965b', 'grassLight':'#b3cc91',
    'leafDark':'#365f3f', 'leaf':'#568549', 'leafLight':'#7ba35a', 'leafSun':'#a2bf6b',
    'earth':'#aa8056', 'sand':'#e4c994', 'roof':'#b35d49', 'roofLight':'#da8561',
    'water':'#68adae', 'waterLight':'#a4d5c5', 'pink':'#e49b8d', 'gold':'#e6bb62'
}
assets = {}
assemblies = {}

def canvas(w=32,h=32,bg=(0,0,0,0)):
    im=Image.new('RGBA',(w,h),bg)
    return im,ImageDraw.Draw(im)

def save(name, im):
    assert im.mode=='RGBA'
    assets[name]=im
    return im

def rect(d, box, color):
    d.rectangle(box,fill=P.get(color,color))

def poly(d, points, color):
    d.polygon(points,fill=P.get(color,color))

def line(d, points, color, width=1):
    d.line(points,fill=P.get(color,color),width=width)

def blob(d,box,color):
    d.ellipse(box,fill=P.get(color,color))

def split(name,im):
    assert im.width%32==0 and im.height%32==0
    frames=[]
    for y in range(im.height//32):
        for x in range(im.width//32):
            part=f'{name}-{x}-{y}'
            save(part,im.crop((x*32,y*32,x*32+32,y*32+32)))
            frames.append({'name':part,'x':x*32,'y':y*32})
    assemblies[name]={'width':im.width,'height':im.height,'tiles':frames}
    # Composite previews are conveniences; game renders the constituent 32px tiles.
    im.save(PUBLIC/f'{name}.png',optimize=True)

# Grass uses a constant base, sparse irregular clusters, and no checkerboard seams.
for i in range(8):
    im,d=canvas(bg=P['grass']);rng=random.Random(87+i)
    for j in range(9):
        x,y=rng.randrange(2,28),rng.randrange(2,28)
        color=rng.choice(['#8eb374','#98bc7e','#9abf80'])
        rect(d,(x,y,x+rng.randrange(1,4),y+1),color)
    for j in range(2 if i<6 else 4):
        x,y=rng.randrange(3,28),rng.randrange(3,28)
        line(d,[(x-2,y),(x,y+2),(x+1,y-1)],'#7da361')
        d.point((x+2,y),fill='#b1cb91')
    if i==7:
        for x,y in [(8,8),(23,22)]:
            rect(d,(x,y,x+1,y+1),'#eee1a1')
    save(f'grass-{i}',im)

# 4-bit N/E/S/W autotiles: terrain blends, rounded stepped shores and joined soil.
def terrain(kind,mask):
    im,d=canvas();px=im.load();rng=random.Random(200+mask)
    base={'path':'#e2c794','soil':'#ae8052','wet':'#795747','water':'#669fae'}[kind]
    edge={'path':'#b79c66','soil':'#855c3f','wet':'#5e493b','water':'#638569'}[kind]
    light={'path':'#f0d9ad','soil':'#c99760','wet':'#916955','water':'#acd3b8'}[kind]
    coords=set()
    n,e,s,w=[bool(mask & bit) for bit in (1,2,4,8)]
    for y in range(32):
        for x in range(32):
            left=0 if w else 3+(1 if y<5 or y>27 else 0)
            right=31 if e else 28-(1 if y<5 or y>27 else 0)
            top=0 if n else 3+(1 if x<5 or x>27 else 0)
            bottom=31 if s else 28-(1 if x<5 or x>27 else 0)
            if left<=x<=right and top<=y<=bottom:coords.add((x,y))
    for x,y in coords:
        border=any((x+dx,y+dy) not in coords and 0<=x+dx<32 and 0<=y+dy<32 for dx,dy in [(0,-1),(1,0),(0,1),(-1,0)])
        px[x,y]=Image.new('RGBA',(1,1),edge if border else base).getpixel((0,0))
    # Furrows and horizontal wavelets are clipped to the terrain shape.
    details,_=canvas()
    dd=ImageDraw.Draw(details)
    if kind in ('soil','wet'):
        for y in (6,14,22,30):
            line(dd,[(1,y),(30,y)],light)
            line(dd,[(2,y+2),(29,y+2)],edge)
        for x,y in [(8,10),(23,19),(14,28)]:rect(dd,(x,y,x+1,y),light)
    elif kind=='water':
        line(dd,[(4,10),(9,10)],'#7fbcba');line(dd,[(20,24),(26,24)],'#75b7b4')
        line(dd,[(12,11),(14,11)],'#8ec7bf')
    else:
        for x,y in [(4,12),(19,7),(12,27),(26,18)]:
            rect(dd,(x,y,x+1,y),rng.choice(['#d1b781','#ecd3a2']))
    for x,y in coords:
        c=details.getpixel((x,y))
        if c[3] and all((x+dx,y+dy) in coords or not(0<=x+dx<32 and 0<=y+dy<32) for dx,dy in [(0,-1),(1,0),(0,1),(-1,0)]):px[x,y]=c
    if kind=='water':
        # Bank, sandy lip, shallow water: three unblurred bands follow every mask.
        for x,y in coords:
            # Recompute the stepped bounds at this pixel, including tile corners.
            distances=[]
            if not w:distances.append(x-(3+(1 if y<5 or y>27 else 0)))
            if not e:distances.append((28-(1 if y<5 or y>27 else 0))-x)
            if not n:distances.append(y-(3+(1 if x<5 or x>27 else 0)))
            if not s:distances.append((28-(1 if x<5 or x>27 else 0))-y)
            distance=min(distances,default=99)
            if distance==1:px[x,y]=(206,201,155,255)
            elif distance==2:px[x,y]=(152,191,166,255)
            elif distance==3:px[x,y]=(128,182,176,255)
    return im

for kind in ('path','soil','wet','water'):
    for mask in range(16):save(f'{kind}-{mask}',terrain(kind,mask))

# Shadows are pixel silhouettes with intentional partial opacity, no blur filter.
im,d=canvas();blob(d,(5,23,27,28),(49,78,43,65));save('shadow',im)
im,d=canvas();line(d,[(5,16),(11,16),(13,14),(17,14)],'#b4ddd1');line(d,[(19,22),(26,22)],'#84bfb9');save('ripples',im)
im,d=canvas();blob(d,(9,17,27,24),'#407f5e');poly(d,[(11,17),(21,16),(25,19),(18,21),(10,20)],'#83ac68');poly(d,[(20,16),(21,20),(24,17)],'#65a9ab');blob(d,(9,12,15,17),'#e8acaa');d.point((12,13),fill='#f4dec0');save('lily',im)

# Original top-down footprints and 32px assembly coordinates are preserved.
# All materials share upper-left sunlight; details are opaque pixel clusters.
# Canopy tiers overlap like roof courses: lit tops, scalloped lips, cool undersides.
def leaf_fan(d, cx, cy, width, height, base, sun, shadow):
    left=cx-width//2;right=left+width
    points=[(left,cy+height//2),(left+2,cy+3),(left+6,cy+1),
            (cx-2,cy),(cx+5,cy+1),(right-3,cy+4),(right,cy+height//2),
            (right-1,cy+height-3),(right-4,cy+height-1),
            (right-8,cy+height-2),(right-11,cy+height),
            (cx,cy+height-1),(cx-4,cy+height+1),
            (left+5,cy+height-1),(left+1,cy+height-3)]
    poly(d,[(x,y+2) for x,y in points],shadow)
    d.polygon(points,fill=base,outline=shadow)
    poly(d,[(left+2,cy+height//2),(left+4,cy+4),(left+8,cy+2),
            (cx,cy+1),(cx+5,cy+2),(cx+2,cy+4),
            (cx-3,cy+5),(cx-5,cy+8),(left+6,cy+8)],sun)
    # Small three-tone leaf clusters sit inside broad planes, away from the lip.
    for x,y in [(cx-5,cy+height//2),(cx+6,cy+height//2+1)]:
        poly(d,[(x-2,y+1),(x,y-1),(x+3,y),(x+4,y+2),(x+1,y+2),(x,y+4)],sun)
        line(d,[(x+1,y+3),(x+3,y+2)],base)
    # Short paired strokes describe leaves; quiet centers keep the crown legible.
    line(d,[(left+6,cy+height-3),(left+8,cy+height-2),(left+10,cy+height-4)],sun)
    line(d,[(cx+4,cy+height-4),(cx+6,cy+height-3),(cx+8,cy+height-5)],shadow)

for variant in ('oak','apple'):
    im,d=canvas(64,96)
    blob(d,(10,82,58,91),(46,69,49,64))
    # A narrow dark side and two lit bark planes separate the trunk from the crown.
    poly(d,[(27,51),(36,51),(37,81),(44,87),(35,87),(31,83),
            (25,88),(19,88),(26,80)],'#594839')
    poly(d,[(28,55),(32,55),(32,81),(25,85),(28,78)],'#bc8b56')
    rect(d,(32,56,35,80),'#93643f')
    line(d,[(30,62),(30,76)],'#e0b97a')
    line(d,[(35,68),(34,78),(38,83)],'#725037')
    line(d,[(28,65),(20,58)],'#715237',3)
    line(d,[(34,62),(44,54)],'#715237',3)
    # Broad scalloped tiers retain the original crown envelope, with readable gaps.
    leaf_fan(d,31,9,30,19,'#699a64','#a4c57c','#344f43')
    leaf_fan(d,20,22,32,21,'#6d9c64','#a0c277','#355b46')
    leaf_fan(d,44,23,30,22,'#58865b','#87b16f','#304f40')
    leaf_fan(d,15,38,27,22,'#66945d','#95b96f','#34583f')
    leaf_fan(d,48,40,27,22,'#4c7b52','#7da264','#304f3c')
    leaf_fan(d,32,35,34,24,'#709d62','#a0be77','#345b43')
    leaf_fan(d,30,53,31,17,'#588957','#83ac66','#314f3d')
    if variant=='apple':
        for x,y in [(15,34),(43,36),(25,53),(49,53),(32,21)]:
            # Stems and a dark underside keep fruit distinct from leaves.
            rect(d,(x+2,y-2,x+2,y),'#594936')
            poly(d,[(x,y),(x+2,y),(x+3,y+1),(x+5,y),(x+6,y+2),
                    (x+5,y+5),(x+2,y+6),(x,y+4)],'#853e42')
            rect(d,(x+1,y+1,x+4,y+3),'#d76c5d')
            rect(d,(x+1,y+1,x+2,y+2),'#f8b183')
            line(d,[(x+3,y-1),(x+5,y-2)],'#c0d58b')
    split(f'tree-{variant}',im)

# Cottage: same 128x128 silhouette, warm roof, cream walls and sage door.
im,d=canvas(128,128)
blob(d,(12,110,121,125),(52,64,48,65))
# A stone footing grounds the facade; timber edges frame quiet cream panels.
rect(d,(18,57,111,113),'#644b3e')
rect(d,(22,64,106,105),'#efdaad')
rect(d,(22,64,106,70),'#c5a274')
for y in (77,86,95,104):
    line(d,[(23,y),(105,y)],'#cfb184')
    line(d,[(24,y+1),(105,y+1)],'#f7e6bd')
for x in (21,62,104):
    rect(d,(x,67,x+3,107),'#996e49')
    line(d,[(x,70),(x,104)],'#bd925e')
rect(d,(20,106,108,112),'#897e69')
for row,y in enumerate((107,111)):
    for x in range(21+(row%2)*5,106,11):
        rect(d,(x,y,min(x+8,106),min(y+2,112)),'#bbb09a')
        d.point((x,y),fill='#e4d6b6')
# The roof outline and ridge stay in their original locations.
roof_shape=[(4,43),(25,19),(103,19),(124,43),(124,66),(4,66)]
poly(d,roof_shape,'#62473c')
roof_mask=Image.new('L',im.size);rd=ImageDraw.Draw(roof_mask)
rd.polygon([(8,42),(28,22),(101,22),(120,42),(120,59),(8,59)],fill=255)
roof,td=canvas(128,128)
rect(td,(0,0,127,127),'#a75c4f')
# Staggered shingles have a lit top, warm face and one dark lower edge.
for row,y in enumerate(range(23,60,7)):
    for col,x in enumerate(range(-8+(row%2)*7,129,14)):
        face=['#bc7059','#c37a5e','#b96a54'][(col+row*2)%3]
        rect(td,(x,y,x+12,y+5),face)
        line(td,[(x+1,y),(x+11,y)],'#e2a178')
        line(td,[(x+12,y+1),(x+12,y+5)],'#965044')
        line(td,[(x,y+6),(x+13,y+6)],'#854a40')
        if (col+row)%4==0:line(td,[(x+3,y+2),(x+6,y+2)],'#d58b68')
roof.putalpha(roof_mask);im.alpha_composite(roof);d=ImageDraw.Draw(im)
line(d,[(8,42),(28,22)],'#e3a87d',2)
line(d,[(102,22),(120,42)],'#ae6651',2)
rect(d,(26,18,103,21),'#cc8963')
line(d,[(28,18),(101,18)],'#f0bf8b')
rect(d,(6,60,122,64),'#a97050')
line(d,[(8,60),(120,60)],'#e5aa76')
rect(d,(10,65,117,68),'#674a3b')
rect(d,(24,69,103,70),'#b38c62')
for x in (23,62,104):rect(d,(x,66,x+3,71),'#775338')
# Chimney cap, staggered mortar and a dark opening.
rect(d,(88,10,101,28),'#795347')
for row,y in enumerate((12,17,22,27)):
    for x in range(88-(row%2)*4,102,8):
        rect(d,(max(89,x),y,min(x+6,100),min(y+3,28)),'#b58369')
        line(d,[(max(89,x),y),(min(x+6,100),y)],'#d1a387')
rect(d,(86,7,103,11),'#ad886d');rect(d,(88,7,101,8),'#5c4940')
line(d,[(86,10),(102,10)],'#d4b08a')
# Four panes, a distinct sill and slatted shutters.
rect(d,(32,76,56,96),'#71503c')
rect(d,(34,78,54,94),'#f3e1b5')
rect(d,(36,79,52,92),'#659da1')
for x in (36,46):
    rect(d,(x,79,x+6,83),'#b8ddd0')
    line(d,[(x,89),(x+5,84)],'#8dbfb6')
rect(d,(43,78,45,94),'#f8e9c5');rect(d,(34,85,54,86),'#f8e9c5')
for x in (27,57):
    rect(d,(x,77,x+4,94),'#4e7060')
    rect(d,(x,78,x+2,93),'#8baa80')
    for y in (80,84,88,92):line(d,[(x,y),(x+3,y)],'#b1c395')
rect(d,(31,95,57,97),'#c99e68')
line(d,[(32,95),(56,95)],'#f3d5a0')
# Inset door: pale glazing, cool edge, brass latch, two lower panels.
rect(d,(76,75,96,111),'#664e3d');rect(d,(78,77,94,109),'#426a61')
rect(d,(79,78,92,108),'#749d88');line(d,[(79,78),(79,107)],'#b0c3a0')
rect(d,(81,80,90,91),'#355d5d');rect(d,(82,81,89,89),'#9ac7bd')
line(d,[(82,81),(88,81)],'#d4e6cd');line(d,[(82,88),(87,83)],'#bcdcc6')
for x in (81,87):
    rect(d,(x,96,x+4,105),'#527b6b');rect(d,(x+1,97,x+3,104),'#88ab8c')
rect(d,(91,94,92,98),'#665b40');d.point((91,95),fill='#f5d493')
# Three flower heads sit above a soil band, separated from the planter's rim.
rect(d,(31,99,57,104),'#77513b');rect(d,(33,100,55,103),'#b58356')
line(d,[(32,99),(56,99)],'#e4b57c')
for x in (36,44,52):
    line(d,[(x,98),(x,93)],'#456d4a')
    line(d,[(x-2,97),(x,96),(x+2,96)],'#72924f')
    blob(d,(x-2,90,x+2,94),'#b85f63');rect(d,(x-1,90,x+1,91),'#f1aaa0')
    d.point((x,92),fill='#ffe7a7')
# Porch plank ends and a bracket-mounted lantern complete the same small facade.
rect(d,(71,111,101,115),'#a98359');line(d,[(72,111),(100,111)],'#e8c997')
rect(d,(67,116,105,120),'#c8a576');line(d,[(68,116),(104,116)],'#f0d5a5')
line(d,[(68,120),(104,120)],'#8d704e')
for x in (78,91):line(d,[(x,117),(x,119)],'#a18157')
line(d,[(68,76),(68,78),(71,78)],'#594b3b')
rect(d,(67,79,72,86),'#5b5342');rect(d,(68,80,70,84),'#edbd6c')
line(d,[(68,80),(68,83)],'#fff0bd');rect(d,(66,78,73,79),'#6e624b')
split('cottage',im)

# Small scenery: discrete sprites with expressive silhouettes.
im,d=canvas();blob(d,(2,24,29,29),(62,88,44,55));poly(d,[(6,24),(5,16),(12,9),(21,10),(27,18),(26,25),(18,27)],'#737f70');poly(d,[(6,17),(12,10),(21,11),(24,17),(16,19)],'#b7bba0');line(d,[(11,13),(18,12),(20,14)],'#d4d0ad');line(d,[(16,19),(20,24)],'#8e9984');save('rock',im)
im,d=canvas();blob(d,(3,24,28,29),(62,88,44,55));poly(d,[(5,18),(8,13),(24,13),(27,19),(24,26),(8,26)],'#855334');rect(d,(9,15,23,24),'#a87143');line(d,[(9,16),(24,16)],'#ce9b5c');line(d,[(10,21),(24,21)],'#674a32');blob(d,(4,15,11,25),'#d8ad6b');blob(d,(6,17,9,23),'#a36e40');d.point((7,20),fill='#6e4d34');save('log',im)
# Low foliage uses the same scalloped drawing language as the tree canopy.
im,d=canvas();blob(d,(3,25,29,29),(46,69,49,50))
leaf_fan(d,16,11,25,15,'#5c8960','#9ab976','#355840')
line(d,[(9,25),(12,26),(14,25)],'#789c5b')
save('bush',im)
im,d=canvas();blob(d,(2,27,29,30),(62,88,44,40))
for x,y in [(7,26),(13,24),(21,27),(24,22)]:
    line(d,[(x,y),(x-1,y-9)],'#4f8043');line(d,[(x,y-4),(x+3,y-7)],'#6e9d4d')
save('tuft',im)
for name,flower,shade in [('daisies','#fff2cd','#c8bd9b'),('poppies','#efaaa0','#b56468')]:
    im,d=canvas()
    for x,y in [(8,18),(21,12),(25,25)]:
        line(d,[(x,y+7),(x,y)],'#49754d')
        line(d,[(x,y+5),(x-3,y+3)],'#6c9557')
        rect(d,(x-1,y-2,x+1,y+2),shade)
        rect(d,(x-2,y-1,x+2,y+1),flower)
        d.point((x,y-2),fill=flower)
        rect(d,(x,y,x+1,y+1),'#d5a14f');d.point((x,y),fill='#f5ce73')
    save(name,im)
im,d=canvas()
for x,y in [(9,22),(22,26)]:
    rect(d,(x-1,y-5,x+1,y),'#f1d7a7');blob(d,(x-5,y-10,x+5,y-4),'#b96e51');line(d,[(x-3,y-9),(x+1,y-9)],'#e3a270');d.point((x+2,y-6),fill='#efd8a2')
save('mushrooms',im)
im,d=canvas();blob(d,(1,25,30,28),(62,88,44,55))
rect(d,(3,12,29,15),'#90603d');rect(d,(3,20,29,23),'#a57145')
for x in (3,26):
    poly(d,[(x-1,8),(x+1,5),(x+3,8),(x+3,28),(x-1,28)],'#b18350');line(d,[(x,9),(x,26)],'#dfb577');d.point((x+1,14),fill='#685136');d.point((x+1,22),fill='#685136')
save('fence',im)
im,d=canvas();rect(d,(14,14,17,28),'bark');rect(d,(8,6,25,18),'#795038');rect(d,(9,7,24,16),'#c89b5e');line(d,[(10,8),(23,8)],'#e3bb76');poly(d,[(13,14),(16,10),(20,10),(20,14)],'#668745');save('sign',im)
im,d=canvas();rect(d,(14,17,17,29),'#90603d');poly(d,[(7,9),(10,6),(24,6),(27,10),(27,18),(7,18)],'#668c87');rect(d,(9,10,17,17),'#99b7a2');line(d,[(19,8),(25,8),(25,16),(19,16),(19,8)],'#476b65');rect(d,(23,4,25,10),'#b36e56');save('mailbox',im)
im,d=canvas();blob(d,(5,24,27,29),(62,88,44,55));rect(d,(6,8,26,27),'#8e603c');rect(d,(8,9,24,25),'#bd8c54');line(d,[(9,11),(23,11)],'#ddb376');line(d,[(10,12),(10,24)],'#a47044');line(d,[(21,12),(21,24)],'#a47044');line(d,[(8,23),(23,11)],'#e1b77a',2);rect(d,(8,8,24,10),'#e0b277');save('crate',im)
im,d=canvas();blob(d,(5,25,27,29),(62,88,44,55));poly(d,[(10,7),(22,7),(25,12),(25,24),(21,27),(10,27),(7,23),(7,12)],'#8a5a3b');rect(d,(10,9,22,25),'#b5824b');line(d,[(13,10),(13,24)],'#d09a57');line(d,[(19,10),(19,24)],'#8e5f39');rect(d,(7,13,25,15),'#718475');rect(d,(7,22,25,24),'#718475');blob(d,(9,5,23,11),'#c79d65');blob(d,(12,7,20,9),'#8c663e');save('barrel',im)
im,d=canvas();rect(d,(14,16,17,30),'bark');rect(d,(6,15,26,17),'#997146');rect(d,(11,13,22,23),'#c58a5c');poly(d,[(10,23),(12,14),(19,14),(22,23)],'#6d9690');rect(d,(12,9,20,14),'#e8c184');rect(d,(9,8,23,10),'#926a3e');rect(d,(12,5,20,8),'#c79e58');d.point((14,11),fill='#564536');d.point((18,11),fill='#564536');line(d,[(13,24),(11,27)],'#d9b270');line(d,[(20,24),(23,27)],'#d9b270');save('scarecrow',im)
im,d=canvas()
for x,y in [(10,27),(22,24)]:
    line(d,[(x,y),(x,y-19)],'#5f8444',2);poly(d,[(x,y-5),(x-6,y-10),(x-2,y-11),(x,y-8)],'#7fa24e');blob(d,(x-5,y-24,x+5,y-14),'#edc76b');blob(d,(x-3,y-22,x+3,y-16),'#96663a');rect(d,(x-1,y-21,x,y-19),'#ce9650')
save('sunflowers',im)
im,d=canvas()
for x,h in [(7,15),(13,21),(21,17),(26,11)]:
    line(d,[(x,30),(x,30-h)],'#647a44');rect(d,(x-1,30-h-4,x+1,30-h+2),'#b3864b');line(d,[(x,25),(x-3,20)],'#7c9b4b')
save('reeds',im)

# Three visibly different crop stages, with separated blades and a pale turnip root.
for stage in range(3):
    im,d=canvas();blob(d,(9,26,24,29),(53,65,42,54))
    if stage==2:
        poly(d,[(12,19),(21,19),(24,22),(22,26),(18,28),(16,30),
                (15,28),(11,26),(9,23)],'#b7a69a')
        blob(d,(10,19,23,26),'#f0dfbf')
        line(d,[(12,21),(12,23),(14,25)],'#fff2d6')
        line(d,[(20,25),(22,23)],'#d2bda2')
        line(d,[(15,19),(20,19)],'#bf8d9a')
    if stage==0:
        # Open V silhouette: the stem remains visible between the two seed leaves.
        line(d,[(16,27),(16,23)],'#42704c')
        poly(d,[(15,25),(11,23),(10,19),(14,20),(16,23)],'#568455')
        line(d,[(11,20),(14,22)],'#9fc778')
        poly(d,[(16,25),(17,20),(22,18),(21,22),(18,25)],'#6b9c5e')
        line(d,[(18,21),(21,19)],'#bfdb8d')
    else:
        # Each leaf owns a dark edge, a middle plane and a short lit vein.
        for points,col,vein in [
            ([(15,24),(9,20),(6,14),(7,11),(12,13),(16,20)],'#3f7450',[(8,14),(12,19)]),
            ([(17,24),(18,16),(23,10),(26,9),(25,15),(21,21)],'#4f8a55',[(23,13),(20,18)]),
            ([(16,23),(12,15),(12,8),(15,6),(18,11),(19,19)],'#79a563',[(14,10),(16,17)])]:
            if stage==1:
                points=[(round(16+(x-16)*.8),round(25+(y-25)*.8)) for x,y in points]
                vein=[(round(16+(x-16)*.8),round(25+(y-25)*.8)) for x,y in vein]
            poly(d,points,col);line(d,vein,'#b3cd80')
    save(f'crop-{stage}',im)


# Golden wheat has three distinct silhouettes and a matching inventory icon.
for stage in range(3):
    im,d=canvas(); blob(d,(8,27,24,30),(53,65,42,54))
    if stage == 0:
        for x in (13,18):
            line(d,[(x,28),(x-1,23)],'#718e45',2)
        poly(d,[(12,25),(8,22),(9,19),(13,22)],'#8eaa50')
        poly(d,[(18,26),(21,22),(24,23),(20,27)],'#a0b85a')
    elif stage == 1:
        for x,h in ((9,15),(14,19),(19,22),(24,16)):
            line(d,[(x,28),(x,28-h)],'#728944',2)
            poly(d,[(x,24),(x-5,20),(x-4,18),(x,21)],'#91a84d')
            poly(d,[(x,21),(x+4,17),(x+5,18),(x,24)],'#b1bb5a')
    else:
        for x,h in ((8,14),(13,19),(19,22),(24,16)):
            line(d,[(x,29),(x,29-h)],'#7a8b42',2)
            for offset in range(4):
                yy=29-h+offset*2
                if yy < 27:
                    poly(d,[(x,yy),(x-3,yy-2),(x-2,yy),(x,yy+1)],'#e2bd55')
                    poly(d,[(x,yy+1),(x+3,yy-1),(x+3,yy+1),(x,yy+2)],'#f0d276')
            line(d,[(x,29-h),(x,29-h-3)],'#d4aa45')
    save(f'wheat-crop-{stage}',im)
# Readable inventory icon: three golden seed heads with separate awns.
icon,d=canvas()
for x,top in ((9,9),(16,5),(23,10)):
    line(d,[(x,28),(x,top+5)],'#657d3e',2)
    for row in range(4):
        y=top+row*3
        blob(d,(x-3,y,x,y+3),'#e0b34c')
        blob(d,(x,y+1,x+3,y+4),'#f1d276')
        line(d,[(x-2,y+1),(x-5,y-2)],'#d4a341')
        line(d,[(x+2,y+2),(x+5,y-1)],'#d4a341')
    line(d,[(x,top+3),(x,top-1)],'#d4a341')
line(d,[(9,28),(16,28),(23,28)],'#7a8b42',2)
save('icon-wheat',icon)
# Seed icon uses individual golden kernels so it cannot be confused with turnip foliage.
seed_icon,d=canvas()
for x,y in ((10,12),(17,9),(23,14),(13,20),(21,23)):
    poly(d,[(x,y-3),(x+3,y-1),(x+2,y+3),(x-1,y+2)],'#e5bd58')
    line(d,[(x,y-1),(x+1,y+2)],'#fff0a0')
    line(d,[(x-2,y+3),(x+2,y-3)],'#9b8346')
blob(d,(6,26,26,29),'#896e43')
line(d,[(9,26),(22,26)],'#d4b675')
save('icon-wheat-seed',seed_icon)


# Four palette variants, four directions, four frames; every frame exactly 32x32.
coats=[('#668f98','#456d79','#a8c5b4'),('#bd7863','#925b50','#edb98b'),('#aa985a','#7b7648','#dbca8a'),('#91869c','#6e637f','#c2afbd')]
for ci,(coat,shade,light) in enumerate(coats):
    for direction in ('down','left','right','up'):
        for frame in range(4):
            im,d=canvas();bob=1 if frame in (1,3) else 0
            lx=10+(1 if frame==1 else 0);rx=18-(1 if frame==3 else 0)
            for x,lift in [(lx,frame==3),(rx,frame==1)]:
                rect(d,(x,25,x+4,29-int(lift)),'#6b5846')
                rect(d,(x,26,x+2,28-int(lift)),'#968060')
                rect(d,(x-1,29-int(lift),x+5,30-int(lift)),'#4c4840')
                line(d,[(x,29-int(lift)),(x+3,29-int(lift))],'#a68d68')
            # Dark shoulder edges, small sleeve planes, two separate hands.
            poly(d,[(10,17+bob),(22,17+bob),(24,21+bob),(23,24+bob),
                    (21,27),(11,27),(8,24+bob),(8,21+bob)],'#514e46')
            rect(d,(10,18+bob,22,24+bob),shade)
            rect(d,(11,18+bob,20,25),coat)
            rect(d,(10,19+bob,12,21+bob),light)
            rect(d,(8,22+bob,10,24+bob),'#cf9875')
            rect(d,(8,22+bob,9,23+bob),'#f4cfaa')
            rect(d,(22,22+bob,24,24+bob),'#cf9875')
            rect(d,(22,22+bob,23,23+bob),'#f4cfaa')
            if direction=='up':
                line(d,[(13,19+bob),(13,25)],light)
                rect(d,(11,25,21,26),shade)
            else:
                # Two straps, a pale bib and a single pocket readable at 1x.
                rect(d,(13,19+bob,14,22+bob),'#e7d4ad')
                rect(d,(19,19+bob,20,22+bob),'#d1bd96')
                rect(d,(13,22+bob,20,26),'#ead9b7')
                line(d,[(14,22+bob),(19,22+bob)],'#fff0cd')
                rect(d,(16,24,18,25),'#baaa89')
            # Face is a clean warm plane beneath the hat; hair forms the outer edge.
            blob(d,(9,8+bob,23,19+bob),'#684b3c')
            rect(d,(11,11+bob,21,17+bob),'#f0c9a3')
            rect(d,(12,17+bob,20,18+bob),'#d49d7a')
            line(d,[(12,11+bob),(19,11+bob)],'#ffe0b9')
            if direction=='up':
                rect(d,(10,11+bob,22,17+bob),'#75503d')
                line(d,[(11,15+bob),(12,17+bob),(16,17+bob)],'#ac7850')
                rect(d,(18,12+bob,20,16+bob),'#593f35')
            elif direction in ('left','right'):
                rect(d,(10,11+bob,14,17+bob),'#77513e')
                line(d,[(11,12+bob),(11,15+bob)],'#a57350')
                rect(d,(20,13+bob,20,14+bob),'#49443d')
                rect(d,(22,15+bob,23,16+bob),'#d5a073')
                d.point((21,16+bob),fill='#df9e88')
            else:
                rect(d,(12,13+bob,13,14+bob),'#48423c')
                rect(d,(19,13+bob,20,14+bob),'#48423c')
                d.point((11,16+bob),fill='#e3a08a')
                d.point((21,16+bob),fill='#e3a08a')
                line(d,[(16,17+bob),(17,17+bob)],'#af745a')
            # Original straw-hat silhouette; weave, band and brim are distinct planes.
            poly(d,[(8,8+bob),(10,3+bob),(13,1+bob),(21,1+bob),
                    (24,4+bob),(24,8+bob),(28,9+bob),(28,11+bob),
                    (5,11+bob),(5,9+bob)],'#80613e')
            poly(d,[(10,7+bob),(12,3+bob),(20,2+bob),(23,5+bob),(23,8+bob)],'#dfba78')
            line(d,[(12,4+bob),(14,3+bob),(20,3+bob)],'#ffe2a1')
            line(d,[(13,5+bob),(20,5+bob)],'#c9a064')
            rect(d,(10,7+bob,23,8+bob),'#7e6850')
            line(d,[(11,7+bob),(20,7+bob)],shade)
            rect(d,(7,9+bob,26,10+bob),'#e9c98a')
            line(d,[(9,9+bob),(22,9+bob)],'#ffe6af')
            if direction=='left':im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            save(f'farmer-{ci}-{direction}-{frame}',im)

# UI icons, matching actual world sprites, no emoji or platform-dependent rendering.
im,d=canvas();line(d,[(10,26),(22,5)],'#765139',3);line(d,[(10,25),(21,6)],'#bf945d');poly(d,[(5,7),(10,3),(22,9),(20,13),(9,9),(7,14),(4,13)],'#607b7c');line(d,[(8,5),(19,10)],'#c4cdb4',2);save('icon-hoe',im)
im,d=canvas();poly(d,[(8,13),(21,13),(24,19),(22,26),(10,27),(7,22)],'#547d82');rect(d,(10,15,20,24),'#83b9b6');line(d,[(10,16),(19,16)],'#b6d7c7');line(d,[(9,14),(5,12),(3,14),(4,20),(8,21)],'#648b89',2);poly(d,[(21,17),(25,14),(28,14),(27,18),(24,22),(22,22)],'#7ba8a3');line(d,[(12,12),(12,8),(18,8),(20,12)],'#a9c6b5',2);save('icon-water',im)
im,d=canvas();poly(d,[(9,6),(22,6),(21,11),(24,15),(24,27),(7,27),(7,15),(10,11)],'#927049');rect(d,(9,13,22,25),'#e7c58e');rect(d,(10,7,21,9),'#c69b63');rect(d,(11,16,20,23),'#f6e3b4');line(d,[(16,22),(16,17)],'#638e4d');poly(d,[(16,19),(12,16),(14,15),(17,18),(19,14),(21,15),(18,20)],'#88ad58');save('icon-seed',im)
save('icon-turnip',assets['crop-2'].copy());save('icon-wood',assets['log'].copy());save('icon-stone',assets['rock'].copy())
im,d=canvas();blob(d,(9,9,23,23),'#e9bf64');blob(d,(11,11,21,21),'#f4d78e')
for x,y in [(16,4),(16,27),(4,16),(27,16),(7,7),(25,25),(7,25),(25,7)]:rect(d,(x-1,y-1,x+1,y+1),'#d7a355')
save('icon-sun',im)
im,d=canvas();blob(d,(10,8,23,21),'#efcf79');blob(d,(13,11,20,18),'#8c693e');line(d,[(16,21),(16,28)],'#648747');poly(d,[(15,25),(9,20),(10,25),(15,27)],'#91ac58');save('icon-flower',im)

# New residents extend the original atlas without replacing the existing farmers.
from characters import generate_characters
generate_characters(assets, PUBLIC)
from characters_48 import generate_characters_48
generate_characters_48(assets, PUBLIC)

# Import native-resolution walk and gesture sheets, in atlas order.
from characters import DIRECTIONS
sheets = [
    ('mainoha-sheet.png', 'mainoha', DIRECTIONS, 4),
    ('sayo-sheet.png', 'sayo', DIRECTIONS, 4),
    ('sayo-yawn.png', 'sayo', ('yawn',), 8),
    ('wakaba-sheet.png', 'wakaba', DIRECTIONS, 4),
    ('wakaba-idle.png', 'wakaba', ('idle',), 6),
]
for filename, resident, directions, columns in sheets:
    with Image.open(Path(__file__).parent / 'sprites' / filename) as sheet:
        assert sheet.mode == 'RGBA' and sheet.size == (32 * columns, 48 * len(directions)), filename
        for row, direction in enumerate(directions):
            for frame in range(columns):
                left, top = frame * 32, row * 48
                assets[f'resident-48-{resident}-{direction}-{frame}'] = sheet.crop(
                    (left, top, left + 32, top + 48)
                )

# Pack native frame dimensions with 1px extrusion: terrain 32x32, residents 32x48.
# Shelf packing retains the existing positions until the first taller frame.
ATLAS_SIZE=1024
atlas,_=canvas(ATLAS_SIZE,ATLAS_SIZE);frames={}
x=y=1;row_height=0
for name,im in assets.items():
    width,height=im.size
    assert im.mode=='RGBA' and (width,height) in ((32,32),(32,48)),(name,im.size)
    if x+width+1>ATLAS_SIZE:
        x=1;y+=row_height+2;row_height=0
    assert y+height+1<=ATLAS_SIZE, 'Atlas capacity exceeded'
    atlas.alpha_composite(im,(x,y))
    atlas.paste(im.crop((0,0,width,1)),(x,y-1))
    atlas.paste(im.crop((0,height-1,width,height)),(x,y+height))
    atlas.paste(im.crop((0,0,1,height)),(x-1,y))
    atlas.paste(im.crop((width-1,0,width,height)),(x+width,y))
    frames[name]={'frame':{'x':x,'y':y,'w':width,'h':height},'rotated':False,'trimmed':False,
                  'spriteSourceSize':{'x':0,'y':0,'w':width,'h':height},
                  'sourceSize':{'w':width,'h':height}}
    im.save(OUT/'tiles'/f'{name}.png',optimize=True)
    im.save(PUBLIC/'tiles'/f'{name}.png',optimize=True)
    if name.startswith('icon-'):im.save(OUT/f'{name}.png',optimize=True)
    x+=width+2;row_height=max(row_height,height)
atlas.save(OUT/'farm-atlas.png',optimize=True)
(OUT/'farm-atlas.json').write_text(json.dumps({'frames':frames,'meta':{'image':'farm-atlas.png','size':{'w':ATLAS_SIZE,'h':ATLAS_SIZE},'scale':'1','tileSize':32,'characterFrameSize':[32,48]}},indent=2),encoding='utf-8')
(OUT/'assemblies.json').write_text(json.dumps(assemblies,indent=2),encoding='utf-8')

# Nearest-neighbor preview/contact sheet, with larger multi-tile assembly examples.
preview,pd=canvas(960,704,'#eee5ce')
pd.text((28,20),'L I T T L E   A C R E    /    S P R I N G   S E T',fill=P['ink'],font_size=22)
pd.text((29,54),f'ORIGINAL PIXEL ART  /  32px GRID  /  {len(assets)} FRAMES',fill='#897b5b',font_size=13)
# Diorama uses the exact assets that the game loads.
scene,_=canvas(288,160,P['grass'])
for y in range(5):
    for x in range(9):scene.alpha_composite(assets[f'grass-{(x*3+y*5)%8}'],(x*32,y*32))
for x in range(9):scene.alpha_composite(assets['path-10'],(x*32,128))
scene.alpha_composite(Image.open(PUBLIC/'cottage.png'),(25,-6))
scene.alpha_composite(Image.open(PUBLIC/'tree-oak.png'),(195,4))
scene.alpha_composite(assets['fence'],(145,96));scene.alpha_composite(assets['mailbox'],(142,85));scene.alpha_composite(assets['sunflowers'],(7,93));scene.alpha_composite(assets['daisies'],(183,92));scene.alpha_composite(assets['farmer-0-down-0'],(115,121));scene.alpha_composite(assets['crate'],(173,114))
preview.alpha_composite(scene.resize((864,480),Image.Resampling.NEAREST),(48,90))
keys=['icon-hoe','icon-water','icon-seed','icon-turnip','icon-wood','icon-stone','crop-0','crop-1','crop-2','farmer-0-down-0','farmer-1-left-1','farmer-2-up-0','farmer-3-right-1']
for i,name in enumerate(keys):
    x=28+i*70
    preview.alpha_composite(assets[name].resize((64,64),Image.Resampling.NEAREST),(x,587))
pd.text((29,674),'WARM EARTH / SAGE GREEN / STRAW GOLD / SOFT TEAL',fill='#897b5b',font_size=13)
preview.convert('RGB').save(PUBLIC/'preview.png',optimize=True)
manifest={'tileSize':32,'characterFrameSize':[32,48],'count':len(assets),'frames':list(assets),'frameSizes':{name:list(im.size) for name,im in assets.items()},'assemblies':assemblies}
(PUBLIC/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(f'Generated {len(assets)} original sprites (32x32 terrain / 32x48 residents), padded atlas, named PNGs, assemblies, and preview.')

# Reusable package: generated PNGs and indices, plus the editable source.
from zipfile import ZipFile, ZIP_DEFLATED
with ZipFile(PUBLIC/'little-acre-32px.zip','w',compression=ZIP_DEFLATED) as z:
    z.write(OUT/'farm-atlas.png','farm-atlas.png')
    z.write(OUT/'farm-atlas.json','farm-atlas.json')
    z.write(OUT/'assemblies.json','assemblies.json')
    for file in sorted((PUBLIC/'tiles').glob('*.png')):z.write(file,'tiles/'+file.name)
    for name in ('preview.png','cottage.png','tree-oak.png','tree-apple.png','manifest.json'):
        z.write(PUBLIC/name,name)
    for file in sorted((PUBLIC/'characters').rglob('*')):
        if file.is_file():z.write(file,'characters/'+file.relative_to(PUBLIC/'characters').as_posix())
    z.write(Path(__file__),'source/webui/art/generate_assets.py')
    for filename, *_ in sheets:
        z.write(Path(__file__).parent / 'sprites' / filename, f'source/webui/art/sprites/{filename}')
    z.write(Path(__file__).parent/'characters.py','source/webui/art/characters.py')
    z.write(Path(__file__).parent/'characters_details.py','source/webui/art/characters_details.py')
    z.write(Path(__file__).parent/'characters_48.py','source/webui/art/characters_48.py')
    z.write(Path(__file__).parent/'characters_48_wave2.py','source/webui/art/characters_48_wave2.py')
    z.write(Path(__file__).parent/'characters_48_wave3.py','source/webui/art/characters_48_wave3.py')
    guide=Path(__file__).parent/'README.md'
    if guide.exists():z.write(guide,'README.md')
print('Updated downloadable little-acre-32px.zip.')
