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
async def main():
    for _ in range(80):
        try:
            with urllib.request.urlopen('http://127.0.0.1:'+str(debug_port)+'/json',timeout=.5) as f:t=json.load(f)[0];break
        except Exception:await asyncio.sleep(.1)
    else:raise RuntimeError('CDP unavailable')
    async with websockets.connect(t['webSocketDebuggerUrl'],max_size=32*1024*1024,open_timeout=10) as ws:
        c=CDP(ws)
        for m in ['Runtime.enable','Page.enable','Log.enable']:await c.call(m)
        await c.call('Emulation.setDeviceMetricsOverride',{'width':844,'height':390,'deviceScaleFactor':1,'mobile':True,'screenWidth':844,'screenHeight':390})
        await c.call('Emulation.setTouchEmulationEnabled',{'enabled':True,'maxTouchPoints':2})
        await c.call('Page.navigate',{'url':'http://127.0.0.1:'+str(http_port)+'/'})
        for _ in range(160):
            if await c.eval('!!window.__simDebug'):break
            await asyncio.sleep(.25)
        else:raise RuntimeError('bootstrap timeout')
        async def touch(t,points):await c.call('Input.dispatchTouchEvent',{'type':t,'touchPoints':points})
        async def tap(selector):
            rect=await c.eval(f'(()=>{{const r=document.querySelector({json.dumps(selector)}).getBoundingClientRect();return {{x:r.x+r.width/2,y:r.y+r.height/2,id:1}}}})()')
            await touch('touchStart',[rect]);await touch('touchEnd',[]);await c.frame(3)
        async def save():
            await tap('#hud-bag-toggle')
            assert await c.eval('document.querySelector("#hud-save").getBoundingClientRect().bottom <= window.innerHeight')
            await c.screenshot('touch-bag')
            await tap('#hud-save')
            s=await c.eval('JSON.parse(localStorage.getItem("nongcun_rural_sim_save_v1")).state')
            await tap('#hud-bag-close');return s
        await tap('#hud-start')
        assert await c.eval('matchMedia("(pointer: coarse)").matches')
        await c.screenshot('touch-start')
        before=await save();p0=before['player']['position']
        r=await c.eval('(()=>{const r=document.querySelector("#farm-joystick").getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2,id:2}})()')
        await touch('touchStart',[r])
        await touch('touchMove',[dict(r,x=r['x']+42)])
        await asyncio.sleep(.65);await c.frame(2);await touch('touchEnd',[])
        after=await save();p1=after['player']['position'];assert p1['x']-p0['x']>.55,(p0,p1)
        y0=after['player']['yaw']
        await c.eval("window.events=[];for(const k of ['pointerdown','pointermove','pointerup','pointercancel'])document.addEventListener(k,e=>events.push([k,e.pointerId,e.pointerType,e.target.tagName,e.clientX,e.clientY]),true);")
        print('targets',await c.eval("[document.elementFromPoint(600,180)?.tagName,document.elementFromPoint(670,180)?.tagName]"),flush=True)
        await touch('touchStart',[{'x':600,'y':180,'id':3}]);await asyncio.sleep(.1);await touch('touchMove',[{'x':670,'y':180 ,'id':3}]);await asyncio.sleep(.15);await touch('touchEnd',[]);await asyncio.sleep(.1)
        afterlook=await save();print('look',y0,afterlook['player']['yaw'],await c.eval('events'),flush=True);assert abs(afterlook['player']['yaw']-y0)>.15
        await tap('#hud-hotbar .slot:nth-child(2)')
        await c.pose(-5.8,-3.9,0,-.39);await c.frame(2)
        await tap('#farm-interact');await asyncio.sleep(.65)
        final=await save();assert final['tool']['feedCharges']==3
        await c.screenshot('touch-feed')
        report={'coarseTouch':True,'joystickDisplacement':p1['x']-p0['x'],'lookYawChange':afterlook['player']['yaw']-y0,'feedCharges':final['tool']['feedCharges'],'errors':c.errors}
        print(json.dumps(report));(out/'touch-report.json').write_text(json.dumps(report,indent=2),'utf-8')
try:asyncio.run(main())
finally:
    p.terminate()
    try:p.wait(timeout=5)
    except subprocess.TimeoutExpired:p.kill()
    httpd.shutdown()

