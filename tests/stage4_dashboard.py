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
      window.finish=(result='CURRENT_LIMIT')=>{state=result};
      window.resets=[];
      window.WebSocket=class {
        static OPEN=1;
        constructor(url){
          if(!url.endsWith(':81/rotate-current'))throw Error(url);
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
          attempt,can_reset:['CURRENT_LIMIT','STOPPED','BIAS'].includes(state),
          boot:"0123456789abcdef",history_ready:true,inhibited:state!=='RUNNING',archived:state==='CURRENT_LIMIT',
          phase_direction:state==='CURRENT_LIMIT'?1:0,phase_error_mrad:100,
          bias_excursions:state==='BIAS'?2:0,
          hold_adc:state==='BIAS'?{us:4100,delta_mv:[0,1],last_bias_us:2100,last_bias_delta_mv:[51,-12]}:null,
          field:'OK',raw:1254,mv39:1631,mv36:1629,locked:false,
          bus_upper_mv:12300,ceiling_uv:360000,trip_ma:1200,elapsed_us:2500000,travel:400,duration_ms:7500,target_rpm:50,cruise_mhz:5833,startup_ms:1500,run_counts:384,windows_done:2,
          target_clarke_ma:470,control_period_us:0,watchdog_period_us:1000,raw_backoff_ma:800,feedback_ma:467,command_uv:['CURRENT_LIMIT','STOPPED','BIAS'].includes(state)?0:281250,
          onset_us:1210000,onset_uv:47300,onset_ma:98,
          peak_sum_ma:846,peak_median_ma:618,peak_command_uv:320600,max_pair_us:595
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
    tab.set_content(html)
    tab.clock.run_for(100)
    tab.clock.run_for(5500)
    assert tab.evaluate("calls.length===0")
    assert "1200 mA" in tab.locator("#note").text_content()
    assert "250 ms link timeout" in tab.locator("#note").text_content()
    assert tab.locator("#sum").text_content()=="846 / 618 mA"
    assert tab.locator("#feedback").text_content()=="467 / 470 mA"
    assert tab.locator("#onset").text_content()=="47.30 mV \u00b7 98 mA"
    assert "Target 50 rpm · 7.5 s" in tab.locator("#link").text_content()
    assert "2/6" in tab.locator("#run").text_content()
    assert tab.locator("#cmd").text_content()=="281.25 / 320.60 mV"
    assert tab.locator("#hold").is_enabled()
    assert not tab.locator("#reset").is_visible()
    box = tab.locator("#hold").bounding_box()
    assert tab.locator("#stop").bounding_box()["y"]+tab.locator("#stop").bounding_box()["height"]<=675
    tab.mouse.move(box["x"] + 12, box["y"] + 12)
    tab.mouse.down()
    tab.clock.run_for(15)
    if event in ("reset", "bias"):
        tab.evaluate("finish('BIAS')" if event=="bias" else "finish()")
        tab.clock.run_for(400)
        if event=="bias":
            assert 'Saved in this browser' in tab.locator("#result").text_content()
            assert tab.locator("#backup").is_visible()
            assert tab.evaluate("JSON.parse(localStorage.getItem('j65-result:0123456789abcdef:1')).state")== "BIAS"
            assert tab.locator("#timing").is_visible()
            assert "2.1 ms · GPIO39 / 36 deviation 51 / -12 mV" in tab.locator("#timing").text_content()
            assert tab.locator("#bias").text_content()=="2"
        else:
            assert 'saved on controller' in tab.locator("#result").text_content()
            assert tab.locator("#history a").get_attribute("href")=="/history.jsonl"
            assert "Encoder · 5.7°" in tab.locator("#phase").text_content()
        assert tab.locator("#reset").is_visible() and not tab.locator("#hold").is_visible()
        assert tab.locator("#save").get_attribute("href").startswith("blob:")
        before=tab.evaluate("calls.length")
        tab.mouse.up()
        tab.evaluate("document.getElementById('reset').click()")
        tab.clock.run_for(500)
        assert tab.locator("#state").text_content()=="CHECKING"
        assert tab.locator("#bias").text_content()=="0" and tab.locator("#phase").text_content()=="—"
        assert not tab.locator("#timing").is_visible()
        assert not tab.locator("#reset").is_visible()
        tab.clock.run_for(2300)
        assert tab.evaluate("connections===2 && resets.join()==='1' && !stops.length")
        assert tab.evaluate("calls.length")==before
        assert tab.locator("#hold").is_enabled() and not errors
        tab.close()
        return
    if event == "other":
        tab.evaluate("window.dispatchEvent(new PointerEvent('pointerup',{pointerId:42}))")
        tab.evaluate("window.echoDelay=204")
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
        assert tab.locator("#hold").is_enabled() and tab.locator("#stop").is_visible()
        assert tab.locator("#angle").text_content()=="—"
        tab.evaluate("window.drop=false")
    elif event == "ack":
        tab.evaluate("window.noAck=true")
    if event != "early":
        tab.clock.run_for((7400 if event=="telemetry" else 8100) if event in ("telemetry","other","brief") else 600)
    tab.mouse.up()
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
        exercise(browser, "reset")
        exercise(browser, "bias")
        print("PASS reset after current trip, no automatic restart")
        for event, reason in [("other","POINTERUP"), ("telemetry","POINTERUP"),
                              ("brief","POINTERUP"), ("ack","WS_ACK"), ("disconnect","WS_CLOSED"),
                              ("backlog","WS_BACKLOG"), ("early","POINTERUP"), ("blur","BLUR")]:
            calls, detail = exercise(browser, event)
            assert calls[0][0] == "H0"
            if event != "disconnect":
                assert calls.pop()[0] == "STOP " + reason
            assert reason.replace("_", " ") in detail, detail
            beats = [t for _,t in calls]
            assert all(msg == f"H{t-beats[0]}" for msg,t in calls)
            if event in ("other","telemetry","brief"):
                assert beats[-1]-beats[0] >= 8000
                assert max(b-a for a,b in zip(beats, beats[1:])) == (75 if event=="brief" else 25)
            elif event=="ack":
                assert beats[-1]-beats[0] == 350
            else:
                assert len(beats) == 1, calls
            print("PASS", event, len(beats), detail)
        browser.close()
