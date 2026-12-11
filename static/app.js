document.querySelectorAll('form[data-confirm]').forEach(form => form.addEventListener('submit', event => { if (!window.confirm(form.dataset.confirm)) event.preventDefault(); }));
const data = document.querySelector('#chart-data');
if (data) {
  const points = JSON.parse(data.textContent), canvas = document.querySelector('#chart'), ctx = canvas.getContext('2d');
  const w = canvas.width, h = canvas.height, pad = 48, max = Math.max(...points.map(p => p.weight), 1);
  ctx.font = '14px system-ui'; ctx.strokeStyle = '#d6e1d3'; ctx.fillStyle = '#637367';
  for (let i=0;i<=4;i++) { const y=h-pad-(h-2*pad)*i/4; ctx.beginPath(); ctx.moveTo(pad,y); ctx.lineTo(w-pad,y); ctx.stroke(); ctx.fillText((max*i/4).toFixed(1),4,y+4); }
  const x = i => points.length === 1 ? w/2 : pad+i*(w-2*pad)/(points.length-1);
  const y = p => h-pad-p.weight/max*(h-2*pad);
  ctx.strokeStyle='#5e9f38'; ctx.lineWidth=3; ctx.beginPath(); points.forEach((p,i)=> i ? ctx.lineTo(x(i),y(p)) : ctx.moveTo(x(i),y(p))); ctx.stroke();
  points.forEach((p,i)=>{ctx.beginPath();ctx.fillStyle='#4b872d';ctx.arc(x(i),y(p),5,0,Math.PI*2);ctx.fill();});
}
