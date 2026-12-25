"""Replace unprovenanced legacy raster inputs with recorded CC0 photography or authored linework.
No old pixel data is read; existing UV layouts/geometry and the approved rustic palette are retained.
"""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter,ImageOps
import math,random,numpy as np,shutil
ROOT=Path(__file__).resolve().parent.parent
T=ROOT/'blender/textures';P=ROOT/'public/textures';PHOTO=P/'photographic'
N=512;rng=random.Random(6012);nr=np.random.default_rng(20261225)
y,x=np.mgrid[:N,:N]
def rgb(stem):
 p=PHOTO/(stem+'_diff.jpg')
 return np.asarray(Image.open(p).convert('RGB').resize((N,N),Image.Resampling.LANCZOS),np.float32)/255
def grade(a,black,white):
 h=np.asarray(Image.fromarray(np.uint8(a.clip(0,1)*255)).convert('L'),np.float32)/255
 h=np.clip((h-np.quantile(h,.03))/max(.04,np.quantile(h,.97)-np.quantile(h,.03)),0,1)
 return np.asarray(black)[None,None,:]/255+(np.asarray(white)-np.asarray(black))[None,None,:]/255*h[:,:,None]
def image(a):
 return Image.fromarray(np.uint8(np.clip(a,0,1)*255))
def output(stem,a,bump=None):
 im=image(a);im.save(T/(stem+'.jpg'),quality=94,subsampling=0)
 if bump is None:bump=np.asarray(im.convert('L'),np.float32)/255
 Image.fromarray(np.uint8(np.clip(bump,0,1)*255)).save(T/(stem+'_bump.jpg'),quality=93)
 for ext in ['.jpg','_bump.jpg']:shutil.copy2(T/(stem+ext),P/(stem+ext))
# Explicit physical materials sourced from CC0 images; only independent color grading and joints.
wood=rgb('wood');output('wood_planks',grade(wood,(41,29,18),(161,128,88)))
stone=rgb('stone_source');output('stone_masonry',grade(stone,(60,55,44),(179,172,148)))
brick=rgb('brick');output('grey_brick',grade(brick,(47,47,45),(177,178,174)))
mud=rgb('pen_mud');output('courtyard_dirt',grade(mud,(62,46,31),(183,154,119)))
output('concrete_courtyard',grade(rgb('yard_concrete'),(94,87,78),(211,205,193)))
grass=rgb('grass');output('meadow_grass',grade(grass,(39,58,20),(153,166,82)))
plaster=rgb('plaster');output('plaster',grade(plaster,(166,160,145),(244,240,225)))
# Modern ceramic facade panels with fine real plaster grain and individually defined mortar seams.
base=grade(plaster,(177,173,154),(236,232,216))
bump=np.asarray(image(base).convert('L'),np.float32)/255
for row in range(8):
 yy=row*64
 base[max(0,yy-1):yy+1]*=.74;bump[max(0,yy-1):yy+1]*=.72
 for j in range(-1,5):
  xx=(j*128+(row%2)*64)%N
  base[yy:yy+64,max(0,xx-1):xx+1]*=.78;bump[yy:yy+64,max(0,xx-1):xx+1]*=.73
output('cream_stone_paint',base,bump)
roof=rgb('roof_source');output('blue_glazed_roof_tiles',grade(roof,(36,49,61),(129,151,169)))
output('clay_tile',grade(roof,(77,38,22),(180,116,72)))
corr=(.83+.17*np.cos(x*math.tau/64)**4)
fine=nr.normal(0,.010,(N,N))
height=np.clip(.45+.25*np.sin(x*math.tau/64)+fine,0,1)
output('blue_color_steel',np.clip(np.array([.12,.32,.57])[None,None,:]*corr[:,:,None]+fine[:,:,None],0,1),height)
marble=rgb('marble_source');output('white_marble_wall',grade(marble,(153,151,143),(244,241,232)))
tile=rgb('tile_source');output('beige_floor_tiles',grade(tile,(118,106,89),(227,218,198)))
# Newly drawn ornamental quilt, loose fur and mountain ink study; no prior art is copied.
def fur(name,palette):
 a=Image.new('RGB',(N,N),palette[0]);d=ImageDraw.Draw(a)
 for i in range(16000):
  px,py=rng.randrange(N),rng.randrange(N);length=rng.randrange(2,12)
  color=palette[1+(i%3)]
  d.line((px,py,px+rng.randrange(-2,3),py+length),fill=color,width=1)
 a.filter(ImageFilter.GaussianBlur(.5)).save(T/name,quality=92)
