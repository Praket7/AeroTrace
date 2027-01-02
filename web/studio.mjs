const nativeModule = document.querySelector('script[src*="native-workstation.mjs"]');
const nativeEntry = Boolean(nativeModule && new URL(nativeModule.src, document.baseURI).searchParams.get('native') === 'enabled');
const demoMode = new URLSearchParams(location.search).get('mode') === 'demo';
let demoMissionAt = null, demoSpeedPlotY = null;
if (demoMode) ({demoMissionAt} = await import('./demo-mission.mjs'));
let previewStarted = false;

async function startPreview() {
  if (previewStarted) return;
  previewStarted = true;
  const [THREE, {OrbitControls}, {buildReferenceCourtyard}] = await Promise.all([
    import('three'), import('three/addons/controls/OrbitControls.js'), import('./reference-courtyard.mjs')
  ]);

const icons = {
  play:'<path d="m8 5 11 7-11 7z"/>', pause:'<path d="M8 5v14M16 5v14"/>',
  target:'<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="m15 9 5-5"/>',
  policy:'<rect x="5" y="6" width="14" height="13" rx="3"/><path d="M9 10h.1m6 0h.1M9 15h6M12 3v3"/>',
  file:'<path d="M6 3h9l4 4v14H6zM14 3v5h5M9 12h7m-7 4h7"/>',
  chart:'<path d="M4 20h16M7 16v-5m5 5V5m5 11V8"/>',
  settings:'<circle cx="12" cy="12" r="4"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M19 5l-2 2M7 17l-2 2"/>',
  home:'<path d="m3 11 9-8 9 8M6 10v10h12V10m-9 10v-6h6v6"/>',
  layers:'<path d="m3 9 9-5 9 5-9 5zM3 13l9 5 9-5M3 17l9 5 9-5"/>',
  drone:'<path d="M9 9h6v6H9zM9 9 5 5m10 4 4-4M9 15l-4 4m10-4 4 4"/><circle cx="5" cy="5" r="2"/><circle cx="19" cy="5" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="19" r="2"/>',
  folder:'<path d="M3 7V5h7l2 3h9v11H3z"/>', cube:'<path d="m12 3 9 5-9 5-9-5zM3 8v9l9 5 9-5V8m-9 5v9"/>',
  terrain:'<path d="m2 19 7-11 4 6 3-4 6 9z"/>',sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M19 5l-2 2M7 17l-2 2"/>',
  wind:'<path d="M3 8h13a3 3 0 1 0-3-3M2 12h17a3 3 0 1 1-3 3M4 16h6a3 3 0 1 1-3 3"/>',
  route:'<circle cx="5" cy="18" r="2"/><circle cx="19" cy="6" r="2"/><path d="M7 18h7a4 4 0 0 0 0-8h-4a3 3 0 0 1 0-6h7"/>',
  check:'<rect x="4" y="4" width="16" height="16" rx="2"/><path d="m7 12 3 3 7-7"/>',
  landing:'<circle cx="12" cy="12" r="9"/><path d="M9 7v10m6-10v10m-6-5h6"/>',
  camera:'<path d="M3 8h4l2-3h6l2 3h4v12H3z"/><circle cx="12" cy="14" r="3"/>',
  more:'<path d="M5 12h1m6 0h1m6 0h1"/>',cursor:'<path d="m5 3 14 11-7 1-3 6z"/>',
  hand:'<path d="M8 12V6a2 2 0 0 1 4 0v5-7a2 2 0 0 1 4 0v8-5a2 2 0 0 1 4 0v8c0 5-3 7-8 7-3 0-5-2-7-5l-2-4c-1-3 2-4 4-1l1 1"/>',
  move:'<path d="M12 2v20M2 12h20M9 5l3-3 3 3M9 19l3 3 3-3M5 9l-3 3 3 3m14-6 3 3-3 3"/>',
  expand:'<path d="M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5"/>',
  activity:'<path d="M2 13h4l3-8 4 15 3-9 2 2h4"/>',
  start:'<path d="M5 5v14m13-14-10 7 10 7z"/>',back:'<path d="m15 5-10 7 10 7z"/>',
  forward:'<path d="m9 5 10 7-10 7z"/>',end:'<path d="M19 5v14M6 5l10 7-10 7z"/>'
};
function icon(name){return '<svg viewBox="0 0 24 24" aria-hidden="true">'+(icons[name]||'')+'</svg>';}
document.querySelectorAll('[data-icon]').forEach(e=>e.innerHTML=icon(e.dataset.icon));

const stage=document.getElementById('studio-stage'), canvas=document.getElementById('studio-scene');
const cameraCanvas=document.getElementById('studio-camera'), status=document.getElementById('studio-scene-status');
if (!stage || !canvas || !cameraCanvas || !status) throw new Error('Studio entrypoint requires the simulation page');
let world,renderer,camera,controls,downCamera,downRenderer;
try {
  world=buildReferenceCourtyard();
  renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha:false});
  renderer.setPixelRatio(Math.min(devicePixelRatio||1,2));
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
  renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.15;
  camera=new THREE.PerspectiveCamera(42,1,.08,180);
  camera.up.set(0,0,1);
  controls=new OrbitControls(camera,canvas);
  controls.enableDamping=false;controls.minDistance=1.2;controls.maxDistance=80;
  function reset(){camera.position.set(6.2,-11.5,7.5);controls.target.set(.4,3.3,1.0);controls.update();}
  reset();
  if (demoMode) { controls.enabled = false; camera.position.set(8,-10,7); controls.target.set(0,0,1.3); controls.update(); }
  downRenderer=new THREE.WebGLRenderer({canvas:cameraCanvas,antialias:true});
  downRenderer.setPixelRatio(Math.min(devicePixelRatio||1,1.5));
  downRenderer.shadowMap.enabled=true;downRenderer.shadowMap.type=THREE.PCFSoftShadowMap;
  downRenderer.toneMapping=THREE.ACESFilmicToneMapping;downRenderer.toneMappingExposure=1.15;
  downCamera=new THREE.PerspectiveCamera(80,1,.05,100);downCamera.up.set(0,1,0);
  function size(r,c,el){
    const w=Math.max(1,el.clientWidth),h=Math.max(1,el.clientHeight);
    r.setSize(w,h,false);c.aspect=w/h;c.updateProjectionMatrix();
  }
  function render(){
    if(!renderer)return;
    size(renderer,camera,stage);renderer.render(world.scene,camera);
    size(downRenderer,downCamera,cameraCanvas);
    const v=world.vehicle.position;
    downCamera.position.set(v.x,v.y,v.z+.03);downCamera.lookAt(v.x,v.y,0);
    world.vehicle.visible=false;downRenderer.render(world.scene,downCamera);world.vehicle.visible=true;
  }
  controls.addEventListener('change',render);
  new ResizeObserver(render).observe(stage);
  new ResizeObserver(render).observe(cameraCanvas);
  document.querySelectorAll('[data-camera]').forEach(b=>b.addEventListener('click',()=>{
    const action=b.dataset.camera;
    if(action==='reset'){reset();render();return;}
    if(action==='expand'){if(document.fullscreenElement)document.exitFullscreen();else stage.requestFullscreen?.();return;}
    if(action==='focus'){controls.target.fromArray(selectedPoint);controls.update();render();return;}
    controls.mouseButtons.LEFT=action==='pan'?THREE.MOUSE.PAN:THREE.MOUSE.ROTATE;
    document.querySelectorAll('[data-camera="orbit"],[data-camera="pan"]').forEach(x=>x.classList.toggle('is-active',x===b));
  }));
  const focus={building:[2,4.4,2],ground:[0,0,0],pad:[0,.1,0],drone:[0,.15,2.8]};
  let selectedPoint=focus.pad;
  const lightSelect=document.getElementById('studio-lighting'),windInput=document.getElementById('studio-wind');
  function applyEnvironment(){
    const mode=lightSelect.value;
    world.sun.color.set(mode==='late'?0xffc582:mode==='overcast'?0xdde9ff:0xfff1dc);
    world.sun.intensity=mode==='overcast'?1.1:2.8;
    world.ambient.intensity=mode==='overcast'?2.2:1.7;
    document.getElementById('studio-wind-value').value=Number(windInput.value).toFixed(1);
    window.dispatchEvent(new CustomEvent('aerotrace-environment-change'));render();
  }
  lightSelect.addEventListener('change',applyEnvironment);windInput.addEventListener('input',applyEnvironment);
  document.getElementById('studio-environment-reset').addEventListener('click',()=>{
    lightSelect.value='daylight';windInput.value='2';applyEnvironment();
  });
  document.querySelectorAll('[data-focus]').forEach(b=>b.addEventListener('click',()=>{
    const key=b.dataset.focus, p=focus[key];
    document.querySelectorAll('[data-focus]').forEach(x=>x.classList.toggle('is-selected',x===b));
    if(p){selectedPoint=p;const offset=camera.position.clone().sub(controls.target);controls.target.fromArray(p);camera.position.copy(controls.target).add(offset);controls.update();render();}
  }));
  window.addEventListener('aerotrace-preview-frame',e=>{
    const t=e.detail.time/1000;
    if (demoMode) {
      const mission = demoMissionAt(e.detail.time);
      world.vehicle.position.set(mission.eastM, mission.northM, mission.upM);
      world.vehicle.rotation.z = (mission.headingDeg - 90) * Math.PI / 180;
      downCamera.position.set(mission.eastM,mission.northM,mission.upM+.03);
      downCamera.lookAt(mission.eastM,mission.northM,0);
      document.getElementById('demo-phase').textContent = `${mission.phase} · SYNTHETIC`;
      render(); return;
    }
    const wind=Number(document.getElementById('studio-wind').value)/2;
    world.vehicle.position.set(.12*wind*Math.sin(t*.09),.15+.08*wind*Math.sin(t*.07),2.8+.06*Math.sin(t*.11));
    world.vehicle.rotation.z=.08*Math.sin(t*.04);render();
  });
  status.textContent='Visual study · synthetic preview';
  render();
  // Redraw once all PBR maps have loaded.
  world.ready.then(render);
} catch(error) {
  status.textContent='3D preview unavailable · '+error.message;
}

