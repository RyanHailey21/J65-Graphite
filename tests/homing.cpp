// Build on a host with g++ -std=c++11 tests/homing.cpp -o build/homing
#include "../Controller/src/Stage1.h"
#include "../Controller/src/Stage2.h"
#include "../Controller/src/Stage3.h"
#include "../Controller/src/Stage4.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <initializer_list>

struct FakeWire {
  uint8_t reg = 0;
  int index = 0;
  bool shortRead = false;
  void beginTransmission(uint8_t address) { assert(address == 0x36); }
  size_t write(uint8_t value) {
    assert(value == 0x0b || value == 0x1a);
    reg = value;
    return 1;
  }
  int endTransmission(bool stop) { assert(!stop); return 0; }
  size_t requestFrom(uint8_t address, size_t size, bool stop) {
    assert(address == 0x36 && size == 3 && stop);
    index = 0;
    return shortRead && reg == 0x1a ? 2 : 3;
  }
  int read() {
    const uint8_t angle[] = {0x20, 0xff, 0xfe};
    const uint8_t field[] = {63, 0xfa, 0xbc};
    assert(index < 3);
    return (reg == 0x0b ? angle : field)[index++];
  }
};

void testStage1() {
  stage1::Monitor m;
  FakeWire bus;
  auto &r = m.reading;
  assert(stage1::readSensor(bus, r));
  assert(r.valid() && r.raw == 4094 && r.agc == 63 && r.magnitude == 0xabc);
  uint32_t now = 0;
  auto home = [&]() {
    for (int i = 0; i <= 250; ++i) m.update(true, now += 2000);
    assert(m.joint.home(now));
  };
  home();
  for (int i = 0; i < 64; ++i) {
    r.raw = (r.raw + 64) % 4096;
    m.update(true, now += 2000);
  }
  assert(fabsf(m.joint.jointRadians() * 360 / TWOPI_F + 6) < 1e-5f);
  bus.shortRead = true;
  assert(!stage1::readSensor(bus, r));
  m.update(false, now += 2000);
  assert(m.lostHome == 1 && !m.joint.home(now));
  for (auto status : {0, 0x10, 0x30, 0x28, 0x18}) {
    home();
    r.status = status;
    assert(!r.valid() && strcmp(r.field(), "OK") != 0);
    m.update(true, now += 2000);
    assert(!m.joint.homed() && !m.joint.home(now));
    r.status = 0x20;
    m.update(true, now += 2000);
    assert(!m.joint.home(now));
  }
  assert(m.errors == 6 && m.lostHome == 6);
  home();
  m.update(true, now += 11000);
  assert(!m.joint.homed() && m.lostHome == 7);
  puts("PASS Stage 1 registers, field faults, short reads, lost home and 6 degrees per turn");
}

