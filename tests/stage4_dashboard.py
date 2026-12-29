"""Offline Chrome test for the embedded Stage 4A page. No hardware access."""
from pathlib import Path
from playwright.sync_api import sync_playwright

PAGE = Path(__file__).resolve().parents[1] / "Controller/src/Stage4Page.h"


def exercise(browser, event, source=PAGE):
    html = source.read_text(encoding="utf8").split('R"HTML(')[1].split(')HTML"')[0]
    tab = browser.new_page(viewport={"width": 370, "height": 675})
    tab.route("**/*", lambda route: route.abort())
    errors = []
    tab.on("pageerror", lambda exc: errors.append(str(exc)))
    tab.clock.install()
    tab.clock.pause_at(tab.evaluate("new Date(Date.now()+1000).toISOString()"))
    tab.evaluate("""() => {
      window.calls=[];window.stops=[];window.connections=0;
      const storage={};
      Object.defineProperty(window,'localStorage',{value:Object.assign(storage,{
        getItem:k=>storage[k],setItem:(k,v)=>storage[k]=v})});
      let state='READY', reason='', attempt=1;
      window.finish=(result='STALL')=>{state=result};
      window.resets=[];
      window.WebSocket=class {
        static OPEN=1;
        constructor(url){
          if(!url.endsWith(window.jointTest?':81/joint':':81/rotate-current'))throw Error(url);
          window.channel=this;
          connections++;this.bufferedAmount=0;this.readyState=1;
        }
        send(msg){
          if(msg.startsWith('H')){
            if(!msg.endsWith('@'+attempt))throw Error('stale hold');
            msg=msg.split('@')[0];
          }
          calls.push([msg,performance.now()]);
          if(msg.startsWith('H')){
            if(state==='READY')state='HOLDING';
            if(state==='HOLDING' && Number(msg.slice(1))>=400)state='RUNNING';
            if(!window.noAck)setTimeout(()=>this.onmessage({data:msg}),window.echoDelay||10);
          }
          else if(msg.startsWith('STOP '))state='STOPPED';
          else throw Error(msg);
        }
        close(){this.readyState=3;this.onclose()}
      };
      window.fetch=async(url,opts)=>{
        if(url==='/telemetry' && window.drop)throw Error('missed display poll');
        if(url==='/telemetry')return {ok:true,json:async()=>({
          mode:'4A',test:'rotation',lease_ms:250,ms:Date.now(),state,stop_reason:reason,peak_delta_mv:[0,0],
          attempt,can_reset:['STALL','STOPPED','LINK_LOST'].includes(state),
          boot:"0123456789abcdef",history_ready:!window.noStorage,history_count:20,history_total:1441792,
          history_free:window.full?4096:1228800,inhibited:state!=='RUNNING',archived:state==='STALL',
          phase_direction:state==='STALL'?1:0,lead_mrad:1571,zero_mrad:3142,request_mv:315,feedforward_mv:151,assist_mv:0,
          field:'OK',raw:1254,locked:false,
          bus_upper_mv:12300,ceiling_uv:760000,elapsed_us:6000000,travel:400,duration_ms:14400,
          step_rpm:50,target_rpm:300,cruise_mhz:35000,startup_ms:1900,run_counts:384,windows_done:2,
          reference_mrpm:100000,measured_mrpm:-99800,available_uv:440000,window_ms:1000,window_counts:[-3413,-6827,0,0,0,0],
          commutation:'encoder_zero_velocity_voltage_pi',control_period_us:500,watchdog_period_us:1000,alignment_mv:175,command_uv:['STALL','STOPPED','LINK_LOST'].includes(state)?0:281250,
          onset_us:1210000,onset_uv:47300,
          peak_command_uv:320600,max_loop_us:595
        })};
        if(url!=='/bench')throw Error('Unexpected URL');
        if(opts.headers['X-Action']==='RESET'){
          resets.push(opts.headers['X-Attempt']);
          state='CHECKING';attempt++;
          setTimeout(()=>state='READY',2000);
          return {ok:true};
        }
        stops.push(opts.headers['X-Action']);
        state='STOPPED';reason=opts.headers['X-Stop'];
        return {ok:true};
      };
    }""")
    if event=="position":
        tab.evaluate("""() => {
          window.jointTest=true;
          const request=window.fetch;
          let target=0;
          window.fetch=async(url,opts)=>{
            if(opts.headers?.['X-Action']==='HOME'){
              if(opts.headers['X-Attempt']!=='1')throw Error('bad attempt');
              target=Number(opts.headers['X-Degrees']);return {ok:true}
            }
            if(opts.headers?.['X-Action']==='RESET')target=0;
            const r=await request(url,opts);
            if(url!=='/telemetry')return r;
            const s=await r.json();
            return {ok:true,json:async()=>({...s,stage:5,mode:'5',ratio:60,test:'position',
              homed:!!target,can_home:!target,target_rpm:600,ceiling_uv:1360000,excursion_deg:target,
              long_deg:90,long_duration_ms:20000,cycle_ms:Math.abs(target)===90?20000:14400,
              peak_reference_mrpm:600000,peak_measured_mrpm:588900,
              position_mdeg:0,goal_deg:target,reached_us:0})}
          };
        }""")
    tab.set_content(html)
    tab.clock.run_for(100)
    tab.clock.run_for(5500)
    assert tab.evaluate("calls.length===0")
    if event=="position":
        assert tab.locator("#start").is_disabled()
        assert tab.locator("#home").is_enabled()
        assert tab.locator("#degrees").input_value()=="5"
        assert "14.4 s max" in tab.locator("#link").text_content()
        assert tab.locator("#storage").text_content()=="20 saved · 1200 / 1408 KiB free"
        tab.evaluate("window.full=true")
        tab.clock.run_for(300)
        assert "Low space" in tab.locator("#storage").text_content()
        tab.evaluate("window.noStorage=true")
        tab.clock.run_for(300)
        assert "unavailable" in tab.locator("#storage").text_content()
        assert tab.locator("#download").is_hidden()
        tab.evaluate("window.noStorage=false;window.full=false")
        assert "600 motor rpm" in tab.locator("#link").text_content()
        tab.locator("#degrees").select_option("-90")
        tab.clock.run_for(300)
        assert "20 s max" in tab.locator("#link").text_content()
        assert "90° arc" in tab.locator("#instructions").text_content()
        assert "set home with the motor off" in tab.locator("#instructions").text_content()
        tab.locator("#home").evaluate("e=>e.click()")
        tab.clock.run_for(300)
        assert tab.evaluate("calls.length===0")
        assert tab.locator("#start").is_enabled()
        assert "-90° → 0°" in tab.locator("#start").text_content()
        assert "90° arc" in tab.locator("#instructions").text_content()
        assert "Return to zero is automatic" in tab.locator("#instructions").text_content()
        assert tab.locator("#stop").bounding_box()["y"]+tab.locator("#stop").bounding_box()["height"]<=675
        tab.locator("#start").evaluate("e=>e.click()")
        tab.clock.run_for(850)
        assert tab.locator("#state").text_content()=="RUNNING"
        tab.locator("#stop").evaluate("e=>e.click()")
        tab.clock.run_for(400)
        assert tab.evaluate("stops[0]==='STOP'")
        tab.locator("#reset").evaluate("e=>e.click()")
        tab.clock.run_for(2600)
        assert tab.locator("#start").is_disabled() and tab.locator("#home").is_enabled()
        assert tab.locator("#degrees").input_value()=="5"
        assert "14.4 s max" in tab.locator("#link").text_content()
        assert "90° arc" not in tab.locator("#instructions").text_content()
        assert tab.evaluate("calls.filter(([m])=>m==='H0').length===1")
        assert not errors, errors
        tab.close()
        return
    assert "Velocity → voltage · 175 mV alignment · Encoder only · No current protection" in tab.locator("#note").text_content()
    assert "250 ms link timeout" in tab.locator("#note").text_content()
    assert tab.locator("#gap").text_content()=="595 µs"
    assert tab.locator("#sum,#feedback,#sense,#bias").count()==0
    assert tab.locator("#demand").text_content()=="—"
    assert tab.locator("#onset").text_content()=="47.30 mV"
    assert "50 → 300 rpm · 14.4 s" in tab.locator("#link").text_content()
    assert "100.0 / -99.8 rpm" in tab.locator("#speed").text_content()
    assert "440 mV" in tab.locator("#cap").text_content()
    assert "2/6" in tab.locator("#run").text_content()
    assert tab.locator("#cmd").text_content()=="281.25 / 320.60 mV"
    assert tab.locator("#start").is_enabled()
    assert not tab.locator("#reset").is_visible()
    box = tab.locator("#start").bounding_box()
    assert tab.locator("#stop").bounding_box()["y"]+tab.locator("#stop").bounding_box()["height"]<=675
    tab.mouse.move(box["x"] + 12, box["y"] + 12)
    tab.mouse.down()
    assert tab.evaluate("calls.length===0")
    tab.mouse.up()
    tab.clock.run_for(15)
    assert tab.locator("#start").is_disabled()
    tab.evaluate("document.getElementById('start').click()")
    assert tab.evaluate("calls.length===1 && calls[0][0]==='H0'")
    if event in ("reset", "lost"):
        tab.evaluate("finish('LINK_LOST')" if event=="lost" else "finish()")
        tab.clock.run_for(400)
        if event=="lost":
            assert 'Saved in this browser' in tab.locator("#result").text_content()
            assert tab.locator("#backup").is_visible()
            assert tab.evaluate("JSON.parse(localStorage.getItem('j65-result:0123456789abcdef:1')).state")== "LINK_LOST"
            assert tab.locator("#state").text_content()=="LINK LOST"
        else:
            assert tab.locator("#state").text_content()=="STALL"
            assert 'saved on controller' in tab.locator("#result").text_content()
            assert tab.locator("#history a").get_attribute("href")=="/history.jsonl"
            assert tab.locator("#ff").text_content()=="151 / 0 mV"
            assert tab.locator("#demand").text_content()=="315 mV"
            assert "Velocity PI · 90.0° lead · zero 180.0°" in tab.locator("#phase").text_content()
        assert tab.locator("#reset").is_visible() and not tab.locator("#start").is_visible()
        assert tab.locator("#save").get_attribute("href").startswith("blob:")
        before=tab.evaluate("calls.length")
        tab.evaluate("document.getElementById('reset').click()")
        tab.clock.run_for(500)
        assert tab.locator("#state").text_content()=="CHECKING"
        assert tab.locator("#phase").text_content()=="—"
        assert not tab.locator("#timing").is_visible()
        assert not tab.locator("#reset").is_visible()
        tab.clock.run_for(2300)
        assert tab.evaluate("connections===2 && resets.join()==='1' && !stops.length")
        assert tab.evaluate("calls.length")==before
        assert tab.locator("#start").is_enabled() and not errors
        tab.close()
        return
    if event == "other":
        tab.evaluate("window.dispatchEvent(new PointerEvent('pointerup',{pointerId:42}))")
        tab.evaluate("window.echoDelay=204")
    elif event == "hidden":
        tab.evaluate("Object.defineProperty(document,'hidden',{value:true});document.dispatchEvent(new Event('visibilitychange'))")
    elif event == "blur":
        tab.evaluate("window.dispatchEvent(new Event('blur'))")
    elif event == "disconnect":
        tab.evaluate("channel.close()")
    elif event == "backlog":
        tab.evaluate("channel.bufferedAmount=4")
    elif event == "brief":
        tab.evaluate("channel.bufferedAmount=4;setTimeout(()=>channel.bufferedAmount=0,45)")
    elif event == "telemetry":
        tab.evaluate("window.drop=true")
        tab.clock.run_for(700)
        assert tab.locator("#state").text_content()=="Telemetry delayed"
        assert tab.locator("#start").is_disabled() and tab.locator("#stop").is_visible()
        assert tab.locator("#angle").text_content()=="—"
        tab.evaluate("window.drop=false")
    elif event == "ack":
        tab.evaluate("window.noAck=true")
    if event != "early":
        tab.clock.run_for((14300 if event=="telemetry" else 15000) if event in ("telemetry","other","brief") else 600)
    if event in ("other","telemetry","brief","early"):
        assert tab.evaluate("stops.length===0")
        assert tab.locator("#start").is_disabled()
        tab.locator("#stop").click()
    tab.clock.run_for(300)
    calls = tab.evaluate("calls")
    assert tab.evaluate("connections===1 && JSON.stringify(stops)==='[\"STOP\"]'")
    detail = tab.locator("#timing").text_content()
    tab.close()
    assert not errors, errors
    return calls, detail


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        exercise(browser, "position")
        print("PASS Stage 5 home, signed selection, stop and reset")
        exercise(browser, "reset")
        exercise(browser, "lost")
        print("PASS reset after stall, no automatic restart")
        for event, reason in [("other","BUTTON"), ("telemetry","BUTTON"),
                              ("brief","BUTTON"), ("ack","WS_ACK"), ("disconnect","WS_CLOSED"),
                              ("backlog","WS_BACKLOG"), ("early","BUTTON"), ("blur","BLUR"), ("hidden","HIDDEN")]:
            calls, detail = exercise(browser, event)
            assert calls[0][0] == "H0"
            if event != "disconnect":
                assert calls.pop()[0] == "STOP " + reason
            assert reason.replace("_", " ") in detail, detail
            beats = [t for _,t in calls]
            assert all(msg == f"H{t-beats[0]}" for msg,t in calls)
            if event in ("other","telemetry","brief"):
                assert beats[-1]-beats[0] >= 14900
                assert max(b-a for a,b in zip(beats, beats[1:])) == (75 if event=="brief" else 25)
            elif event=="ack":
                assert beats[-1]-beats[0] == 350
            else:
                assert len(beats) == 1, calls
            print("PASS", event, len(beats), detail)
        browser.close()
