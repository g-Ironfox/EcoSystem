"""Shared small pixel details used by native resident sprites."""

from characters import CREAM

def resident_details(p,c,side,back):
    r=p.rect;line=p.line;dot=p.dot;ci=c['id']
    # Round the tiny accessories without increasing how many each person wears.
    if ci=='xinghe':
        r((6,6,8,8),'#aacb8f');dot(6,5,'#c9dba7')
        if not back:
            line([(13,34),(13,36),(15,37),(18,36),(19,34)],'#b7c19d')
            dot(15,35,c['cloth'])
        else:
            # A tied apron seen from behind; keep the bib pocket on the front.
            r((12,27,21,29),c['cloth'])
            line([(12,24),(20,29)],CREAM)
            line([(20,24),(12,29)],CREAM)
            r((13,33,20,38),CREAM)
            dot(15,32,c['accent']);dot(18,32,c['accent'])
    elif ci=='xiling':
        p.poly([(25,10),(27,9),(29,10),(28,12),(26,12)],'#eed19a')
        dot(26,11,CREAM)
        if not back:
            r((23,35,27,36),'#d2ad78');dot(25,36,CREAM)
    elif ci=='shuoye':
        # Round lenses soften the otherwise angular cropped-hair silhouette.
        for x in (10,18):
            r((x-1,7,x+4,9),'#5a5558')
            r((x,6,x+3,10),'#d7b67b')
            r((x,7,x+3,9),'#9ebbb1')
            dot(x,7,'#fff0c8');dot(x+3,9,'#6d8d89')
    elif not back:
        # One large, quiet cape highlight; keep the center star readable.
        line([(9,26),(8,29),(10,29)],'#b7c7a3')
    if not back and not side:
        # The bangs may cover a corner of an eye, but leave pupils visible in skin.
        for x in (14,21):
            at=p.xy(x,16)
            color=p.image.getpixel(at)
            if color[:3] in [(243,208,177),(245,231,200),tuple(bytes.fromhex(c['eye'][1:]))]:
                dot(x,16,'#594d59')
        # Add a tiny warm cheek light, distinct from the eye whites.
        dot(11,19,'#f4b9ad');dot(22,19,'#f4b9ad')


