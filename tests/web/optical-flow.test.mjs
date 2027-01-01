import {test} from 'node:test';
import assert from 'node:assert/strict';
import {estimateFlow} from '../../web/optical-flow.mjs';
test('recovers known right and down motion and marks flat areas invalid',()=>{
 const w=40,h=35, a=Array.from({length:h},(_,y)=>Array.from({length:w},(_,x)=>x>5&&x<34&&y>5&&y<29 ? (x*73+y*151+x*y*17)%256 : 0));
 const b=a.map((row,y)=>row.map((_,x)=>x>=2&&y>=1?a[y-1][x-2]:0));
 const result=estimateFlow(a,b,{radius:2,search:3,step:3});
 const center=result.find(s=>s.x===14&&s.y===14);
 assert.deepEqual([center.valid,center.dx,center.dy],[true,2,1]);
 assert.ok(estimateFlow(a.map(row=>row.map(()=>0)),a.map(row=>row.map(()=>0))).some(s=>!s.valid && s.reason==='low texture'));
});
test('rejects ambiguous and search-limited matches and malformed inputs',()=>{
 const a=Array.from({length:20},(_,y)=>Array.from({length:20},(_,x)=>(x+y)%2*255));
 assert.ok(estimateFlow(a,a).some(s=>s.reason==='ambiguous match'));
 const b=a.map((row,y)=>row.map((_,x)=>(x*67+y*37+x*y*7)%256));
 const shifted=b.map((row,y)=>row.map((_,x)=>x>=1?b[y][x-1]:0));
 assert.ok(estimateFlow(b,shifted,{search:1}).some(s=>s.reason==='search limit'));
 assert.throws(()=>estimateFlow([[1]],[[1,2]]));
 assert.throws(()=>estimateFlow(a,a,{step:0}));
});