void testStage2() {
  using namespace stage2;
  static_assert(SDA0 == 19 && SCL0 == 18, "retain Stage 1 I2C");
  static_assert(SENSE0_A == 39 && SENSE0_B == 36, "check CSV column names");
  for (auto pin : CONTROL) {
    assert(pin != SDA0 && pin != SCL0 && pin != SENSE0_A && pin != SENSE0_B);
  }
  Window a, b;
  for (unsigned i = 0; i < 10; ++i) {
    a.add(1600 + i);
    b.add(1700);
  }
  assert(a.count == 10 && a.low == 1600 && a.high == 1609 && a.mean() == 1605);
  assert(b.mean() == 1700 && b.low == b.high);
  a = {};
  assert(!a.count && !a.mean());
  a.add(0);
  a.add(3300);
  assert(a.low == 0 && a.high == 3300 && a.mean() == 1650);
  Snapshot s{4294967297ULL, {}, 12, a, b};
  stage1::Reading enc;
  enc.status = 0x20;
  enc.raw = 4095;
  enc.agc = 130;
  enc.magnitude = 2345;
  assert(!s.valid());
  assert(!s.sensor.record(true, enc));
  assert(s.fresh(s.ms + 999) && !s.fresh(s.ms + 1000) && !s.fresh(0));
  char body[256];
  int len = s.json(body, sizeof body);
  assert(len > 0 && size_t(len) < sizeof body && int(strlen(body)) == len);
  assert(!strcmp(body, "{\"ms\":4294967297,\"field\":\"OK\",\"raw\":4095,"
                       "\"agc\":130,\"magnitude\":2345,\"bad_samples\":12,"
                       "\"failed\":0,\"attempts\":1,\"mv39\":[1650,0,3300],\"mv36\":[1700,1700,1700]}"));
  enc.status = 0x30;
  assert(s.sensor.record(true, enc));
  enc.status = 0x20;
  assert(!s.sensor.record(true, enc));
  assert(s.sensor.failed == 1 && s.sensor.attempts == 3 && !s.valid());
  s.json(body, sizeof body);
  assert(strstr(body, "\"field\":\"WEAK\",\"raw\":null,\"agc\":130"));
  assert(s.sensor.record(false, enc));
  assert(!s.sensor.record(true, enc));
  s.json(body, sizeof body);
  assert(strstr(body, "\"I2C_ERROR\",\"raw\":null,\"agc\":null,\"magnitude\":null"));
  assert(s.json(body, 8) >= 8);
  s.sensor = {};
  assert(!s.sensor.record(true, enc) && s.valid());
  Retry retry;
  const uint32_t t = UINT32_MAX - 30;
  assert(retry.due(t) && !retry.resetBus(t, false));
  assert(!retry.due(t+99) && retry.due(t+100));
  for (unsigned i=1; i<9; ++i) assert(!retry.resetBus(t+i*100, false));
  assert(retry.resetBus(t+900, false));
  assert(!retry.due(t+950) && retry.due(t+1000));
  assert(!retry.resetBus(t+1000, true) && retry.due(t+1010));
  puts("PASS Stage 2 pins, ADC windows, JSON, stale samples, window faults and bus recovery");
}

void testWifiSetup() {
  using namespace stage2;
  assert(validKey("ABCDEF23456789GH"));
  assert(!validKey("ABCDEF23456789G0") && !validKey("abc"));
  Profile p = {};
  assert(!p.valid() && !p.parse("\t12345678") && !p.parse("test\tshort"));
  assert(!p.parse("test\t12345678\tmore"));
  assert(p.parse("test name\tpass word") && !strcmp(p.ssid,"test name") && !strcmp(p.pass,"pass word"));
  assert(!p.parse("bad\tshort") && !strcmp(p.ssid,"test name") && !strcmp(p.pass,"pass word"));
  assert(!p.parse("123456789012345678901234567890123\t12345678"));
  Command c;
  assert(!c.push('W') && !c.push('X') && c.push('\r'));
  assert(strcmp(c.line,"AP KEY") && !c.push('\n'));
  for (int i=0; i<140; ++i) assert(!c.push('W'));
  assert(!c.push('\n') && !c.line[0]);
  assert(!c.push('?') && c.push('\n') && !strcmp(c.line,"?"));
  puts("PASS Wi-Fi key format, profile validation and serial command framing");
}

