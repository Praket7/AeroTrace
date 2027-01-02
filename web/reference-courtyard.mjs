import * as THREE from 'three';
import {metricPlaneRepeat} from './metric-texture.mjs';

// Render-only visual study. Coordinates are metres in a right-handed, Z-up frame.
export function buildReferenceCourtyard() {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x81929a);
  // A daylight environment supplies broad reflections to metal and glass.
  const skyCanvas=document.createElement('canvas');skyCanvas.width=1024;skyCanvas.height=512;
  const sky=skyCanvas.getContext('2d');
  const skyGradient=sky.createLinearGradient(0,0,0,512);
  for(const [stop,color] of [[0,'#65849d'],[.34,'#b7c7d0'],[.48,'#e0ded1'],[.51,'#95968b'],[.7,'#686963'],[1,'#424642']])skyGradient.addColorStop(stop,color);
  sky.fillStyle=skyGradient;sky.fillRect(0,0,1024,512);
  const sunGlow=sky.createRadialGradient(340,170,0,340,170,55);
  sunGlow.addColorStop(0,'#fff8e5');sunGlow.addColorStop(.18,'rgba(255,246,221,.8)');sunGlow.addColorStop(1,'rgba(255,246,221,0)');
  sky.fillStyle=sunGlow;sky.fillRect(285,115,110,110);
  const environment=new THREE.CanvasTexture(skyCanvas);
  environment.mapping=THREE.EquirectangularReflectionMapping;environment.colorSpace=THREE.SRGBColorSpace;
  scene.environment=environment;scene.environmentIntensity=.62;
  const world = new THREE.Group(); scene.add(world);
  const standard = (color, roughness = .8, metalness = 0) =>
    new THREE.MeshStandardMaterial({color, roughness, metalness});
  const steel = standard(0x697578,.38,.62), dark = standard(0x242b2d,.62,.55);
  const zinc = standard(0xa0a7a5,.44,.63), yellow = standard(0xc6a13a,.62,.28);
  const door = standard(0x596466,.66,.38), rubber = standard(0x1e2222,.91);
  const white = standard(0xb9bcb3,.67,.05), glass = standard(0x263d43,.22,.48);
  const lamp = new THREE.MeshStandardMaterial({color:0xffe6ad,emissive:0xffbb58,emissiveIntensity:2});
  let texturesReady;
  const ready=new Promise(resolve=>{texturesReady=resolve;});
  const manager=new THREE.LoadingManager(()=>texturesReady());
  const loader = new THREE.TextureLoader(manager);
  function surface(name, repeatX, repeatY, color=0xffffff) {
    const url = kind => new URL('../scene/reference-materials/'+name+'_'+kind+'.jpg', import.meta.url).href;
    const map = loader.load(url('diffuse')), normalMap = loader.load(url('nor_gl')), roughnessMap = loader.load(url('rough'));
    for (const t of [map, normalMap, roughnessMap]) {
      t.wrapS=t.wrapT=THREE.RepeatWrapping; t.repeat.set(repeatX,repeatY); t.anisotropy=8;
    }
    map.colorSpace=THREE.SRGBColorSpace;
    return new THREE.MeshStandardMaterial({color,map,normalMap,roughnessMap,roughness:1,
      normalScale:new THREE.Vector2(.8,.8)});
  }
  function metricPlaneSurface(name,widthM,heightM,tileWidthM,tileHeightM,color=0xffffff) {
    const material=surface(name,1,1,color);
    const repeat=metricPlaneRepeat(widthM,heightM,tileWidthM,tileHeightM);
    for(const texture of [material.map,material.normalMap,material.roughnessMap]) texture.repeat.set(...repeat);
    return material;
  }
  const ground=metricPlaneSurface('concrete_floor',36,30,2.09,2.09,0xe3e3df);
  ground.map=loader.load(new URL('../scene/reference-materials/courtyard_weathering.jpg',import.meta.url).href);
  ground.map.colorSpace=THREE.SRGBColorSpace;ground.map.anisotropy=8;
  ground.map.wrapS=ground.map.wrapT=THREE.ClampToEdgeWrapping;ground.map.repeat.set(1,1);
  // Licensed concrete at its documented 3.94 m reference repeat.
  const wall=surface('concrete_floor',15/3.94,7.2/3.94,0xe1e1d9);
  const trimConcrete=surface('concrete',1.2/3.94,.42/3.94,0xc9cbc4);
  const roof=metricPlaneSurface('asphalt_01',15.25,7.5,2.09,2.09,0xe3e4e2);
  ground.normalScale.set(.42,.42);wall.normalScale.set(.08,.08);roof.normalScale.set(.38,.38);
  const lane=metricPlaneSurface('asphalt_01',4.5,30,2.09,2.09,0xe5e5e2);
  function mesh(geometry, material, x,y,z, parent=world) {
    const m=new THREE.Mesh(geometry,material);m.position.set(x,y,z);
    m.castShadow=true;m.receiveShadow=true;parent.add(m);return m;
  }
  const box=(x,y,z,a,b,c,mat,parent=world)=>mesh(new THREE.BoxGeometry(a,b,c),mat,x,y,z,parent);
  function cylinder(a,b,r,mat,parent=world,segments=16) {
    const start=new THREE.Vector3(...a), end=new THREE.Vector3(...b), d=end.clone().sub(start);
    const m=mesh(new THREE.CylinderGeometry(r,r,d.length(),segments),mat,...start.clone().add(end).multiplyScalar(.5).toArray(),parent);
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),d.normalize());return m;
  }
  function ring(point, axis, radius, thickness, mat, parent=world) {
    const m=mesh(new THREE.TorusGeometry(radius,thickness,8,32),mat,...point,parent);
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0,0,1),new THREE.Vector3(...axis).normalize());return m;
  }
  function pipe(points,r,mat=steel) {
    for(let i=1;i<points.length;i++) cylinder(points[i-1],points[i],r,mat);
    for(let i=1;i<points.length-1;i++) mesh(new THREE.SphereGeometry(r,16,10),mat,...points[i]);
  }
  function flange(p,axis,r) {
    const v=new THREE.Vector3(...axis).normalize(), c=new THREE.Vector3(...p);
    cylinder(c.clone().addScaledVector(v,-.035).toArray(),c.clone().addScaledVector(v,.035).toArray(),r*1.6,zinc);
    const u=new THREE.Vector3(Math.abs(v.z)>.8?1:0,0,Math.abs(v.z)>.8?0:1).cross(v).normalize();
    const w=v.clone().cross(u);
    for(let i=0;i<8;i++) {
      const q=c.clone().addScaledVector(u,Math.cos(i*Math.PI/4)*r*1.28).addScaledVector(w,Math.sin(i*Math.PI/4)*r*1.28);
      cylinder(q.clone().addScaledVector(v,-.05).toArray(),q.clone().addScaledVector(v,.05).toArray(),.023,dark,world,6);
    }
  }
  // Ground slab, weathered paving, expansion joints, and the service lane.
  box(0,3,-.18,38,32,.32,standard(0x555b58));
  const floor=mesh(new THREE.PlaneGeometry(36,30),ground,0,3,.005);floor.castShadow=false;
  const asphalt=mesh(new THREE.PlaneGeometry(4.5,30),lane,-15,3,.018);asphalt.castShadow=false;
  const joint=standard(0x4e4d47,1);
  for(let x=-12;x<=16;x+=3.6) box(x,3,.012,.014,29,.008,joint);
  for(let y=-11;y<=17;y+=3.6) box(1,y,.013,32,.014,.008,joint);
  // Worn landing paint, generated deterministically as a transparent decal.
  const paintCanvas=document.createElement('canvas');paintCanvas.width=paintCanvas.height=1024;
  const ctx=paintCanvas.getContext('2d');ctx.fillStyle='#d4d4c6';
  const rect=(x,y,w,h)=>ctx.fillRect(x,y,w,h);
  for(const [x,y,sx,sy] of [[80,80,1,1],[944,80,-1,1],[80,944,1,-1],[944,944,-1,-1]]) {
    rect(sx>0?x:x-220,sy>0?y:y-66,220,66);
    rect(sx>0?x:x-66,sy>0?y:y-220,66,220);
  }
  rect(344,320,66,384);rect(614,320,66,384);rect(344,479,336,66);
  let seed=39271;const rand=()=>((seed=(seed*1664525+1013904223)>>>0)/4294967296);
  ctx.globalCompositeOperation='destination-out';
  for(let i=0;i<18000;i++){ctx.globalAlpha=.12+rand()*.6;const r=rand()*2.3;ctx.fillRect(rand()*1024,rand()*1024,r,r*.7);}
  const paintTex=new THREE.CanvasTexture(paintCanvas);paintTex.colorSpace=THREE.SRGBColorSpace;
  const paint=new THREE.MeshStandardMaterial({map:paintTex,transparent:true,roughness:.97,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2});
  const mark=mesh(new THREE.PlaneGeometry(3.6,3.6),paint,0,.1,.035);mark.castShadow=false;
  // Concrete utility building and panelized facade.
  box(2,8.1,2.1,15,7.2,4.2,wall);
  // Projecting corner pilasters, sill and coping add layered cast-concrete depth
  // while keeping the 15 × 7.2 × 4.2 m envelope unchanged.
  for(const x of [-5.43,9.43]){
    box(x,4.43,2.12,.22,.18,4.04,trimConcrete);
    box(x,4.32,2.12,.31,.08,4.08,zinc);
  }
  box(2,4.39,.24,15.04,.22,.22,trimConcrete);
  box(2,4.27,.12,15.18,.08,.24,zinc);
  box(2,4.48,.13,15.35,.24,.26,standard(0x737570));
  for(let i=0;i<10;i++) {
    const x=-4.75+i*1.5;
    // Shallow precast strips leave a distinct shadow gap at each bay.
    box(x,4.425,2.16,1.425,.045,3.98,trimConcrete);
    box(x-.72,4.397,2.16,.018,.012,3.95,dark);
    for(const z of [.38,3.92]) cylinder([x-.63,4.392,z],[x-.63,4.375,z],.019,dark,world,8);
  }
  // Restrained exposed-aggregate wear at slab edges, varied with a fixed seed.
  const edgeWear=standard(0x96958a,.98), edgeDark=standard(0x696a63,1);
  let wearSeed=19431;const wearRand=()=>((wearSeed=(wearSeed*1664525+1013904223)>>>0)/4294967296);
  const chips=new THREE.InstancedMesh(new THREE.BoxGeometry(1,1,1),edgeWear,96);
  const chipMatrix=new THREE.Matrix4(), chipScale=new THREE.Vector3(), chipQuat=new THREE.Quaternion();
  for(let i=0;i<96;i++){
    const side=i%4, t=wearRand()*30-15, x=side<2?(side===0?-17.92:17.92):t, y=side<2?t:(side===2?-11.92:17.92);
    chipScale.set(.025+wearRand()*.11,.018+wearRand()*.07,.004+wearRand()*.006);
    chipMatrix.compose(new THREE.Vector3(x,y,.011+chipScale.z/2),chipQuat,chipScale);chips.setMatrixAt(i,chipMatrix);
  }
  chips.castShadow=false;chips.receiveShadow=true;world.add(chips);
  const stain=mesh(new THREE.PlaneGeometry(1.2,.12),edgeDark,-17.55,-7,.019);stain.rotation.z=.04;stain.castShadow=false;
  // Perimeter traffic barriers, palletized loads and a compact service rack.
  const barrierConcrete=standard(0xb8ae8a,.94), barrierStripe=standard(0xc64e1c,.82);
  for(const x of [-12,-9.8,-7.6]) {
    box(x,-10.5,.405,2,.45,.81,barrierConcrete);
    box(x,-10.731,.64,1.7,.008,.12,barrierStripe);
  }
  const crate=standard(0x8c663d,.93), crateTop=standard(0x5e452c,.96);
  for(const x of [14,15.4]) {
    box(x,10.5,.65,1.2,1,1.1,crate);
    box(x,10.5,1.22,1.22,1.02,.04,crateTop);
    for(const dx of [-.39,0,.39])box(x+dx,9.985,.16,.11,.03,.24,crateTop);
  }
  const rackSteel=standard(0x626c6c,.43,.57), rackPipe=standard(0xa2aaa8,.34,.68);
  for(const x of [-17.78,-16.62]) {
    for(const y of [8.5,12.5])box(x,y,2,.12,.12,4,rackSteel);
    for(const z of [.35,3.65])box(x,10.5,z,.2,4.15,.14,rackSteel);
  }
  for(const z of [1.3,2.7]) {
    cylinder([-17.2,8.5,z],[-17.2,12.5,z],.08,rackPipe);
  }
  for(const y of [8.65,12.35]) {
    box(-17.2,y,2,.98,.14,3.7,rackSteel);
  }
  box(2,8.1,4.23,15.45,7.65,.22,steel);
  const roofTop=mesh(new THREE.PlaneGeometry(15.25,7.5),roof,2,8.1,4.36);roofTop.castShadow=false;
  for(const [x,y,a,b] of [[2,4.34,15.5,.18],[2,11.86,15.5,.18],[-5.7,8.1,.18,7.6],[9.7,8.1,.18,7.6]]) {
    box(x,y,4.47,a,b,.28,wall);box(x,y,4.63,a+.05,b+.05,.045,zinc);
  }
  // Accumulated dirt and runoff along the concrete panel joints.
  const grimeCanvas=document.createElement('canvas');grimeCanvas.width=2048;grimeCanvas.height=512;
  const grime=grimeCanvas.getContext('2d');
  let grimeSeed=783;const grain=()=>((grimeSeed=(grimeSeed*1664525+1013904223)>>>0)/4294967296);
  for(let i=0;i<240;i++){
    const x=grain()*2048,y=grain()*512,r=3+grain()*24;
    const g=grime.createRadialGradient(x,y,0,x,y,r);
    g.addColorStop(0,'rgba(53,49,39,'+(.015+grain()*.07)+')');g.addColorStop(1,'rgba(53,49,39,0)');
    grime.fillStyle=g;grime.fillRect(x-r,y-r,r*2,r*2);
  }
  for(let i=0;i<140;i++){
    const x=grain()*2048,h=5+grain()*42,w=1+grain()*5;
    const g=grime.createLinearGradient(0,0,0,h);g.addColorStop(0,'rgba(48,44,35,.13)');g.addColorStop(1,'rgba(48,44,35,0)');
    grime.fillStyle=g;grime.fillRect(x,0,w,h);
  }
  const grimeTex=new THREE.CanvasTexture(grimeCanvas);grimeTex.colorSpace=THREE.SRGBColorSpace;
  const grimeMat=new THREE.MeshStandardMaterial({map:grimeTex,transparent:true,depthWrite:false,roughness:1,polygonOffset:true,polygonOffsetFactor:-1});
  const dirt=mesh(new THREE.PlaneGeometry(14.95,4.0),grimeMat,2,4.416,2.17);dirt.rotation.x=Math.PI/2;dirt.castShadow=false;
  // Recessed steel access door, frame, hinges, glazing and handle.
  box(3.0,4.38,1.22,1.36,.12,2.45,dark);
  box(3.0,4.29,1.19,1.20,.08,2.32,door);
  box(3.0,4.235,1.83,.52,.035,.56,steel);box(3.0,4.211,1.83,.42,.018,.45,glass);
  box(3.43,4.21,1.04,.08,.06,.19,zinc);
  cylinder([3.43,4.16,1.06],[3.28,4.16,1.06],.022,zinc);
  for(const z of [.45,1.95]) box(2.39,4.22,z,.055,.075,.15,steel);
  // Wall lamp, conduit, junction boxes and louvered ventilation intake.
  box(3.0,4.24,2.75,.48,.20,.18,dark);box(3.0,4.12,2.72,.36,.09,.085,lamp);
  const glow=new THREE.PointLight(0xffc67d,4,3);glow.position.set(3,3.98,2.7);scene.add(glow);
  box(6.65,4.35,2.2,1.65,.13,1.58,steel);box(6.65,4.26,2.2,1.48,.08,1.40,dark);
  for(let i=0;i<13;i++){const m=box(6.65,4.19,1.55+i*.105,1.43,.13,.038,steel);m.rotation.x=-.32;}
  for(const x of [-3.7,-2.6]) {
    box(x,4.28,1.72,.54,.19,.72,door);
    pipe([[x,4.2,1.35],[x,4.2,.30]],.026,zinc);
  }
  for(const z of [3.35,3.53]) {
    pipe([[-5.6,4.16,z],[1.1,4.16,z],[1.1,4.16,.35]],.04,steel);
    for(const x of [-5,-3,-1,1]) box(x,4.11,z,.08,.12,.14,zinc);
  }
  // Identification plates and small electrical details.
  function signTexture(text,subtitle,bg,fg) {
    const c=document.createElement('canvas');c.width=512;c.height=256;
    const g=c.getContext('2d');g.fillStyle=bg;g.fillRect(0,0,512,256);
    g.strokeStyle=fg;g.lineWidth=9;g.strokeRect(12,12,488,232);
    g.fillStyle=fg;g.textAlign='center';g.font='bold 62px sans-serif';g.fillText(text,256,105);
    g.font='bold 30px sans-serif';g.fillText(subtitle,256,174);
    const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t;
  }
  function plate(x,y,z,w,h,texture) {
    const m=mesh(new THREE.PlaneGeometry(w,h),new THREE.MeshStandardMaterial({map:texture,roughness:.8}),x,y,z);
    m.rotation.x=Math.PI/2;m.castShadow=false;
  }
  plate(3.0,4.242,1.37,.22,.11,signTexture('P-04','ACCESS','#c9ccbd','#313a36'));
  plate(-8.3,3.73,1.57,.42,.25,signTexture('CAUTION','KEEP CLEAR','#d7ad38','#343027'));
  for(const x of [-3.7,-2.6]){
    box(x,4.17,1.72,.46,.025,.61,steel);
    for(const dx of [-.18,.18])for(const dz of [-.25,.25])
      cylinder([x+dx,4.14,1.72+dz],[x+dx,4.12,1.72+dz],.018,zinc,world,6);
    box(x+.13,4.13,1.71,.035,.025,.12,zinc);
  }
  // Roof air handling units with slatted sides, fans and guards.
  function hvac(x,y) {
    // Packaged unit on 0.18 m rails with a rain hood, side panels and a service disconnect.
    for(const dx of [-.72,.72]){
      box(x+dx,y,4.57,.12,1.18,.24,dark);
      box(x+dx,y-.50,4.71,.34,.20,.06,zinc);
    }
    box(x,y,4.75,2.0,1.5,.18,dark);box(x,y,5.24,1.85,1.34,.85,zinc);
    box(x,y-.69,5.23,1.60,.04,.55,dark);
    for(let i=0;i<8;i++)box(x,y-.725,4.99+i*.068,1.57,.045,.018,steel);
    box(x,y+.69,5.25,1.94,.08,.96,steel);
    for(const dx of [-.87,.87])box(x+dx,y,5.25,.06,1.35,.78,dark);
    box(x+.94,y-.42,5.05,.10,.22,.30,door);
    cylinder([x+.995,y-.45,5.05],[x+1.01,y-.45,4.76],.018,zinc,world,8);
    for(const dx of [-.46,.46]){
      cylinder([x+dx,y,5.67],[x+dx,y,5.74],.35,dark);
      ring([x+dx,y,5.76],[0,0,1],.32,.018,zinc);
      for(let k=0;k<4;k++){const blade=box(x+dx,y,5.76,.55,.045,.014,steel);blade.rotation.z=k*Math.PI/4;}
      cylinder([x+dx,y,5.73],[x+dx,y,5.79],.065,zinc);
      for(const r of [.12,.21,.29])ring([x+dx,y,5.80],[0,0,1],r,.006,zinc);
      for(let k=0;k<4;k++){
        const a=k*Math.PI/4;
        cylinder([x+dx-Math.cos(a)*.32,y-Math.sin(a)*.32,5.81],[x+dx+Math.cos(a)*.32,y+Math.sin(a)*.32,5.81],.006,zinc);
      }
    }
  }
  hvac(1.6,7.1);hvac(5.0,8.5);
  pipe([[1.6,7.8,4.72],[1.6,9.7,4.72],[5,9.7,4.72],[5,9.2,4.72]],.065,steel);
  // Roof curbs and a compact exhaust plenum tie equipment into the roof plane.
  for(const [x,y,w,d] of [[1.6,7.1,2.12,1.62],[5,8.5,2.12,1.62]]){
    box(x,y,4.50,w,d,.12,trimConcrete);
    for(const yy of [y-d/2,y+d/2])box(x,yy,4.57,w,.055,.12,zinc);
  }
  box(7.55,8.15,4.64,1.35,.62,.52,steel);
  box(7.55,8.15,4.93,1.48,.72,.08,zinc);
  for(const yy of [7.93,8.37])box(7.55,yy,4.67,1.20,.045,.38,dark);
  for(let x=-4.8;x<9;x+=1.4)box(x,4.65,4.42,.10,.20,.13,zinc);
  pipe([[-5.4,4.65,4.52],[9.3,4.65,4.52]],.042,steel);
  for(const x of [-4,-1]) {
    cylinder([x,9,4.4],[x,9,5.05],.16,steel);cylinder([x,9,5.05],[x,9,5.15],.25,zinc);
    box(x,9,4.54,.40,.40,.14,trimConcrete);box(x,9,5.16,.36,.36,.045,dark);
  }
  // Distant service buildings close the industrial courtyard beyond the roofline.
  const background=standard(0x92958d,.92);
  box(-1,20,3.7,39,4,7.4,background);
  box(-1,20,7.5,39.5,4.3,.22,steel);
  for(let x=-18;x<18;x+=2.5){
    box(x,17.94,3.7,.08,.12,7.3,steel);
  }
  // Industrial pipe rack and vertical process tank behind the fence.
  cylinder([-10.5,8,0],[-10.5,8,6.8],1.05,zinc);
  for(const z of [.3,2.6,5.2,6.7]) ring([-10.5,8,z],[0,0,1],1.06,.035,steel);
  cylinder([-10.5,8,6.8],[-10.5,8,6.95],1.1,steel);
  for(const x of [-13,-8,-5.8]) {
    for(const y of [7.0,9.5]) {box(x,y,2.5,.16,.16,5,steel);box(x,y,.10,.55,.55,.2,dark);}
    box(x,8.25,4.9,.18,3,.18,steel);
  }
  for(const [y,z,r,mat] of [[7.2,5.2,.19,zinc],[8,5.45,.14,steel],[9,5.25,.23,zinc]]) {
    pipe([[-15,y,z],[-6,y,z],[-5.55,y,z-.35],[-5.55,5.15,z-.35],[-5.55,5.15,1.1]],r,mat);
    for(const x of [-12.5,-8.1])flange([x,y,z],[1,0,0],r);
  }
  // Chain-link enclosure with real diamond wire geometry.
  function fence(x1,x2,y,height) {
    const width=x2-x1;
    for(let x=x1;x<=x2+.01;x+=width/4) {
      cylinder([x,y,.04],[x,y,height+.10],.042,zinc);
      cylinder([x,y,.03],[x,y,.11],.12,dark);
    }
    for(const z of [.15,height])cylinder([x1,y,z],[x2,y,z],.028,zinc);
    const points=[];
    for(const slope of [-1,1]) for(let k=-height;k<width+height;k+=.16) {
      let xa=k,za=0,xb=k+slope*height,zb=height;
      if(xa<0){za=(0-k)/slope;xa=0;} if(xa>width){za=(width-k)/slope;xa=width;}
      if(xb<0){zb=(0-k)/slope;xb=0;} if(xb>width){zb=(width-k)/slope;xb=width;}
      if(za>=0&&zb<=height&&zb>za&&za<=height&&zb>=0) points.push(x1+xa,y,za,x1+xb,y,zb);
    }
    const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(points,3));
    world.add(new THREE.LineSegments(g,new THREE.LineBasicMaterial({color:0x737d79,transparent:true,opacity:.68})));
  }
  fence(-15,-5.8,3.8,2.5);
  // IBC tote with steel cage and timber pallet.
  const pallet=standard(0x74654c,.94);
  box(-5.65,3.13,.12,1.45,1.15,.18,pallet);
  box(-5.65,3.13,.77,1.22,.96,1.08,white);
  for(const z of [.32,.60,.91,1.22]) {
    for(const y of [2.62,3.64])box(-5.65,y,z,1.32,.035,.035,steel);
    for(const x of [-6.30,-5.0])box(x,3.13,z,.035,1.05,.035,steel);
  }
  for(let x=-6.25;x<=-5.05;x+=.24)for(const y of [2.62,3.64])box(x,y,.77,.032,.032,1.08,steel);
  cylinder([-5.65,3.13,1.30],[-5.65,3.13,1.37],.11,dark);
  // Safety bollards and painted hazard area.
  for(const x of [-4.65,1.85,4.12,7.85]) {
    cylinder([x,3.73,.08],[x,3.73,1.05],.083,yellow);
    cylinder([x,3.73,.035],[x,3.73,.12],.14,steel);
    mesh(new THREE.SphereGeometry(.083,16,8),yellow,x,3.73,1.05);
  }
  for(let i=0;i<10;i++) {
    const stripe=box(8.5+i*.22,1.2,.028,.075,2.5,.009,yellow);stripe.rotation.z=-.55;
  }
  // Trench drain with individually modeled bars and edge rails.
  box(-3.7,.1,.024,.42,7.6,.025,dark);
  for(const x of [-3.91,-3.49])box(x,.1,.044,.035,7.6,.03,steel);
  const bars=new THREE.InstancedMesh(new THREE.BoxGeometry(.38,.035,.025),zinc,100);
  const matrix=new THREE.Matrix4();
  for(let i=0;i<100;i++){matrix.makeTranslation(-3.7,-3.65+i*.075,.048);bars.setMatrixAt(i,matrix);}
  bars.castShadow=true;bars.receiveShadow=true;world.add(bars);
  // Small facade scupper grate with a bolted steel frame. Kept distinct from the long trench drain.
  box(9.62,4.05,.046,.34,.72,.025,dark);
  for(const x of [9.47,9.77])box(x,4.05,.065,.025,.76,.035,zinc);
  const scupperSlats=new THREE.InstancedMesh(new THREE.BoxGeometry(.27,.018,.018),steel,18);
  const slatMatrix=new THREE.Matrix4();
  for(let i=0;i<18;i++){slatMatrix.makeTranslation(9.62,3.70+i*.041,.082);scupperSlats.setMatrixAt(i,slatMatrix);}
  scupperSlats.castShadow=true;scupperSlats.receiveShadow=true;world.add(scupperSlats);
  const fasteners=new THREE.InstancedMesh(new THREE.CylinderGeometry(.022,.022,.012,8),zinc,4);
  for(let i=0;i<4;i++){
    const mx=new THREE.Matrix4().makeTranslation(i%2?9.77:9.47, i<2?3.72:4.38,.087);
    fasteners.setMatrixAt(i,mx);
  }
  fasteners.castShadow=true;fasteners.receiveShadow=true;world.add(fasteners);
  // Foreground guard rail, with foot plates and elbow joints.
  for(const x of [-7,-5,-3]) {
    box(x,-6.1,.04,.24,.24,.08,steel);
    pipe([[x,-6.1,.07],[x,-6.1,1.05]],.048,yellow);
  }
  for(const z of [.56,1.05])pipe([[-7,-6.1,z],[-3,-6.1,z]],.045,yellow);
  // Galvanized service line and elbow in the near foreground.
  pipe([[-4.0,-7.4,.06],[-4.0,-7.4,1.35],[-3.8,-7.4,1.55],[-2.7,-7.4,1.55]],.11,zinc);
  flange([-4.0,-7.4,.3],[0,0,1],.11);
  // Soft contact staining below fixtures anchors them to the paving.
  const contactCanvas=document.createElement('canvas');contactCanvas.width=contactCanvas.height=128;
  const contactCtx=contactCanvas.getContext('2d');
  const contactGradient=contactCtx.createRadialGradient(64,64,9,64,64,64);
  contactGradient.addColorStop(0,'rgba(25,24,21,.48)');
  contactGradient.addColorStop(.38,'rgba(30,27,22,.26)');
  contactGradient.addColorStop(.72,'rgba(45,40,32,.10)');
  contactGradient.addColorStop(1,'rgba(30,27,22,0)');
  contactCtx.fillStyle=contactGradient;contactCtx.fillRect(0,0,128,128);
  const contactMap=new THREE.CanvasTexture(contactCanvas);contactMap.colorSpace=THREE.SRGBColorSpace;
  const contactMat=new THREE.MeshBasicMaterial({map:contactMap,transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2});
  function contact(x,y,w,h){
    const m=mesh(new THREE.PlaneGeometry(w,h),contactMat,x,y,.039);m.castShadow=false;m.receiveShadow=false;
  }
  for(const x of [-4.65,1.85,4.12,7.85])contact(x,3.73,.52,.52);
  contact(-5.65,3.13,2.1,1.8);contact(-10.5,8,3.8,3.8);
  for(const x of [-7,-5,-3])contact(x,-6.1,.6,.6);
  // Reference quadcopter. Body axes +X forward, +Z up.
  const vehicle=new THREE.Group();vehicle.name='preview-vehicle';scene.add(vehicle);
  const body=mesh(new THREE.SphereGeometry(1,32,16),door,0,0,0,vehicle);body.scale.set(.42,.28,.145);
  const canopy=mesh(new THREE.SphereGeometry(1,24,12),white,-.04,0,.085,vehicle);canopy.scale.set(.29,.21,.085);
  for(const [x,y] of [[.48,.43],[.48,-.43],[-.48,.43],[-.48,-.43]]) {
    cylinder([x*.35,y*.35,.015],[x,y,.015],.041,dark,vehicle);
    cylinder([x,y,-.025],[x,y,.11],.085,steel,vehicle);
    cylinder([x,y,.11],[x,y,.145],.033,zinc,vehicle);
    const prop=mesh(new THREE.CircleGeometry(.24,32),new THREE.MeshStandardMaterial({color:0x6a7476,transparent:true,opacity:.19,side:THREE.DoubleSide,depthWrite:false}),x,y,.15,vehicle);prop.castShadow=false;
    mesh(new THREE.SphereGeometry(.027,12,8),new THREE.MeshStandardMaterial({color:x>0?0xff3322:0x44cc88,emissive:x>0?0x991100:0x116633,emissiveIntensity:2}),x,y,-.045,vehicle);
    const bladeMat=new THREE.MeshStandardMaterial({color:0x30383b,roughness:.48,transparent:true,opacity:.62});
    for(const a of [Math.PI/6,Math.PI*7/6]){
      const blade=box(x+Math.cos(a)*.13,y+Math.sin(a)*.13,.155,.20,.036,.012,bladeMat,vehicle);
      blade.rotation.z=a;
    }
  }
  const gimbal=mesh(new THREE.SphereGeometry(.105,20,12),dark,.21,0,-.12,vehicle);
  cylinder([.26,0,-.12],[.32,0,-.12],.061,glass,vehicle);
  for(const x of [-.23,.23]) {
    const pts=[[x,-.17,-.08],[x,-.22,-.22],[x,.22,-.22],[x,.17,-.08]];
    for(let i=1;i<pts.length;i++)cylinder(pts[i-1],pts[i],.018,dark,vehicle);
  }
  vehicle.position.set(0,.15,2.8);vehicle.scale.setScalar(1.18);
  const ambient=new THREE.HemisphereLight(0xe7edf2,0x777772,1.7);scene.add(ambient);
  const sun=new THREE.DirectionalLight(0xfff1dc,2.8);sun.position.set(5,-12,17);
  sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);
  Object.assign(sun.shadow.camera,{left:-20,right:20,top:20,bottom:-20,near:.5,far:65});
  sun.shadow.camera.updateProjectionMatrix();sun.shadow.bias=-.0003;sun.shadow.normalBias=.025;scene.add(sun);
  return {scene,vehicle,sun,world,ambient,ready};
}
