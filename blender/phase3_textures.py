"""Local texture artwork for the six physical signboards, no external requests."""
from PIL import Image,ImageFont,ImageDraw,ImageEnhance,ImageFilter
from pathlib import Path
import random
ROOT=Path(__file__).resolve().parent
TEX=ROOT/'textures'
fontfile=r'C:\Windows\Fonts\msyhbd.ttc'
if not Path(fontfile).is_file():
    candidates=['/System/Library/Fonts/PingFang.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc']
    fontfile=next((p for p in candidates if Path(p).is_file()),fontfile)
f=ImageFont.truetype(fontfile,64)
s=ImageFont.truetype(fontfile,25)
labels={'pig':('猪 圈','饲养 · 清洁'),'cow':('牛 圈','草料 · 鲜奶'),'chicken':('鸡 舍','谷粒 · 鸡蛋'),'pond':('池 塘','鸭鹅 · 打水'),'garden':('菜 园','翻土 · 播种 · 浇水'),'market':('收 货','出售农产品')}
rng=random.Random(13)
base=Image.open(TEX/'wood_planks.jpg').convert('RGB').resize((540,210))
base=ImageEnhance.Brightness(base).enhance(.51)
for name,(title,subtitle) in labels.items():
    img=base.copy();draw=ImageDraw.Draw(img)
    draw.rectangle((10,10,529,199),outline=(172,161,121),width=2)
    draw.line((44,118,496,118),fill=(170,156,115),width=2)
    draw.text((270,65),title,font=f,fill=(239,227,192),anchor='mm')
    draw.text((270,150),subtitle,font=s,fill=(216,205,178),anchor='mm')
    # Light abrasion of the printed paint.
    mask=Image.new('L',img.size);d=ImageDraw.Draw(mask)
    for _ in range(600):
        x=rng.randrange(15,525);y=rng.randrange(16,194)
        d.line((x,y,x+rng.randint(1,4),y),fill=rng.randint(45,135))
    img=Image.composite(base,img,mask)
    img.save(TEX/('wayfinding-'+name+'.png'))



# Weathered canvas from the local fabric height source: weave, faded spots and darker contact wear.
import numpy as np
height=Image.open(TEX/'real_cloth_height.png').convert('L')
n=512;y,x=np.mgrid[:n,:n]
v=np.asarray(height,dtype=np.float32)
macro=np.sin(x*.032+y*.016)*.47+np.cos(y*.055-x*.021)*.30+np.sin((x+y)*.073)*.23
v=np.clip(125+(v-128)*1.1+macro*15,0,255)
img=Image.fromarray(np.uint8(v))
from PIL import ImageOps
ImageOps.colorize(img,'#3f3b30','#b3a77b').save(TEX/'phase3_work_glove.jpg',quality=94)
d=(v-128)/255
dx=(np.roll(d,-1,axis=1)-np.roll(d,1,axis=1))*2.6
dy=(np.roll(d,-1,axis=0)-np.roll(d,1,axis=0))*2.6
normal=np.stack([-dx,dy,np.ones_like(dx)],axis=2);normal/=np.linalg.norm(normal,axis=2,keepdims=True)
Image.fromarray(np.uint8(np.clip((normal*.5+.5)*255,0,255))).save(TEX/'phase3_glove_normal.png')
