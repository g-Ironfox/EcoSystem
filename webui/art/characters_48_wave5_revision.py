from pathlib import Path
from PIL import Image, ImageDraw
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from characters import Pixels, INK, CREAM, CREAM_SHADE, GOLD
from characters_48_wave3 import face, boots

OUT=Path(__file__).resolve().parents[1]/'frontend/public/art/characters/48/wave-05'
C=dict(id='mutang',hair='#9a6b66',hair_light='#d39a7d',hair_shadow='#684e55',
       cloth='#78968a',light='#b5c2a1',dark='#4d6864',accent='#c87266',
       eye='#738d83',skin='#f2d0b5')

def draw(frame=0, ornament='original', refined=False):
    p=Pixels(48); r,poly,line,dot=p.rect,p.poly,p.line,p.dot
    # Feet first; same baseline and boot construction as the established cast.
    boots(p,C,frame,False)
    # One loose side lock keeps the outline asymmetrical without widening the body.
    poly([(20,12),(24,14),(26,19),(25,24),(23,28),(21,26),(22,22),(21,18)],C['hair_shadow'])
    poly([(21,15),(23,16),(24,20),(23,24),(22,23)],C['hair'])
    line([(22,17),(23,20)],C['hair_light'])
    if refined:
        # Restore the broader outlined upper-body silhouette from the selected reference.
        poly([(10,22),(14,22),(16,24),(18,22),(22,23),(24,27),(23,32),(21,35),(10,35),(8,32),(8,27)],INK)
        poly([(11,23),(14,23),(16,25),(18,23),(21,24),(22,27),(21,32),(19,34),(11,34),(10,32),(10,27)],C['cloth'])
        # Restore the reference sleeve shapes and both sides of their outlines.
        poly([(8,26),(11,27),(10,33),(8,34),(6,31)],INK)
        poly([(9,27),(10,28),(9,32),(8,32),(7,31)],C['cloth'])
        poly([(21,27),(24,26),(26,31),(24,34),(22,33),(21,30)],INK)
        poly([(22,28),(24,28),(25,31),(24,32),(23,32)],C['cloth'])
        # Fill only the seam pixels above the inner cuff contours.
        for x,y in ((10,27),(11,28),(11,29),(10,30),
                    (21,27),(22,27),(21,28),(21,29),(21,30),(22,30)):
            dot(x,y,C['cloth'])
        r((6,32,8,34),C['skin']); r((24,32,26,34),C['skin'])
        # Keep the simple light collar; no extra chest stripe.
        poly([(12,23),(14,23),(16,25),(18,23),(20,24),(18,27),(16,26),(14,28),(12,26),(11,27)],CREAM)
        r((15,27,16,28),GOLD)
        r((11,34,20,35),C['accent'])
        # Keep the fuller skirt and restore its one-pixel outline.
        poly([(10,35),(21,35),(23,40),(21,42),(9,42),(8,40)],INK)
        poly([(11,36),(20,36),(21,40),(20,41),(10,41),(9,40)],C['dark'])
        # Plain cream pocket, kept deliberately simple and unoutlined.
        poly([(14,36),(18,36),(19,39),(18,40),(14,40),(13,39)],CREAM)
    else:
        # Narrow shoulders, visible waist and small A-line skirt.
        poly([(11,22),(14,22),(16,24),(18,22),(21,23),(23,27),(22,33),(20,35),(11,35),(9,33),(9,27)],INK)
        poly([(12,23),(14,23),(16,25),(18,23),(20,24),(21,28),(20,32),(19,34),(12,34),(11,32),(11,28)],C['cloth'])
        # Cream collar points to the face and separates neck from jacket.
        poly([(12,23),(14,23),(16,25),(18,23),(20,24),(18,27),(16,26),(14,28),(12,26),(11,27)],CREAM)
        r((15,27,16,28),GOLD)
        r((12,34,19,35),C['accent'])
        poly([(11,35),(20,35),(22,40),(20,42),(10,42),(9,40)],INK)
        poly([(12,36),(19,36),(20,40),(19,41),(11,41),(10,40)],C['dark'])
        # A single pale panel, not a broad apron/bib.
        poly([(14,36),(18,36),(19,40),(14,40)],CREAM)
        # Close-set sleeves and hands, leaving negative space at the waist.
        poly([(9,27),(11,28),(10,33),(8,34),(7,32)],C['cloth']); r((7,33,9,35),C['skin'])
        poly([(21,28),(23,28),(24,32),(22,34),(20,32)],C['cloth']); r((22,33,24,35),C['skin'])
    # Thread spool remains attached at the belt side.
    r((23,35,26,39),INK); r((24,36,25,38),C['accent']); r((24,37,25,37),GOLD)
    # Head outline and face reuse the wave-03 pixel anatomy/eyes.
    poly([(8,10),(10,6),(15,4),(20,5),(24,9),(25,15),(23,20),(20,23),(11,22),(8,19),(7,14)],C['hair_shadow'])
    poly([(9,10),(11,7),(15,5),(20,6),(23,10),(23,16),(21,19),(19,21),(12,21),(9,18),(8,14)],C['hair'])
    face(p,C,False,frame)
    # Broken fringe follows the old sprites' chunky hair planes; eyes remain open.
    poly([(8,11),(10,7),(14,5),(19,5),(23,8),(25,12),(22,12),(20,10),(18,13),(16,10),(13,14),(11,11),(9,15)],C['hair_shadow'])
    poly([(10,9),(14,6),(18,6),(21,8),(22,10),(20,9),(18,11),(16,9),(13,12),(11,10)],C['hair'])
    line([(12,8),(15,7),(18,7)],C['hair_light'])
    if ornament=='button':
        # A rescued four-hole button, repurposed as a hair clip from the repair shop.
        poly([(23,2),(26,2),(28,4),(28,6),(26,8),(23,8),(21,6),(21,4)],INK)
        poly([(23,3),(26,3),(27,4),(27,6),(25,7),(23,7),(22,6),(22,4)],CREAM)
        # Four tiny buttonholes, reduced to a clear paired mark at sprite scale.
        dot(23,4,C['dark']); dot(25,4,C['dark'])
        dot(23,6,C['dark']); dot(25,6,C['dark'])
    elif ornament=='kite-clean-v3':
        # Keep the established kite scale; slight lean, one continuous tail.
        poly([(24,2),(28,5),(27,8),(23,9),(20,6),(21,4)],INK)
        poly([(24,3),(27,5),(26,7),(23,8),(21,6),(22,5)],CREAM)
        poly([(22,5),(24,6),(26,7),(23,8),(21,6)],C['accent'])
        line([(21,4),(26,7)],GOLD)
        # Short tail exits the lower-right edge, staying clear of the hair.
        line([(27,8),(28,8),(29,9),(30,9)],INK)
        # One colored knot marks the tail without becoming a second shape.
        dot(29,8,C['accent'])
    elif ornament=='kite-tilted':
        # A compact clockwise-leaning kite; the diagonal spar makes its tilt explicit.
        poly([(25,2),(29,5),(27,8),(23,9),(20,6),(22,3)],INK)
        poly([(25,3),(28,5),(26,7),(23,8),(21,6),(23,4)],CREAM)
        poly([(23,4),(26,5),(26,7),(23,8),(22,6)],C['accent'])
        line([(22,3),(27,7)],GOLD)
        # One fine trailing line and one tiny bow, following the same wind direction.
        line([(27,8),(28,9),(28,10),(29,11),(29,12)],INK)
        dot(27,10,C['accent']); dot(29,11,GOLD)
    elif ornament=='kite-tail-v4':
        # Preserve the earlier kite body exactly; revise only the tail.
        poly([(24,2),(28,5),(24,9),(20,6)],INK)
        poly([(24,3),(27,5),(24,8),(21,6)],CREAM)
        poly([(24,6),(27,5),(24,8)],C['accent'])
        line([(24,3),(24,8)],GOLD)
        # Keep the old downward flow, but make it one connected fine string.
        line([(24,9),(25,10),(26,11),(27,12)],INK)
        # A tiny two-pixel bow is tied across the string near its end.
        dot(26,10,C['accent']); dot(27,11,C['accent'])
    elif ornament=='kite-tail-line':
        # Preserve the previous kite; only replace its tail with a black ribbon line.
        poly([(24,2),(28,5),(24,9),(20,6)],INK)
        poly([(24,3),(27,5),(24,8),(21,6)],CREAM)
        poly([(24,6),(27,5),(24,8)],C['accent'])
        line([(24,3),(24,8)],GOLD)
        # Tail leaves the bottom point and streams to the right; no colored bows.
        line([(24,9),(25,10),(26,10),(27,11),(28,11),(29,10)],INK)
    elif ornament=='clear-kite':
        # An unmistakable diamond kite, with a cross-spar and two short tail bows.
        poly([(24,2),(28,5),(24,9),(20,6)],INK)
        poly([(24,3),(27,5),(24,8),(21,6)],CREAM)
        poly([(24,6),(27,5),(24,8)],C['accent'])
        line([(24,3),(24,8)],GOLD)
        line([(24,9),(25,10),(26,11),(26,12)],INK)
        poly([(25,10),(23,10),(24,12)],C['accent'])
        poly([(26,11),(28,10),(27,13)],GOLD)
    else:
        # Original, softer folded-paper clip retained as the first version.
        poly([(21,6),(25,1),(29,7),(24,12)],INK)
        poly([(22,6),(25,3),(27,7),(24,10)],CREAM)
        poly([(24,6),(27,7),(24,10)],C['accent']); dot(24,6,GOLD)
    if frame in (1,2,3):
        # Match the established walk cycle: the upper body bobs while the opposite boot lifts.
        upper=p.image.crop((0,0,32,39))
        ImageDraw.Draw(p.image).rectangle((0,0,31,38),fill=(0,0,0,0))
        p.image.alpha_composite(upper,(0,1))
    return p.image

if __name__=='__main__':
    im=draw(); OUT.mkdir(parents=True,exist_ok=True); im.save(OUT/'mutang-sketch-v7.png')
    scale=8; scaled=im.resize((32*scale,48*scale),Image.Resampling.NEAREST)
    bg=Image.new('RGB',(320,440),'#f3ecdc'); bg.paste(scaled,(32,24),scaled)
    ImageDraw.Draw(bg).ellipse((92,410,228,425),fill='#dfe0c8')
    bg.save(OUT/'mutang-sketch-v7-preview.png')








