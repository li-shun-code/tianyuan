from PIL import Image
import numpy as np
n=512
x,y=np.meshgrid(np.arange(n)/n,np.arange(n)/n)
t=2*np.pi
h=.024*np.sin(t*(x*5+y*11)+.7*np.sin(t*(x*3-y*2)))+.013*np.cos(t*(x*14-y*7))+.009*np.sin(t*(x*29+y*19))
dx=(np.roll(h,1,1)-np.roll(h,-1,1))*11
dy=(np.roll(h,1,0)-np.roll(h,-1,0))*11
normal=np.stack([dx,dy,np.ones_like(dx)],-1);normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
Image.fromarray(np.uint8(np.clip(normal*.5+.5,0,1)*255)).save('public/textures/realistic/pond-normal.png')

