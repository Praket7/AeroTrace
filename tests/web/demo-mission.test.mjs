import test from 'node:test';
import assert from 'node:assert/strict';
import {DEMO_DURATION_MS, DEMO_SPEED_PLOT_MAX_MPS, demoMissionAt, demoPhaseAt, demoSpeedPlotY} from '../../web/demo-mission.mjs';

test('synthetic mission is deterministic, bounded and follows all five phases', () => {
  assert.deepEqual([0,6000,15000,22000,31000,36000].map(demoPhaseAt), ['Takeoff','Traverse','Hover','Return','Land','Land']);
  for (let time=0; time<=DEMO_DURATION_MS; time+=37) {
    const a=demoMissionAt(time), b=demoMissionAt(time);
    assert.deepEqual(a,b);
    assert.ok(a.eastM>=0 && a.eastM<=4.2);
    assert.ok(a.northM>=-.45 && a.northM<=1.1);
    assert.ok(a.upM>=0 && a.upM<=2.8);
    assert.ok(Number.isFinite(a.speedMps) && a.speedMps>=0);
    assert.ok(Math.abs(a.speedMps-Math.hypot(a.velocityMps.eastMps,a.velocityMps.northMps,a.velocityMps.upMps))<1e-12);
  }
  assert.equal(demoMissionAt(-100).timeMs,0);
  assert.equal(demoMissionAt(99999).timeMs,DEMO_DURATION_MS);
  assert.equal(demoMissionAt(0).upM,.15);
  assert.equal(demoMissionAt(36000).upM,0);
});

test('speed and velocity are the finite difference of the same trajectory', async () => {
  const {demoVelocityAt}=await import('../../web/demo-mission.mjs');
  for (const time of [0, 2300, 6000, 9400, 15000, 22000, 27800, 31000, 36000]) {
    assert.deepEqual(demoMissionAt(time).velocityMps,demoVelocityAt(time));
  }
  assert.ok(demoMissionAt(9400).speedMps>0);
});

test('demo speed plot maps nonnegative speed monotonically on a fixed 5 m/s scale', () => {
  const height=100;
  const ys=[0,1,2.5,5,8].map(speed=>demoSpeedPlotY(speed,height));
  assert.deepEqual(ys,[100,85.6,64,28,28]);
  assert.equal(DEMO_SPEED_PLOT_MAX_MPS,5);
  assert.ok(ys.every(y=>y>=0 && y<=height));
});

test('demo mode is linked from landing and has live exit, auto run and restart controls', async () => {
  const {readFile}=await import('node:fs/promises');
  const html=await readFile(new URL('../../web/index.html',import.meta.url),'utf8');
  const studio=await readFile(new URL('../../web/studio.mjs',import.meta.url),'utf8');
  assert.match(html,/href="\.\/index\.html\?mode=demo">▶ Run demo/);
  assert.match(studio,/querySelector\('a\[href="\.\/index\.html"\]'\)\.textContent='Live status'/);
  assert.doesNotMatch(studio,/insertAdjacentHTML\('afterbegin','<a class="demo-live-link"/);
  assert.match(studio,/if\(!reduced\)setPlaying\(true\)/);
  assert.match(studio,/demo-restart/);
  assert.match(studio,/scrub\.value=String\(Math\.round\(time\/100\)\*100\)/);
  assert.match(studio,/querySelector\('\[data-track-label="vel"\] span'\)\.firstChild\.textContent='Vertical speed '/);
  assert.match(html,/<label data-track-label="vel"><input type="checkbox" data-track="vel" checked>/);
  assert.match(studio,/const count=Math\.max\(2,Math\.min\(360,Math\.ceil\(duration\/100\)\+1\)\)/);
  assert.match(studio,/ticks\.dataset\.layoutKey!==tickLayoutKey/);
  assert.match(studio,/if\(c\.width!==pixelWidth\)c\.width=pixelWidth/);
});
