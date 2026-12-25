import os
"""Isolated runtime QA: real Chromium WebGL rendering, no user's browser profile."""
import asyncio, base64, functools, http.server, json, pathlib, socket, subprocess, sys, threading, urllib.request, time, uuid
import websockets
root=pathlib.Path(__file__).resolve().parent
out=root/'qa'; out.mkdir(exist_ok=True)
chrome=os.environ.get('TIANYUAN_HEADLESS_CHROME', str(pathlib.Path.home()/'AppData/Local/ms-playwright/chromium_headless_shell-1234/chrome-headless-shell-win64/chrome-headless-shell.exe'))
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
def port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0)); return s.getsockname()[1]
http_port=port(); debug_port=port()
httpd=http.server.ThreadingHTTPServer(('127.0.0.1',http_port),functools.partial(Handler,directory=str(root/'dist')))
threading.Thread(target=httpd.serve_forever,daemon=True).start()
p=subprocess.Popen([chrome,'--headless','--no-first-run','--disable-background-networking','--disable-extensions','--disable-gpu-sandbox','--enable-unsafe-swiftshader','--use-gl=angle','--use-angle='+('d3d11' if '--gpu' in sys.argv else 'swiftshader'),'--window-size=1280,800','--remote-debugging-port='+str(debug_port),'--user-data-dir='+str(out/('profile-'+uuid.uuid4().hex[:8])),'about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
class CDP:
    def __init__(self,ws): self.ws=ws;self.seq=0;self.errors=[]
    async def call(self,method,params={}):
        self.seq+=1
        ident=self.seq
        await self.ws.send(json.dumps({'id':ident,'method':method,'params':params}))
        while True:
            r=json.loads(await self.ws.recv())
            if r.get('method')=='Runtime.exceptionThrown': self.errors.append(r['params']['exceptionDetails'])
            if r.get('method')=='Log.entryAdded' and r['params']['entry'].get('level')=='error':self.errors.append(r['params']['entry'])
            if r.get('id')==ident:
                if 'error' in r: raise RuntimeError(r)
                return r.get('result',{})
    async def eval(self,expr):
        r=await self.call('Runtime.evaluate',{'expression':expr,'returnByValue':True,'awaitPromise':True})
        if 'exceptionDetails' in r: raise RuntimeError(r)
        return r['result'].get('value')
    async def screenshot(self,name):
        r=await self.call('Page.captureScreenshot',{'format':'png','fromSurface':True})
        (out/(name+'.png')).write_bytes(base64.b64decode(r['data']))
    async def frame(self, n=2):
        await self.eval(f"new Promise(resolve=>{{let i=0;function step(){{if(++i>={n})resolve(true);else requestAnimationFrame(step)}}requestAnimationFrame(step)}})")
    async def click(self,selector):
        rect=await self.eval(f"(()=>{{const r=document.querySelector({json.dumps(selector)}).getBoundingClientRect();return {{x:r.x+r.width/2,y:r.y+r.height/2}}}})()")
        for t in ['mousePressed','mouseReleased']:
            await self.call('Input.dispatchMouseEvent',{'type':t,'button':'left','clickCount':1,**rect})
    async def press(self,code,key,which):
        await self.key(code,key,'keyDown',which);await self.key(code,key,'keyUp',which)
    async def pose(self,x,z,yaw,pitch):
        await self.eval(f'__simDebug.setPose({x},{z},{yaw},{pitch})');await self.frame()
    async def hint(self):
        return await self.eval('document.querySelector("#hud-hint").innerText')
    async def save(self):
        await self.eval('if(document.pointerLockElement) document.exitPointerLock()')
        if await self.eval('document.querySelector("#hud-bag-drawer").classList.contains("hidden")'):
            await self.press('Tab','Tab',9)
        await self.click('#hud-save')
        state=await self.eval('JSON.parse(localStorage.getItem("nongcun_rural_sim_save_v1")).state')
        await self.click('#hud-bag-close')
        return state
    async def key(self,code,key,kind,which):
        await self.call('Input.dispatchKeyEvent',{'type':kind,'code':code,'key':key,'windowsVirtualKeyCode':which,'nativeVirtualKeyCode':which})
async def record_frames(ws_url,stop):
    frames=out/'phase2_frames'; frames.mkdir(exist_ok=True)
    times=[]
    async with websockets.connect(ws_url,max_size=16*1024*1024) as ws:
        await ws.send(json.dumps({'id':1,'method':'Page.startScreencast','params':{'format':'jpeg','quality':82,'maxWidth':1280,'maxHeight':800,'everyNthFrame':2}}))
        serial=2
        while not stop.is_set():
            try: ev=json.loads(await asyncio.wait_for(ws.recv(),timeout=1))
            except asyncio.TimeoutError: continue
            if ev.get('method')!='Page.screencastFrame': continue
            v=ev['params']; f=frames/('%05d.jpg'%len(times))
            f.write_bytes(base64.b64decode(v['data']))
            times.append((f,v.get('metadata',{}).get('timestamp',time.time())))
            await ws.send(json.dumps({'id':serial,'method':'Page.screencastFrameAck','params':{'sessionId':v['sessionId']}})); serial+=1
        await ws.send(json.dumps({'id':serial,'method':'Page.stopScreencast'}))
    if len(times)<20:raise RuntimeError('Too few actual screencast frames')
    lst=[]
    for i,(f,ts) in enumerate(times):
        dur=max(.015,times[i+1][1]-ts) if i+1<len(times) else .04
        lst+=["file '"+f.as_posix()+"'",'duration %.5f'%dur]
    lst+=["file '"+times[-1][0].as_posix()+"'"]
    concat=out/'phase2_concat.txt';concat.write_text('\n'.join(lst)+'\n','utf-8')
    dest=out/'tianyuan-phase2-gameplay.mp4'
    subprocess.run(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(concat),'-vf','fps=24,format=yuv420p','-c:v','libx264','-preset','fast','-crf','22','-movflags','+faststart',str(dest)],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    print(json.dumps({'captured_frames':len(times),'wall_seconds':times[-1][1]-times[0][1],'video':str(dest)},ensure_ascii=True),flush=True)

async def main():
    import math
    for _ in range(80):
        try:
            with urllib.request.urlopen('http://127.0.0.1:'+str(debug_port)+'/json',timeout=.5) as f:t=json.load(f)[0];break
        except Exception:await asyncio.sleep(.1)
    else:raise RuntimeError('CDP unavailable')
    report={"steps":[]}
    async with websockets.connect(t['webSocketDebuggerUrl'],max_size=32*1024*1024,open_timeout=10) as ws:
        c=CDP(ws)
        async def step(name,tool,target,expect,view=None):
            await c.press('Digit'+str(tool),str(tool),48+tool)
            tx,tz,ty=target
            candidates=[view] if view else [(tx,tz+1.65),(tx+1.7,tz),(tx,tz-1.7),(tx-1.65,tz)]
            for view in candidates:
                x,z=view
                yaw=math.atan2(x-tx,z-tz);pitch=math.atan2(ty-1.62,math.hypot(x-tx,z-tz))
                await c.pose(x,z,yaw,pitch);await c.frame(3)
                hint=await c.hint()
                if expect in hint:
                    await c.press('KeyE','e',69);await asyncio.sleep(1.50);await c.frame(3)
                    toast=await c.eval('document.querySelector("#hud-toast").innerText')
                    report['steps'].append({"name":name,"hint":hint,"toast":toast})
                    await c.screenshot('farm-'+name)
                    return await c.save()
            await c.screenshot('farm-failed-'+name)
            raise RuntimeError(f'{name} missing hint {expect}: {hint}')
        async def animal_view(species,tool=None,expect=None):
            state=await c.save()
            a=next(a for a in state['animals'] if a['species']==species)
            tx,tz=a['position']['x'],a['position']['z']
            h={'cow':.9,'cat':.24,'chicken':.30,'duck':.22,'goose':.44}[species]
            if tool:return await step(species,tool,(tx,tz,h),expect)
            await c.pose(tx,tz+2.1,0,math.atan2(h-1.62,2.1));await c.frame(8);await asyncio.sleep(1.0)
            await c.screenshot('farm-'+species)
        stop=asyncio.Event();rec=None
        try:
            for m in ['Runtime.enable','Page.enable','Log.enable']:await c.call(m)
            await c.call('Emulation.setDeviceMetricsOverride',{'width':1280,'height':800,'deviceScaleFactor':1,'mobile':False})
            await c.call('Page.navigate', {'url':'http://127.0.0.1:'+str(http_port)+'/'})
            for i in range(150):
                if await c.eval('!!window.__simDebug'):break
                await asyncio.sleep(.25)
            else:raise RuntimeError('game bootstrap failed')
            await c.click('#hud-start');await c.frame(3)
            rec=asyncio.create_task(record_frames(t['webSocketDebuggerUrl'],stop));await asyncio.sleep(2.5)
            await c.screenshot('farm-start')
            await animal_view('cow',4,'牛奶')
            s=await c.save();assert s['inventory']['freshMilk']>=1
            await animal_view('cat',1,'抚摸')
            for species in ['chicken','duck','goose']:await animal_view(species)
            await step('scoop',2,(-5.8,-5.8,.85),'饲料',(-5.8,-3.95))
            s=await step('chicken-feeding',2,(11.6,-2.5,.20),'鸡槽',(11.6,-.75));assert s['tool']['feedCharges']==2
            s=await step('duck-feeding',2,(12.2,4.6,.10),'喂');assert s['tool']['feedCharges']==1
            # Take a real pile, then dump it in the compost pit.
            s=await c.save();pile=s['manurePiles'][0]
            s=await step('shovel',3,(pile['position']['x'],pile['position']['z'],.06),'猪圈污物');assert s['tool']['shovelLoaded']
            s=await step('compost',3,(-19.6,-.2,.45),'堆肥',(-21.2,-.2));assert s['inventory']['compost']>=1
            s=await step('till',5,(-8.5,13.0,.10),'翻')
            assert s['soilPlots'][0]['state']=='tilled'
            s=await step('plant',1,(-8.5,13.0,.10),'播种')
            assert s['soilPlots'][0]['crop']['growthDays']==0
            s=await step('fertilize',1,(-8.5,13.0,.18),'农家肥')
            assert s['soilPlots'][0]['crop']['fertilized']
            s=await step('draw-water',4,(5,-3.2,.56),'水');assert s['tool']['waterCharges']==3
            s=await step('water',4,(-8.5,13.0,.12),'浇水');assert s['soilPlots'][0]['state']=='watered'
            s=await step('sleep-day2',1,(0,-8.3,1.12),'休息',(0,-6.2));assert s['day']==2 and s['soilPlots'][0]['crop']['growthDays']==1
            if s['soilPlots'][0]['state']!='watered':
                s=await step('water-day2',4,(-8.5,13.0,.18),'浇水')
            s=await step('sleep-day3',1,(0,-8.3,1.12),'休息',(0,-6.2));assert s['day']==3 and s['soilPlots'][0]['crop']['growthDays']==2
            await c.pose(-8.5,14.4,0,-.75);await c.screenshot('farm-grown')
            s=await step('harvest',1,(-8.5,13.0,.22),'收获白菜');assert s['inventory']['vegetables']==5
            # Egg collection is tested using a legitimately spawned egg in the live save.
            s=await c.save()
            if s['duckEggs']:
                egg=s['duckEggs'][0];before=sum(s['inventory'][k] for k in ['chickenEggs','duckEggs','gooseEggs'])
                s=await step('collect-egg',1,(egg['position']['x'],egg['position']['z'],.05),'拾取')
                assert sum(s['inventory'][k] for k in ['chickenEggs','duckEggs','gooseEggs'])==before+1
            else:report['eggNote']='No natural egg available during this run'
            before=s['inventory']['coins']
            s=await step('sell',1,(3,6.6,.30),'出售',(3,5.0))
            assert s['inventory']['coins']>before and s['inventory']['vegetables']==0
            await c.press('Tab','Tab',9);await c.click('#hud-buy-seeds');await c.frame()
            await c.screenshot('farm-economy')
            await c.click('#hud-save');s=await c.eval('JSON.parse(localStorage.getItem("nongcun_rural_sim_save_v1")).state')
            report['finalInventory']=s['inventory'];report['day']=s['day']
            await c.call('Page.reload')
            for i in range(150):
                if await c.eval('!!window.__simDebug'):break
                await asyncio.sleep(.25)
            await c.click('#hud-start');await c.frame(3)
            restored=await c.save()
            assert restored['inventory']==s['inventory'] and restored['day']==3
            report['reload']=True
        finally:
            if rec is not None:
                stop.set();await rec
            report['renderer']=await c.eval('(()=>{const g=document.querySelector("canvas").getContext("webgl2");const i=g.getExtension("WEBGL_debug_renderer_info");return i?g.getParameter(i.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER)})()')
            report['frameMs']=await c.eval('new Promise(resolve=>{let prev=0,a=[];function step(now){if(prev)a.push(now-prev);prev=now;if(a.length>=30)resolve(a);else requestAnimationFrame(step)}requestAnimationFrame(step)})')
            report['errors']=c.errors
            (out/'farm-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
            print(json.dumps(report,ensure_ascii=True))
try: asyncio.run(main())
finally:
    p.terminate()
    try:p.wait(timeout=5)
    except subprocess.TimeoutExpired:p.kill()
    httpd.shutdown()

