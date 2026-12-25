"""Blend photographed plaster detail into the previous tile facade; preserve its seam layout."""
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parent.parent
TEX=ROOT/'blender/textures'
PHOTO=ROOT/'public/textures/photographic'
size=(2048,2048)
def rgb(p):
 return np.asarray(Image.open(p).convert('RGB').resize(size, Image.Resampling.LANCZOS),dtype=np.float32)/255
tile=rgb(TEX/'cream_stone_paint.jpg')
photo=rgb(PHOTO/'plaster_diff.jpg')
brightness=np.mean(photo,axis=2,keepdims=True)
weather=np.clip(brightness/max(.01,float(np.median(brightness))),.58,1.3)
out=np.clip(tile*(.50+.50*weather),0,1)
Image.fromarray((out*255).astype('uint8')).save(TEX/'phase4_facade_diff.jpg',quality=92)
tile_n=rgb(TEX/'phase2_cream_normal.png')*2-1
photo_n=rgb(PHOTO/'plaster_normal.jpg')*2-1
n=tile_n.copy()
n[:,:,:2]+=photo_n[:,:,:2]*.52
n/=np.maximum(.001,np.linalg.norm(n,axis=2,keepdims=True))
Image.fromarray(((n*.5+.5)*255).clip(0,255).astype('uint8')).save(TEX/'phase4_facade_normal.png')


# Colour-grade the actual grass photograph to a humid, living subtropical meadow.
# Preserve every photographic leaf/shadow; avoid using a painted procedural grass pattern.
grass=rgb(PHOTO/'grass_diff.jpg')
graded=np.clip(grass*np.array([.61,.84,.61]),0,1)
Image.fromarray((graded*255).astype('uint8')).save(TEX/'phase4_grass_lush.jpg',quality=93)