const scrub=document.getElementById('studio-scrub'),play=document.getElementById('studio-play');
let time=Number(scrub.value),playing=false,last=0,frame=0;
function clock(ms){
  ms=Math.max(0,Math.floor(ms));const h=Math.floor(ms/3600000),m=Math.floor(ms/60000)%60,s=Math.floor(ms/1000)%60;
  return [h,m,s].map(n=>String(n).padStart(2,'0')).join(':')+'.'+String(ms%1000).padStart(3,'0');
}
function drawPlot(){
  const c=document.getElementById('studio-plot'),r=c.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);
  if(!r.width||!r.height)return;
  const w=r.width,h=r.height, duration=Number(scrub.max)||0;
  const pixelWidth=Math.round(w*d),pixelHeight=Math.round(h*d);
  if(c.width!==pixelWidth)c.width=pixelWidth;
  if(c.height!==pixelHeight)c.height=pixelHeight;
  const ctx=c.getContext('2d');if(!ctx)return;ctx.setTransform(d,0,0,d,0,0);ctx.clearRect(0,0,w,h);
  // Both preview modes use the existing modeled trajectory formulas. Their
  // labels distinguish illustrative values from recorded telemetry.
  const wind=Number(document.getElementById('studio-wind').value);
  const ordinarySampleAt=ms=>{const t=ms/1000,windScale=wind/2;return {upM:2.8+.06*Math.sin(t*.11),velocityMps:{upMps:.0066*Math.cos(t*.11)},headingDeg:4.58*Math.sin(t*.04),speedMps:Math.hypot(.0066*Math.cos(t*.11),.0056*windScale*Math.cos(t*.07),.0108*windScale*Math.cos(t*.09))};};
  const sampleAt=demoMode?demoMissionAt:ordinarySampleAt;
  const definitions=[
    {key:'alt',color:'#48d7ee',unit:'m',value:m=>m.upM},
    {key:'vel',color:'#ffad5c',unit:'m/s',value:m=>m.velocityMps.upMps},
    {key:'yaw',color:'#c5a0ff',unit:'°',value:m=>m.headingDeg}
  ];
  // Only measured fixture/recorded data is allowed to add these metrics.
  const source=document.getElementById('studio-timeline-source').dataset.source||'synthetic';
  if(source==='fixture'||source==='recorded')definitions.push(
    {key:'conf',color:'#6ee7a8',unit:'%',value:m=>m.confidence},
    {key:'battery',color:'#ffe16b',unit:'%',value:m=>m.batteryPercent});
  const visible=definitions.filter(track=>document.querySelector('[data-track="'+track.key+'"]').checked);
  document.querySelectorAll('[data-track-label="conf"],[data-track-label="battery"]').forEach(label=>{label.hidden=true;});
  const ticks=document.getElementById('studio-ticks');
  const tickLayoutKey=`${Math.round(w)}:${duration}`;
  if(ticks.dataset.layoutKey!==tickLayoutKey){
    ticks.replaceChildren();
    const tickCount=Math.max(2,Math.min(7,Math.floor(w/76)));
    for(let i=0;i<tickCount;i++){
      const label=document.createElement('span'),ms=duration*i/(tickCount-1);
      label.textContent=duration<=60000?`${(ms/1000).toFixed(ms%1000?1:0)} s`:`${Math.floor(ms/60000)}:${String(Math.floor(ms/1000)%60).padStart(2,'0')}`;
      ticks.append(label);
    }
    ticks.dataset.layoutKey=tickLayoutKey;
  }
  const cacheKey=`${demoMode?'demo':'preview'}:${wind}:${duration}`;
  if(!drawPlot.seriesCache||drawPlot.seriesCache.key!==cacheKey){
    const count=Math.max(2,Math.min(360,Math.ceil(duration/100)+1));
    const series=new Map();
    for(const track of definitions){
      const values=[];
      for(let i=0;i<count;i++){
        const ms=count===1?0:duration*i/(count-1),m=sampleAt(ms),value=track.value(m);
        if(Number.isFinite(value))values.push({time:ms,value});
      }
      let min=values.length?Math.min(...values.map(p=>p.value)):0;
      let max=values.length?Math.max(...values.map(p=>p.value)):1;
      if(min===max){const pad=Math.max(Math.abs(min)*.05,.5);min-=pad;max+=pad;}else{const pad=(max-min)*.08;min-=pad;max+=pad;}
      series.set(track.key,{values,min,max});
    }
    drawPlot.seriesCache={key:cacheKey,series};
  }
  const laneH=visible.length? h/visible.length:h;
  for(let index=0;index<visible.length;index++){
    const track=visible[index],top=index*laneH,bottom=top+laneH;
    const cached=drawPlot.seriesCache.series.get(track.key),values=cached?.values||[];
    if(!values.length)continue;
    const {min,max}=cached;
    const scale=document.querySelector('[data-track-scale="'+track.key+'"]');
    if(scale)scale.textContent=`${min.toFixed(track.key==='yaw'?0:2)}–${max.toFixed(track.key==='yaw'?0:2)} ${track.unit}`;
    ctx.strokeStyle='#293034';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(0,top+.5);ctx.lineTo(w,top+.5);ctx.stroke();
    const py=value=>bottom-5-(value-min)/(max-min)*Math.max(1,laneH-11);
    ctx.strokeStyle=track.color;ctx.lineWidth=1.7;ctx.beginPath();
    values.forEach((point,i)=>{const x=duration?point.time/duration*w:0,y=py(point.value);if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);});ctx.stroke();
    const current=track.value(sampleAt(time)),readout=document.querySelector('[data-track-value="'+track.key+'"]');
    if(readout)readout.textContent=Number.isFinite(current)?(track.key==='yaw'?current.toFixed(0):current.toFixed(2)):'—';
  }
  const x=duration?Math.max(0,Math.min(w,time/duration*w)):0;
  ctx.strokeStyle='#fff';ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,h);ctx.stroke();
}
function update(){
  const t=time/1000,txt=clock(time),wind=Number(document.getElementById('studio-wind').value)/2;
  if (demoMode) {
    const m=demoMissionAt(time), velocity=[m.velocityMps.eastMps,m.velocityMps.northMps,m.velocityMps.upMps];
    scrub.value=String(Math.round(time/100)*100);
    for(const id of ['studio-time','studio-cursor-time'])document.getElementById(id).textContent=(id==='studio-time'?'t = ':'')+clock(time);
    document.getElementById('st-time').textContent=(time/1000).toFixed(1)+' s';
    document.getElementById('st-alt').textContent=m.upM.toFixed(2);
    document.getElementById('st-pos').textContent=[m.eastM,m.northM,m.upM].map(n=>n.toFixed(2)).join(', ');
    document.getElementById('st-speed').textContent=Math.hypot(...velocity).toFixed(2);
    document.getElementById('st-vel').textContent=velocity.map(n=>n.toFixed(2)).join(', ');
    document.getElementById('st-att').textContent='0.00, 0.00, '+m.headingDeg.toFixed(1);
    document.getElementById('st-source').textContent='Synthetic trajectory';
    document.querySelector('.studio-preview-label').textContent=`SYNTHETIC DEMO · ${m.phase.toUpperCase()} · ${playing?'RUNNING':'PAUSED'}`;
    window.dispatchEvent(new CustomEvent('aerotrace-preview-frame',{detail:{time}}));drawPlot();return;
  }
  const velocity=[.0108*wind*Math.cos(t*.09),.0056*wind*Math.cos(t*.07),.0066*Math.cos(t*.11)];
  scrub.value=String(Math.round(time/50)*50);
  for(const id of ['studio-time','studio-cursor-time'])document.getElementById(id).textContent=(id==='studio-time'?'t = ':'')+txt;
  document.getElementById('st-time').textContent=txt;
  document.getElementById('st-alt').textContent=(2.8+.06*Math.sin(t*.11)).toFixed(3);
  document.getElementById('st-pos').textContent=[.12*wind*Math.sin(t*.09),.15+.08*wind*Math.sin(t*.07),2.8+.06*Math.sin(t*.11)].map(n=>n.toFixed(3)).join(', ');
  document.getElementById('st-speed').textContent=Math.hypot(...velocity).toFixed(3);
  document.getElementById('st-vel').textContent=velocity.map(n=>n.toFixed(3)).join(', ');
  document.getElementById('st-att').textContent='0.00, 0.00, '+(4.58*Math.sin(t*.04)).toFixed(2);
  window.dispatchEvent(new CustomEvent('aerotrace-preview-frame',{detail:{time}}));drawPlot();
}
function setPlaying(value){
  playing=value;last=0;play.innerHTML=icon(playing?'pause':'play');play.setAttribute('aria-label',playing?'Pause preview':'Play preview');
  document.querySelector('.studio-preview-label').textContent=playing?'Preview · playing':'Preview · paused';
  cancelAnimationFrame(frame);if(playing)frame=requestAnimationFrame(tick);
}
function tick(now){
  if(!playing)return;
  if(!last)last=now;
  if(now-last>=50){
    const duration=demoMode?36000:720000;
    time=Math.min(duration,time+(now-last)*Number(document.getElementById('studio-speed').value));
    last=now;update();
  }
  if(time>=(demoMode?36000:720000))setPlaying(false);else frame=requestAnimationFrame(tick);
}
window.addEventListener('aerotrace-environment-change',update);
scrub.addEventListener('input',()=>{time=Number(scrub.value);update();});
document.querySelectorAll('[data-transport]').forEach(b=>b.addEventListener('click',()=>{
  const duration=demoMode?36000:720000;
  const a=b.dataset.transport;if(a==='play'){if(time>=duration)time=0;setPlaying(!playing);return;}
  setPlaying(false);time=a==='start'?0:a==='end'?duration:Math.max(0,Math.min(duration,time+(a==='back'?-1000:1000)));update();
}));
document.querySelectorAll('[data-track]').forEach(x=>x.addEventListener('change',drawPlot));
document.getElementById('studio-ticks').innerHTML=Array.from({length:13},(_,i)=>'<span>00:'+String(i).padStart(2,'0')+':00</span>').join('');
new ResizeObserver(drawPlot).observe(document.getElementById('studio-plot'));
update();
if (demoMode) {
  document.body.classList.add('synthetic-demo-mode');
  document.getElementById('studio-preview-cta').hidden=true;
  document.getElementById('studio-preview-links').hidden=false;
  document.getElementById('studio-preview-links').querySelector('a[href="./index.html"]').textContent='Live status';
  document.getElementById('studio-view-label').textContent='Synthetic courtyard mission';
  document.getElementById('studio-timeline-source').textContent='Synthetic demo · modeled trajectory';
  document.getElementById('demo-timeline-title').textContent='Mission timeline · 36 s';
  document.getElementById('studio-scrub').max='36000';document.getElementById('studio-scrub').step='100';document.getElementById('studio-scrub').value='0';
  document.getElementById('studio-ticks').dataset.layoutKey='';
  document.getElementById('studio-timeline-source').dataset.source='synthetic';
  document.querySelector('[data-track-label="alt"] span').firstChild.textContent='Altitude ';
  document.querySelector('[data-track-label="vel"] span').firstChild.textContent='Vertical speed ';
  document.getElementById('studio-play').setAttribute('aria-label','Run synthetic mission');
  document.getElementById('demo-restart').hidden=false;
  document.getElementById('demo-restart').addEventListener('click',()=>{setPlaying(false);time=0;update();setPlaying(true);});
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
  time=0;update();if(!reduced)setPlaying(true);
}
}

if (nativeEntry) {
  document.getElementById('native-preview-toggle')?.addEventListener('click', () => {
    queueMicrotask(() => {
      if (document.body.classList.contains('native-show-preview')) startPreview();
    });
  });
} else {
  startPreview();
}
