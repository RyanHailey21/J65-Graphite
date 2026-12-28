#pragma once

namespace stage2 {
// Embedded in flash so the AP needs neither internet access nor a filesystem.
constexpr char PAGE[] = R"HTML(<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>J65 · Motor telemetry</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#eef1f3;color:#182833;font:15px system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(950px,94%);margin:24px auto}header,footer,.line{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
header{border-bottom:1px solid #bdc9cd;padding-bottom:18px}
h1{font-size:20px;margin:0;letter-spacing:-.5px}h1 b{background:#192f3b;color:white;margin-right:12px;padding:6px 10px;border-radius:5px}
h1 b:before{content:"";display:inline-block;width:5px;height:14px;background:#ff995d;transform:skew(-18deg);margin-right:7px}
h2,small,footer{font:600 12px/1.5 ui-monospace,Consolas,monospace;letter-spacing:1px;text-transform:uppercase;color:#536975;margin:0}
#link,#field{border-radius:5px;font-weight:600;padding:5px 10px;font-size:14px;background:#fff0db;color:#834311}
#link.live,#field.ok{background:#d5f2e9;color:#006954}
#link:before{content:"";display:inline-block;background:currentColor;border-radius:50%;width:8px;height:8px;margin-right:7px}
.grid{display:grid;grid-template-columns:43% 1fr;gap:14px;margin:18px 0}
section{background:white;border-radius:14px;border:1px solid #d6dfe1;padding:22px;min-width:0}
.dial{grid-row:span 2;background:#142e3a;color:white;border:none;display:flex;flex-direction:column;justify-content:space-between}
.dial small,.dial h2{color:#a4bec8}
svg{display:block;width:min(100%,340px);margin:5px auto}
#angle{font-size:36px;letter-spacing:-1px;font-weight:600;fill:white}
#needle{fill:#ff995d}#arc{stroke:#ff995d}
.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:18px 0 10px}
strong{display:block;font-size:clamp(19px,3vw,28px);letter-spacing:-.8px;font-weight:600;overflow-wrap:anywhere}
p{color:#526971;line-height:1.45;font-size:14px;margin:12px 0 0}
#tip{min-height:42px}#bad.warn{color:#b75112}
#bench{margin-bottom:14px;border-left:5px solid #db782d}
#bench .metrics{grid-template-columns:1fr 1fr}
#bench strong{font-size:20px}
#lock{color:#914011;font-weight:700}
.row{border-bottom:1px solid #dbe2e4;padding:15px 0;display:grid;grid-template-columns:1fr 1fr 1.35fr;align-items:center;gap:5px}
.row span{text-align:right;font:14px ui-monospace,Consolas,monospace}
.row b{color:#007869}.row:nth-child(3) b{color:#305d9a}
.row strong{font-size:22px;text-align:right}
footer{letter-spacing:.4px}
@media(max-width:700px){.grid{grid-template-columns:1fr;gap:10px;margin:12px 0}section{padding:16px}
svg{width:min(100%,245px)}h1{font-size:17px}main{margin:16px auto}h1 b{margin-right:5px}
header{padding-bottom:12px}small,h2,footer{font-size:11px}.row strong{font-size:19px}.row span{font-size:12px}#tip{min-height:0}}
</style>
<main>
<header><h1><b>J65</b> Motor telemetry</h1><span id="link" role="status">Connecting</span></header>
<div class="grid">
<section class="dial">
<div class="line"><h2>Motor angle</h2><small>AS5600</small></div>
<svg viewBox="0 0 310 310" role="img" aria-label="Single-turn motor angle">
<circle cx="155" cy="155" r="122" fill="none" stroke="#385461" stroke-width="6"/>
<circle id="arc" cx="155" cy="155" r="122" fill="none" stroke-width="6" transform="rotate(-90 155 155)" pathLength="4096" stroke-dasharray="0 4096"/>
<g id="ticks" stroke="#84a3b1"></g>
<g text-anchor="middle" fill="#acc6d0" font-size="12">
<text x="155" y="18">0°</text><text x="295" y="159">90°</text>
<text x="155" y="303">180°</text><text x="16" y="159">270°</text>
<text x="155" y="163" id="angle">—</text>
<text x="155" y="190" letter-spacing="2" font-size="10">SINGLE TURN</text></g>
<path id="needle" d="M148 52 L155 33 L162 52 Z" visibility="hidden"/>
</svg>
<div class="line"><small>Raw count</small><span><b id="raw">—</b> / 4095</span></div>
</section>
<section>
<div class="line"><h2>Magnetic field</h2><span id="field" role="status">Waiting</span></div>
<div class="metrics">
<div><small>Magnitude</small><strong id="mag">—</strong></div>
<div><small>AGC</small><strong id="agc">—</strong></div>
<div><small>Bad since boot</small><strong id="bad">—</strong></div>
</div>
<div class="line"><small>Failed / attempted this window</small><b id="faults">—</b></div>
<p id="tip">Waiting for a reading from the controller.</p>
</section>
<section>
<div class="line"><h2>Sense inputs · <span style="text-transform:none">mV</span></h2><small>Mean / min–max</small></div>
<div class="row"><b>GPIO39</b><strong id="v39">—</strong><span id="r39">—</span></div>
<div class="row"><b>GPIO36</b><strong id="v36">—</strong><span id="r36">—</span></div>
<p>Ten samples per window. These voltages are uncalibrated. Keep both motors disconnected.</p>
</section>
</div>
<section id="bench" hidden>
<div class="line"><h2>Stage 3 · M0 commissioning</h2><span id="lock">Output locked · No PWM</span></div>
<div class="metrics">
<div><small>Simulated FOC test</small><strong id="foc">—</strong></div>
<div><small>Sense reference</small><strong id="bias">—</strong></div>
<div><small>GPIO39 · nominal</small><strong id="ma39">—</strong><span id="z39"></span></div>
<div><small>GPIO36 · nominal</small><strong id="ma36">—</strong><span id="z36"></span></div>
</div>
<p id="reason"></p>
</section>
<footer><span id="stage">Read only · No PWM</span><span>Uptime &nbsp;<b id="up">—</b></span></footer>
</main>
<script>
const el=id=>document.getElementById(id);
const put=(id,value)=>{el(id).textContent=value??'—'};
for(let i=0;i<72;i++){
  const tick=document.createElementNS('http://www.w3.org/2000/svg','path');
  tick.setAttribute('d',i%6?'M155 43v5':'M155 43v12');
  tick.setAttribute('transform','rotate('+5*i+' 155 155)');
  el('ticks').append(tick);
}
const tips={
  OK:'Field in range. Magnitude and gain are raw sensor values.',
  I2C_ERROR:'Encoder read failed. Check power and SDA/SCL. Disconnect power before changing wires.',
  NO_MAGNET:'No magnet detected. Check the carrier and gap with power off.',
  WEAK:'Weak field. Check the magnet gap and alignment with power off.',
  STRONG:'Strong field. Check the magnet gap with power off.',
  INVALID_FIELD:'Conflicting field flags. Inspect the sensor with power off.'
};
const reasons={
  CHECK_RAILS:'Sense voltage outside the screening range. Expected on USB alone with the MKS unpowered.',
  RAIL_FAULT:'Sense input went out of range after settling. Disconnect power and inspect before reset.',
  CHECK_ENCODER:'A valid encoder reading is required for a stationary reference.',
  CHECK_BIAS:'Check the amplifier supply and bias with a meter. Keep the motor unplugged.',
  HOLD_STILL:'Hold the rotor still for two seconds with all motor leads disconnected.',
  SETTLING:'Collecting 200 stationary samples. Keep the motor disconnected.',
  NOISY:'The input varied by more than 100 mV. Inspect the supply and wiring.',
  GAP:'Sampling paused. Collecting a new reference.',
  EXCURSION:'Large voltage change. Disconnect power and inspect the circuit before resetting.',
  REFERENCE:'Changes relative to the no-load reference assume 10 mΩ and gain 50. Phase mapping and polarity are unverified.'
};
function draw(s){
  if(s){
    el('bench').hidden=s.stage!==3;
    put('stage','Stage '+(s.stage??2)+' · Read only · No PWM');
  }
  if(!el('bench').hidden){
    put('foc',s?(s.foc_test?'Passed':'Failed'):null);
    put('bias',s?.sense?.replaceAll('_',' '));
    put('reason',s?reasons[s.sense]:'Waiting for fresh measurements.');
    [39,36].forEach((pin,i)=>{
      put('ma'+pin,s?.nominal_ma?s.nominal_ma[i]+' mA':null);
      put('z'+pin,s?.offset_mv?'Reference '+s.offset_mv[i]+' mV':'');
    });
  }
  const valid=s?.field==='OK' && !s.failed && Number.isInteger(s.raw) && s.raw>=0 && s.raw<4096;
  const degrees=valid?s.raw*360/4096:0;
  put('link',s?'Live':'Offline');
  el('link').className=s?'live':'';
  put('angle',valid?degrees.toFixed(1)+'°':null);
  put('raw',valid?s.raw:null);
  el('needle').setAttribute('visibility',valid?'visible':'hidden');
  el('needle').setAttribute('transform','rotate('+degrees+' 155 155)');
  el('arc').setAttribute('stroke-dasharray',(valid?s.raw:0)+' 4096');
  put('field',s?s.field.replaceAll('_',' '):'No data');
  el('field').className=valid?'ok':'';
  put('tip',s?tips[s.field]:'No fresh data. Check power and the J65 Wi-Fi connection. Retrying automatically.');
  put('mag',s?.magnitude);put('agc',s?.agc);put('bad',s?.bad_samples);
  put('faults',s?.attempts!=null?s.failed+' / '+s.attempts:null);
  el('bad').className=s?.bad_samples?'warn':'';
  for(const pin of [39,36]){
    const v=s?.['mv'+pin];
    put('v'+pin,v?.[0]);put('r'+pin,v?v[1]+'–'+v[2]:null);
  }
  const t=Math.floor(s?.ms/1000);
  put('up',s?[Math.floor(t/3600),Math.floor(t/60)%60,t%60].map(n=>String(n).padStart(2,'0')).join(':'):null);
}
let lastMs=-1,lastUpdate=0;
async function poll(){
  const ac=new AbortController(),timer=setTimeout(()=>ac.abort(),1100);
  try{
    const res=await fetch('/telemetry',{signal:ac.signal,cache:'no-store'});
    if(!res.ok)throw Error();
    const s=await res.json();
    if(!Number.isSafeInteger(s.ms)||!Object.hasOwn(tips,s.field))throw Error();
    if(s.ms!==lastMs){
      draw(s);
      lastMs=s.ms;lastUpdate=Date.now();
    }
  }catch{ /* The freshness timer also covers frozen and repeat samples. */ }
  finally{clearTimeout(timer);setTimeout(poll,120)}
}
function expire(){
  if(Date.now()-lastUpdate>1500)draw(null);
}
lastUpdate=Date.now();
setInterval(expire,250);
document.addEventListener('visibilitychange',expire);
poll();
</script>
</html>)HTML";
}  // namespace stage2
