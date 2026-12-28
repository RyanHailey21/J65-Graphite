// Build on a host with g++ -std=c++11 tests/homing.cpp -o build/homing
#include "../Controller/src/Stage1.h"
#include "../Controller/src/Stage2.h"
#include "../Controller/src/Stage3.h"
#include "../Controller/src/Stage4.h"
#include "../Controller/src/Stage4History.h"
#include <string>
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
  static_assert(fixture.ceiling()==.360f && fixture.busVolts()==12.1f, "Voltage profile");
  static_assert(TARGET_MA==470 && LIMIT_MA==1200 && BACKOFF_MA==800, "Clarke feedback and raw sum trip");
  static_assert(!Bench{true,true,0,true}.valid() && !Bench{true,true,12600,true}.valid(),
                "Unverified or excessive bus");
  static_assert(!Bench{true,true,12000,false}.valid() && SENSE_MV_PER_AMP==500 && IDLE_LIMIT_MA==500,
                "Verified inline sensing required");
  static_assert(!Bench{false,true,12000,true}.valid() && !Bench{true,false,12000,true}.valid(),
                "Driver and mechanical checks required");
  static_assert(fixture.valid() && !board.valid(), "Synthetic setup only");
  static_assert(sampleWindow(2400,false,3200) && !sampleWindow(2720,false,3200),"PWM window");
  for (int tick : {2687,2879,2823,2795,2637}) assert(!sampleWindow(tick,false,3200));
  {
    PwmStartup pwm;
    const uint32_t t=0xfffffff0u; // cross timer wrap during hold
    assert(!pwm.ready(t,3200,1600,1600,1600,false));
    pwm.record(t);
    assert(!pwm.sampledAfterSettle(t+500,t-1));
    assert(!pwm.sampledAfterSettle(t+500,t+79));
    assert(pwm.sampledAfterSettle(t+500,t+80));
    assert(!pwm.sampledAfterSettle(t+500,t+501));
    assert(!pwm.ready(t+79,3200,1600,1600,1600,false));
    assert(pwm.ready(t+80,3200,1600,1600,1600,false));
    assert(pwm.ready(t+400000,3200,1600,1600,1600,false));
    assert(!pwm.ready(t+400000,3200,1600,1600,1600,true));
    assert(!pwm.ready(t+400000,3200,0,1600,1600,false));
    assert(!pwm.ready(t+400000,3200,1600,0,1600,false));
    assert(!pwm.ready(t+400000,3200,1600,1600,0,false));
    assert(!pwm.ready(t+400000,3201,1600,1600,1600,false));
    assert(!pwm.ready(t+400000,0,0,0,0,false));
    for (unsigned i=0;i<=3201;++i)
      assert(PwmStartup::lowWindow(i,3200)==(i>=2400 && i<=3200));
  }
  static_assert(!sampleWindow(640,true,3200) && !sampleWindow(640,false,3200),"Reject valley");
  for (unsigned count=0;count<=3200;++count) {
    assert(!sampleWindow(count,true,3200));
    assert(sampleWindow(count,false,3200)==(2240<=count && count<=2432));
  }
  static_assert(!sampleWindow(1600,false,3200) && !sampleWindow(2550,true,3200) &&
                !sampleWindow(3000,false,3200) && !sampleWindow(0,false,0),"Reject switching edges");
  const Sample still{true,4090,1650,1650,{}};
  Heartbeat beat;
  char staleBeat[]="H0@1", newBeat[]="H0@2", missingTag[]="H0";
  assert(!Heartbeat::stripAttempt(staleBeat,2) && !Heartbeat::stripAttempt(missingTag,2));
  assert(Heartbeat::stripAttempt(newBeat,2) && !strcmp(newBeat,"H0"));
  for(const char *bad : {"","H","H1","H-1","H1x","H2001","ARM"})
    assert(!beat.accept(bad,0));
  const uint32_t origin=0xffffd000u;
  // Reproduce 446 us transfer and 7.35 ms idle on the old Wi-Fi core.
  // Even 1 ms current intervals should request a new read by the second
  // update. Never queue another read while waiting for the first.
  for (uint32_t startTime : {origin,0xfffffe00u}) {
    assert(!requestAngle(startTime+1499,startTime,startTime));
    assert(requestAngle(startTime+1500,startTime,startTime));
    assert(!requestAngle(startTime+8366,startTime+7796,startTime));
    uint32_t started=startTime, published=startTime;
    for (unsigned us=500; us<=END_US; us+=500) {
      const uint32_t now=startTime+us;
      if (now-started>=446) published=started;
      assert(now-published<=SAMPLE_US);
      if (requestAngle(now,started,published)) started=now;
    }
  }
  assert(beat.accept("H0",origin));
  assert(beat.accept("H35",origin+95000) && beat.leaseUs==origin+35000);
  assert(beat.accept("H70",origin+96000) && beat.leaseUs==origin+70000);
  assert(!beat.accept("H70",origin+97000) && !beat.accept("H35",origin+98000));
  assert(!beat.accept("H220",origin+100000));
  static_assert(LEASE_MS==250 && CLIENT_GAP_MS==150,"Unloaded Stage 4A timing");
  assert(!beat.accept("H105",origin+320000)); // stale despite recent socket reads
  uint32_t now = 0xffda0000u;
  auto step = [&](Jog &j, Sample s, Action a, unsigned dt) {
    now += dt;
    j.tick(now,s,a,now);
    assert(j.volts >= 0 && j.volts <= fixture.ceiling());
    assert(j.state == State::running || j.volts == 0);
  };
  for (Jog locked : {Jog(board,true),Jog(fixture,false)}) {
    step(locked,still,Action::hold,1000);
    assert(!strcmp(locked.status,"LOCKED"));
  }
  // Replay the 25.796 ms startup sample and a disconnected encoder. Neither
  // may arm on recovery or retain any part of the old bias window.
  for (bool missing : {false,true}) {
    Jog startup(fixture,true);
    uint32_t t=0xffff0000u;
    for(int i=0;i<199;++i) startup.tick(t+=10000,still,Action::none,0);
    const Sample bad=missing ? Sample{false,0,142,142,{}} : still;
    for(int i=0;i<10;++i) {
      t+=10000;
      startup.tick(t,bad,Action::hold,t,0,0,25796);
      assert(startup.state==State::checking && !startup.volts);
      assert(!strcmp(startup.status,missing ? "WAIT_ENCODER" : "WAIT_FRESH"));
    }
    Jog cancelled=startup;
    cancelled.tick(t+1000,bad,Action::stop,t,0,0,25796);
    assert(cancelled.state==State::ended && !strcmp(cancelled.status,"STOPPED"));
    for(int i=0;i<=200;++i) {
      assert(startup.state==State::checking);
      t+=10000;
      startup.tick(t,still,Action::hold,t,0,0,1000);
    }
    assert(startup.state==State::ready && !startup.volts && !startup.limitUs);
    Jog pending=startup;
    pending.tick(t+1000,bad,Action::hold,t+1000,0,0,25796);
    assert(pending.state==State::ended);
    startup.tick(t+1000,still,Action::hold,t+1000);
    startup.tick(t+2000,bad,Action::hold,t+2000,0,0,25796);
    startup.tick(t+3000,still,Action::hold,t+3000);
    assert(!startup.volts);
    if (!missing) { assert(startup.state==State::holding); continue; }
    assert(startup.state==State::ended);
    assert(!strcmp(startup.status,missing ? "ENCODER" : "ENCODER_AGE"));
  }
  Jog bias(fixture,true), noisy(fixture,true);
  step(bias,{true,4090,1300,1650,{}},Action::none,10000);
  assert(!strcmp(bias.status,"BIAS"));
  step(noisy,still,Action::none,10000);
  step(noisy,{true,4090,1650,1751,{}},Action::none,10000);
  assert(!strcmp(noisy.status,"BIAS"));
  step(noisy,still,Action::none,10000);
  step(noisy,{true,4090,1650,1701,{}},Action::none,10000);
  assert(!strcmp(noisy.status,"NOISY"));
  for(int i=0;i<=200;++i) step(noisy,still,Action::none,10000);
  assert(noisy.state==State::ready);
  Jog ready(fixture,true);
  for (int i=0;i<=200;++i) step(ready,still,Action::none,10000);
  assert(ready.state == State::ready);
  Jog stalled=ready;
  stalled.tick(now+41000,still,Action::none,0);
  assert(!strcmp(stalled.status,"CHECK_BIAS"));
  for (unsigned i=1;i<=201;++i)
    stalled.tick(now+41000+i*10000,{true,4090,1670,1650,{}},Action::none,0);
  assert(stalled.state==State::ready && !strcmp(stalled.status,"READY"));
  stalled.tick(now+2061000,{true,4090,1705,1650,{}},Action::none,0);
  assert(!strcmp(stalled.status,"CHECK_BIAS")); // reference still 1650
  Jog idle=ready;
  for(int i=0;i<230;++i) step(idle,{true,4090,1720,1650,{}},Action::hold,10000);
  assert(!strcmp(idle.status,"CHECK_BIAS") && !idle.active());
  for(int i=0;i<200;++i) step(idle,still,Action::hold,10000);
  assert(!strcmp(idle.status,"READY") && !idle.active() && idle.peak39==0);
  now-=4300000;
  Jog idleTrip=ready;
  idleTrip.tick(now+1000,{true,4090,1780,1650,{}},Action::hold,now+1000);
  assert(!strcmp(idleTrip.status,"CHECK_BIAS") && !idleTrip.active());
  idleTrip.tick(now+2000,{true,4090,1900,1650,{}},Action::hold,now+2000);
  assert(!strcmp(idleTrip.status,"CURRENT_LIMIT") && idleTrip.state==State::ended);
  Jog bumped = ready;
  bumped.tick(now+1000,{true,15,1790,1650,{}},Action::hold,now+1000);
  assert(!strcmp(bumped.status,"NOT_STILL"));
  // Waiting past the former five-second arm window consumes no attempt.
  for (int i=0;i<600;++i) step(ready,still,Action::none,10000);
  ready.tick(now+500,still,Action::hold,now+500,0,35);
  assert(ready.state == State::ready); // a heartbeat cannot replace pointer-down
  Jog delayed=ready, timeout=ready;
  delayed.tick(now+1000,still,Action::hold,now+1000);
  Jog slow=delayed;
  delayed.checkSample(PREP_US);
  delayed.tick(now+1000+PREP_US+1,still,Action::hold,now+1000+PREP_US+1);
  delayed.timing("TIMER_GAP",12345,SAMPLE_US);
  assert(!strcmp(delayed.status,"PREP_GAP") && !strcmp(delayed.faultStage,"HOLDING"));
  assert(delayed.faultUs==PREP_US+1 && delayed.limitUs==PREP_US && !delayed.volts);
  slow.checkSample(PREP_US+1);
  assert(!strcmp(slow.status,"PREP_SAMPLE"));
  // Delays with the driver off are tolerable, but cannot start the jog.
  auto neutralPair=[&](uint32_t t) {
    Sample s=still;
    s.adc.skew=-120;
    s.adc.requested39=t-100;
    s.adc.a.phase=2323;
    s.adc.b.phase=2263;
    return s;
  };
  for (unsigned i=1;i<=101;++i) {
    uint32_t t=now+10000*i;
    timeout.tick(t,still,Action::hold,t,0,(i-1)*10);
    if (i==41) {
      assert(timeout.state==State::holding && !timeout.volts);
      Jog fresh=timeout;
      fresh.tick(t+1000,still,Action::none,t+1000);
      assert(fresh.state==State::holding && fresh.trace.startup.requested);
      fresh.trace.startup.record(t+1050);
      fresh.tick(t+2000,neutralPair(t+2000),Action::none,0);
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
  assert(recovered.state==State::holding && recovered.trace.startup.requested);
  recovered.trace.startup.record(at+1050);
  recovered.tick(at+2000,neutralPair(at+2000),Action::none,0);
  assert(recovered.state==State::running && recovered.elapsed==0);
  Jog released=waiting;
  released.tick(at+1000,still,Action::stop,at+1000,0,0,8415);
  released.tick(at+2000,still,Action::hold,at+2000,0,402,1000);
  assert(!strcmp(released.status,"STOPPED") && !released.volts);
  Jog invalid=waiting;
  invalid.tick(at+1000,{false,0,1650,1650,{}},Action::none,0,0,0,8415);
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
  for(unsigned i=413;i<=372+LEASE_MS;++i)
    buffered.tick(now+i*1000,still,Action::none,0);
  assert(!strcmp(buffered.status,"LINK_LOST") && !buffered.volts);
  Jog pressed=ready;
  assert(!pressed.syncAdcToPwm());
  pressed.tick(now+1000,still,Action::hold,now+1000);
  assert(!pressed.syncAdcToPwm());
  assert(!pressed.trace.startup.requested);
  Sample disturbed=still;
  disturbed.mv39=1700;
  disturbed.mv36=1600;
  disturbed.adc.a.phase=2400;
  disturbed.adc.b.phase=2500;
  pressed.tick(now+2000,disturbed,Action::none,0);
  assert(pressed.state==State::holding && !pressed.volts);
  Jog holdTrip=pressed;
  disturbed.mv39=1850;
  holdTrip.tick(now+3000,disturbed,Action::none,0);
  assert(!strcmp(holdTrip.status,"CURRENT_LIMIT") && holdTrip.trace.hold.delta39==200);
  disturbed.mv39=1701;
  pressed.tick(now+3000,disturbed,Action::hold,now+3000);
  assert(pressed.trace.biasExcursions==1 && pressed.state==State::holding);
  pressed.tick(now+4000,still,Action::none,0);
  const auto &h=pressed.trace.firstBias;
  assert(!pressed.syncAdcToPwm() && !pressed.trace.pairs && !pressed.volts);
  assert(h.us==2000 && h.mv39==1701 && h.mv36==1600 && h.delta39==51 && h.delta36==-50);
  assert(h.phase39==2400 && h.phase36==2500);
  pressed.tick(now+5000,still,Action::stop,0);
  assert(!strcmp(pressed.status,"STOPPED"));
  assert(pressed.reset(fixture,true,true) && !pressed.trace.hold.us && !pressed.syncAdcToPwm());
  for (int i=0;i<=400;++i) {
    now+=1000;
    ready.tick(now,{true,4090,1690,1630,{}},i%40 ? Action::none : Action::hold,now,0,i);
    assert(ready.state==State::holding && !ready.syncAdcToPwm());
    assert(ready.trace.startup.requested==(i==400));
  }
  assert(ready.trace.parked.us==400000 && ready.trace.parked.mv39==1690);
  ready.trace.startup.record(now+50);
  assert(ready.syncAdcToPwm());
  // 0FB1B84EB8AC attempts 2 and 3. A real shift under neutral must still
  // inhibit M0 even if the full parked hold was clean.
  for (int drop:{65,70,78}) {
    Jog failed=ready;
    auto s=neutralPair(now+1000);
    s.mv39-=drop;
    s.mv36+=drop==65 ? 8 : drop==70 ? 2 : 1;
    failed.tick(now+1000,s,Action::none,0);
    assert(failed.state==State::holding && !failed.volts && !failed.trace.pairs);
    assert(failed.trace.neutralPairs==1 && failed.trace.hold.delta39==-drop);
    assert(failed.trace.parked.mv39==1690 && failed.trace.parked.mv36==1630);
    Jog transient=failed;
    for(unsigned i=2;i<=6;++i) {
      transient.tick(now+i*1000,neutralPair(now+i*1000),Action::none,0);
      assert(transient.state==(i<6 ? State::holding : State::running));
    }
    assert(!transient.volts && transient.trace.firstBias.delta39==-drop);
    Jog lost=failed;
    for(unsigned i=2;i<=250;++i) lost.tick(now+i*1000,s,Action::none,0);
    assert(!strcmp(lost.status,"LINK_LOST") && !lost.volts);
    for(unsigned i=2;i<=600;++i)
      failed.tick(now+i*1000,s,i%25?Action::none:Action::hold,now+i*1000,0,400+i);
    assert(!strcmp(failed.status,"BIAS") && !failed.volts && !failed.trace.pairs);
    assert(failed.reset(fixture,true,true) && !failed.trace.startup.requested &&
           !failed.trace.neutralPairs && !failed.trace.parked.us);
  }
  Jog early=ready;
  early.tick(now+349,neutralPair(now+349),Action::none,0); // GPIO36 at +79 us
  assert(early.state==State::holding && !early.volts);
  early.tick(now+1000,neutralPair(now+1000),Action::stop,0);
  assert(!strcmp(early.status,"STOPPED") && !early.volts);
  now+=1000;
  ready.tick(now,neutralPair(now),Action::hold,now,0,401);
  assert(ready.trace.neutralPairs==1 && ready.trace.hold.mv39==1650);
  assert(ready.state == State::running && ready.syncAdcToPwm());
  assert(ready.peak39==0 && ready.peak36==0);
  assert(!ready.reset(fixture,true,true) && ready.state==State::running);
  Jog broken(fixture,true);
  broken.end("DRIVER");
  assert(!broken.reset(fixture,true,true));
  // Synthetic current response, not a motor model. Exercise saturation,
  // recovery without windup and regulation across a change of gain.
  assert(!clarkeMa(0,0));
  for (unsigned deg=0;deg<360;++deg) {
    const float angle=deg*TWOPI_F/360;
    const int a=lroundf(235*cosf(angle)), b=lroundf(235*cosf(angle-TWOPI_F/3));
    assert(abs(clarkeMa(a,b)-TARGET_MA)<3);
    assert(clarkeMa(a,b)==clarkeMa(-a,-b) && clarkeMa(a,b)==clarkeMa(b,a));
  }
  // Replay the recorded signed deviations, using synthetic 400 us spacing.
  Jog recorded=ready;
  const int samples[][2]={{194,-255},{194,-261},{170,-243},{199,-243},
                           {219,-234},{204,-263},{226,-252},{325,-326}};
  unsigned when=now;
  for(auto &p:samples) recorded.monitor(when+=400,1650+p[0],1650+p[1]);
  assert(recorded.state==State::ended && !strcmp(recorded.status,"CURRENT_LIMIT"));
  assert(recorded.peakSumMa==1302 && recorded.volts==0 && clarkeMa(325,-326)==752);
  assert(recorded.trace.oldest(7).a==325 && !recorded.trace.eventCount);
  // Recorded 50 rpm tail, jog-1798475233891. Replay the signed pairs at
  // their measured intervals. Fixed inputs cannot predict motor response.
  {
    const int tail[][3]={{0,279,-266},{277,270,-252},{557,291,-271},{837,273,-252},
                         {1412,285,-247},{1785,291,-235},{2037,285,-253},{2320,287,-338}};
    Jog replay=ready;
    // Start this high-voltage replay beyond the soft-start envelope.
    for(unsigned i=1;i<=1200;++i) {
      const unsigned t=now+i*1000;
      replay.tick(t,{true,4090,1670,1630,{}},i%25?Action::none:Action::hold,t,0,400+i);
    }
    replay.trend={};
    replay.regulator.magnitude={};
    replay.volts=.246236f;
    replay.regulator.filteredMa=591;
    float before=0;
    for (unsigned i=0;i<8;++i) {
      const auto &r=tail[i];
      before=replay.volts;
      replay.tick(now+1200400+r[0],{true,4090,1650+r[1],1650+r[2],{}},Action::none,0);
      if(i<7) assert(replay.state==State::running && replay.volts<before);
    }
    assert(!strcmp(replay.status,"CURRENT_LIMIT") && replay.peakSumMa==1250 && !replay.volts);
    assert(before>.228f && before<.229f);
    assert(replay.trace.oldest(7).uv==uint32_t(before*1e6f+.5f));
  }
  {
    CurrentTrend raw;
    raw.add(400); raw.add(400); raw.add(1100);
    assert(raw.median==400 && fabs(decayRate(raw)-.96f)<1e-5f);
    raw.add(900);
    assert(fabs(decayRate(raw)-.96f)<1e-5f);
    raw.add(950);
    assert(fabs(decayRate(raw)-5.28f)<1e-5f);
    raw.add(1100); raw.add(1150);
    assert(fabs(decayRate(raw)-9.6f)<1e-5f);
    CurrentRegulator reg;
    assert(!reg.update(.004f,.36f,raw,1000,true)); // never command a reversal
    raw.add(300); raw.add(300);
    assert(reg.update(0,.36f,raw,1000,true)<=.000241f);
  }
  Jog captured=ready;
  for (unsigned i=1;i<=17;++i) {
    Acquisition adc{};
    adc.requested39=now+i*500-88;
    captured.monitor(now+i*500,1650+(i==10?250:10),1650-250,adc);
  }
  const auto &window=captured.trace;
  assert(window.eventCount==9 && window.trigger==4 && window.event[4].a==250);
  assert(window.event[0].us==3000 && window.event[8].us==7000 && window.event[4].adc.requested39==4912);
  assert(window.oldest(7).us==8500);
  assert(window.first.us==500 && window.first.a==10 && window.first.b==-250);
  // The 39 excursion window must survive wrap and a later spike. Skew
  // is signed for ordering, aggregated as absolute time across the attempt.
  {
    CurrentTrace c;
    Acquisition adc{};
    adc.skew=-120;
    adc.a.returned=-1450;
    for (unsigned i=1;i<=20;++i) {
      adc.requested39=0xffffff00u+i*400-50;
      c.add(i*400,i==10 || i==16 ? -363 : -190,189,.16f,2.89f,adc,false,0xffffff00u);
    }
    assert(c.maxSkewUs==120 && c.sumSkewUs==2400);
    assert(c.hasFirst39 && c.first39[0].us==3600 && c.first39[1].us==4000 && c.first39[2].us==4400);
    assert(c.first39[1].adc.requested39==3950 && c.first39[1].adc.a.returned==-1450);
    assert(c.isolated[0]==0 && c.isolated[1]==2);
  }
  // Replaying the terminal signed pairs from attempts 2, 3 and 4 of
  // 90B7E89F25AF must trip even with the new fixed GPIO36-first order.
  const int adcTrips[][2]={{371,-240},{-449,165},{240,-366}};
  for (auto &pair:adcTrips) {
    Jog replay=ready;
    Acquisition adc{};
    adc.skew=-120;
    replay.monitor(now+400,1650+pair[0],1650+pair[1],adc);
    assert(!strcmp(replay.status,"CURRENT_LIMIT") && !replay.volts);
    assert(replay.trace.count==1 && !replay.trace.hasFirst39);
  }
  // CDA541024075 runs 2–4 stopped on the first powered pair at zero command.
  const int startupTrips[][3]={{370,577,-459},{374,585,-465},{371,707,-419}};
  for (const auto &p:startupTrips) {
    Jog replay=ready;
    replay.trace.startup.record(now-400000);
    replay.monitor(now+p[0],1650+p[1],1650+p[2]);
    assert(!strcmp(replay.status,"CURRENT_LIMIT") && !replay.volts);
    const auto &first=replay.trace.first;
    assert(first.us==unsigned(p[0]) && first.a==p[1] && first.b==p[2] && !first.uv);
    assert(replay.reset(fixture,true,true));
    assert(!replay.trace.startup.loaded && !replay.trace.first.us);
  }
  auto trackingRaw=[](unsigned i) {
    return (4090+int(electricalTurns(i*1000)*4096/7))%4096;
  };
  Jog closed=ready;
  for(unsigned i=1;i<=4200;++i) {
    Sample s=still;
    // Synthetic balanced current vector along the alpha axis.
    s.raw=trackingRaw(i);
    const float ma=(i<=2100 ? 1000.f : i<=3300 ? 2000.f : 2500.f)*closed.volts;
    s.mv39+=int(ma*.5f+.5f);
    s.mv36-=int(ma*.25f+.5f);
    const unsigned t=now+i*1000;
    closed.tick(t,s,i%35?Action::none:Action::hold,t,0,400+i);
    assert(closed.state==State::running);
    if(i==2100) assert(closed.volts==fixture.ceiling() && closed.trace.oldest(7).uv==fixture.commandMv*1000);
    if(i==2150) assert(closed.volts<fixture.ceiling()-.001f);
    if(i==3000) assert(fabs(closed.regulator.filteredMa-TARGET_MA)<.01f*TARGET_MA);
    if(i==3300 || i==4200) {
      assert(fabs(closed.regulator.filteredMa-TARGET_MA)<3);
      assert(fabs(closed.volts-(TARGET_MA/(i==3300?2000.f:2500.f)))<.002f);
    }
  }
  closed.tick(now+4201000,{true,4090,1950,1350,{}},Action::none,0);
  assert(!strcmp(closed.status,"CURRENT_LIMIT") && !closed.volts);
  for (int channel : {0,1}) {
    Jog missing=ready;
    for(unsigned i=1;i<=1400;++i) {
      Sample sample=still;
      if(channel) sample.mv39+=10; else sample.mv36-=10;
      const unsigned t=now+i*1000;
      missing.tick(t,sample,i%35?Action::none:Action::hold,t,0,400+i);
    }
    assert(!strcmp(missing.status,"NO_FEEDBACK") && !missing.volts);
  }
  // Synthetic 854 mA spike, then foldback and shutdown. The previous
  // bench trace recorded the peak magnitude but not its signed pair.
  Jog trip=ready;
  for(unsigned i=1;i<=25;++i)
    trip.tick(now+i*1000,still,Action::none,0);
  assert(trip.radians>0 && trip.radians<.13f && trip.volts>0);
  const float beforeSpike=trip.volts;
  trip.tick(now+25441,{true,4090,2050,1623,{}},Action::none,0);
  assert(trip.state==State::running && trip.volts==beforeSpike && trip.peakSumMa==854);
  assert(trip.trace.count==8 && trip.trace.oldest(0).us==19000);
  const auto &last=trip.trace.oldest(7);
  assert(last.us==25441 && last.a==400 && last.b==-27 && last.uv==375 && last.mrad==0);
  trip.tick(now+26000,{true,4090,2050,1650,{}},Action::hold,now+26000);
  assert(trip.trend.median==BACKOFF_MA && trip.volts<beforeSpike && trip.peakMedianMa==BACKOFF_MA);
  trip.tick(now+26500,{true,4090,2250,1650,{}},Action::none,0);
  assert(!strcmp(trip.status,"CURRENT_LIMIT") && !trip.volts);
  // Replay the last eight signed pairs from the 167.342 ms bench stop.
  Jog logged=ready;
  int history[][2]={{17,9},{5,-1},{36,11},{7,-2},{5,-5},{21,28},{16,11},{155,18}};
  unsigned atPair=now;
  for (auto &p:history) logged.monitor(atPair+=200,1650+p[0],1650+p[1]);
  assert(logged.peakSumMa==346 && logged.peakMedianMa==98 && logged.state==State::running);
  logged.monitor(atPair+200,1650,1400);
  assert(logged.state==State::running && logged.peakSumMa==500);
  logged.monitor(atPair+400,1650,1250);
  assert(logged.state==State::running && logged.peakSumMa==800);
  logged.monitor(atPair+600,1650,1150);
  assert(logged.state==State::running && logged.peakSumMa==1000);
  logged.monitor(atPair+800,1650,1050);
  assert(logged.state==State::ended && logged.peakSumMa==LIMIT_MA);
  // Measured deviations from jog-1798471354294. Read order was not
  // recorded. Replay both orders and check that a raw trip always wins.
  for (int sign : {-1,1}) {
    Jog replay=ready;
    const int pairs[][2]={{-47,271},{-56,270},{-187,270},{-68,273},
                          {-71,266},{-61,268},{-76,266},{-289,279}};
    Acquisition adc{};
    unsigned at=now;
    for(auto &pair:pairs) {
      adc.skew=sign*(replay.trace.pairs%2?-40:40);
      replay.monitor(at+=200,1650+pair[0],1650+pair[1],adc);
    }
    assert(replay.state==State::running && replay.peakSumMa==1136);
    assert(replay.trace.isolated[sign>0?0:1]==1 && replay.trace.pairs==8);
    assert(!replay.trace.isolated[2] && !replay.trace.isolated[3]);
    replay.monitor(at+200,1650-321,1650+279,adc);
    assert(!strcmp(replay.status,"CURRENT_LIMIT") && replay.peakSumMa==1200);
    assert(replay.trace.oldest(7).adc.skew==adc.skew);
  }
  // Replay the last bench timing with synthetic current and motion.
  // A late valid angle cannot increase drive, delay Stop or mask current.
  Jog jitter=ready;
  for(unsigned i=1;i<=40;++i)
    jitter.tick(now+i*1000,still,i==35?Action::hold:Action::none,now+i*1000,0,435,1000);
  const float before=jitter.volts;
  jitter.tick(now+40327,still,Action::none,0,0,0,4113);
  assert(jitter.state==State::running && jitter.volts==before && before>0);
  Jog staleEncoder=jitter, interrupted=jitter, excessive=jitter;
  interrupted.tick(now+40500,still,Action::stop,0,0,0,4286);
  assert(!strcmp(interrupted.status,"STOPPED") && !interrupted.volts);
  excessive.tick(now+40500,{true,4090,2250,1650,{}},Action::none,0,0,0,4286);
  assert(!strcmp(excessive.status,"CURRENT_LIMIT") && !excessive.volts);
  for(unsigned age=5000;age<=ENCODER_US;age+=1000)
    staleEncoder.tick(now+36214+age,still,Action::none,0,0,0,age);
  assert(staleEncoder.state==State::running && staleEncoder.volts==before);
  staleEncoder.tick(now+36214+8366,still,Action::none,0,0,0,8366);
  assert(staleEncoder.state==State::ended && !strcmp(staleEncoder.status,"ENCODER_AGE"));
  assert(staleEncoder.limitUs==ENCODER_US && !staleEncoder.volts);
  for(unsigned i=41;i<=750;++i) {
    Sample s=still;
    if(i>200) s.raw=(4090+int((i>650?450:i-200)/2))%4096;
    s.mv39+=20; s.mv36-=20;
    jitter.tick(now+i*1000,s,i%35?Action::none:Action::hold,now+i*1000,0,400+i,1000);
  }
  assert(jitter.confirmed && jitter.log.onset.us==232000 && jitter.state==State::running);
  Jog peaks=ready;
  peaks.tick(now+1000,{true,4090,1647,1662,{}},Action::hold,now+1000);
  assert(peaks.peak39==3 && peaks.peak36==12);
  uint32_t start = now;
  auto fault = [&](const char *why, Sample s, unsigned dt) {
    Jog j = ready;
    now = start;
    step(j,s,Action::hold,dt);
    assert(!strcmp(j.status,why));
    step(j,still,Action::hold,1000);
    assert(!strcmp(j.status,why) && j.state==State::ended);
  };
  fault("RAIL",{true,4090,0,1650,{}},1000);
  fault("ENCODER",{false,0,1650,1650,{}},1000);
  // The logged maxima (124, 71 mV) were not simultaneous. Reproduce the
  // recorded 270 mA peak with synthetic pairs, then test a one-sided trip.
  Jog asymmetric=ready;
  asymmetric.monitor(start+100,1650+124,1650-11);
  asymmetric.monitor(start+200,1650-64,1650+71);
  assert(asymmetric.state==State::running && asymmetric.peakSumMa==270);
  assert(asymmetric.peak39==124 && asymmetric.peak36==71);
  asymmetric.monitor(start+300,1650,1650-599);
  assert(asymmetric.state==State::running && asymmetric.peakSumMa==1198);
  asymmetric.monitor(start+400,1650,1650-600);
  assert(!strcmp(asymmetric.status,"CURRENT_LIMIT") && !asymmetric.volts);
  fault("CURRENT_LIMIT",{true,4090,1650+124,1650+476,{}},1000);
  fault("CURRENT_LIMIT",{true,4090,1950,1350,{}},1000);
  fault("SENSE_GAP",still,PAIR_US+1);
  Jog delayedPair=ready;
  delayedPair.monitor(start+1000,1650,1650);
  assert(delayedPair.state==State::running && delayedPair.maxPairUs==1000);
  delayedPair.monitor(start+2014,1650,1650);
  assert(!strcmp(delayedPair.status,"SENSE_GAP") && delayedPair.maxPairUs==1014 &&
         delayedPair.faultUs==1014 && delayedPair.limitUs==1000 && !delayedPair.volts);
  for (int a : {-1,1}) for (int b : {-1,1}) {
    Jog j=ready;
    j.monitor(start+100,1650+a*299,1650+b*300);
    assert(j.state==State::running && j.peakSumMa==1198);
    j.monitor(start+250,1650+a*300,1650+b*300);
    assert(!strcmp(j.status,"CURRENT_LIMIT") && !j.volts && j.peakSumMa==LIMIT_MA);
    assert(j.maxPairUs==150 && j.elapsed==250);
    j.tick(start+300,still,Action::hold,start+300);
    assert(!strcmp(j.status,"CURRENT_LIMIT") && !j.volts);
    fault("CURRENT_LIMIT",{true,4090,1650+a*300,1650+b*300,{}},1000);
  }
  fault("SENSE_GAP",still,SAMPLE_US+1);
  Jog late=ready;
  late.checkSample(SAMPLE_US+1);
  assert(!strcmp(late.status,"RUN_SAMPLE") && !strcmp(late.faultStage,"RUNNING"));
  assert(late.faultUs==SAMPLE_US+1 && late.limitUs==SAMPLE_US && !late.volts);
  fault("STEP",{true,19,1650,1650,{}},1000);
  // Keep the lease valid for the full duration, including qualification.
  Heartbeat longHold;
  for(unsigned i=0;i<MAX_HOLD_MS;i+=25) {
    char msg[16];
    snprintf(msg,sizeof msg,"H%u",i);
    assert(longHold.accept(msg,start+i*1000));
  }
  char boundary[16];
  snprintf(boundary,sizeof boundary,"H%u",unsigned(MAX_HOLD_MS));
  assert(longHold.accept(boundary,start+MAX_HOLD_MS*1000));
  snprintf(boundary,sizeof boundary,"H%u",unsigned(MAX_HOLD_MS+1));
  assert(!longHold.accept(boundary,start+(MAX_HOLD_MS+1)*1000));
  // One short queue stall, followed by a burst. Never credit the queue
  // delay as fresh hold time, even across the micros() counter wrap.
  Heartbeat delayedBeats;
  assert(delayedBeats.accept("H0",origin));
  assert(delayedBeats.accept("H25",origin+26000));
  assert(delayedBeats.accept("H100",origin+142000));
  assert(delayedBeats.leaseUs==origin+100000);
  assert(delayedBeats.accept("H125",origin+143000));
  assert(!delayedBeats.accept("H150",origin+375000));
  // Simulate a 193 ms TCP gap with queued 25 ms sends across micros() wrap.
  // A delayed batch must neither expire early nor renew beyond the sent time.
  Heartbeat burst;
  assert(burst.accept("H0",origin) && burst.echoDue(origin));
  for (unsigned i=1;i<=7;++i) {
    const uint32_t arrival=origin+193000+i*100;
    char msg[16];
    snprintf(msg,sizeof msg,"H%u",25*i);
    assert(burst.accept(msg,arrival));
    assert(burst.echoDue(arrival)==(i==1 || i==7));
    assert(burst.leaseUs==origin+i*25000);
  }
  assert(burst.accept("H200",origin+201000) && burst.echoDue(origin+201000));
  assert(!burst.accept("H225",origin+450000));
  for (int sign : {-1,1})
  for (int profile=0;profile<6;++profile) {
    Jog moved=ready;
    int wraps=0;
    for(unsigned i=1;i<=END_US/1000;++i) {
      Sample s=still;
      // Independent seven-pair reference, including both encoder wrap directions.
      const int runMs=i>1500 ? int(i)-1500 : 0;
      int counts=i==70 || i>=1040 ? 16 : 0;
      if(profile==0) counts=0; // stationary
      if(profile==1) {
        const double t=runMs/1000.;
        const double turns=t<1.5 ? (2./3.+31.*t/18.)*t : 4.875+35./6.*(t-1.5);
        counts+=int(turns*4096/7);
      }
      if(profile==2) counts+=(runMs<1500 ? runMs : 1500)*2/5; // stall
      if(profile==3) counts+=(runMs<3000 ? runMs : 6000-runMs)*2/5; // reversal
      if(profile==4) counts+=runMs*2/5 + (runMs>=200 && runMs<240 ? -int((runMs-200)/2) :
                                          runMs>=240 && runMs<280 ? -int((280-runMs)/2) : 0);
      s.raw=(4090+sign*counts+TRAVEL_COUNTS)%4096;
      if(i==1040) { s.mv39+=14; s.mv36-=6; }
      if(i>=150 && i!=1040) { s.mv39+=20; s.mv36-=20; }
      const unsigned t=start+i*1000;
      const float lastAngle=moved.radians;
      moved.tick(t,s,i%35?Action::none:Action::hold,t,0,400+i);
      if(i==1050 && profile) assert(moved.confirmed && moved.state==State::running);
      if(profile==1 && i==3200) {
        // At the same time a different encoder position must change the
        // field. Test the lead clamp, then freeze the rotor after capture.
        auto phase=moved.phase;
        const int actual=moved.travel-moved.rotation.base;
        float nominal=0, lag=0;
        assert(!phase.update(3200000,actual,nominal));
        assert(!phase.update(3200000,actual-sign*16,lag));
        assert(fabsf(nominal-lag-TWOPI_F*8*RotorPhase::turnsPerCount)<.0001f);
        assert(!phase.update(3200000,actual-sign*160,lag));
        assert(fabsf(phase.error)>.25f);
        assert(fabsf(nominal-lag-TWOPI_F*(160*RotorPhase::turnsPerCount-1.f/12))<.01f);
        Jog stuck=moved;
        for(unsigned j=1;j<=100;++j)
          stuck.tick(t+j*1000,s,j%25?Action::none:Action::hold,t+j*1000,0,400+i+j);
        assert(!strcmp(stuck.status,"PHASE_LOST") && !stuck.volts);
        assert(stuck.reset(fixture,true,true) && !stuck.phase.locked && !stuck.phase.samples);
      }
      if(profile!=1 && i==3000) {
        assert(!strcmp(moved.status,"PHASE_ACQUIRE") && !moved.volts && !moved.phase.locked);
        break;
      }
      if(i<END_US/1000) {
        assert(moved.state==State::running && moved.volts<=fixture.ceiling());
        const float ms=i<200 ? i*i/400.f : i-100.f;
        assert(fabs(moved.volts-fminf(fixture.ceiling(),.24f*ms/1000))<.00001f);
        assert(moved.radians>=0 && moved.radians<TWOPI_F);
        if (moved.radians<lastAngle) ++wraps;
        const float change=moved.radians-lastAngle+(moved.radians<lastAngle?TWOPI_F:0.f);
        assert(change>0 && change<.041f);
        if(i>3050) {
          assert(moved.phase.locked && moved.phase.direction==sign);
          assert(fabs(change-50.*7/60000*TWOPI_F)<.0036f);
        }
      }
    }
    if(profile!=1) continue;
    assert(moved.state==State::ended && !moved.volts && moved.elapsed==END_US);
    assert(wraps==31 && moved.peakCommandUv==fixture.commandMv*1000 && moved.rotation.completed==WINDOWS);
    assert(moved.log.count==151 && moved.log.points[150].us==END_US);
    const auto &ph=moved.log.points[40];
    assert(ph.delta39==20 && ph.delta36==-20 && ph.mrad>1630 && ph.mrad<1655);
    assert(ph.rawMa==2*(abs(ph.delta39)+abs(ph.delta36)));
    if (profile) {
      assert(moved.log.onset.us==1040000 && moved.log.onset.counts==sign*16);
      assert(moved.log.onset.rawMa==40 && moved.log.onset.medianMa==80);
      assert(moved.log.onset.uv>225000 && moved.log.onset.uv<226000);
    }
    assert(!strcmp(moved.status,"SUSTAINED"));
    for (int n:moved.rotation.counts) assert(n*sign>=190);
    const int prior=moved.rampRaw;
    assert(moved.reset(fixture,true,true) && moved.seedDirection==sign);
    assert(!moved.phase.locked && !moved.volts && !moved.active());
    const float seed=moved.seedOffset+sign*prior*RotorPhase::turnsPerCount;
    assert(fabsf(seed-.5f)<.00001f);
  }
  assert(fabs(electricalTurns(START_US)-.5f)<1e-6f);
  assert(electricalTurns(1000)<.000001f);
  assert(fabsf((electricalTurns(START_US)-electricalTurns(START_US-1000))*1000.f-ENTRY_HZ)<.001f);
  assert(fabs(electricalTurns(START_US+RAMP_US)-5.375f)<1e-6f);
  assert(fabs(electricalTurns(END_US)-31.625f)<4e-6f);
  for(int sign:{-1,1}) {
    Jog limit=ready;
    for(int i=1;i<=TRAVEL_COUNTS/8;++i) {
      Sample s=still;
      s.raw=(4090+TRAVEL_COUNTS+sign*i*8)%4096;
      s.mv39+=20; s.mv36-=20;
      const unsigned t=start+i*1000;
      limit.tick(t,s,i%35?Action::none:Action::hold,t,0,400+i);
    }
    assert(limit.travel==sign*20480 && !strcmp(limit.status,"TRAVEL") && !limit.volts);
  }
  // A significant reversal inside a single positive window cannot pass.
  Rotation backtrack;
  backtrack.record(START_US,0);
  backtrack.record(START_US+100000,80);
  backtrack.record(START_US+200000,60);
  for(unsigned i=1;i<=WINDOWS;++i) backtrack.record(START_US+i*WINDOW_US,i*100);
  assert(!backtrack.sustained());
  // A long-running attempt still stops on one raw 1200 mA pair or release.
  for(int stop=0;stop<2;++stop) {
    Jog j=ready;
    for(unsigned i=1;i<=4000;++i) {
      const unsigned t=start+i*1000;
      Sample s=still;
      s.raw=trackingRaw(i);
      if(i==4000 && !stop) s.mv39+=600;
      else { s.mv39+=20; s.mv36-=20; }
      j.tick(t,s,i==4000 && stop?Action::stop:(i%35?Action::none:Action::hold),t,0,400+i);
    }
    assert(!j.volts && !strcmp(j.status,stop?"STOPPED":"CURRENT_LIMIT"));
    assert(j.resettable() && !j.reset(fixture,true,false) && !j.reset(fixture,false,true));
    assert(j.reset(fixture,true,true) && j.state==State::checking && !j.resettable());
    assert(!j.trace.count && !j.log.count && !j.elapsed && !j.peakSumMa && !j.regulator.filteredMa);
    // Recheck the entire stationary window. Held or replayed pulses cannot start.
    for (unsigned i=0;i<=200;++i) {
      unsigned t=start+4100000+i*10000;
      j.tick(t,still,Action::hold,t,0,500);
      assert(!j.active() && !j.volts);
    }
    assert(j.state==State::ready);
    j.tick(start+6110000,still,Action::hold,start+6110000,0,510);
    assert(j.state==State::ready);
    j.tick(start+6120000,still,Action::hold,start+6120000);
    assert(j.state==State::holding && !j.volts);
  }
  Jog gone=ready;
  for(unsigned i=1;i<LEASE_MS;++i) gone.tick(start+i*1000,still,Action::none,0);
  assert(gone.state==State::running && gone.volts>0);
  Jog releasedInGap=gone;
  releasedInGap.tick(start+249500,still,Action::stop,0);
  assert(!strcmp(releasedInGap.status,"STOPPED") && !releasedInGap.volts);
  gone.tick(start+250000,still,Action::hold,start+250000,0,650);
  assert(!strcmp(gone.status,"LINK_LOST") && !gone.volts && gone.faultUs==250000);
  Jog stale=ready;
  stale.tick(start+100,still,Action::hold,start-31000);
  assert(!strcmp(stale.status,"STALE_COMMAND") && !stale.volts);
  Jog lateStop=ready;
  for(unsigned i=1;i<=1100;++i) {
    const unsigned t=start+i*1000;
    lateStop.tick(t,{true,4090,1670,1630,{}},i==1100?Action::stop:(i%35?Action::none:Action::hold),t);
  }
  assert(!strcmp(lateStop.status,"STOPPED") && !lateStop.volts);
  puts("PASS Stage 4A sustained rotation, wrap, stall, reversal, onset, timing, release and current trip");
}

static void testHistory(const char *root) {
  stage4::ResultStore store{root};
  const char *id="abcdef0123456789-0000000001";
  const std::string first="{\"attempt\":1,\"trace\":\""+std::string(13500,'a')+"\"}";
  assert(store.append(id,first.c_str(),first.size()));
  assert(!store.append(id,"{}",2) && !store.append("../bad","{}",2));
  assert(store.append("abcdef0123456789-0000000002","{}",2));
  stage4::ResultStore reopened{root};
  assert(!reopened.stream([](const char *,size_t) {return false;}));
  std::string lines;
  assert(reopened.stream([&](const char *p,size_t n) {lines.append(p,n);return true;}));
  assert(lines==first+"\n{}\n" || lines=="{}\n"+first+"\n");
  puts("PASS terminal results survive reopen and cannot overwrite prior evidence");
}

int main(int argc,char **argv) {
  if(argc==2) testHistory(argv[1]);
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
