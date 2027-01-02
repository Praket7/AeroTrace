import {test, after} from 'node:test';
import assert from 'node:assert/strict';
import {chromium} from 'playwright';
import {createServer} from 'node:http';
import {readFile, mkdir, writeFile, rm} from 'node:fs/promises';
import {mkdtemp} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {tmpdir} from 'node:os';
import {resolve, extname, sep} from 'node:path';

const root=resolve('dist/public'), artifacts=resolve(process.env.REPLAY_ARTIFACTS ?? '/private/tmp/aerotrace-replay-evidence');
const mime={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json'};
let server,browser;
after(async()=>{await browser?.close();if(server?.listening)await new Promise(r=>server.close(r));});

test('native folder replay UI works without WebGL',async()=>{
  await mkdir(artifacts,{recursive:true});
  server=createServer(async(req,res)=>{try{const path=resolve(root,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));if(!path.startsWith(root+sep))throw Error('outside root');const file=path.endsWith(sep)?path+'index.html':path;let data=await readFile(file);if(file.endsWith('index.html'))data=Buffer.from(data.toString().replace('<script type="module" src="studio.mjs"></script>',''));res.writeHead(200,{'content-type':mime[extname(file)]??'application/octet-stream'});res.end(data);}catch{res.writeHead(404);res.end('Not found');}});
  await new Promise((ok,bad)=>{server.once('error',bad);server.listen(0,'127.0.0.1',ok);});
  browser=await chromium.launch({headless:true,...(process.env.REPLAY_BROWSER_EXECUTABLE?{executablePath:process.env.REPLAY_BROWSER_EXECUTABLE}:{}),...(process.env.REPLAY_BROWSER_CHANNEL?{channel:process.env.REPLAY_BROWSER_CHANNEL}:{})});
  const page=await browser.newPage({viewport:{width:1440,height:900}}), errors=[];
  page.on('pageerror',e=>errors.push(e.message));page.on('requestfailed',r=>errors.push(`${r.url()} ${r.failure()?.errorText}`));
  const bundle=await mkdtemp(`${tmpdir()}/aerotrace-native-browser-`);
  const snap=async name=>page.screenshot({path:`${artifacts}/${name}.png`,fullPage:true});
  try{
    await page.goto(`http://127.0.0.1:${server.address().port}/web/index.html`,{waitUntil:'domcontentloaded'});
    const put=async(path,data)=>{const f=`${bundle}/${path}`;await mkdir(f.slice(0,f.lastIndexOf('/')),{recursive:true});await writeFile(f,data);return{path,sha256:createHash('sha256').update(data).digest('hex')};};
    const a=Buffer.from([255,0,0,17,0,255,0,17]),b=Buffer.from([0,0,255,17,255,255,0,17]);
    const frames=[{path:'camera/a.bin',clock:'gazebo_sim_time_ns',source_time_ns:1_000_000_000,encoding:'rgb8',width_px:1,height_px:2,step_bytes:4,frame_id:'native-a',sha256:createHash('sha256').update(a).digest('hex')},{path:'camera/b.bin',clock:'gazebo_sim_time_ns',source_time_ns:2_000_000_000,encoding:'rgb8',width_px:1,height_px:2,step_bytes:4,frame_id:'native-b',sha256:createHash('sha256').update(b).digest('hex')}];
    const inventory=[await put('camera/a.bin',a),await put('camera/b.bin',b),await put('camera-index.json',Buffer.from(JSON.stringify(frames))),await put('native-telemetry.jsonl',Buffer.from(JSON.stringify({source_clock:'px4_boot_ms',source_time_ms:1000,position_m:[1,2,3],velocity_m_s:[0,0,0],frame:'NED',simulation_time_mapping:{status:'unavailable',reason:'unmapped'}})+'\n'))];
    await writeFile(`${bundle}/bundle.json`,JSON.stringify({schema_version:1,artifacts:inventory}));
    await page.addInitScript(()=>{const d=crypto.subtle.digest.bind(crypto.subtle);crypto.subtle.digest=(...x)=>new Promise((ok,no)=>setTimeout(()=>d(...x).then(ok,no),120));});
    await page.locator('#native-replay-import').setInputFiles(bundle);
    await page.waitForFunction(()=>document.querySelector('#native-replay-status').textContent.startsWith('Verifying '));
    await page.locator('#native-replay-cancel').click();
    await page.waitForFunction(()=>document.querySelector('#native-replay-status').textContent.includes('Import cancelled'));
    await page.locator('#native-replay-import').setInputFiles(bundle);
    await page.waitForFunction(()=>document.querySelector('#native-replay-status').textContent.includes('Verified 2 native camera frames'));
    assert.equal(await page.locator('#native-camera-id').innerText(),'native-a');
    assert.deepEqual(await page.locator('#native-camera-image').evaluate(c=>[...c.getContext('2d').getImageData(0,0,1,1).data]),[255,0,0,255]);
    await page.locator('#playback-seek').evaluate(e=>{e.value='1000';e.dispatchEvent(new Event('input',{bubbles:true}));});
    await page.waitForFunction(()=>document.querySelector('#native-camera-id').textContent==='native-b');
    assert.deepEqual(await page.locator('#native-camera-image').evaluate(c=>[...c.getContext('2d').getImageData(0,0,1,1).data]),[0,0,255,255]);
    assert.match(await page.locator('#native-telemetry-clock').innerText(),/px4_boot_ms → gazebo_sim_time_ns has no verified mapping/);
    await snap('native-replay-seek');
    await page.locator('#playback-seek').evaluate(e=>{e.value='0';e.dispatchEvent(new Event('input',{bubbles:true}));});
    await page.locator('#playback-play').click();
    await page.waitForFunction(()=>document.querySelector('#native-camera-id').textContent==='native-b',{timeout:3000});
    await snap('native-replay-playing');
    assert.deepEqual(errors,[],errors.join('\n'));
  }catch(e){await snap('native-replay-failure').catch(()=>{});throw e;}finally{await page.close();await rm(bundle,{recursive:true,force:true});}
});
