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
    for _ in range(50):
        try:
            with urllib.request.urlopen('http://127.0.0.1:'+str(debug_port)+'/json',timeout=.5) as f:
                t=json.load(f)[0]; break
        except Exception: await asyncio.sleep(.1)
    else: raise RuntimeError('CDP unavailable')
    async with websockets.connect(t['webSocketDebuggerUrl'],max_size=32*1024*1024,open_timeout=10) as ws:
        c=CDP(ws)
        await c.call('Runtime.enable')
        await c.call('Page.enable')
        await c.call('Log.enable')
        await c.call('Emulation.setDeviceMetricsOverride',{'width':1280,'height':800,'deviceScaleFactor':1,'mobile':False})
        await c.call('Page.navigate', {'url':'http://127.0.0.1:'+str(http_port)+'/'})
        for i in range(100):
            x=await c.eval('!!window.__simDebug')
            if x: break
            await asyncio.sleep(.25)
        else: raise RuntimeError('game bootstrap failed')
        await c.click('#hud-start')
        await c.frame(3)
        await c.screenshot(sys.argv[1]+'-courtyard')
        # Camera positioning uses the project's existing debug hook, not game-state mutation.
        await c.pose(-9.1,-3.2,3.141592653589793/2,-.32)
        await c.screenshot(sys.argv[1]+'-pigpen')
        report={}
        if '--play' in sys.argv:
            await c.pose(2.8,1.3,0,-.40);await c.frame(6)
            dog_state=await c.save()
            # Frame dog from saved simulation state. Pet interaction is real input with normal cooldown.
            dog=next(a for a in dog_state['animals'] if a['species']=='dog')
            await c.press('Digit1','1',49)
            await c.pose(dog['position']['x'],dog['position']['z']+1.8,0,-.47);await c.frame(6)
            report['dogHint']=await c.hint()
            if '大黄' in report['dogHint']:
                await c.press('KeyE','e',69);await asyncio.sleep(.18);await c.frame(2)
                report['dogToast']=await c.eval('document.querySelector("#hud-toast").innerText')
                await c.screenshot(sys.argv[1]+'-dog')
                s3=await c.save();report['dogAffectionAcquired']=next(a for a in s3['animals'] if a['id']==dog['id'])['affection']-dog['affection']
                assert report['dogAffectionAcquired']==8,report
            else:
                await c.screenshot(sys.argv[1]+'-dog')
                raise RuntimeError(report)
            # Keyboard-selected tool; real view raycast and E, not injected chore execution.
            await c.press('Digit2','2',50)
            await c.pose(-5.8,-3.9,0,-.39)
            report['binHint']=await c.hint()
            await c.press('KeyE','e',69);await asyncio.sleep(.62);await c.frame(2)
            report['binToast']=await c.eval('document.querySelector("#hud-toast").innerText')
            await c.screenshot(sys.argv[1]+'-scoop')
            s0=await c.save();report['scooped']=s0['tool']['feedCharges'];assert report['scooped']==3,report
            # Real keyboard movement through the existing west entrance.
            await c.pose(-7.5,0,3.141592653589793/2,0)
            await c.key('KeyW','w','keyDown',87);await asyncio.sleep(.8);await c.frame(3);await c.key('KeyW','w','keyUp',87)
            s1=await c.save();report['gateX']=s1['player']['position']['x'];assert report['gateX'] < -8.8,report
            await c.pose(-9.25,-2.97,3.141592653589793/2,-.53)
            report['troughHint']=await c.hint()
            await c.press('KeyE','e',69);await asyncio.sleep(.68);await c.frame(2)
            report['troughToast']=await c.eval('document.querySelector("#hud-toast").innerText')
            await c.screenshot(sys.argv[1]+'-feed')
            await asyncio.sleep(.8);await c.screenshot(sys.argv[1]+'-feeding')
            s2=await c.save();report['fed']=s2['tool']['feedCharges'];report['troughRemaining']=s2['troughFeed'];report['chores']=s2['inventory']['totalChoresDone']
            assert report['fed']==2 and report['chores']>=1,report
            await c.call('Page.reload')
            for i in range(100):
                if await c.eval('!!window.__simDebug'):break
                await asyncio.sleep(.25)
            await c.click('#hud-start');await c.frame(2)
            saved=await c.save();report['reloadCharges']=saved['tool']['feedCharges'];report['reloadChores']=saved['inventory']['totalChoresDone']
            assert report['reloadCharges']==2 and report['reloadChores']>=1,report
        report['renderer']=await c.eval('(()=>{const g=document.querySelector("canvas").getContext("webgl2");const i=g.getExtension("WEBGL_debug_renderer_info");return i?g.getParameter(i.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER)})()')
        report['frameMs']=await c.eval('new Promise(resolve=>{let prev=0,a=[];function step(now){if(prev)a.push(now-prev);prev=now;if(a.length>=10)resolve(a);else requestAnimationFrame(step)}requestAnimationFrame(step)})')
        report['errors']=c.errors
        (out/(sys.argv[1]+'-report.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
        print(json.dumps(report,ensure_ascii=True))
try: asyncio.run(main())
finally:
    p.terminate()
    try: p.wait(timeout=5)
    except subprocess.TimeoutExpired: p.kill()
    httpd.shutdown()
