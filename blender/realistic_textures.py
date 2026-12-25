"""Normal maps built from the user's existing photographic texture set.
Canvas gloves are a woven material, not bare plastic-looking fingers."""
from PIL import Image,ImageFilter,ImageOps
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parent/'textures'
def normal(src,dest,strength=2):
    im=Image.open(R/src).convert('L').resize((512,512),Image.Resampling.LANCZOS)
    a=np.asarray(im,dtype=np.float32)/255
    dx=(np.roll(a,-1,axis=1)-np.roll(a,1,axis=1))*strength
    dy=(np.roll(a,-1,axis=0)-np.roll(a,1,axis=0))*strength
    v=np.stack([-dx,dy,np.ones_like(dx)],axis=2);v/=np.linalg.norm(v,axis=2,keepdims=True)
    Image.fromarray(np.uint8(np.clip((v*.5+.5)*255,0,255))).save(R/dest)
normal('wood_planks_bump.jpg','real_wood_normal.png',1.4)
normal('blue_color_steel_bump.jpg','real_steel_normal.png',.8)
rng=np.random.default_rng(113)
n=512;y,x=np.mgrid[:n,:n]
base=128+8*np.sin(x*2*np.pi/7)+8*np.sin(y*2*np.pi/7)+rng.normal(0,4,(n,n))
im=Image.fromarray(np.uint8(np.clip(base,0,255)))
im.save(R/'real_cloth_height.png')
normal('real_cloth_height.png','real_cloth_normal.png',.33)
ImageOps.colorize(im,'#766d54','#c8ba8f').save(R/'real_glove.jpg',quality=91)
ImageOps.colorize(im,'#283c45','#6b7b80').save(R/'real_sleeve.jpg',quality=91)