void testStage3() {
  static_assert(j65::IQ_MAX == 0.5f, "commissioning ceiling");
  stage3::Reference ref;
  uint32_t t = UINT32_MAX - 40;
  auto step = [&](int raw, int a, int b) {
    ref.sample(t += 10, raw >= 0, raw, a, b);
  };
  auto state = [&]() { return ref.report(true, 1635, 1630).state; };
  char buf[200];
  step(-1, 142, 142);
  assert(!strcmp(state(), "CHECK_RAILS"));
  ref.report(false, 142, 142).json(buf, sizeof buf);
  assert(strstr(buf, "\"locked\":true,\"foc_test\":false"));
  assert(strstr(buf, "\"offset_mv\":null,\"nominal_ma\":null"));
  step(-1, 1635, 1630);
  assert(!strcmp(state(), "CHECK_ENCODER"));
  step(1, 1250, 1620);
  assert(!strcmp(state(), "CHECK_BIAS"));
  step(4095, 1635, 1630);
  step(2, 1635, 1630);
  assert(!strcmp(state(), "SETTLING"));
  step(20, 1635, 1630);
  assert(!strcmp(state(), "HOLD_STILL"));
  step(3, 1635, 1630);
  t += 50;
  step(3, 1635, 1630);
  assert(!strcmp(state(), "GAP"));
  step(3, 1635, 1630);
  step(3, 1740, 1630);
  assert(!strcmp(state(), "NOISY"));
  for (int i=0; i<199; ++i) step(i%2 ? 4095 : 1, 1635, 1630);
  assert(!strcmp(state(), "SETTLING"));
  step(0, 1635, 1630);
  assert(!strcmp(state(), "REFERENCE"));
  step(1000, 1645, 1625);
  auto r = ref.report(true, 1645, 1625);
  assert(r.zero39 == 1635 && r.zero36 == 1630 && r.ma39 == 20 && r.ma36 == -10);
  r.json(buf, sizeof buf);
  assert(strstr(buf, "\"nominal_ma\":[20,-10]"));
  step(1000, 142, 142);
  assert(!ref.report(true, 142, 142).zero39);
  for (int i=0; i<210; ++i) step(1000, 1635, 1630);
  assert(!strcmp(state(), "RAIL_FAULT"));
  ref = {};
  for (int i=0; i<200; ++i) step(1000, 1635, 1630);
  step(-1, 1635, 1379);
  step(1000, 1635, 1630);
  assert(!strcmp(state(), "EXCURSION"));
  puts("PASS Stage 3 reference, wrap, motion, gaps, noise, nominal scaling and latched excursion");
}

