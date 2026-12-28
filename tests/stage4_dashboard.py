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
      let state='READY', reason='';
      window.WebSocket=class {
        static OPEN=1;
        constructor(url){
          if(!url.endsWith('/jog'))throw Error(url);
          window.channel=this;
          connections++;this.bufferedAmount=0;this.readyState=1;
        }
        send(msg){
          calls.push([msg,performance.now()]);
          if(msg==='ARM'){
            state='ARMED';
            setTimeout(()=>this.onmessage({data:'ARM'}),180);
          }else if(msg.startsWith('H'))state='HOLDING'; // no per-beat reply
          else if(msg.startsWith('STOP '))state='STOPPED';
          else throw Error(msg);
        }
        close(){this.readyState=3;this.onclose()}
      };
      window.fetch=async(url,opts)=>{
        if(url==='/telemetry')return {ok:true,json:async()=>({
          mode:'4A',ms:Date.now(),state,stop_reason:reason,peak_delta_mv:[0,0],
          field:'OK',raw:1254,mv39:1631,mv36:1629,locked:false,
          bus_upper_mv:12300,ceiling_uv:10000,elapsed_us:0,travel:0,sweep:0
        })};
        if(url!=='/bench')throw Error('Unexpected URL');
        stops.push(opts.headers['X-Action']);
        state='STOPPED';reason=opts.headers['X-Stop'];
        return {ok:true};
      };
    }""")
    tab.set_content(html)
    tab.clock.run_for(100)
    tab.evaluate("document.getElementById('arm').click()")
    tab.clock.run_for(120)
    assert tab.locator("#hold").is_disabled()
    tab.clock.run_for(180)
    assert tab.locator("#hold").is_enabled()
    box = tab.locator("#hold").bounding_box()
    tab.mouse.move(box["x"] + 12, box["y"] + 12)
    tab.mouse.down()
    tab.clock.run_for(15)
    if event == "other":
        tab.evaluate("window.dispatchEvent(new PointerEvent('pointerup',{pointerId:42}))")
    elif event == "blur":
        tab.evaluate("window.dispatchEvent(new Event('blur'))")
    elif event == "disconnect":
        tab.evaluate("channel.close()")
    elif event == "backlog":
        tab.evaluate("channel.bufferedAmount=4")
    if event != "early":
        tab.clock.run_for(1200)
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
        for event, reason in [("other","POINTERUP"), ("disconnect","WS_CLOSED"),
                              ("backlog","WS_BACKLOG"), ("early","POINTERUP"), ("blur","BLUR")]:
            calls, detail = exercise(browser, event)
            assert calls.pop(0)[0] == "ARM"
            if event != "disconnect":
                assert calls.pop()[0] == "STOP " + reason
            assert reason.replace("_", " ") in detail, detail
            beats = [t for _,t in calls]
            assert all(msg == f"H{t-beats[0]}" for msg,t in calls)
            if event == "other":
                assert beats[-1]-beats[0] >= 1050
                assert all(b-a == 35 for a,b in zip(beats, beats[1:]))
            else:
                assert len(beats) == 1, calls
            print("PASS", event, len(beats), detail)
        browser.close()
