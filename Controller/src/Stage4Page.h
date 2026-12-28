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
#again a{float:right;color:#006954;font-weight:600}
#reset{margin-top:12px;background:#142e3a}#reset:disabled{opacity:.55}
#hold{-webkit-touch-callout:none;-webkit-user-select:none}
@media(max-height:920px){body{margin:8px auto;font-size:15px}header,section{padding:12px;margin:8px 0}
h1{font-size:24px;margin-top:4px}p{margin-top:6px}dt,dd{padding:6px 0}button{padding:12px;margin-top:8px}}
</style>
<header><small>J65 &nbsp; / &nbsp; STAGE 4A &nbsp; / &nbsp; M0 ROTATION</small><h1 id="state">Connecting</h1>
<p id="note">Waiting for telemetry.</p><p id="timing" hidden></p></header>
<section id="controls" hidden><small id="link">Connecting controls</small>
<p>Secure the unloaded drive. Keep clear and keep a hand at the supply cutoff. Hold for 0.4 s to start. Release to stop.</p>
<button id="hold" disabled>Hold to rotate M0</button>
<button id="stop">Stop</button></section>
<section><dl>
<dt>AS5600</dt><dd id="angle">—</dd>
<dt>GPIO39 / 36</dt><dd id="sense">—</dd>
<dt>Hold deviations</dt><dd id="bias">—</dd>
<dt>Commutation</dt><dd id="phase">—</dd>
<dt>Motor travel</dt><dd id="travel">—</dd>
<dt>After startup</dt><dd id="run">—</dd>
<dt>First motion</dt><dd id="onset">—</dd>
<dt>Clarke magnitude / target</dt><dd id="feedback">—</dd>
<dt>Peak raw / median</dt><dd id="sum">—</dd>
<dt>Command / peak</dt><dd id="cmd">—</dd>
<dt>Longest ADC gap</dt><dd id="gap">—</dd>
<dt>Oldest angle / read</dt><dd id="age">—</dd>
<dt>Drive time</dt><dd id="time">—</dd>
</dl></section>
<section id="again" hidden><a id="save">Save log</a><small id="trial"></small>
<p id="result">Output disabled. Reset repeats the stationary checks.</p>
<button id="reset" disabled>Reset test</button></section>
<section id="history" hidden>
<a href="/history.jsonl" download="j65-results.jsonl">Download controller history</a>
</section>
<button id="backup" hidden>Download browser backup</button>
<script>
const el=id=>document.getElementById(id);
const show=(id,v)=>el(id).textContent=v;
let pointer=null,last=0,stamp=-1,generation=0;
let socket=null,retry=0,pressed=0;
let ackAt=0,sentAt=0;
let attempt=null,resetting=false,logged=null;
const backupPrefix='j65-result:';
function backupKeys(){
  return Object.keys(localStorage).filter(k=>k.startsWith(backupPrefix)).sort();
}
try{el('backup').hidden=!backupKeys().length}catch{}
el('backup').onclick=()=>{
  const records=backupKeys().map(k=>localStorage.getItem(k)+'\n');
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob(records,{type:'application/x-ndjson'}));
  a.download='j65-browser-results.jsonl';a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
