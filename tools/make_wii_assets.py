"""Compile native-size, antialiased Nunito glyphs and the Wii glass backdrop.
The original logo is preserved. No network or system font dependency at build time.
"""
from pathlib import Path
import json
import math
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT/'assets/fonts/Nunito.ttf'
SIZES = [14, 18, 22, 32, 56]
CODES = sorted(set(range(32, 127)) | {ord(c) for c in 'àâäçéèêëîïôöùûüÿÀÂÄÇÉÈÊËÎÏÔÖÙÛÜœŒ…•’‘“”–—'})

def array(name, data, kind):
    return f'static const {kind} {name}[]={{\n' + ',\n'.join(','.join(str(v) for v in data[i:i+32]) for i in range(0,len(data),32)) + '\n};\n'

# Draw static glass panels above native resolution, then downsample their edges.
factor = 2
background = Image.new('RGB',(640*factor,480*factor))
pixels = background.load()
for y in range(background.height):
    for x in range(background.width):
        wave = math.sin(x/factor/160 + y/factor/210)*3
        pixels[x,y]=(int(231+wave),int(244+wave),int(252+wave/3))
d = ImageDraw.Draw(background)
for i in range(3):
    points=[(x*factor,int((390+i*22+math.sin(x/165+i)*18))*factor) for x in range(641)]
    d.line(points,fill=(210+i*6,232+i*4,247),width=2*factor)
for box,radius,fill in [((24,18,616,464),28,(235,247,254)),((48,101,592,142),19,(249,253,255)),((48,154,592,324),24,(249,253,255)),((48,338,312,376),17,(245,251,255)),((328,338,592,376),17,(245,251,255))]:
    shadow=Image.new('RGBA',background.size)
    sd=ImageDraw.Draw(shadow)
    rect=tuple(v*factor for v in box)
    sd.rounded_rectangle((rect[0],rect[1]+3*factor,rect[2],rect[3]+3*factor),radius*factor,fill=(72,128,172,26))
    background=Image.alpha_composite(background.convert('RGBA'),shadow.filter(ImageFilter.GaussianBlur(4*factor))).convert('RGB')
    d=ImageDraw.Draw(background)
    d.rounded_rectangle(rect,radius*factor,fill=fill,outline=(255,255,255),width=2*factor)
logo=Image.open(ROOT/'assets/logo.png').convert('RGB')
box=ImageChops.difference(logo,Image.new('RGB',logo.size,'white')).getbbox()
logo=logo.crop(box);logo.thumbnail((64*factor,51*factor),Image.Resampling.LANCZOS)
background.paste(logo,(49*factor,34*factor))
background=background.resize((640,480),Image.Resampling.LANCZOS)
header='#pragma once\n#include <stdint.h>\n'
header+='typedef struct {int width,height;const uint8_t *pixels,*advance;} HnFont;\n'
header+=array('hn_background',[((r>>3)<<11)|((g>>2)<<5)|(b>>3) for r,g,b in background.getdata()],'uint16_t')
header+=array('hn_codepoints',CODES,'uint16_t')
font_defs=[]
metadata=[]
for index,size in enumerate(SIZES):
    oversample=3
    font=ImageFont.truetype(str(FONT),size*oversample)
    if hasattr(font,'set_variation_by_axes'):
        font.set_variation_by_axes([400])
    ascent,descent=font.getmetrics()
    width=math.ceil(max(font.getlength(chr(c)) for c in CODES)/oversample)+3
    height=math.ceil((ascent+descent)/oversample)+4
    glyphs=[];advances=[]
    for code in CODES:
        image=Image.new('L',(width*oversample,height*oversample))
        ImageDraw.Draw(image).text((oversample,ascent+oversample),chr(code),font=font,fill=255,anchor='ls')
        image=image.resize((width,height),Image.Resampling.LANCZOS)
        glyphs.extend(image.tobytes())
        advances.append(max(1,math.ceil(font.getlength(chr(code))/oversample)))
    header+=array(f'hn_glyphs_{index}',glyphs,'uint8_t')
    header+=array(f'hn_advance_{index}',advances,'uint8_t')
    font_defs.append(f'{{{width},{height},hn_glyphs_{index},hn_advance_{index}}}')
    metadata.append({'size':size,'width':width,'height':height,'coverage_levels':len(set(glyphs))})
header+='static const HnFont hn_fonts[]={'+','.join(font_defs)+'};\n'
# Wii-inspired hand pointer. The index tip (20, 3) is the click hotspot.
scale=4
mask=Image.new('L',(48*scale,52*scale))
md=ImageDraw.Draw(mask)
outline=[(17,25),(17,7),(18,4),(20,3),(22,4),(23,7),(23,18),(25,16),(28,17),(29,21),(32,20),(35,22),(35,25),(38,25),(40,28),(39,36),(34,43),(33,46),(18,46),(15,40),(7,32),(5,29),(5,26),(7,24),(10,25),(17,32)]
md.polygon([(x*scale,y*scale) for x,y in outline],fill=255)
md.line([(x*scale,y*scale) for x,y in outline+[outline[0]]],fill=255,width=scale,joint='curve')
hand=Image.new('RGBA',mask.size)
shadow=Image.new('RGBA',mask.size,(7,55,100,100));shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(2*scale)).point(lambda a:a//3))
hand=Image.alpha_composite(hand,shadow)
border=Image.new('RGBA',mask.size,(17,93,164,255));border.putalpha(mask.filter(ImageFilter.MaxFilter(13)))
hand=Image.alpha_composite(hand,border)
fill=Image.new('RGBA',mask.size,(255,255,255,255));fill.putalpha(mask)
hand=Image.alpha_composite(hand,fill)
hd=ImageDraw.Draw(hand)
for coords in [(23,21,23,29),(29,24,29,30),(35,27,34,32),(18,40,33,40)]:
    hd.line(tuple(v*scale for v in coords),fill=(83,135,180,255),width=scale)
number_font=ImageFont.truetype(str(FONT),8*scale)
if hasattr(number_font,'set_variation_by_axes'):
    number_font.set_variation_by_axes([700])
hd.text((25*scale,34*scale),'1',font=number_font,anchor='mm',fill=(17,93,164,255))
hand=hand.resize((48,52),Image.Resampling.LANCZOS)
header+=array('hn_hand_cursor',hand.tobytes(),'uint8_t')
license=(ROOT/'assets/fonts/OFL.txt').read_text()
header+='static const char hn_font_license[] __attribute__((used)) = '+json.dumps(license)+';\n'
(ROOT/'wii/source/ui_assets.h').write_text(header)
(ROOT/'build').mkdir(exist_ok=True)
background.save(ROOT/'build/wii-background.png')
hand.save(ROOT/'build/wii-hand-cursor.png')
(ROOT/'build/wii-font-metrics.json').write_text(json.dumps(metadata,indent=2))
print('Nunito antialiasée :',', '.join(f'{size}px' for size in SIZES))
