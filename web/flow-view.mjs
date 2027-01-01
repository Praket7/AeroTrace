import {estimateFlow} from './optical-flow.mjs';
const w=80,h=60;
// Deterministic textured central region and flat surroundings.
const first=Array.from({length:h},(_,y)=>Array.from({length:w},(_,x)=>x>=12&&x<66&&y>=10&&y<49 ? 40+((x*73+y*151+x*y*17)%180) : 25));
const second=Array.from({length:h},(_,y)=>Array.from({length:w},(_,x)=>x>=2&&y>=1 ? first[y-1][x-2] : 25));
const canvas=document.querySelector('#view'), ctx=canvas.getContext('2d'), status=document.querySelector('#status');
function draw(){
  const image=ctx.createImageData(w,h);
  first.forEach((row,y)=>row.forEach((v,x)=>{const i=(y*w+x)*4; image.data.set([v,v,v,255],i)}));
  ctx.putImageData(image,0,0);
  try {
    const samples=estimateFlow(first,second,{radius:Number(document.querySelector('#radius').value),search:Number(document.querySelector('#search').value),step:Number(document.querySelector('#step').value)});
    if(document.querySelector('#show').checked) for(const s of samples){
      if(!s.valid){ctx.fillStyle='#ff5656';ctx.fillRect(s.x-0.5,s.y-0.5,2,2);continue;}
      ctx.strokeStyle='#00ffff';ctx.lineWidth=0.7;ctx.beginPath();ctx.moveTo(s.x,s.y);ctx.lineTo(s.x+s.dx,s.y+s.dy);ctx.stroke();ctx.fillStyle='#00ffff';ctx.fillRect(s.x+s.dx-0.5,s.y+s.dy-0.5,1,1);
    }
    status.textContent=`${samples.filter(s=>s.valid).length} valid; ${samples.filter(s=>!s.valid).length} invalid samples. Invalid: image boundary, low texture, ambiguous match, high error, or search limit.`;
  } catch(e){status.textContent=e.message;}
}
document.querySelectorAll('input').forEach(input=>input.addEventListener('input',draw));draw();
