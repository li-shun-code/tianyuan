"""Acquire public CC0 material source files from the official Poly Haven catalog.
Runtime is offline: this is an optional source-building step, not a runtime request."""
from pathlib import Path
import json,urllib.request,concurrent.futures,hashlib,time
from PIL import Image
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'public/textures/photographic'
OUT.mkdir(parents=True,exist_ok=True)
MATERIALS={
 'yard_concrete':'concrete_floor_02',
 'road_concrete':'concrete_floor_01',
 'pen_mud':'brown_mud_02',
 'grass':'leafy_grass',
 'footpath':'grass_path_3',
 'wood':'weathered_brown_planks',
 'plaster':'white_plaster_rough_01',
 'brick':'brick_wall_08',
}
HDRS={'clear_sky':'rustig_koppie_puresky'}
def req(url):
 return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; Pastoral asset editor)'}),timeout=45)
def read_catalog(id):
 for attempt in range(5):
  try:
   with req('https://api.polyhaven.com/files/'+id) as r:return json.load(r)
  except Exception:
   if attempt==4:raise
   time.sleep(.7*(attempt+1))
def select(catalog,aliases,res,exts):
 for k,v in catalog.items():
  if k.lower() in aliases:
   for size in (res,'1k','2k'):
    for ext in exts:
     if size in v and ext in v[size]:return v[size][ext]
 raise ValueError('No requested file '+str(aliases)+' | '+','.join(catalog))
def save_file(item,dest):
 for attempt in range(4):
  try:
   if dest.is_file() and dest.stat().st_size==item['size']:raw=dest.read_bytes()
   else:
    with req(item['url']) as r:raw=r.read()
    if len(raw)!=item['size']:raise ValueError('Size mismatch '+dest.name)
    dest.write_bytes(raw)
   if dest.suffix in ['.jpg','.png']:
    with Image.open(dest) as im:im.verify()
   elif not raw.startswith(b'#?RADIANCE'):raise ValueError('Invalid HDR')
   return {'url':item['url'],'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
  except Exception as ex:
   print('retry',dest.name,attempt+1,type(ex).__name__,flush=True)
   if attempt==3:raise
   time.sleep(.8*(attempt+1))
def material(pair):
 label,id=pair;c=read_catalog(id);out={}
 for key,alias,res,exts in [
  ('diff',{'diff','diffuse','basecolor','base color'},'2k',['jpg']),
  ('normal',{'nor_gl','normal (gl)','normal gl'},'2k',['jpg','png']),
  ('rough',{'rough','roughness'},'1k',['jpg','png'])
 ]:
  ent=select(c,alias,'1k' if (label in ('footpath','brick') and key=='normal') or label=='plaster' else res,exts);suffix=Path(ent['url']).suffix
  out[key]={'file':label+'_'+key+suffix,**save_file(ent,OUT/(label+'_'+key+suffix))}
 print('CC0',id,label,flush=True)
 return label,{'source':'https://polyhaven.com/a/'+id,'license':'CC0 1.0','maps':out}
def hdr(pair):
 label,id=pair;c=read_catalog(id)
 ent=select(c,{'hdri','hdr'},'1k',['hdr'])
 dest=OUT/(label+'.hdr')
 return label,{'source':'https://polyhaven.com/a/'+id,'license':'CC0 1.0','maps':{'hdr':{'file':dest.name,**save_file(ent,dest)}}}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
 records=dict(pool.map(material,MATERIALS.items()))
 records.update(dict(pool.map(hdr,HDRS.items())))
(OUT/'sources.json').write_text(json.dumps(records,indent=2)+'\n','utf-8')
print('Downloaded',len(records),'CC0 source sets',sum(p.stat().st_size for p in OUT.iterdir())//1024**2,'MiB',flush=True)



