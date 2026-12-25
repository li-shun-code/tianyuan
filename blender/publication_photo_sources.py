from pathlib import Path
import urllib.request,urllib.error,json,hashlib,time,concurrent.futures
from PIL import Image
from io import BytesIO
OUT=Path('public/textures/photographic')
entries={'stone_source':'stone_wall','roof_source':'grey_roof_01','marble_source':'white_marble','tile_source':'marble_tiles'}
def get(url):
 for i in range(5):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; Pastoral asset editor)'}),timeout=35) as r:return r.read()
  except Exception as e:
   print('retry',url.split('/')[-1],i+1,type(e).__name__,flush=True)
   if i==4:raise
   time.sleep(1+i)
def load(pair):
 label,remote=pair
 catalog=json.loads(get('https://api.polyhaven.com/files/'+remote))
 data=next(v for k,v in catalog.items() if k.lower() in {'diff','diffuse','base color','basecolor'})
 ref=data['1k']['jpg']
 raw=get(ref['url'])
 assert len(raw)==ref['size']
 Image.open(BytesIO(raw)).verify()
 f=OUT/(label+'_diff.jpg');f.write_bytes(raw)
 print(label, len(raw),flush=True)
 return label,{'source':'https://polyhaven.com/a/'+remote,'license':'CC0 1.0','maps':{'diff':{'file':f.name,'url':ref['url'],'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}}}
if __name__=='__main__':
 p=OUT/'publication-sources.json'
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rec=dict(pool.map(load,entries.items()))
 p.write_text(json.dumps(rec,indent=2)+'\n','utf-8')

