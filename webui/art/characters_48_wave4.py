"""Wave 04 resident prototype built on the existing 32x48 renderer."""
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw
from characters import DIRECTIONS, CREAM, INK, font
from characters_48_wave3 import render_wave3

CHARACTERS_04 = [
    dict(id='chengxi', name='澄汐', role='河岸邮差', subtitle='清早的第一封信，总有水汽的味道',
         description='浅青短发、软檐邮帽和斜挎邮包形成一条轻快的斜线。围巾尾端像河面上的小旗，黄铜邮章把蓝绿色的衣服和小镇的暖色连起来。',
         base='canglin', hair='#6f96a7', hair_light='#afd0d0', hair_shadow='#4d667f', cloth='#618d9a', light='#a1c2be', dark='#465f76', accent='#dfb96f', eye='#638f94', skin='#f3d0b1',
         traits=['浅青短发 / 软檐邮帽 / 河蓝围巾', '斜挎邮包 / 黄铜邮章 / 小镇信件']),
    dict(id='jihe', name='霁禾', role='蜂园采蜜人', subtitle='太阳出来以前，花粉已经落在她的袖口',
         description='蜂蜜色遮阳帽、奶油短发和圆润的围裙构成明亮的上半身。袖口的薄荷绿和腰侧小蜜罐，让甜暖的黄褐色里留出一块清凉的颜色。',
         base='feiyu', hair='#d19b63', hair_light='#f1c587', hair_shadow='#9a6f56', cloth='#d2a15e', light='#e9c985', dark='#8c694d', accent='#78a397', eye='#8d7c55', skin='#f4cdb3',
         traits=['蜂蜜色遮阳帽 / 奶油短发 / 薄荷袖口', '圆围裙 / 小蜜罐 / 黄铜蜂针']),
    dict(id='mutang', name='木棠', role='木匠学徒', subtitle='木屑落在肩上时，她已经想好下一块木板',
         description='栗棕短发、宽肩工装背心和腰侧工具形成结实的三角轮廓。袖口卷起、木槌露出一小截，橘红色木棠花是整套深色衣服里最醒目的亮点。',
         base='canglin', hair='#745753', hair_light='#b48672', hair_shadow='#50434a', cloth='#a87955', light='#c39768', dark='#66534d', accent='#d88870', eye='#9a795e', skin='#edc5aa',
         traits=['栗棕短发 / 宽肩工装背心 / 卷袖', '腰侧木槌 / 皮革工具带 / 木棠花']),
    dict(id='qingheng', name='青蘅', role='雨季药师', subtitle='她认得每一种雨后会发亮的叶子',
         description='深绿兜帽、雨披和藤编药篮构成下圆上窄的轮廓。帽檐下露出一缕灰青长发，胸前的浅色药草结与篮中的小叶片提供柔和的识别点。',
         base='youbai', hair='#6f877d', hair_light='#b3c4a5', hair_shadow='#50665f', cloth='#638c78', light='#9fba97', dark='#4e6c61', accent='#d8a2a5', eye='#75927c', skin='#f2cfb3',
         traits=['深绿兜帽 / 灰青长发 / 雨披', '藤编药篮 / 药草结 / 雨后叶片']),
]


def render(c, direction='down', frame=0):
    base = dict(next(x for x in __import__('characters_48_wave3', fromlist=['CHARACTERS_03']).CHARACTERS_03 if x['id'] == c['base']))
    base.update({k: c[k] for k in ('hair','hair_light','hair_shadow','cloth','light','dark','accent','eye','skin')})
    base['id'] = c['base']
    return render_wave3(base, direction, frame)


def make_gif(frames, out):
    steps = [im.convert('RGB').resize((128, 192), Image.Resampling.NEAREST) for im in frames]
    palette = Image.new('RGB', (512, 192))
    for i, im in enumerate(steps): palette.paste(im, (i * 128, 0))
    pal = palette.quantize(colors=96)
    indexed = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in steps]
    indexed[0].save(out, save_all=True, append_images=indexed[1:], duration=160, loop=0, disposal=2, optimize=False)


