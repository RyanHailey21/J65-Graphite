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
#homeRow{margin-top:8px;display:flex;gap:8px}#homeRow[hidden]{display:none}
#home{margin:0}select{font:600 17px system-ui;border:1px solid #687d85;border-radius:8px;padding:8px;color:#142e3a;background:white}
#position{font-size:17px;font-weight:600;font-variant-numeric:tabular-nums}
#storage{display:block;margin:0 0 7px;font-weight:600;font-variant-numeric:tabular-nums}
#storage.low{color:#aa3426}#history a{color:#006954}
button:disabled{background:#687d85}#stop{background:#aa3426}
#again a{float:right;color:#006954;font-weight:600}
#reset{margin-top:12px;background:#142e3a}#reset:disabled{opacity:.55}
@media(max-height:920px){body{margin:8px auto;font-size:15px}header,section{padding:12px;margin:8px 0}
h1{font-size:24px;margin-top:4px}p{margin-top:6px}dt,dd{padding:6px 0}button{padding:12px;margin-top:8px}}
</style>
<header><small id="title">J65 &nbsp; / &nbsp; M0 BENCH</small><h1 id="state">Connecting</h1>
<p id="note">Waiting for telemetry.</p><p id="timing" hidden></p></header>
<section id="controls" hidden><small id="link">Connecting controls</small>
<p id="instructions">Secure the unloaded drive. Allow a full sweep. Keep clear and stay at the cutoff. Alignment moves both ways. Tap Start once and keep this page open. Tap Stop to end early.</p>
<div id="homeRow" hidden>
<select id="degrees" aria-label="Output target in degrees">
<option value="5">+5°</option><option value="-5">−5°</option>
<option value="15">+15°</option><option value="-15">−15°</option>
<option value="30">+30°</option><option value="-30">−30°</option>
<option value="90">+90°</option><option value="-90">−90°</option>
</select><button id="home" disabled>Set home here</button></div>
<p id="position" hidden></p>
<button id="start" disabled>Start test</button>
<button id="stop">Stop</button></section>
<section><dl>
<dt>AS5600</dt><dd id="angle">—</dd>
<dt>Commutation</dt><dd id="phase">—</dd>
<dt>Target / encoder</dt><dd id="speed">—</dd>
<dt id="peakLabel" hidden>Peak target / measured</dt><dd id="peaks" hidden>—</dd>
<dt>Voltage ceiling</dt><dd id="cap">—</dd>
<dt>Motor travel</dt><dd id="travel">—</dd>
<dt id="runLabel">After startup</dt><dd id="run">—</dd>
<dt>First motion</dt><dd id="onset">—</dd>
<dt>Feedforward / assist</dt><dd id="ff">—</dd>
<dt>Voltage request</dt><dd id="demand">—</dd>
<dt>Command / peak</dt><dd id="cmd">—</dd>
<dt>Longest loop gap</dt><dd id="gap">—</dd>
<dt>Oldest angle / read</dt><dd id="age">—</dd>
<dt>Drive time</dt><dd id="time">—</dd>
</dl></section>
<section id="again" hidden><a id="save">Save log</a><small id="trial"></small>
<p id="steps"></p>
<p id="result">Output disabled. Reset repeats the stationary checks.</p>
<button id="reset" disabled>Reset test</button></section>
<section id="history" hidden>
<span id="storage"></span><a id="download" href="/history.jsonl" download="j65-results.jsonl">Download controller history</a>
</section>
<button id="backup" hidden>Download browser backup</button>
<script>
const el=id=>document.getElementById(id);
const show=(id,v)=>el(id).textContent=v;
const rotationInstructions=el('instructions').textContent;
let joint=false;
let startedAt=null,last=0,stamp=-1,generation=0;
let socket=null,retry=0;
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
  ++generation;startedAt=null;
  const old=socket;socket=null;old?.close();
  el('start').disabled=true;
}
el('reset').onclick=async()=>{
  if(resetting || el('reset').disabled || startedAt!==null)return;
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
el('home').onclick=async()=>{
  if(el('home').disabled || startedAt!==null || performance.now()-last>350)return;
  el('home').disabled=true;
  try{
    const r=await fetch('/bench',{method:'POST',headers:{'X-Action':'HOME',
      'X-Attempt':String(attempt),'X-Degrees':el('degrees').value},
      redirect:'error',signal:AbortSignal.timeout(2000)});
    if(!r.ok)throw Error();
  }catch{show('position','Home unconfirmed. Check the drive.')}
};
const connected=()=>socket?.readyState===WebSocket.OPEN;
function connect(){
  const ws=new WebSocket('ws://'+location.hostname+':81/'+(joint?'joint':'rotate-current'));
  socket=ws;
  ws.onmessage=({data})=>{
    if(socket!==ws || startedAt===null || !/^H\d+$/.test(data))return;
    // Credit the phone's original send time, never the arrival of a delayed echo.
    const sent=startedAt+Number(data.slice(1));
    if(sent<=sentAt && sent>ackAt)ackAt=sent;
  };
  ws.onclose=()=>{
    if(socket!==ws)return;
    socket=null;retry=performance.now()+1000;
    el('start').disabled=true;
    if(startedAt!==null)stop('WS_CLOSED');
  };
}
function stop(reason){
  ++generation;startedAt=null;el('start').disabled=true;
  if(connected())try{socket.send('STOP '+reason)}catch{}
  // Use an independent path even if the WebSocket is stalled or closing.
  fetch('/bench',{method:'POST',headers:{'X-Action':'STOP','X-Stop':reason},
    redirect:'error',keepalive:true}).catch(()=>{});
}
el('stop').onclick=()=>stop('BUTTON');
function pulse(request,now=performance.now()){
  if(startedAt===null || request!==generation)return;
  if(document.hidden)return stop('HIDDEN');
  if(!connected())return stop('WS_CLOSED');
  if(now-Math.max(startedAt,ackAt)>350)return stop('WS_ACK');
  if(socket.bufferedAmount){
    // Skip one queued beat instead of building a backlog. Never replay it.
    if(now-sentAt>=100)return stop('WS_BACKLOG');
  }else{
    sentAt=now;
    try{socket.send('H'+Math.floor(now-startedAt)+'@'+attempt)}catch{return stop('WS_ERROR')}
  }
  setTimeout(()=>pulse(request),25);
}
el('start').onclick=()=>{
  if(startedAt!==null || el('start').disabled || document.hidden || !connected())return;
  const now=performance.now();
  if(now-last>350)return stop('STALE_VIEW');
  startedAt=now;ackAt=0;
  el('start').disabled=true;
  show('start','Starting…');
  pulse(++generation,now);
};
// Disabling the clicked button blurs that element. Only leaving the
// window itself should cancel the attempt.
for(const name of ['blur','pagehide'])
  window.addEventListener(name,()=>{if(startedAt!==null)stop(name.toUpperCase())});
document.addEventListener('visibilitychange',()=>{if(document.hidden && startedAt!==null)stop('HIDDEN')});
function offline(fatal=false){
  if(!fatal && startedAt!==null && connected() &&
     performance.now()-Math.max(startedAt,ackAt)<=350){
    show('state','Telemetry delayed');
    show('note','Tap Stop to end the test. Live measurements unavailable.');
    clearReadings();
    return;
  }
  if(startedAt!==null)stop('TELEMETRY');
  el('history').hidden=true;
  ++generation;el('controls').hidden=true;el('timing').hidden=true;el('again').hidden=true;
  el('reset').disabled=true;
  show('state','Offline');show('note','Check the drive locally. Cut motor power if connected.');
  clearReadings();
}
function clearReadings(){
  for(const id of ['position','peaks','angle','phase','speed','cap','travel','run','onset','ff','demand','cmd','gap','age','time','steps'])show(id,'—');
}
async function poll(){
  try{
    const r=await fetch('/telemetry',{cache:'no-store',signal:AbortSignal.timeout(250)});
    if(!r.ok)throw Error();
    const s=await r.json();
    const previousMode=joint;
    joint=s.stage===5 && s.mode==='5' && s.test==='position' && s.ratio===60;
    if((!joint && (s.mode!=='4A' || s.test!=='rotation')) || s.commutation!=='encoder_zero_velocity_voltage_pi' || !Number.isInteger(s.alignment_mv) ||
       !Number.isFinite(s.ms))return offline(true);
    if(s.ms===stamp)throw Error();
    if(s.ms<stamp || s.attempt!==attempt || previousMode!==joint){
      el('degrees').value='5';
      detach();attempt=s.attempt;resetting=false;logged=null;
    }
    stamp=s.ms;last=performance.now();
    show('title',joint?'J65   /   STAGE 5   /   M0 JOINT':'J65   /   STAGE 4A   /   M0 ROTATION');
    if(joint){
      const longMove=Math.abs(s.homed?s.excursion_deg:Number(el('degrees').value))===s.long_deg;
      const instruction=s.homed?
        'Alignment moves both ways. Return to zero is automatic. Keep this page open and stay at the cutoff.':
        'Secure the unloaded drive. Mark the current output angle as zero. Choose a target, then set home with the motor off.';
      show('instructions',(longMove?'Clear the full 90° arc and return path. ':'')+instruction);
      el('homeRow').hidden=s.homed;
      el('home').disabled=!s.can_home || s.state!=='READY' || !s.inhibited;
      el('position').hidden=false;
      show('position',s.homed?'Estimated '+(s.position_mdeg/1000).toFixed(2)+'°   /   Goal '+s.goal_deg+'°':'Home unset');
      show('runLabel','Outbound estimate');
      el('peaks').hidden=el('peakLabel').hidden=false;
      show('peaks',s.phase_direction?[s.peak_reference_mrpm,s.peak_measured_mrpm].map(v=>(v/1000).toFixed(1)).join(' / ')+' rpm':'—');
    }
    show('state',s.state==='HOLDING'?'STARTING':s.state.replaceAll('_',' '));
    if(previousMode && !joint){
      el('homeRow').hidden=el('position').hidden=el('peaks').hidden=el('peakLabel').hidden=true;
      show('instructions',rotationInstructions);
      show('runLabel','After startup');
    }
    const stopped=s.state==='STOPPED' && s.stop_reason;
    el('timing').hidden=!s.limit_us && !stopped;
    if(stopped)show('timing','Stop request · '+s.stop_reason.replaceAll('_',' '));
    if(s.limit_us)show('timing',s.fault_stage+' · '+s.fault_us+' µs measured · '+s.limit_us+' µs limit');
    show('note',s.locked?'Read only · No PWM. Keep all motor leads disconnected.':
      (s.bus_upper_mv/1000).toFixed(2)+' V bus bound · '+(s.ceiling_uv/1000).toFixed(0)+' mV max · '+
      (joint?'Joint → velocity → voltage · ':'Velocity → voltage · ')+s.alignment_mv+' mV alignment · '+
      'Encoder only · No current protection · '+s.lease_ms+' ms link timeout');
    const degrees=v=>(v*360/4096).toFixed(1)+'°';
    show('angle',s.field==='OK'?degrees(s.raw):'Invalid');
    const electrical=v=>(v*.18/Math.PI).toFixed(1)+'°';
    show('phase',s.phase_direction?'Velocity PI · '+electrical(s.lead_mrad)+' lead · zero '+electrical(s.zero_mrad):
      s.state==='RUNNING'?'Aligning · out and back':
      s.state.startsWith('ALIGN_')?'Probe '+s.probe_counts.join(' / ')+' counts':'—');
    show('travel',s.locked?'—':degrees(s.travel));
    show('speed',s.elapsed_us?[s.reference_mrpm,s.measured_mrpm].map(v=>(v/1000).toFixed(1)).join(' / ')+' rpm':'—');
    show('cap',s.elapsed_us?(s.available_uv/1000).toFixed(0)+' mV':'—');
    show('run',joint?(s.reached_us?(s.reached_mdeg/1000).toFixed(2)+'°':'—'):s.elapsed_us<s.startup_ms*1000?'—':degrees(s.run_counts)+' · '+s.windows_done+'/6');
    show('onset',s.onset_us?(s.onset_uv/1000).toFixed(2)+' mV':'—');
    show('ff',s.phase_direction?s.feedforward_mv+' / '+s.assist_mv+' mV':'—');
    show('demand',!s.phase_direction?'—':s.request_mv+' mV');
    show('cmd',s.locked?'—':[s.command_uv,s.peak_command_uv].map(x=>(x/1000).toFixed(2)).join(' / ')+' mV');
    show('gap',s.locked||!s.max_loop_us?'—':s.max_loop_us+' µs');
    show('age',s.max_angle_age_us?s.max_angle_age_us+' / '+s.read_at_max_us+' µs':'—');
    show('time',s.locked?'—':Math.floor(s.elapsed_us/1000)+' ms');
    const ended=!s.locked && s.can_reset===true && Number.isInteger(attempt) && s.command_uv===0;
    el('again').hidden=!ended;
    el('reset').disabled=!ended || resetting;
    el('history').hidden=s.locked || !Number.isInteger(s.history_count);
    el('download').hidden=!s.history_ready || !s.inhibited || s.state==='HOLDING';
    const measured=s.history_ready && s.history_total>0;
    const low=measured && s.history_free<s.history_total/10;
    el('storage').classList.toggle('low',!measured || low);
    show('storage',!s.history_ready?'Controller storage unavailable':
        s.history_count+' saved · '+(measured?Math.floor(s.history_free/1024)+' / '+
        Math.floor(s.history_total/1024)+' KiB free':'Space unknown')+
        (low?' · Low space. Sync logs while stopped.':''));
    if(ended && logged!==attempt){
      detach();logged=attempt;
      show('trial','ATTEMPT '+attempt);
      show('steps',joint?(s.excursion_deg?'Target '+s.excursion_deg+'° · Last estimate '+(s.position_mdeg/1000).toFixed(2)+'°':'Home unset'):s.windows_done?'Target → encoder rpm · '+s.window_counts.slice(0,s.windows_done).map(
        (n,i)=>s.step_rpm*(i+1)+' → '+(n*60000/(4096*s.window_ms)).toFixed(1)).join(' · '):'No completed plateau');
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
    const limit=joint && !s.homed && Math.abs(Number(el('degrees').value))===s.long_deg?s.long_duration_ms:(s.cycle_ms??s.duration_ms);
    show('link',connected()?(joint?'Up to '+s.target_rpm+' motor rpm · ':s.step_rpm+' → '+s.target_rpm+' rpm · ')+(limit/1000)+' s max':'Connecting controls');
    if(startedAt!==null && el('controls').hidden)stop('STATE_CHANGE');
    const busy=startedAt!==null || s.state==='HOLDING' || s.state==='RUNNING';
    el('start').disabled=busy || (joint && !s.homed) || !connected() || s.state!=='READY' || s.locked;
    show('start',busy?(s.state==='RUNNING'?'Test running':'Starting…'):joint?(s.homed?'Start '+s.excursion_deg+'° → 0°':'Start out and back'):'Start test');
  }catch{offline()}finally{setTimeout(poll,startedAt===null?100:180)}
}
setInterval(()=>{if(performance.now()-last>400)offline()},100);
poll();
</script></html>)HTML";
}  // namespace stage4