static void testStage4() {
  using namespace stage4;
  static_assert(!authorized && !POWER_STAGE && !METER_VERIFIED, "Locked firmware only");
  constexpr Bench fixture{true,true,12100,true};
  static_assert(fixture.ceiling()==.010f && fixture.busVolts()==12.1f, "Voltage profile");
  static_assert(!Bench{true,true,0,true}.valid() && !Bench{true,true,12600,true}.valid(),
                "Unverified or excessive bus");
  static_assert(!Bench{true,true,12000,false}.valid() && SENSE_MV_PER_AMP==500 && LIMIT_MA==500,
                "Verified inline sensing required");
  static_assert(!Bench{false,true,12000,true}.valid() && !Bench{true,false,12000,true}.valid(),
                "Driver and mechanical checks required");
  static_assert(fixture.valid() && !board.valid(), "Synthetic setup only");
  const Sample still{true,4090,1650,1650};
  Heartbeat beat;
  for(const char *bad : {"","H","H1","H-1","H1x","H2001","ARM"})
    assert(!beat.accept(bad,0));
  const uint32_t origin=0xffffd000u;
  assert(beat.accept("H0",origin));
  assert(beat.accept("H35",origin+95000) && beat.leaseUs==origin+35000);
  assert(beat.accept("H70",origin+96000) && beat.leaseUs==origin+70000);
  assert(!beat.accept("H70",origin+97000) && !beat.accept("H35",origin+98000));
  assert(!beat.accept("H220",origin+100000));
  assert(!beat.accept("H105",origin+220000)); // stale despite recent socket reads
  uint32_t now = 0xffda0000u;
  auto step = [&](Jog &j, Sample s, Action a, unsigned dt) {
    now += dt;
    j.tick(now,s,a,now);
    assert(j.volts >= 0 && j.volts <= .010f);
    assert(j.state == State::running || j.volts == 0);
  };
  for (Jog locked : {Jog(board,true),Jog(fixture,false)}) {
    step(locked,still,Action::arm,1000);
    step(locked,still,Action::hold,1000);
    assert(!strcmp(locked.status,"LOCKED"));
  }
  // Replay the 25.796 ms startup sample and a disconnected encoder. Neither
  // may arm on recovery or retain any part of the old bias window.
  for (bool missing : {false,true}) {
    Jog startup(fixture,true);
    uint32_t t=0xffff0000u;
    for(int i=0;i<199;++i) startup.tick(t+=10000,still,Action::none,0);
    const Sample bad=missing ? Sample{false,0,142,142} : still;
    for(int i=0;i<10;++i) {
      t+=10000;
      startup.tick(t,bad,Action::arm,t,0,0,25796);
      assert(startup.state==State::checking && !startup.volts);
      assert(!strcmp(startup.status,missing ? "WAIT_ENCODER" : "WAIT_FRESH"));
    }
    Jog cancelled=startup;
    cancelled.tick(t+1000,bad,Action::stop,t,0,0,25796);
    assert(cancelled.state==State::ended && !strcmp(cancelled.status,"STOPPED"));
    for(int i=0;i<=200;++i) {
      assert(startup.state==State::checking);
      t+=10000;
      startup.tick(t,still,Action::arm,t,0,0,1000);
    }
    assert(startup.state==State::ready && !startup.volts && !startup.limitUs);
    Jog pending=startup;
    pending.tick(t+1000,bad,Action::arm,t+1000,0,0,25796);
    assert(pending.state==State::ended);
    startup.tick(t+1000,still,Action::arm,t+1000);
    startup.tick(t+2000,bad,Action::hold,t+2000,0,0,25796);
    startup.tick(t+3000,still,Action::arm,t+3000);
    assert(startup.state==State::ended && !startup.volts);
    assert(!strcmp(startup.status,missing ? "ENCODER" : "ENCODER_AGE"));
  }
  Jog bias(fixture,true), noisy(fixture,true);
  step(bias,{true,4090,1300,1650},Action::none,10000);
  assert(!strcmp(bias.status,"BIAS"));
  step(noisy,still,Action::none,10000);
  step(noisy,{true,4090,1650,1751},Action::none,10000);
  assert(!strcmp(noisy.status,"NOISY"));
  for(int i=0;i<=200;++i) step(noisy,still,Action::none,10000);
  assert(noisy.state==State::ready);
  Jog ready(fixture,true);
  for (int i=0;i<=200;++i) step(ready,still,Action::none,10000);
  assert(ready.state == State::ready);
  Jog idle=ready;
  for(int i=0;i<230;++i) step(idle,{true,4090,1720,1650},Action::arm,10000);
  assert(!strcmp(idle.status,"CHECK_BIAS") && !idle.active());
  for(int i=0;i<200;++i) step(idle,still,Action::arm,10000);
  assert(!strcmp(idle.status,"READY") && !idle.active() && idle.peak39==0);
  now-=4300000;
  Jog idleTrip=ready;
  idleTrip.tick(now+1000,{true,4090,1780,1650},Action::arm,now+1000);
  assert(!strcmp(idleTrip.status,"CHECK_BIAS") && !idleTrip.active());
  idleTrip.tick(now+2000,{true,4090,1820,1650},Action::arm,now+2000);
  assert(!strcmp(idleTrip.status,"CURRENT_LIMIT") && idleTrip.state==State::ended);
  Jog bumped = ready;
  bumped.tick(now+1000,{true,15,1790,1650},Action::arm,now+1000);
  assert(!strcmp(bumped.status,"NOT_STILL"));
  step(ready,still,Action::hold,1000);
  assert(ready.state == State::ready);
  step(ready,still,Action::arm,1000);
  assert(ready.state == State::armed);
  Jog delayed=ready, slow=ready, timeout=ready;
  delayed.checkSample(PREP_US);
  delayed.tick(now+PREP_US+1,still,Action::hold,now+PREP_US+1);
  delayed.timing("TIMER_GAP",12345,SAMPLE_US);
  assert(!strcmp(delayed.status,"PREP_GAP") && !strcmp(delayed.faultStage,"ARMED"));
  assert(delayed.faultUs==PREP_US+1 && delayed.limitUs==PREP_US && !delayed.volts);
  slow.checkSample(PREP_US+1);
  assert(!strcmp(slow.status,"PREP_SAMPLE"));
  // Delays with the driver off are tolerable, but cannot start the jog.
  for (unsigned i=1;i<=101;++i) {
    uint32_t t=now+10000*i;
    timeout.tick(t,still,Action::hold,t,0,(i-1)*10);
    if (i==41) {
      assert(timeout.state==State::holding && !timeout.volts);
      Jog fresh=timeout;
      fresh.tick(t+1000,still,Action::none,t+1000);
      assert(fresh.state==State::running);
    }
  }
  assert(!strcmp(timeout.status,"START_TIMEOUT") && !timeout.volts);
  // Replay the 7.415 ms angle at the start boundary. No second press is
  // needed, and waiting cannot extend the original hold deadline.
  Jog waiting=ready;
  for (unsigned i=0;i<=400;++i) {
    const uint32_t t=now+(i+1)*1000;
    waiting.tick(t,still,i%40 ? Action::none : Action::hold,t,0,i,i==400 ? 7415 : 1000);
  }
  assert(waiting.state==State::holding && !waiting.volts && !waiting.limitUs);
  const uint32_t at=now+401000;
  Jog recovered=waiting;
  recovered.tick(at+1000,still,Action::none,0,0,0,SAMPLE_US);
  assert(recovered.state==State::running && recovered.elapsed==0);
  Jog released=waiting;
  released.tick(at+1000,still,Action::stop,at+1000,0,0,8415);
  released.tick(at+2000,still,Action::hold,at+2000,0,402,1000);
  assert(!strcmp(released.status,"STOPPED") && !released.volts);
  Jog invalid=waiting;
  invalid.tick(at+1000,{false,0,1650,1650},Action::none,0,0,0,8415);
  assert(!strcmp(invalid.status,"ENCODER") && !invalid.volts);
  Jog disconnected=waiting;
  for (unsigned i=1;i<=600;++i) {
    const uint32_t t=at+i*1000, age=7415+i*1000;
    disconnected.tick(t,still,Action::none,0,0,0,age);
    waiting.tick(t,still,i%35 ? Action::none : Action::hold,t,0,400+i,age);
    assert(!waiting.volts && !disconnected.volts);
  }
  assert(!strcmp(disconnected.status,"LINK_LOST") && disconnected.faultUs==LEASE_MS*1000);
  assert(!strcmp(waiting.status,"START_TIMEOUT") && waiting.faultUs==1000000);
  Jog buffered=ready;
  for(unsigned i=0;i<=410;++i) {
    uint32_t t=now+1000*(i+1);
    buffered.tick(t,still,i%35 ? Action::none : Action::hold,t,0,i);
  }
  assert(buffered.state==State::holding && !buffered.volts); // phone still below 400 ms
  buffered.tick(now+412000,still,Action::hold,now+412000,40000,410);
  assert(buffered.state==State::holding && !buffered.volts); // too old to start
  for(unsigned i=413;i<=522;++i)
    buffered.tick(now+i*1000,still,Action::none,0);
  assert(!strcmp(buffered.status,"LINK_LOST") && !buffered.volts);
  Jog armed=ready;
  armed.tick(now+1000,{true,4090,1770,1650},Action::hold,now+1000);
  assert(!strcmp(armed.status,"BIAS") && armed.state==State::ended);
  Jog expired = ready;
  uint32_t armedAt = now;
  for (int i=0;i<5000;++i) step(expired,still,Action::none,1000);
  assert(!strcmp(expired.status,"ARM_EXPIRED"));
  now = armedAt;
  for (int i=0;i<=400;++i) {
    if (i==400) assert(ready.state == State::holding);
    now+=1000;
    ready.tick(now,{true,4090,1690,1630},i%40 ? Action::none : Action::hold,now,0,i);
  }
  assert(ready.state == State::running);
  assert(ready.peak39==0 && ready.peak36==0);
  Jog staleEncoder=ready;
  staleEncoder.tick(now+500,still,Action::hold,now+500,0,500,SAMPLE_US+1);
  assert(staleEncoder.state==State::ended && !strcmp(staleEncoder.status,"ENCODER_AGE"));
  assert(staleEncoder.limitUs==SAMPLE_US && !staleEncoder.volts);
  Jog peaks=ready;
  peaks.tick(now+1000,{true,4090,1647,1662},Action::hold,now+1000);
  assert(peaks.peak39==3 && peaks.peak36==12);
  uint32_t start = now;
  auto fault = [&](const char *why, Sample s, unsigned dt) {
    Jog j = ready;
    now = start;
    step(j,s,Action::hold,dt);
    assert(!strcmp(j.status,why));
    step(j,still,Action::arm,1000);
    assert(!strcmp(j.status,why) && j.state==State::ended);
  };
  fault("RAIL",{true,4090,0,1650},1000);
  fault("ENCODER",{false,0,1650,1650},1000);
  // The logged maxima (124, 71 mV) were not simultaneous. Reproduce the
  // recorded 270 mA peak with synthetic pairs, then test a one-sided trip.
  Jog asymmetric=ready;
  asymmetric.monitor(start+100,1650+124,1650-11);
  asymmetric.monitor(start+200,1650-64,1650+71);
  assert(asymmetric.state==State::running && asymmetric.peakSumMa==270);
  assert(asymmetric.peak39==124 && asymmetric.peak36==71);
  asymmetric.monitor(start+300,1650,1650-169);
  assert(asymmetric.state==State::running && asymmetric.peakSumMa==338);
  asymmetric.monitor(start+400,1650,1650-170);
  assert(!strcmp(asymmetric.status,"CURRENT_LIMIT") && !asymmetric.volts);
  fault("CURRENT_LIMIT",{true,4090,1650+124,1650+71},1000);
  fault("CURRENT_LIMIT",{true,4090,1740,1560},1000);
  fault("SENSE_GAP",still,PAIR_US+1);
  for (int a : {-1,1}) for (int b : {-1,1}) {
    Jog j=ready;
    j.monitor(start+100,1650+a*84,1650+b*85);
    assert(j.state==State::running && j.peakSumMa==338);
    j.monitor(start+250,1650+a*85,1650+b*85);
    assert(!strcmp(j.status,"CURRENT_LIMIT") && !j.volts && j.peakSumMa==340);
    assert(j.maxPairUs==150 && j.elapsed==250);
    j.tick(start+300,still,Action::hold,start+300);
    assert(!strcmp(j.status,"CURRENT_LIMIT") && !j.volts);
    fault("CURRENT_LIMIT",{true,4090,1650+a*85,1650+b*85},1000);
  }
  fault("RUN_GAP",still,SAMPLE_US+1);
  Jog late=ready;
  late.checkSample(SAMPLE_US+1);
  assert(!strcmp(late.status,"RUN_SAMPLE") && !strcmp(late.faultStage,"RUNNING"));
  assert(late.faultUs==SAMPLE_US+1 && late.limitUs==SAMPLE_US && !late.volts);
  fault("STEP",{true,19,1650,1650},1000);
  for (int sign : {-1,1})
  for (const char *why : {"COMPLETE","STOPPED","LINK_LOST","NO_PROGRESS","TRAVEL","REVERSAL","STALLED","SHORT_TRAVEL","UNSETTLED","STALE_COMMAND"}) {
    Jog j=ready;
    now=start;
    for (int i=1; i<=750 && j.active(); ++i) {
      Sample s=still;
      Action a=i%40 ? Action::none : Action::hold;
      if (!strcmp(why,"STOPPED")) a=Action::stop;
      if (!strcmp(why,"LINK_LOST")) a=Action::none;
      if (!strcmp(why,"TRAVEL") && i>200) s.raw=(4090+sign*(i-200)*2)%4096;
      if (!strcmp(why,"REVERSAL") && i>200) s.raw=(4090+sign*(i<=260?i-200:320-i))%4096;
      if (!strcmp(why,"UNSETTLED") && i>175) s.raw=(4090+sign*(i-175))%4096;
      if (!strcmp(why,"STALLED") && i>200) s.raw=(4090+sign*(i<=280?i-200:80))%4096;
      if (!strcmp(why,"COMPLETE")) {
        int capture=i<150 ? -i/3 : -50;
        int motion=i<=200 ? 0 : i<650 ? (i-200)/2 : 225;
        s.raw=(4090+sign*(capture+motion))%4096;
      }
      if (!strcmp(why,"SHORT_TRAVEL") && i>200) s.raw=(4090+(i-200)/10)%4096;
      if (!strcmp(why,"STALE_COMMAND")) j.tick(now,still,Action::hold,now-31000);
      else step(j,s,a,1000);
      if (!strcmp(why,"COMPLETE") && i>=150 && i<=200)
        assert(j.volts==.010f && j.radians==0 && j.sweep==0);
    }
    assert(j.state==State::ended && !strcmp(j.status,why) && j.volts==0);
    if (!strcmp(why,"COMPLETE")) assert(j.sweep==sign*225 && j.travel==sign*175 && j.elapsed==750000);
  }
  for (int jam : {451,515,549,590,600}) {
    Jog j=ready;
    now=start;
    for(int i=1;i<=750 && j.active();++i) {
      int travel=(i<=200 ? 0 : ((i<jam?i:jam)-200)/2);
      step(j,{true,(4090+travel)%4096,1650,1650},Action::hold,1000);
    }
    assert(!strcmp(j.status,"STALLED") && j.elapsed<=650000 && !j.volts);
  }
  Jog fade=ready;
  now=start;
  for(int i=1;i<=750;++i) {
    int travel=i<=200 ? 0 : i<=550 ? (i-200)*80/350 : i<=650 ? 80+(i-550)/10 : 90;
    step(fade,{true,(4090+travel)%4096,1650,1650},Action::hold,1000);
  }
  assert(!strcmp(fade.status,"COMPLETE") && !fade.volts);
  puts("PASS Stage 4A lock, voltage bounds, raw ADC, timing, both directions, stall and single jog");
}