def draw_lineup(out):
    board = Image.new('RGB', (1440, 1100), '#f3ecdd')
    d = ImageDraw.Draw(board)
    d.text((38, 26), '四位新住民 / 小镇职业组', fill=INK, font=font(30, True))
    d.text((40, 77), '河岸邮差 · 蜂园采蜜人 · 木匠学徒 · 雨季药师     原生32×48，继续站在同一个小镇里。', fill='#837a6b', font=font(16))
    for i, c in enumerate(CHARACTERS_04):
        x = 28 + i * 352
        d.rounded_rectangle((x, 124, x + 330, 1008), radius=8, fill='#fbf6ea', outline='#d8cdb9')
        d.text((x + 20, 144), c['name'], fill=INK, font=font(27, True))
        d.text((x + 21, 188), c['role'], fill=c['dark'], font=font(16))
        portrait = render(c).resize((192, 288), Image.Resampling.NEAREST)
        d.ellipse((x + 81, 491, x + 252, 510), fill='#d6d9c2')
        board.paste(portrait, (x + 68, 226), portrait)
        for j, color in enumerate((c['hair_shadow'], c['hair'], c['hair_light'], c['cloth'], c['accent'], CREAM)):
            d.rounded_rectangle((x + 22 + j * 48, 548, x + 57 + j * 48, 570), radius=3, fill=color)
        for j, text in enumerate(c['traits']): d.text((x + 18, 602 + j * 28), text, fill='#837a6b', font=font(13))
        d.line((x + 20, 680, x + 310, 680), fill='#ded4c4')
        for j, direction in enumerate(DIRECTIONS):
            view = render(c, direction).resize((64, 96), Image.Resampling.NEAREST)
            board.paste(view, (x + 28 + j * 70, 708), view)
        d.text((x + 23, 829), '前 / 左 / 右 / 后 · 2倍整数放大', fill='#837a6b', font=font(13))
        board.paste(render(c), (x + 28, 885), render(c))
        d.text((x + 78, 894), '← 原生32×48', fill='#837a6b', font=font(14))
        d.text((x + 22, 965), 'RGBA · 四方向×四帧 · 脚底锚点一致', fill=INK, font=font(13))
    d.text((40, 1042), '奶油白、黄铜色与柔和暗边把四个人物连在一起。', fill=INK, font=font(19))
    board.save(out / 'lineup.png', optimize=True)


def main():
    root = Path(__file__).resolve().parents[1]
    out = root / 'frontend' / 'public' / 'art' / 'characters' / '48' / 'wave-04'
    out.mkdir(parents=True, exist_ok=True)
    metadata = []
    for c in CHARACTERS_04:
        sheet = Image.new('RGBA', (128, 192))
        views = Image.new('RGBA', (128, 48))
        for row, direction in enumerate(DIRECTIONS):
            for frame in range(4):
                im = render(c, direction, frame)
                sheet.alpha_composite(im, (frame * 32, row * 48))
                if frame == 0: views.alpha_composite(im, (row * 32, 0))
        sheet.save(out / f"{c['id']}-sheet.png", optimize=True)
        views.save(out / f"{c['id']}-views.png", optimize=True)
        render(c).save(out / f"{c['id']}.png", optimize=True)
        make_gif([render(c, 'down', f) for f in (0, 1, 0, 3)], out / f"{c['id']}-walk.gif")
        metadata.append({k: v for k, v in c.items() if k not in ('base', 'traits')} | {'traits': c['traits'], 'frameSize': [32, 48], 'origin': [0.5, 1], 'collection': 'wave-04', 'assetBase': 'wave-04/', 'sheet': f"{c['id']}-sheet.png", 'sheetSize': [128, 192], 'framePrefix': f"resident-48-{c['id']}", 'directions': list(DIRECTIONS), 'framesPerDirection': 4, 'walkSequence': [0, 1, 0, 3]})
    (out / 'characters.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    notes = '# 小镇住民 · 第四组\n\n'
    notes += '第一版先把四种职业放进现有小镇：河岸邮差、蜂园采蜜人、木匠学徒、雨季药师。四人均使用原生 32×48 网格，脚底落在第 46 行，四向四帧。\n\n'
    for c in CHARACTERS_04: notes += f"## {c['name']} · {c['role']}\n\n{c['subtitle']}。{c['description']}\n\n"
    notes += '命名沿用现有角色的两字诗意结构：澄汐、霁禾、木棠、青蘅。名字不直接复述职业，而是用水汽、晴光、木香和雨后药草留下气质线索。\n'
    (out / 'design-notes.md').write_text(notes, encoding='utf-8')
    draw_lineup(out)
    print(f'generated {len(CHARACTERS_04)} characters in {out}')


if __name__ == '__main__': main()