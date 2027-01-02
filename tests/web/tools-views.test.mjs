import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {test} from 'node:test';

const html = await readFile(new URL('../../web/tools.html', import.meta.url), 'utf8');
const css = await readFile(new URL('../../web/studio.css', import.meta.url), 'utf8');

test('advanced tools home presents six linked compact views and keeps existing workspace controls', async () => {
  const views = await readFile(new URL('../../web/tools-views.mjs', import.meta.url), 'utf8');
  assert.equal((html.match(/class="tool-card"/g) || []).length, 6);
  for (const view of ['calibration', 'scene', 'replay', 'analysis', 'evidence', 'logs']) assert.match(html, new RegExp(`data-tools-view="${view}"`));
  assert.match(views, /home\.hidden = view !== 'home'/);
  assert.match(html, /id="native-replay-import"/);
  assert.match(html, /id="playback-seek"/);
  assert.match(css, /\.tools-home\{[^}]*grid-template-columns:repeat\(3,minmax\(0,1fr\)\)/);
  assert.match(css, /\.tools-home\{[^}]*grid-template-columns:1fr/);
});

test('calibration remains explicitly uncalibrated in a centered readable layout', () => {
  assert.match(html, /World ↔ PX4 registration: uncalibrated/);
  assert.match(html, /Camera intrinsics: unavailable/);
  assert.match(css, /data-tools-view="calibration"\]>.workspace\{display:block;width:min\(920px/);
});

async function loadHosted(url, fetchImpl) {
  const nodes = new Map();
  const intervals = [];
  globalThis.window = {addEventListener(){}};
  globalThis.location = new URL(url);
  globalThis.document = {body:{dataset:{},classList:{add(){}}},querySelectorAll:()=>[],getElementById:id=>{
    if (!nodes.has(id)) nodes.set(id,{hidden:false,textContent:'',dataset:{},setAttribute(){},addEventListener(){}});
    return nodes.get(id);
  }};
  globalThis.fetch = fetchImpl;
  globalThis.setInterval = (fn, ms) => { intervals.push({fn,ms}); };
  const moduleUrl = new URL('../../web/tools-views.mjs', import.meta.url);
  await import(`${moduleUrl.href}?${Math.random()}`);
  return {nodes,intervals};
}

test('hash aliases navigate to their view URL while preserving query and avoiding loops', async () => {
  const listeners = {};
  const replacements = [];
  globalThis.window = {addEventListener:(name, fn) => { listeners[name] = fn; }};
  globalThis.location = new URL('http://localhost/tools.html?live=preview#calibration-title');
  globalThis.location.replace = value => replacements.push(value);
  globalThis.document = {body:{dataset:{},classList:{add(){}}},querySelectorAll:()=>[],querySelector:()=>({textContent:''}),getElementById:()=>null};
  globalThis.setInterval = () => {};
  const moduleUrl = new URL('../../web/tools-views.mjs', import.meta.url);
  await import(`${moduleUrl.href}?hashchange=${Math.random()}`);
  listeners.hashchange();
  assert.deepEqual(replacements, ['/tools.html?live=preview&view=calibration#calibration-title']);
  globalThis.location = new URL('http://localhost/tools.html?view=calibration#calibration-title');
  listeners.hashchange();
  assert.equal(replacements.length, 1);
  delete globalThis.document; delete globalThis.location; delete globalThis.setInterval;
});

test('hosted HTTPS status polls every two seconds and clears data honestly offline', async () => {
  let live = true;
  const {nodes,intervals} = await loadHosted('https://example.test/tools.html', async () => ({ok:true,json:async()=>live
    ? {status:'live',received_at:'2027-01-02T12:00:00.000Z',telemetry:{position_m:[1.23456,-2,3]}}
    : {status:'offline'}}));
  assert.equal(intervals.at(-1).ms,2000);
  assert.equal(nodes.get('hosted-tools-indicator').textContent,'LIVE');
  assert.equal(nodes.get('hosted-tools-position').textContent,'1.235, -2.000, 3.000');
  assert.equal(nodes.get('hosted-tools-receipt').textContent,'2027-01-02T12:00:00.000Z');
  live=false;
  await intervals.at(-1).fn();
  assert.equal(nodes.get('hosted-tools-indicator').textContent,'OFFLINE');
  assert.equal(nodes.get('hosted-tools-position').textContent,'—');
  assert.equal(nodes.get('hosted-tools-receipt').textContent,'—');
  delete globalThis.document; delete globalThis.location; delete globalThis.fetch; delete globalThis.setInterval;
});

test('local HTTP tools do not start hosted polling', async () => {
  const {intervals} = await loadHosted('http://localhost/tools.html', async () => { throw Error('unexpected fetch'); });
  assert.deepEqual(intervals,[]);
  delete globalThis.document; delete globalThis.location; delete globalThis.fetch; delete globalThis.setInterval;
});
