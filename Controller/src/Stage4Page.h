#pragma once
namespace stage4 {
constexpr char PAGE[] = R"HTML(<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>J65 · M0 bench</title>
<style>
*{box-sizing:border-box}body{background:#edf1f3;color:#142e3a;font:16px system-ui;margin:6vh auto;width:min(92%,620px)}
header,section{padding:22px;background:white;border-radius:14px;margin:12px 0}
header{background:#142e3a;color:white;border-left:6px solid #ff995d}
small{font:600 13px ui-monospace,monospace;letter-spacing:1px}
h1{margin:10px 0 0;font-size:30px}p{line-height:1.5;margin-bottom:0}
dl{display:grid;grid-template-columns:1fr auto;margin:0}
dt,dd{border-bottom:1px solid #dde5e9;padding:12px 0;margin:0}
dd{font-weight:600;text-align:right;font-variant-numeric:tabular-nums}
button{border:0;padding:17px;background:#006954;border-radius:8px;color:white;font:600 17px system-ui;touch-action:none;user-select:none;width:100%;margin-top:12px}
button:disabled{background:#687d85}#stop{background:#aa3426}
#hold{-webkit-touch-callout:none;-webkit-user-select:none}
@media(max-height:920px){body{margin:8px auto;font-size:15px}header,section{padding:12px;margin:8px 0}
h1{font-size:24px;margin-top:4px}p{margin-top:6px}dt,dd{padding:6px 0}button{padding:12px;margin-top:8px}}
</style>
<header><small>J65 &nbsp; / &nbsp; STAGE 4A &nbsp; / &nbsp; M0 VOLTAGE</small><h1 id="state">Connecting</h1>
<p id="note">Waiting for telemetry.</p><p id="timing" hidden></p></header>
<section><dl>
<dt>AS5600</dt><dd id="angle">—</dd>
<dt>GPIO39 / 36</dt><dd id="sense">—</dd>
<dt>Travel / sweep</dt><dd id="travel">—</dd>
<dt>Jog peak Δ39 / Δ36</dt><dd id="peak">—</dd>
<dt>Peak |A| + |B| (est.)</dt><dd id="sum">—</dd>
<dt>Longest ADC gap</dt><dd id="gap">—</dd>
<dt>Jog time</dt><dd id="time">—</dd>
</dl></section>
<section id="controls" hidden><small id="link">Connecting controls</small>
<p>Secure the unloaded drive. Keep clear and keep a hand at the supply cutoff. Release to stop.</p>
<button id="arm" disabled>Arm M0</button><button id="hold" disabled>Hold to jog</button>
<button id="stop">Stop</button></section>
<script>
const el=id=>document.getElementById(id);
const show=(id,v)=>el(id).textContent=v;
let pointer=null,last=0,stamp=-1,arming=false,armedHere=false,generation=0;
let socket=null,retry=0,pressed=0;
const connected=()=>socket?.readyState===WebSocket.OPEN;
function connect(){
  const ws=new WebSocket('ws://'+location.host+'/jog');
  socket=ws;
  ws.onmessage=e=>{
    if(socket!==ws)return;
    if(!arming || e.data!=='ARM')return stop('WS_ERROR');
    arming=false;armedHere=true;
  };
  ws.onclose=()=>{
    if(socket!==ws)return;
    socket=null;retry=performance.now()+1000;
    el('arm').disabled=el('hold').disabled=true;
    if(arming || armedHere || pointer!==null)stop('WS_CLOSED');
  };
}
function stop(reason){
  ++generation;pointer=null;arming=armedHere=false;el('hold').disabled=true;
  if(connected())try{socket.send('STOP '+reason)}catch{}
  // Use an independent path even if the WebSocket is stalled or closing.
  fetch('/bench',{method:'POST',headers:{'X-Action':'STOP','X-Stop':reason},
    redirect:'error',keepalive:true}).catch(()=>{});
}
el('stop').onclick=()=>stop('BUTTON');
el('arm').onclick=()=>{
  if(!connected() || document.hidden || performance.now()-last>350)return;
  arming=el('arm').disabled=true;
  const request=++generation;
  try{socket.send('ARM')}catch{return stop('WS_ERROR')}
  setTimeout(()=>{if(arming && request===generation)stop('ARM_TIMEOUT')},1000);
};
function pulse(request){
  if(pointer===null || request!==generation)return;
  if(document.hidden)return stop('HIDDEN');
  const now=performance.now();
  if(now-last>350)return stop('STALE_VIEW');
  if(!connected())return stop('WS_CLOSED');
  if(socket.bufferedAmount)return stop('WS_BACKLOG');
  if(pressed===null)pressed=now;
  try{socket.send('H'+Math.floor(now-pressed))}catch{return stop('WS_ERROR')}
  setTimeout(()=>pulse(request),35);
}
el('hold').oncontextmenu=e=>e.preventDefault();
el('hold').onpointerdown=e=>{
  if(!e.isPrimary || e.button!==0 || !armedHere || pointer!==null || el('hold').disabled)return;
  e.currentTarget.setPointerCapture(e.pointerId);
  pointer=e.pointerId;pressed=null;pulse(generation);
};
for(const name of ['pointerup','pointercancel','lostpointercapture'])
  window.addEventListener(name,e=>{if(e.pointerId===pointer)stop(name.toUpperCase())},true);
for(const name of ['blur','pagehide'])
  window.addEventListener(name,()=>{if(pointer!==null)stop(name.toUpperCase())},true);
document.addEventListener('visibilitychange',()=>{if(document.hidden && (arming||armedHere))stop('HIDDEN')});
function offline(){
  if(pointer!==null || arming || armedHere)stop('TELEMETRY');
  ++generation;el('controls').hidden=true;el('timing').hidden=true;
  show('state','Offline');show('note','Check the drive locally. Cut motor power if connected.');
  for(const id of ['angle','sense','travel','peak','sum','gap','time'])show(id,'—');
}
async function poll(){
  try{
    const r=await fetch('/telemetry',{cache:'no-store',signal:AbortSignal.timeout(250)});
    if(!r.ok)throw Error();
    const s=await r.json();
    if(s.mode!=='4A' || s.ms===stamp)throw Error();
    if(s.ms<stamp){
      ++generation;pointer=null;arming=armedHere=false;
      const old=socket;socket=null;old?.close();
    }
    if(!['READY','ARMED','HOLDING','RUNNING'].includes(s.state))armedHere=false;
    stamp=s.ms;last=performance.now();
    show('state',s.state.replaceAll('_',' '));
    const stopped=s.state==='STOPPED' && s.stop_reason;
    el('timing').hidden=!s.limit_us && !stopped;
    if(stopped)show('timing','Stop request · '+s.stop_reason.replaceAll('_',' '));
    if(s.limit_us)show('timing',s.fault_stage+' · '+s.fault_us+' µs measured · '+s.limit_us+' µs limit');
    show('note',s.locked?'Read only · No PWM. Keep all motor leads disconnected.':
      (s.bus_upper_mv/1000).toFixed(2)+' V bus bound · '+(s.ceiling_uv/1000).toFixed(1)+' mV command cap. No phase current regulation.');
    const degrees=v=>(v*360/4096).toFixed(1)+'°';
    show('angle',s.field==='OK'?degrees(s.raw):'Invalid');
    show('sense',s.mv39+' / '+s.mv36+' mV');
    show('travel',s.locked?'—':degrees(s.travel)+' / '+degrees(s.sweep));
    show('peak',s.locked?'—':s.peak_delta_mv.join(' / ')+' mV');
    show('sum',s.locked||!s.max_pair_us?'—':s.peak_sum_ma+' mA');
    show('gap',s.locked||!s.max_pair_us?'—':s.max_pair_us+' µs');
    show('time',s.locked?'—':Math.floor(s.elapsed_us/1000)+' ms');
    el('controls').hidden=s.locked || !['READY','ARMED','HOLDING','RUNNING'].includes(s.state);
    if(!s.locked && s.state==='READY' && !socket && performance.now()>=retry)connect();
    show('link',connected()?'WebSocket connected · 750 ms max':'Connecting controls');
    el('arm').disabled=!connected() || s.state!=='READY' || arming || armedHere;
    el('hold').disabled=!connected() || !armedHere || !['ARMED','HOLDING','RUNNING'].includes(s.state);
    if(pointer!==null && el('hold').disabled)stop('STATE_CHANGE');
  }catch{offline()}
  setTimeout(poll,85);
}
setInterval(()=>{if(performance.now()-last>400)offline()},100);
poll();
</script></html>)HTML";
}  // namespace stage4