int main() {
  testStage1();
  testStage2();
  testWifiSetup();
  testStage3();
  testStage4();
  JointReference joint;
  uint32_t now=0xffff0000u; // cross micros() rollover during dwell
  int raw=4094;
  auto tick=[&](int delta) {
    raw=(raw+delta+4096)%4096;
    now+=1000;
    return joint.sample(raw,now);
  };
  auto settle=[&]() {
    for(int i=0;i<=500;++i) assert(tick(0));
    assert(joint.home(now) && joint.homed() && joint.jointRadians()==0);
  };
  assert(!joint.homed() && isnan(joint.jointRadians()) && !joint.home(now));
  for(int i=0;i<600;++i) assert(tick(11));
  assert(!joint.home(now));
  settle();
  // Walk a quarter output turn in both directions across the raw seam.
  constexpr int quarterTurnSteps = RATIO * 4096 / (4 * 64);
  for(int sign : {-1,1}) {
    for(int i=0;i<quarterTurnSteps;++i) assert(tick(sign*64));
    assert(fabsf(joint.jointRadians()+sign*TWOPI_F/4)<1e-6f);
    for(int i=0;i<quarterTurnSteps;++i) assert(tick(-sign*64));
    assert(joint.jointRadians()==0);
  }
  now+=11000;
  assert(!tick(0) && !joint.homed());
  settle();
  assert(!tick(2048) && !joint.homed());
  settle();
  joint.clear();
  assert(!joint.homed() && isnan(joint.jointRadians()) && !joint.home(now));
  puts("PASS home, dwell, direction, ratio, wraps, stale and ambiguous samples, reset");
}
