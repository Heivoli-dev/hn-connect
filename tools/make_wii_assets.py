"""Compile the supplied logo and a static glass backdrop into a Wii RGB565 asset.
No network calls. The original logo remains unchanged in assets/logo.png.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math

ROOT = Path(__file__).resolve().parents[1]
background = Image.new('RGB', (640, 480))
pixels = background.load()
for y in range(480):
    for x in range(640):
        wave = math.sin(x / 130 + y / 210) * 5
        pixels[x, y] = (int(225 + y / 480 * 12 + wave), int(241 + wave / 2), 252)
draw = ImageDraw.Draw(background)
for y in range(0, 480, 3):
    draw.line((0, y, 639, y), fill=(232, 244, 252))
for box, radius in [((36, 24, 604, 452), 28), ((80, 148, 560, 330), 26),
                    ((80, 349, 310, 390), 18), ((330, 349, 560, 390), 18),
                    ((180, 408, 460, 443), 17)]:
    shadow = tuple(v + 3 for v in box)
    draw.rounded_rectangle(shadow, radius=radius, fill=(188, 215, 231))
    draw.rounded_rectangle(box, radius=radius, fill=(243, 250, 255), outline='white', width=2)
    draw.line((box[0]+radius, box[1]+4, box[2]-radius, box[1]+4), fill='white', width=2)
logo = Image.open(ROOT / 'assets/logo.png').convert('RGB')
# Compile a display-sized copy, cropping only the white margin for the Wii header.
from PIL import ImageChops
box = ImageChops.difference(logo, Image.new('RGB', logo.size, 'white')).getbbox()
logo = logo.crop(box)
logo.thumbnail((72, 58), Image.Resampling.LANCZOS)
background.paste(logo, (65, 50))
# Rasterize Pillow's embedded default font; no system font dependency.
font = ImageFont.load_default_imagefont() if hasattr(ImageFont, 'load_default_imagefont') else ImageFont.load_default()
glyphs = []
for code in range(32, 127):
    glyph = Image.new('L', (8, 12))
    g = ImageDraw.Draw(glyph)
    g.text((0, 0), chr(code), font=font, fill=255)
    glyph = glyph.resize((16, 24), Image.Resampling.NEAREST)
    glyphs.extend(glyph.tobytes())

def array(name, data, kind):
    return f'static const {kind} {name}[]={{\n' + ',\n'.join(','.join(str(v) for v in data[i:i+24]) for i in range(0,len(data),24)) + '\n};\n'

rgb565 = [((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3) for r,g,b in background.getdata()]
header = '#pragma once\n#include <stdint.h>\n' + array('hn_background', rgb565, 'uint16_t') + array('hn_font', glyphs, 'uint8_t')
(ROOT / 'wii/source/ui_assets.h').write_text(header)
(ROOT / 'build').mkdir(exist_ok=True)
background.save(ROOT / 'build/wii-background.png')
