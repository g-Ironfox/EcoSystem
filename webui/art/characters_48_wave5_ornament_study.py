from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from characters_48_wave5_revision import draw
OUT=Path(__file__).resolve().parents[1]/'frontend/public/art/characters/48/wave-05'
base=Image.open(OUT/'mutang-sketch-v7.png').convert('RGBA')
alt=draw(ornament='clear-kite')
alt.save(OUT/'mutang-ornament-kite-v2.png')
scale=8; sprite=alt.resize((256,384),Image.Resampling.NEAREST)
bg=Image.new('RGB',(320,440),'#f3ecdc'); bg.paste(sprite,(32,24),sprite)
ImageDraw.Draw(bg).ellipse((92,410,228,425),fill='#dfe0c8'); bg.save(OUT/'mutang-ornament-kite-v2-preview.png')
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18)
board=Image.new('RGB',(600,440),'#f3ecdc'); d=ImageDraw.Draw(board)
d.text((139,16),'原发饰',font=font,fill='#514c52'); d.text((402,16),'风筝形发饰',font=font,fill='#514c52')
for x,im in ((24,base),(320,alt)):
 im=im.resize((256,384),Image.Resampling.NEAREST); board.paste(im,(x,42),im)
d.ellipse((86,420,218,434),fill='#dfe0c8'); d.ellipse((382,420,514,434),fill='#dfe0c8')
board.save(OUT/'mutang-ornament-comparison.png')