function detach(){
  ++generation;pointer=null;pressed=null;
  const old=socket;socket=null;old?.close();
  el('hold').disabled=true;
}
el('reset').onclick=async()=>{
  if(resetting || el('reset').disabled || pointer!==null)return;
  resetting=true;el('reset').disabled=true;
  detach();
  const id=attempt;
  show('result','Waiting for stationary checks…');
  try{
    const r=await fetch('/bench',{method:'POST',headers:{'X-Action':'RESET','X-Attempt':String(id)},
      redirect:'error',signal:AbortSignal.timeout(2000)});
    if(!r.ok)throw Error();
  }catch{
    if(attempt===id){
      resetting=false;
      show('result','Reset unconfirmed. Check the controller state.');
    }
  }
};
const connected=()=>socket?.readyState===WebSocket.OPEN;
function connect(){
  const ws=new WebSocket('ws://'+location.hostname+':81/rotate-current');
  socket=ws;
  ws.onmessage=({data})=>{
    if(socket!==ws || pointer===null || pressed===null || !/^H\d+$/.test(data))return;
    // Credit the phone's original send time, never the arrival of a delayed echo.
    const sent=pressed+Number(data.slice(1));
    if(sent<=sentAt && sent>ackAt)ackAt=sent;
  };
  ws.onclose=()=>{
    if(socket!==ws)return;
    socket=null;retry=performance.now()+1000;
    el('hold').disabled=true;
    if(pointer!==null)stop('WS_CLOSED');
  };
}
function stop(reason){
  ++generation;pointer=null;el('hold').disabled=true;
  if(connected())try{socket.send('STOP '+reason)}catch{}
  // Use an independent path even if the WebSocket is stalled or closing.
  fetch('/bench',{method:'POST',headers:{'X-Action':'STOP','X-Stop':reason},
    redirect:'error',keepalive:true}).catch(()=>{});
}
el('stop').onclick=()=>stop('BUTTON');
function pulse(request){
  if(pointer===null || request!==generation)return;
  if(document.hidden)return stop('HIDDEN');
  const now=performance.now();
  if(!connected())return stop('WS_CLOSED');
  if(pressed===null){
    if(now-last>350)return stop('STALE_VIEW');
    pressed=now;ackAt=0;
  }else if(now-Math.max(pressed,ackAt)>350)return stop('WS_ACK');
  if(socket.bufferedAmount){
    // Skip one queued beat instead of building a backlog. Never replay it.
    if(now-sentAt>=100)return stop('WS_BACKLOG');
  }else{
    sentAt=now;
    try{socket.send('H'+Math.floor(now-pressed)+'@'+attempt)}catch{return stop('WS_ERROR')}
  }
  setTimeout(()=>pulse(request),25);
}
el('hold').oncontextmenu=e=>e.preventDefault();
el('hold').onpointerdown=e=>{
  if(!e.isPrimary || e.button!==0 || pointer!==null || el('hold').disabled)return;
  e.currentTarget.setPointerCapture(e.pointerId);
  pointer=e.pointerId;pressed=null;pulse(generation);
};
for(const name of ['pointerup','pointercancel','lostpointercapture'])
  window.addEventListener(name,e=>{if(e.pointerId===pointer)stop(name.toUpperCase())},true);
for(const name of ['blur','pagehide'])
  window.addEventListener(name,()=>{if(pointer!==null)stop(name.toUpperCase())},true);
