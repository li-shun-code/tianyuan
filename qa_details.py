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
    frames=out/'phase3_frames'; frames.mkdir(exist_ok=True)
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
    concat=out/'phase3_concat.txt';concat.write_text('\n'.join(lst)+'\n','utf-8')
    dest=out/'tianyuan-phase3-gameplay.mp4'
    subprocess.run(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(concat),'-vf','fps=24,format=yuv420p','-c:v','libx264','-preset','fast','-crf','22','-movflags','+faststart',str(dest)],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    print(json.dumps({'captured_frames':len(times),'wall_seconds':times[-1][1]-times[0][1],'video':str(dest)},ensure_ascii=True),flush=True)

async def main():
    import math
    for _ in range(100):
        try:
            with urllib.request.urlopen('http://127.0.0.1:'+str(debug_port)+'/json',timeout=.5) as f:t=json.load(f)[0];break
        except Exception:await asyncio.sleep(.1)
    else:raise RuntimeError('CDP unavailable')
    report={"steps":[]}
    async with websockets.connect(t['webSocketDebuggerUrl'],max_size=32*1024*1024,open_timeout=10) as ws:
        c=CDP(ws); stop=asyncio.Event();rec=None
        async def select(tool):
            await c.press('Digit'+str(tool),str(tool),48+tool);await c.frame(2)
        async def aim(tx,tz,ty=0.2,views=None,expect=None):
            candidates=views or [(tx,tz+1.65),(tx+1.7,tz),(tx,tz-1.7),(tx-1.65,tz)]
            for x,z in candidates:
                await c.pose(x,z,math.atan2(x-tx,z-tz),math.atan2(ty-1.62,math.hypot(x-tx,z-tz)))
                await c.frame(8)
                hint=await c.hint()
                if not expect or expect in hint:return hint
            raise RuntimeError(f'No target {expect}: {hint}')
        async def step(name,tool,target,expect,views=None,wait=1.3):
            await select(tool);hint=await aim(*target,views,expect)
            await c.screenshot('details-before-'+name)
            await c.press('KeyE','e',69);await asyncio.sleep(.22);await c.screenshot('details-action-'+name)
            await asyncio.sleep(wait)
            toast=await c.eval("document.querySelector('#hud-toast').textContent")
            report['steps'].append({'name':name,'hint':hint,'toast':toast})
            await c.screenshot('details-after-'+name)
            return await c.save()
        async def current_save():
            await c.click('#hud-save')
            return await c.eval('JSON.parse(localStorage.getItem("nongcun_rural_sim_save_v1")).state')
        try:
            for m in ['Runtime.enable','Page.enable','Log.enable']:await c.call(m)
            await c.call('Emulation.setDeviceMetricsOverride',{'width':1280,'height':800,'deviceScaleFactor':1,'mobile':False})
            await c.call('Page.navigate',{'url':'http://127.0.0.1:'+str(http_port)+'/'})
            for _ in range(180):
                if await c.eval('!!window.__simDebug'):break
                await asyncio.sleep(.25)
            else:raise RuntimeError('bootstrap failed')
            # Initial title screen stays paused.
            clock=await c.eval("document.querySelector('#hud-clock').textContent")
            await asyncio.sleep(1.15)
            assert clock==await c.eval("document.querySelector('#hud-clock').textContent")
            await c.click('#hud-start');await c.frame(5)
            if '--record' in sys.argv:
                rec=asyncio.create_task(record_frames(t['webSocketDebuggerUrl'],stop))
            await asyncio.sleep(1.25);await c.screenshot('details-courtyard')
            # A real bag-open, key-hold and E click cannot move or progress the game.
            await c.eval('if(document.pointerLockElement)document.exitPointerLock()')
            await c.press('Tab','Tab',9);await c.frame()
            a=await current_save()
            await c.key('KeyW','w','keyDown',87);await c.press('KeyE','e',69);await asyncio.sleep(1.1);await c.key('KeyW','w','keyUp',87)
            b=await current_save()
            assert a==b, (a['timeMinutes'],b['timeMinutes'],a['player'],b['player'])
            await c.click('#hud-sound');assert await c.eval("document.querySelector('#hud-sound').getAttribute('aria-pressed')")=='true'
            await c.screenshot('details-bag-paused');await c.click('#hud-bag-close')
            report['pause']=True;report['ambientToggle']=True
            # Move the camera in the real game, no inventory or simulation injection.
            await c.key('KeyW','w','keyDown',87);await asyncio.sleep(.45);await c.key('KeyW','w','keyUp',87);await c.frame(3)
            moved=await c.save();assert moved['player']['position']!=a['player']['position']
            report['movement']=moved['player']['position']
            # Scoop grain and show full hollow tool; physically modeled pig and cow signs.
            s=await step('scoop',2,(-5.8,-5.8,.85),'饲料',[(-5.8,-3.95)])
            assert s['tool']['feedCharges']==3
            await c.pose(-10.12,.35,0,-.30);await asyncio.sleep(1.1);await c.screenshot('details-sign-pig')
            s=await step('pig-feeding',2,(-11.6,-3.2,.23),'猪槽',[(-10.1,-3.2),(-11.6,-1.7),(-11.6,-4.8),(-13.0,-3.2)])
            assert s['tool']['feedCharges']==2
            # Real view of the new hoe head, earth action and state.
            s=await step('hoe',5,(-8.5,13.0,.10),'翻')
            assert s['soilPlots'][0]['state']=='tilled'
            s=await step('plant',1,(-8.5,13.0,.10),'播种')
            assert s['soilPlots'][0]['crop'] is not None
            s=await step('water-draw',4,(5,-3.2,.56),'水')
            assert s['tool']['waterCharges']==3
            # Physical hollow water bucket: fill decreases after watering; deliberate emptying releases bucket.
            s=await step('water-pour',4,(-8.5,13.0,.12),'浇水')
            assert s['tool']['waterCharges']==2 and s['soilPlots'][0]['state']=='watered'
            await c.press('Tab','Tab',9);assert not await c.eval("document.querySelector('#hud-empty-bucket').disabled")
            await c.click('#hud-empty-bucket');s=await current_save();assert s['tool']['waterCharges']==0
            await c.click('#hud-bag-close');report['bucketEmpty']=True
            # Test dirt load strip from the actual initial manure. Shovel head is visible on screen.
            s=await c.save()
            for pile in s['manurePiles']:
                tx,tz=pile['position']['x'],pile['position']['z']
                try:s=await step('shovel',3,(tx,tz,.06),'猪圈污物')
                except RuntimeError:continue
                if s['tool']['shovelLoaded']:break
            assert s['tool']['shovelLoaded']
            # Rain control uses real UI. Compare dry and wet imagery at the same camera pose.
            await select(1);await c.pose(0,4.2,0,-.10);await asyncio.sleep(1.0)
            await c.screenshot('details-dry')
            await c.click('#hud-weather');await asyncio.sleep(3.0);await c.screenshot('details-wet')
            s=await c.save();assert s['weather']=='light_rain'
            assert s['soilPlots'][0]['state']=='watered'
            report['rain']=True
            # Real pond view and waterfowl, not a render from Blender.
            await c.pose(12.0,7.4,-1.96,-.17);await asyncio.sleep(1.8);await c.screenshot('details-rain-pond')
            await c.click('#hud-weather');await asyncio.sleep(2.2)
            await c.pose(0,4.2,0,-.05);await asyncio.sleep(1.2);await c.screenshot('details-final')
            # Persist and reload via page entry point, with no writes to actual user save.
            s=await c.save()
            if rec:stop.set();await rec;rec=None
            await c.call('Page.reload')
            for _ in range(180):
                if await c.eval('!!window.__simDebug'):break
                await asyncio.sleep(.25)
            await c.click('#hud-start');await c.frame(3);r=await c.save()
            assert r['inventory']==s['inventory'] and r['tool']==s['tool']
            report['reload']=True
        finally:
            if rec is not None:stop.set();await rec
            report['renderer']=await c.eval('(()=>{const g=document.querySelector("canvas").getContext("webgl2");const i=g.getExtension("WEBGL_debug_renderer_info");return i?g.getParameter(i.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER)})()')
            report['frameMs']=await c.eval('new Promise(resolve=>{let prev=0,a=[];function step(now){if(prev)a.push(now-prev);prev=now;if(a.length>=60)resolve(a);else requestAnimationFrame(step)}requestAnimationFrame(step)})')
            report['errors']=c.errors
            (out/'details-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
            print(json.dumps(report,ensure_ascii=True),flush=True)
try: asyncio.run(main())
finally:
    p.terminate()
    try:p.wait(timeout=5)
    except subprocess.TimeoutExpired:p.kill()
    httpd.shutdown()
