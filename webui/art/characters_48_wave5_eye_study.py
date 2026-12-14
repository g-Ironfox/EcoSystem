from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from characters_48_wave5_revision import draw
from characters import Pixels, CREAM, INK

out=Path(__file__).resolve().parents[1]/'frontend/public/art/characters/48/wave-05'
base=draw()
gaze=base.copy(); p=Pixels(48); p.image=gaze; p.d=ImageDraw.Draw(gaze)
# Keep the eye whites fixed; move both irises and pupils one native pixel toward screen-left.
for x in (12,19):
    p.rect((x,14,x+2,18),CREAM)
    p.rect((x,14,x+2,14),'#684e55')  # upper lash
    p.rect((x,15,x+1,18),'#738d83') # iris shifted to the left edge
    p.dot(x,16,INK)                 # pupil follows the iris
    p.dot(x+1,15,'#fff6e0')         # catchlight remains readable
# The clip stays in its original layer and position.
gaze.save(out/'mutang-gaze-left.png')
scale=8; neutral=base.resize((256,384),Image.Resampling.NEAREST); left=gaze.resize((256,384),Image.Resampling.NEAREST)
board=Image.new('RGB',(560,440),'#f3ecdc'); d=ImageDraw.Draw(board)
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18)
d.text((106,16),'正视',font=font,fill='#514c52'); d.text((349,16),'视线向左',font=font,fill='#514c52')
board.paste(neutral,(24,42),neutral); board.paste(left,(280,42),left)
d.ellipse((86,420,218,434),fill='#dfe0c8'); d.ellipse((342,420,474,434),fill='#dfe0c8')
board.save(out/'mutang-gaze-left-comparison.png')
