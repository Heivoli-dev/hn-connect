"""Compile and preview the real portable C renderer used by the Wii app."""
from pathlib import Path
import json
import subprocess
import sys
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
subprocess.run([sys.executable,str(ROOT/'tools/make_wii_assets.py')],check=True,cwd=ROOT)
metrics=json.loads((ROOT/'build/wii-font-metrics.json').read_text())
assert all(item['coverage_levels']>32 for item in metrics), 'La police doit avoir des couvertures intermédiaires, pas un masque pixelisé'
subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','tools/render_wii.c','wii/source/renderer.c','wii/source/controls.c','-lm','-o','build/hn-render-wii'],check=True,cwd=ROOT)
for name,screen in [('home',0),('connection',1),('controller',2),('quit',3),('recovery',4),('restore',5)]:
    out=ROOT/'build'/f'wii-{name}.ppm'
    subprocess.run([str(ROOT/'build/hn-render-wii'),str(out),str(screen)],check=True)
    with Image.open(out) as image:
        assert image.size==(640,480)
        image.save(out.with_suffix('.png'))
print('Six écrans Wii rendus avec le même moteur C que la console ; anticrénelage vérifié')
