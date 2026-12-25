from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np
root=Path('blender/textures')
for name,stem in [('cream','cream_stone_paint'),('stone','stone_masonry'),('roof','blue_glazed_roof_tiles'),('plaster','plaster'),('tile','beige_floor_tiles'),('marble','white_marble_wall'),('dirt','courtyard_dirt'),('meadow','meadow_grass')]:
    src=Image.open(root/(stem+'_bump.jpg')).convert('L')
    h=np.asarray(src.resize((512,512))).astype(np.float32)/255
    dx=np.roll(h,1,axis=1)-np.roll(h,-1,axis=1);dy=np.roll(h,1,axis=0)-np.roll(h,-1,axis=0)
    z=np.ones_like(dx);n=np.stack([dx*2.1,dy*2.1,z],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True)
    Image.fromarray(np.uint8(np.clip(n*.5+.5,0,1)*255)).save(root/f'phase2_{name}_normal.png')
font_path=r'C:\Windows\Fonts\simkai.ttf'
for name,text,w,h,vertical in [('couplet-left','春风送暖入新居',128,1024,True),('couplet-right','福气盈门庆丰年',128,1024,True),('couplet-horizontal','四季平安',768,128,False),('market-sign','农家收货箱',640,160,False)]:
    im=Image.new('RGB',(w,h),'#a8201d' if name!='market-sign' else '#c9b183')
    d=ImageDraw.Draw(im);d.rectangle((5,5,w-6,h-6),outline='#d2a252' if name!='market-sign' else '#70532e',width=3)
    font=ImageFont.truetype(font_path,92 if vertical else 102)
    if vertical:
        for i,ch in enumerate(text):
            d.text((w/2,(i+.5)*h/len(text)),ch,fill='#f0cf7e',font=font,anchor='mm')
    else:d.text((w/2,h/2),text,fill='#45291c' if name=='market-sign' else '#efcc70',font=font,anchor='mm')
    im.save(root/(name+'.png'))

