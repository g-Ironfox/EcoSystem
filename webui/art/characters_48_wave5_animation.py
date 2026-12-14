from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from characters_48_wave5_revision import draw, C
from characters import Pixels, CREAM, CREAM_SHADE, INK

OUT=Path(__file__).resolve().parents[1]/'frontend/public/art/characters/48/wave-05'
DIRECTIONS=('down','left','right','up')

def eyes(im,gaze,offset):
    p=Pixels(48); p.image=im; p.d=ImageDraw.Draw(im)
    for x in (12,19):
        y=14+offset
        p.rect((x,y,x+2,y),C['hair_shadow'])
        p.rect((x,y+1,x+2,y+4),CREAM)
        # Keep a two-pixel iris in the sclera; only move the pupil across it.
        iris_x=x if gaze=='left' else x+1
        pupil_x=x if gaze=='left' else x+2 if gaze=='right' else x+1
        p.rect((iris_x,y+1,iris_x+1,y+4),C['eye'])
        p.dot(pupil_x,y+2,INK)
        p.dot(iris_x+1,y+1,'#fff6e0')
    return im

def back_view(frame):
    im=draw(frame); d=ImageDraw.Draw(im); off=1 if frame in (1,2,3) else 0
    def poly(pts,c): d.polygon([(x,y+off) for x,y in pts],fill=c)
    def line(pts,c,w=1): d.line([(x,y+off) for x,y in pts],fill=c,width=w)
    def rect(box,c): d.rectangle((box[0],box[1]+off,box[2],box[3]+off),fill=c)
    # Repaint head as a full rear hair mass; no face details survive this silhouette.
    poly([(7,10),(9,6),(14,4),(20,5),(24,9),(25,15),(24,21),(22,25),(18,28),(12,26),(8,22),(7,16)],C['hair_shadow'])
    poly([(9,10),(11,7),(15,5),(20,6),(23,10),(23,17),(22,21),(19,24),(13,23),(9,20),(8,15)],C['hair'])
    line([(11,9),(14,7),(18,7)],C['hair_light'])
    line([(10,13),(10,19),(13,22)],C['hair_shadow'])
    # Clip sits on the outside of the hair in every view.
    poly([(21,6),(25,1),(29,7),(24,12)],INK)
    poly([(22,6),(25,3),(27,7),(24,10)],CREAM)
    poly([(24,6),(27,7),(24,10)],C['accent']); rect((24,6,24,6),'#d8b16f')
    # Back of the short jacket: quiet cloth plane with crossed kite-string harness.
    poly([(11,22),(14,22),(16,24),(18,22),(21,23),(23,27),(22,33),(20,35),(11,35),(9,33),(9,27)],INK)
    poly([(12,23),(14,23),(16,25),(18,23),(20,24),(21,28),(20,32),(19,34),(12,34),(11,32),(11,28)],C['cloth'])
    line([(12,24),(16,28),(20,24)],CREAM_SHADE,2)
    line([(20,24),(16,28),(12,24)],C['light'],1)
    rect((15,27,16,28),C['accent'])
    # Plain back of the skirt: hem and center seam, no front apron panel.
    rect((12,34,19,35),C['dark'])
    poly([(11,35),(20,35),(22,40),(20,42),(10,42),(9,40)],INK)
    poly([(12,36),(19,36),(20,40),(19,41),(11,41),(10,40)],C['cloth'])
    line([(16,36),(16,40)],C['light'])
    return im

def make_frame(direction,frame):
    im=draw(frame)
    if frame==2:
        # Front-facing rows use the shared blink; the rear row keeps its rear silhouette.
        return back_view(frame) if direction=='up' else im
    if direction=='down': return eyes(im,'center',1 if frame in (1,2,3) else 0)
    if direction=='left': return eyes(im,'left',1 if frame in (1,2,3) else 0)
    if direction=='right': return eyes(im,'right',1 if frame in (1,2,3) else 0)
    return back_view(frame)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    sheet=Image.new('RGBA',(128,192),(0,0,0,0))
    for row,direction in enumerate(DIRECTIONS):
        for frame in range(4): sheet.alpha_composite(make_frame(direction,frame),(frame*32,row*48))
    sheet.save(OUT/'mutang-walk-sheet.png')
    # Contact preview, 4x integer nearest-neighbor scale, preserving frame order.
    scale=4
    board=Image.new('RGB',(600,840),'#f3ecdc'); d=ImageDraw.Draw(board)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18)
    names=('正面','左看','右看','背面')
    for row,name in enumerate(names):
        d.text((24,18+row*202),name,font=font,fill='#514c52')
        for col in range(4):
            frame=sheet.crop((col*32,row*48,(col+1)*32,(row+1)*48)).resize((128,192),Image.Resampling.NEAREST)
            board.paste(frame,(90+col*126,10+row*202),frame)
    board.save(OUT/'mutang-walk-preview.png')
    # Close-up lets the one-pixel gaze shift be checked clearly.
    faceboard=Image.new('RGB',(600,250),'#f3ecdc'); fd=ImageDraw.Draw(faceboard)
    fd.text((139,12),'正视',font=font,fill='#514c52'); fd.text((421,12),'右看',font=font,fill='#514c52')
    for x,direction in ((24,'down'),(304,'right')):
        face=make_frame(direction,0).crop((8,10,25,22)).resize((272,192),Image.Resampling.NEAREST)
        faceboard.paste(face,(x,42),face)
    faceboard.save(OUT/'mutang-gaze-right-face-comparison.png')

if __name__=='__main__': main()