fur('cat_tabby_fur.jpg',[(147,110,76),(79,52,31),(191,146,105),(128,92,60)])
fur('dog_tugou_fur.jpg',[(169,125,72),(111,70,37),(207,166,108),(153,106,59)])
im=Image.new('RGB',(N,N),(209,196,172));d=ImageDraw.Draw(im)
for yy in range(34,N,82):
 for xx in range(34,N,82):
  cx=xx+(yy//82%2)*20;cy=yy
  for a in range(6):
   t=a*math.tau/6;lx=cx+math.cos(t)*11;ly=cy+math.sin(t)*11
   d.ellipse((lx-7,ly-10,lx+7,ly+10),fill=(143,78,71))
  d.ellipse((cx-5,cy-5,cx+5,cy+5),fill=(197,157,89))
  d.line((cx+15,cy+6,cx+29,cy+20),fill=(89,111,78),width=2)
im.filter(ImageFilter.GaussianBlur(.45)).save(T/'floral_quilt_fabric.jpg',quality=93)
# Original decorative landscape, using soft layered mountain silhouettes and ink strokes.
w,h=512,680;im=Image.new('RGB',(w,h),(231,221,195));d=ImageDraw.Draw(im)
for i,(base,c) in enumerate([(335,(193,190,168)),(410,(156,170,158)),(490,(115,141,128)),(594,(73,104,89))]):
 pts=[];forbid=0
 for xx in range(0,w+1,8):
  yy=base-55*math.sin(xx*.019+i*1.68)-29*math.sin(xx*.037+i)-11*math.sin(xx*.089)
  pts.append((xx,int(yy)))
 d.polygon(pts+[(w,h),(0,h)],fill=c)
for _ in range(200):
 xx=rng.randrange(w);yy=rng.randrange(550,665);t=rng.randrange(3,15)
 d.line((xx,yy,xx+1,yy-t),fill=(65,86,76),width=1)
d.ellipse((359,96,403,140),fill=(182,112,75))
im.filter(ImageFilter.GaussianBlur(.8)).save(T/'chinese_landscape_scroll.jpg',quality=94)
# An independently drawn transparent branch mask for dormant older generation code.
im=Image.new('RGBA',(N,N));d=ImageDraw.Draw(im)
d.line((255,500,262,20),fill=(83,66,39,255),width=12)
for i in range(42):
 t=i/42;cy=476-t*437;sign=-1 if i%2 else 1
 ex=259+sign*rng.randint(50,160)*(1-.4*t);ey=cy-rng.randint(24,53)
 d.line((260,cy,ex,ey),fill=(88,82,46,255),width=4)
 vx=sign*rng.randint(12,23);vy=-rng.randint(16,31)
 d.polygon([(ex,ey),(ex+vx,ey+vy//3),(ex+2*vx,ey+vy),(ex+vx,ey+vy*2),(ex,ey+vy)],fill=(rng.randint(57,96),rng.randint(107,156),rng.randint(36,65),255))
im.save(T/'leaf_branch_alpha.png');shutil.copy2(T/'leaf_branch_alpha.png',P/'leaf_branch_alpha.png')
print('Generated 13 base sets and 5 independent decorative replacements')

