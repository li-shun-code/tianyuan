/** Local non-musical foley. The mix starts only from a user gesture. */
export class ChoreAudio {
  private context?: AudioContext;
  private enabled = false;
  private ambience?: { source: AudioBufferSourceNode; gain: GainNode; filter: BiquadFilterNode };
  private stride = 0;
  private rainMix = 0;

  unlock(): void {
    try {
      this.context ??= new AudioContext();
      if (this.context.state === 'suspended') void this.context.resume().catch(() => undefined);
    } catch { /* Silent fallback if Web Audio is unavailable. */ }
  }

  toggle(): boolean {
    this.unlock();
    this.enabled = !this.enabled;
    return this.enabled;
  }

  private foley(duration: number, frequency: number, gainValue: number, q = .65): void {
    const ctx = this.context;
    if (!ctx || ctx.state !== 'running') return;
    const buf = ctx.createBuffer(1, Math.floor(duration * ctx.sampleRate), ctx.sampleRate);
    const data = buf.getChannelData(0);
    let low = 0;
    for (let i = 0; i < data.length; i++) {
      const t = i / data.length;
      const noise = Math.random() * 2 - 1;
      low = low*.79 + noise*.21;
      data[i] = (noise*.6+low*.4) * Math.pow(Math.sin(Math.PI * t), .55) * Math.exp(-t*3.1);
    }
    const src = ctx.createBufferSource(); src.buffer = buf;
    const filter = ctx.createBiquadFilter();filter.type = 'bandpass';filter.frequency.value = frequency;filter.Q.value = q;
    const gain = ctx.createGain();gain.gain.value = gainValue;
    src.connect(filter);filter.connect(gain);gain.connect(ctx.destination);
    src.start();
    src.onended=()=>{src.disconnect();filter.disconnect();gain.disconnect();};
  }

  grain(): void { this.foley(.32, 1700, .16); }
  water(): void { this.foley(.48, 1100, .23, .5);this.foley(.35,3300,.09,.72); }
  dirt(): void { this.foley(.28, 480, .19, .48); }
  pickup(): void { this.foley(.15, 890, .095, .72); }

  update(distance: number, rain: boolean, surface: 'paving'|'soil', dt: number): void {
    const ctx=this.context;
    if (!ctx || ctx.state!=='running')return;
    if(!this.ambience){
      const buffer=ctx.createBuffer(1,ctx.sampleRate*3,ctx.sampleRate);
      let lp=0;const ch=buffer.getChannelData(0);
      for(let i=0;i<ch.length;i++){lp=.82*lp+.18*(Math.random()*2-1);ch[i]=lp*.5+(Math.random()*2-1)*.15;}
      // Crossfade the endpoints before looping so there is no periodic click.
      for(let i=0;i<800;i++){const a=i/800;ch[i]=ch[ch.length-800+i]*(1-a)+ch[i]*a;}
      const source=ctx.createBufferSource();source.buffer=buffer;source.loop=true;
      const filter=ctx.createBiquadFilter();filter.type='lowpass';filter.frequency.value=430;
      const gain=ctx.createGain();gain.gain.value=0;source.connect(filter);filter.connect(gain);gain.connect(ctx.destination);
      source.start();this.ambience={source,gain,filter};
    }
    this.rainMix+=(Number(rain)-this.rainMix)*Math.min(1,dt*1.2);
    this.ambience.filter.frequency.setTargetAtTime(430+this.rainMix*2300,ctx.currentTime,.6);
    this.ambience.gain.gain.setTargetAtTime(this.enabled&&dt>0?.035+this.rainMix*.10:0,ctx.currentTime,.35);
    if(!this.enabled){this.stride=0;return;}
    if(dt<=0)return;
    this.stride+=distance;
    if(this.stride>=.71){
      this.stride%=.71;this.foley(surface==='paving'?.115:.19,surface==='paving'?750:410,.115,.46);
    }
  }
}