document.addEventListener('visibilitychange',()=>{if(document.hidden && pointer!==null)stop('HIDDEN')});
function offline(fatal=false){
  if(!fatal && pointer!==null && connected() && pressed!==null &&
     performance.now()-Math.max(pressed,ackAt)<=350){
    show('state','Telemetry delayed');
    show('note','Release to stop. Live measurements unavailable.');
    clearReadings();
    return;
  }
  if(pointer!==null)stop('TELEMETRY');
  ++generation;el('controls').hidden=true;el('timing').hidden=true;el('again').hidden=true;
  el('reset').disabled=true;
  show('state','Offline');show('note','Check the drive locally. Cut motor power if connected.');
  clearReadings();
}
function clearReadings(){
  for(const id of ['angle','sense','bias','phase','travel','run','onset','feedback','sum','cmd','gap','age','time'])show(id,'—');
}
async function poll(){
  try{
    const r=await fetch('/telemetry',{cache:'no-store',signal:AbortSignal.timeout(250)});
    if(!r.ok)throw Error();
    const s=await r.json();
    if(s.mode!=='4A' || s.test!=='rotation' || !Number.isInteger(s.target_clarke_ma) ||
       !Number.isFinite(s.ms))return offline(true);
    if(s.ms===stamp)throw Error();
    if(s.ms<stamp || s.attempt!==attempt){
      detach();attempt=s.attempt;resetting=false;logged=null;
    }
    stamp=s.ms;last=performance.now();
    show('state',s.state.replaceAll('_',' '));
    const stopped=s.state==='STOPPED' && s.stop_reason;
    const bias=s.state==='BIAS' && s.hold_adc;
    el('timing').hidden=!s.limit_us && !stopped && !bias;
    if(bias)show('timing','Hold at '+((bias.last_bias_us||bias.us)/1000).toFixed(1)+' ms · GPIO39 / 36 deviation '+(bias.last_bias_delta_mv||bias.delta_mv).join(' / ')+' mV');
    if(stopped)show('timing','Stop request · '+s.stop_reason.replaceAll('_',' '));
    if(s.limit_us)show('timing',s.fault_stage+' · '+s.fault_us+' µs measured · '+s.limit_us+' µs limit');
    show('note',s.locked?'Read only · No PWM. Keep all motor leads disconnected.':
      (s.bus_upper_mv/1000).toFixed(2)+' V bus bound · '+(s.ceiling_uv/1000).toFixed(0)+' mV cap · '+
      s.trip_ma+' mA estimated sum trip · '+s.lease_ms+' ms link timeout');
    const degrees=v=>(v*360/4096).toFixed(1)+'°';
    show('angle',s.field==='OK'?degrees(s.raw):'Invalid');
    show('sense',s.mv39+' / '+s.mv36+' mV');
    show('bias',String(s.bias_excursions||0));
    show('phase',s.phase_direction?'Encoder · '+(s.phase_error_mrad*.18/Math.PI).toFixed(1)+'° error':
      (s.state==='RUNNING'?'Acquiring':'—'));
    show('travel',s.locked?'—':degrees(s.travel));
    show('run',s.elapsed_us<s.startup_ms*1000?'—':degrees(s.run_counts)+' · '+s.windows_done+'/6');
    show('onset',s.onset_us?(s.onset_uv/1000).toFixed(2)+' mV · '+s.onset_ma+' mA':'—');
    show('feedback',s.locked?'—':s.feedback_ma+' / '+s.target_clarke_ma+' mA');
    show('sum',s.locked||!s.max_pair_us?'—':s.peak_sum_ma+' / '+s.peak_median_ma+' mA');
    show('cmd',s.locked?'—':[s.command_uv,s.peak_command_uv].map(x=>(x/1000).toFixed(2)).join(' / ')+' mV');
    show('gap',s.locked||!s.max_pair_us?'—':s.max_pair_us+' µs');
    show('age',s.max_angle_age_us?s.max_angle_age_us+' / '+s.read_at_max_us+' µs':'—');
    show('time',s.locked?'—':Math.floor(s.elapsed_us/1000)+' ms');
    const ended=!s.locked && s.can_reset===true && Number.isInteger(attempt) && s.command_uv===0;
    el('again').hidden=!ended;
    el('reset').disabled=!ended || resetting;
    el('history').hidden=!s.history_ready || !s.inhibited || s.state==='HOLDING';
    if(ended && logged!==attempt){
      detach();logged=attempt;
      show('trial','ATTEMPT '+attempt);
      let message='Controller storage unavailable. Save the log before resetting.';
      if(s.archived)message='Output disabled. Result saved on controller.';
      else if(s.boot)try{
        const key=backupPrefix+s.boot+':'+attempt;
        if(!localStorage.getItem(key))localStorage.setItem(key,JSON.stringify(s));
        el('backup').hidden=false;
        message='Controller storage unavailable. Saved in this browser only.';
      }catch{}
      show('result',message);
      const link=el('save');
      if(link.href)URL.revokeObjectURL(link.href);
      link.href=URL.createObjectURL(new Blob([JSON.stringify(s)+'\n'],{type:'application/json'}));
      link.download='jog-'+Date.now()+'.jsonl';
    }
    el('controls').hidden=s.locked || !['READY','HOLDING','RUNNING'].includes(s.state);
    if(!s.locked && s.state==='READY' && !socket && performance.now()>=retry)connect();
    show('link',connected()?'Target '+s.target_rpm+' rpm · '+(s.duration_ms/1000).toFixed(1)+' s max':'Connecting controls');
    el('hold').disabled=!connected() || (s.state!=='READY' &&
      !(pointer!==null && ['HOLDING','RUNNING'].includes(s.state)));
    if(pointer!==null && el('hold').disabled)stop('STATE_CHANGE');
  }catch{offline()}finally{setTimeout(poll,pointer===null?100:180)}
}
setInterval(()=>{if(performance.now()-last>400)offline()},100);
poll();
</script></html>)HTML";
}  // namespace stage4
