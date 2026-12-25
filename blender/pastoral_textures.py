"""Repaint user-provided base texture geometry into a muted sun-warmed gouache palette."""
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageEnhance
from pathlib import Path
import random, math
root=Path(__file__).resolve().parent.parent
src=root/'public/textures'; dst=src/'pastoral'; dst.mkdir(exist_ok=True)
rng = random.Random(914)
styles={
    "meadow_grass.jpg": ("365c3c","81a85e","b7c887",.64,0.8),
    "wood_planks.jpg": ("684e3b","a49b76","dfc199",.50,1.0),
    "stone_masonry.jpg": ("665f57","aba498","e6dac5",.62,1.1),
    "concrete_courtyard.jpg": ("8e877c","c8c0ae","eadfca",.38,1.4),
    "cream_stone_paint.jpg": ("b6a997","e5d8c5","fbecd6",.35,1.2),
    "blue_glazed_roof_tiles.jpg": ("2e505d","5c8088","9bb6b4",.60,1.1),
}
for name,(dark,mid,light,contrast,blur) in styles.items():
    # Preserve original masonry, panel seams and roof overlaps; remove harsh photo grain.
    source=Image.open(src/name).convert('L').resize((512,512),Image.Resampling.LANCZOS)
    source=ImageOps.autocontrast(source,cutoff=3).filter(ImageFilter.GaussianBlur(blur))
    source=ImageEnhance.Contrast(source).enhance(contrast)
    im=ImageOps.colorize(source,'#'+dark,'#'+light,'#'+mid).convert('RGBA')
    strokes=Image.new('RGBA',im.size);d=ImageDraw.Draw(strokes)
    for i in range(800):
        x,y=rng.randrange(512),rng.randrange(512)
        L=rng.randint(4,16) if name=='meadow_grass.jpg' else rng.randint(8,33)
        if name=='wood_planks.jpg':
            dx,dy=rng.randint(-2,2),L
        elif name=='meadow_grass.jpg':
            dx,dy=rng.randint(-7,7),-L
        else:
            dx,dy=L,rng.randint(-3,4)
        color=(255,231,169,rng.randint(8,28)) if i%3 else (88,65,41,rng.randint(5,20))
        d.line((x,y,x+dx,y+dy),fill=color,width=rng.randint(1,3))
    im=Image.alpha_composite(im,strokes.filter(ImageFilter.GaussianBlur(.45))).convert('RGB')
    im.save(dst/name,quality=90,subsampling=0)
    print(name,(dst/name).stat().st_size)

