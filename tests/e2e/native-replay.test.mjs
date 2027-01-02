import {test, after} from 'node:test';
import assert from 'node:assert/strict';
import {chromium} from 'playwright';
import {createServer} from 'node:http';
import {readFile, mkdir, writeFile, rm} from 'node:fs/promises';
import {mkdtemp} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {tmpdir} from 'node:os';
import {resolve, extname, sep} from 'node:path';

const root=resolve('dist/public'), artifacts=resolve(process.env.REPLAY_ARTIFACTS ?? `${tmpdir()}/aerotrace-replay-evidence`);
const mime={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json'};
let server,browser;
after(async()=>{await browser?.close();if(server?.listening)await new Promise(r=>server.close(r));});

test('native folder replay UI works without WebGL',async()=>{
  await mkdir(artifacts,{recursive:true});
  server=createServer(async(req,res)=>{try{const path=resolve(root,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));if(!path.startsWith(root+sep))throw Error('outside root');const file=path.endsWith(sep)?path+'index.html':path;let data=await readFile(file);if(file.endsWith('index.html'))data=Buffer.from(data.toString().replace('<script type="module" src="studio.mjs"></script>',''));res.writeHead(200,{'content-type':mime[extname(file)]??'application/octet-stream'});res.end(data);}catch{res.writeHead(404);res.end('Not found');}});
  await new Promise((ok,bad)=>{server.once('error',bad);server.listen(0,'127.0.0.1',ok);});
  browser=await chromium.launch({headless:true,...(process.env.REPLAY_BROWSER_EXECUTABLE?{executablePath:process.env.REPLAY_BROWSER_EXECUTABLE}:{}),...(process.env.REPLAY_BROWSER_CHANNEL?{channel:process.env.REPLAY_BROWSER_CHANNEL}:{})});
  const page=await browser.newPage({viewport:{width:390,height:844}}), errors=[];
  page.on('pageerror',e=>errors.push(e.message));page.on('requestfailed',r=>errors.push(`${r.url()} ${r.failure()?.errorText}`));
  await page.addInitScript(()=>{
    const digest=crypto.subtle.digest.bind(crypto.subtle);let held=false,release;
    const read=Blob.prototype.arrayBuffer;let aReads=0,holdFrame=false,releaseFrame,measureFrameReads=false;
    window.__digestStarted=new Promise(resolve=>{window.__digestStartedResolve=resolve;});
    window.__releaseDigest=()=>release?.();
    window.__frameReadStarted=new Promise(resolve=>{window.__frameReadStartedResolve=resolve;});
    window.__frameReadFinished=new Promise(resolve=>{window.__frameReadFinishedResolve=resolve;});
    window.__armFrameDecode=()=>{aReads=0;holdFrame=true;measureFrameReads=true;};
    window.__frameReadCount=()=>aReads;
    window.__releaseFrameDecode=()=>releaseFrame?.();
    Blob.prototype.arrayBuffer=function(){
      if(measureFrameReads&&this.name==='a.bin')aReads++;
      if(holdFrame&&this.name==='a.bin'&&aReads===2){holdFrame=false;window.__frameReadStartedResolve();return new Promise((resolve,reject)=>{releaseFrame=()=>read.call(this).then(value=>{window.__frameReadFinishedResolve();resolve(value);},reject);});}
      return read.call(this);
    };
    crypto.subtle.digest=(...args)=>{
      if(held)return digest(...args);
      held=true;window.__digestStartedResolve();
      return new Promise((resolve,reject)=>{release=()=>digest(...args).then(resolve,reject);});
    };
  });
  const bundle=await mkdtemp(`${tmpdir()}/aerotrace-native-browser-`);
  const snap=async name=>page.screenshot({path:`${artifacts}/${name}.png`,fullPage:true});
  const waitForFrame=async(frameId,pixel)=>page.waitForFunction(({frameId,pixel})=>{
    const canvas=document.querySelector('#native-camera-image');
    if(document.querySelector('#native-camera-id').textContent!==frameId||canvas.hidden||canvas.width<1||canvas.height<1)return false;
    return [...canvas.getContext('2d').getImageData(0,0,1,1).data].every((channel,index)=>channel===pixel[index]);
  },{frameId,pixel});
  try{
    await page.goto(`http://127.0.0.1:${server.address().port}/web/tools.html?view=replay`,{waitUntil:'domcontentloaded'});
    await page.locator('#native-replay-entry').click();
    assert.equal(await page.locator('.native-replay-picker').isVisible(),true,'Replay workspace exposes native folder import at narrow width');
    assert.equal(await page.locator('#native-replay-cancel').isVisible(),true,'cancel is visible when import opens');
    assert.equal(await page.locator('#native-replay-import').evaluate(e=>document.activeElement===e),true,'native folder picker receives focus');
    await snap('native-import-entry-narrow');
    const put=async(path,data)=>{const f=`${bundle}/${path}`;await mkdir(f.slice(0,f.lastIndexOf('/')),{recursive:true});await writeFile(f,data);return{path,sha256:createHash('sha256').update(data).digest('hex')};};
    const a=Buffer.from([255,0,0,17,0,255,0,17]),b=Buffer.from([0,0,255,17,255,255,0,17]);
    const frames=[{path:'camera/a.bin',clock:'gazebo_sim_time_ns',source_time_ns:1_000_000_000,encoding:'rgb8',width_px:1,height_px:2,step_bytes:4,frame_id:'native-a',sha256:createHash('sha256').update(a).digest('hex')},{path:'camera/b.bin',clock:'gazebo_sim_time_ns',source_time_ns:2_000_000_000,encoding:'rgb8',width_px:1,height_px:2,step_bytes:4,frame_id:'native-b',sha256:createHash('sha256').update(b).digest('hex')}];
    const inventory=[await put('camera/a.bin',a),await put('camera/b.bin',b),await put('camera-index.json',Buffer.from(JSON.stringify(frames))),await put('native-telemetry.jsonl',Buffer.from(JSON.stringify({source_clock:'px4_boot_ms',source_time_ms:1000,position_m:[1,2,3],velocity_m_s:[0,0,0],frame:'NED',simulation_time_mapping:{status:'unavailable',reason:'unmapped'}})+'\n'))];
    await writeFile(`${bundle}/bundle.json`,JSON.stringify({schema_version:1,artifacts:inventory}));
    await page.locator('#native-replay-import').setInputFiles(bundle);
    await page.evaluate(()=>window.__digestStarted);
    assert.equal(await page.locator('#native-replay-status').innerText(),'Choose a local exported replay bundle folder. The browser checks its inventory and SHA-256 files before display.','status remains pending while the first digest is held');
    assert.equal(await page.locator('#native-replay-cancel').isVisible(),true,'cancel remains visible while verification is in progress');
    assert.equal(await page.locator('#native-replay-cancel').isEnabled(),true,'cancel is actionable while verification is in progress');
    await page.locator('#native-replay-cancel').click();
    assert.equal(await page.locator('#native-replay-status').innerText(),'Import cancelled.');
    await page.evaluate(()=>{window.__armFrameDecode();});
    await page.locator('#native-replay-import').setInputFiles(bundle);
    await page.evaluate(()=>window.__frameReadStarted);
    await page.waitForFunction(()=>document.querySelector('#native-replay-status').textContent.includes('Verified 2 native camera frames'));
    assert.equal(await page.locator('#native-camera-status').innerText(),'Loading verified replay frame','verification is distinct from first frame display');
    assert.equal(await page.locator('#native-camera-image').isHidden(),true,'first frame read barrier holds the image before display');
    assert.equal(await page.locator('#native-camera-id').innerText(),'—','frame identity is unavailable until decode completes');
    await page.locator('#playback-seek').evaluate(e=>{e.value='0';e.dispatchEvent(new Event('input',{bubbles:true}));});
    assert.equal(await page.evaluate(()=>window.__frameReadCount()),2,'reselecting the pending frame reuses its in-flight read');
    await page.locator('#playback-seek').evaluate(e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}));});
    await waitForFrame('native-b',[0,0,255,255]);
    await page.evaluate(()=>window.__releaseFrameDecode());
    await page.evaluate(()=>window.__frameReadFinished);
    await waitForFrame('native-b',[0,0,255,255]);
    assert.equal(await page.locator('#native-camera-status').innerText(),'Displayed verified replay frame');
    await page.locator('#playback-seek').evaluate(e=>{e.value='0';e.dispatchEvent(new Event('input',{bubbles:true}));});
    await waitForFrame('native-a',[255,0,0,255]);
    assert.equal(await page.locator('#native-camera-id').innerText(),'native-a');
    await page.locator('#playback-seek').evaluate(e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}));});
    await waitForFrame('native-b',[0,0,255,255]);
    assert.match(await page.locator('#native-telemetry-clock').innerText(),/px4_boot_ms → gazebo_sim_time_ns has no verified mapping/);
    await snap('native-replay-seek');
    await page.locator('#playback-seek').evaluate(e=>{e.value='0';e.dispatchEvent(new Event('input',{bubbles:true}));e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}));});
    await waitForFrame('native-b',[0,0,255,255]);
    await snap('native-replay-rapid-seek');
    await page.locator('#playback-seek').evaluate(e=>{e.value='0';e.dispatchEvent(new Event('input',{bubbles:true}));});
    await waitForFrame('native-a',[255,0,0,255]);
    await page.locator('#playback-play').click();
    await waitForFrame('native-b',[0,0,255,255]);
    await snap('native-replay-playing');
    await page.locator('#native-replay-return').click();
    await page.waitForFunction(()=>document.querySelector('#replay-source-label').textContent==='SYNTHETIC FIXTURE'&&document.querySelector('#native-camera-image').hidden&&document.querySelector('#native-camera-id').textContent==='—');
    assert.equal(await page.locator('#replay-source-label').innerText(),'SYNTHETIC FIXTURE','return action exits native replay');
    assert.deepEqual(errors,[],errors.join('\n'));
  }catch(e){await snap('native-replay-failure').catch(()=>{});throw e;}finally{await page.close();await rm(bundle,{recursive:true,force:true});}
});
