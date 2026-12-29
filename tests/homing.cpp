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
  static_assert(fixture.ceiling()==.760f && fixture.baseMv==360 && fixture.busVolts()==12.1f, "Voltage profile");
  static_assert(ALIGNMENT_MV==175 && VelocityLoop::kpMvPerRpm==1 && VelocityLoop::kiMvPerRpmS==10, "Voltage profile");
  static_assert(!Bench{true,true,0,true}.valid() && !Bench{true,true,12600,true}.valid(),
                "Unverified or excessive bus");
  static_assert(CONTROL_PERIOD_US==500 && WATCHDOG_PERIOD_US==1000 && LOOP_US==1000,
                "Control pacing and independent watchdog");
  static_assert(!Bench{false,true,12000,true}.valid() && !Bench{true,false,12000,true}.valid(),
                "Driver and mechanical checks required");
  static_assert(fixture.valid() && !board.valid(), "Synthetic setup only");
  {
    PwmStartup pwm;
    const uint32_t t=0xfffffff0u; // cross timer wrap during hold
    assert(!pwm.ready(t,3200,1600,1600,1600,false));
    pwm.record(t);
    assert(!pwm.settled(t+79));
    assert(pwm.settled(t+80));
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
  const Sample still{true,4090};
  Heartbeat beat;
  char staleBeat[]="H0@1", newBeat[]="H0@2", missingTag[]="H0";
  assert(!Heartbeat::stripAttempt(staleBeat,2) && !Heartbeat::stripAttempt(missingTag,2));
  assert(Heartbeat::stripAttempt(newBeat,2) && !strcmp(newBeat,"H0"));
  for(const char *bad : {"","H","H1","H-1","H1x","H2001","ARM"})
    assert(!beat.accept(bad,0));
  const uint32_t origin=0xffffd000u;
  // A completed 446 us read becomes available at the next control tick.
  // Schedule every third tick even when I2C starts a few us after notification.
  for (uint32_t startTime : {origin,0xfffffe00u}) {
    AngleSchedule schedule;
    uint32_t started=startTime, published=startTime;
    for (unsigned us=0;us<END_US;us+=CONTROL_PERIOD_US) {
      const uint32_t now=startTime+us;
      if (now-started>=446) published=started;
      assert(now-published<=SAMPLE_US);
      const bool due=schedule.due(started,published);
      assert(due==(us%ANGLE_PERIOD_US==0));
      if (due) started=now+13;
    }
    // Do not queue work while the previous transfer is outstanding.
    assert(!schedule.due(42,21));
    assert(!schedule.due(42,21));
    assert(schedule.due(42,42));
    assert(!schedule.due(42,42));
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
  // may arm on recovery or retain any part of the old stationary window.
  for (bool missing : {false,true}) {
    Jog startup(fixture,true);
    uint32_t t=0xffff0000u;
    for(int i=0;i<199;++i) startup.tick(t+=10000,still,Action::none,0);
    const Sample bad=missing ? Sample{false,0} : still;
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
  Jog ready(fixture,true);
  for (int i=0;i<=200;++i) step(ready,still,Action::none,10000);
  assert(ready.state == State::ready);
  Jog stalled=ready;
  stalled.tick(now+41000,still,Action::none,0);
  assert(!strcmp(stalled.status,"RECHECKING"));
  for (unsigned i=1;i<=201;++i)
    stalled.tick(now+41000+i*10000,{true,4090},Action::none,0);
  assert(stalled.state==State::ready && !strcmp(stalled.status,"READY"));
  stalled.tick(now+2102000,still,Action::none,0);
  assert(!strcmp(stalled.status,"RECHECKING"));
  stalled.tick(now+2103000,{true,15},Action::none,0);
  assert(!strcmp(stalled.status,"NOT_STILL"));
  Jog bumped = ready;
  bumped.tick(now+1000,{true,15},Action::hold,now+1000);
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
  for (unsigned i=1;i<=101;++i) {
    uint32_t t=now+10000*i;
    timeout.tick(t,still,Action::hold,t,0,(i-1)*10);
    if (i==41) {
      assert(timeout.state==State::holding && !timeout.volts);
      Jog fresh=timeout;
      fresh.tick(t+1000,still,Action::none,t+1000);
      assert(fresh.state==State::holding && fresh.startup.requested);
      fresh.startup.record(t+1050);
      fresh.tick(t+2000,still,Action::none,0);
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
  assert(recovered.state==State::holding && recovered.startup.requested);
  recovered.startup.record(at+1050);
  recovered.tick(at+2000,still,Action::none,0);
  assert(recovered.state==State::running && recovered.elapsed==0);
  Jog released=waiting;
  released.tick(at+1000,still,Action::stop,at+1000,0,0,8415);
  released.tick(at+2000,still,Action::hold,at+2000,0,402,1000);
  assert(!strcmp(released.status,"STOPPED") && !released.volts);
  Jog invalid=waiting;
  invalid.tick(at+1000,{false,0},Action::none,0,0,0,8415);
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
  pressed.tick(now+1000,still,Action::hold,now+1000);
  assert(!pressed.startup.requested);
  pressed.tick(now+5000,still,Action::stop,0);
  assert(!strcmp(pressed.status,"STOPPED"));
  assert(pressed.reset(fixture,true,true) && !pressed.startup.requested);
  for (int i=0;i<=400;++i) {
    now+=1000;
    ready.tick(now,{true,4090},i%40 ? Action::none : Action::hold,now,0,i);
    assert(ready.state==State::holding);
    assert(ready.startup.requested==(i==400));
  }
  ready.startup.record(now+50);
  Jog early=ready;
  early.tick(now+129,still,Action::none,0); // preload at +50 us
  assert(early.state==State::holding && !early.volts);
  early.tick(now+1000,still,Action::stop,0);
  assert(!strcmp(early.status,"STOPPED") && !early.volts);
  now+=1000;
  ready.tick(now,still,Action::hold,now,0,401);
  assert(ready.state == State::running && ready.startup.settled(now));
  assert(!ready.reset(fixture,true,true) && ready.state==State::running);
  Jog broken(fixture,true);
  broken.end("DRIVER");
  assert(!broken.reset(fixture,true,true));
  {
    VelocityLoop pi;
    pi.begin(.5f);
    pi.recovery=1;
    RegulationTimes times;
    auto step=[&](bool fresh) {
      return VoltageControl::update(.4f,.5f,1000,fresh,&pi,&times);
    };
    assert(fabsf(step(true)-.40048f)<1e-6f && times.recovery==1000);
    assert(step(false)==.4f);
    assert(VoltageControl::update(.4999f,.5f,1000,true,&pi,&times)==.5f);
    assert(times.ceiling==1000);
    pi.requestV=0;
    assert(!VoltageControl::update(.0003f,.5f,1000,false,&pi));
  }
  // Independent encoder stimulus: start aligned at 240 degrees, approach
  // 120 degrees, probe out and back, then track the seven-pair schedule.
  auto shaft=[](unsigned us) {
    if(us<1900000) {
      const double approach=fmax(0.,fmin(1.,(double(us)-800000.)/180000.));
      const double out=fmax(0.,fmin(1.,(double(us)-1200000.)/180000.));
      const double back=fmax(0.,fmin(1.,(double(us)-1550000.)/180000.));
      return (-approach+out-back)/3.;
    }
    const double t=(us-1900000)*1e-6;
    double turns=t<1.5 ? (2./3.+31.*t/18.)*t : 4.875;
    for(int j=0;j<6;++j) {
      const double u=fmax(0.,fmin(2.,t-1.5-2*j)), rise=fmax(0.,u-1.);
      turns+=35./6.*((j+1)*u+.5*rise*rise);
    }
    return turns-1./3.;
  };
  auto trackingRaw=[&](unsigned i) {
    return (4090+int(shaft(i*1000)*4096/7))%4096;
  };
  // Replay alignment, handoff and a speed deficit.
  Jog closed=ready;
  for(unsigned i=1;i<=4200;++i) {
    const unsigned t=now+i*1000;
    const int raw=trackingRaw(i>3000 ? 3000+(i-3000)/2 : i);
    const Action action=i%35?Action::none:Action::hold;
    closed.tick(t,{true,raw},action,t,0,400+i);
    assert(closed.state==State::running);
    if(i==1900) assert(fabsf(closed.volts-.175f)<1e-6f);
  }
  assert(closed.volts>.3f && closed.phase.locked);
  // A late angle cannot increase voltage or delay Stop.
  Jog jitter=ready;
  for(unsigned i=1;i<=40;++i)
    jitter.tick(now+i*1000,still,i==35?Action::hold:Action::none,now+i*1000,0,435,1000);
  const float before=jitter.volts;
  jitter.tick(now+40327,still,Action::none,0,0,0,4113);
  assert(jitter.state==State::running && jitter.volts==before && before>0);
  Jog staleEncoder=jitter, interrupted=jitter;
  interrupted.tick(now+40500,still,Action::stop,0,0,0,4286);
  assert(!strcmp(interrupted.status,"STOPPED") && !interrupted.volts);
  for(unsigned age=5000;age<=ENCODER_US;age+=1000)
    staleEncoder.tick(now+36214+age,still,Action::none,0,0,0,age);
  assert(staleEncoder.state==State::running && staleEncoder.volts==before);
  staleEncoder.tick(now+36214+8366,still,Action::none,0,0,0,8366);
  assert(staleEncoder.state==State::ended && !strcmp(staleEncoder.status,"ENCODER_AGE"));
  assert(staleEncoder.limitUs==ENCODER_US && !staleEncoder.volts);
  for(unsigned i=41;i<=750;++i) {
    Sample s=still;
    if(i>200) s.raw=(4090+int((i>650?450:i-200)/2))%4096;
    jitter.tick(now+i*1000,s,i%35?Action::none:Action::hold,now+i*1000,0,400+i,1000);
  }
  assert(jitter.confirmed && jitter.log.onset.us==232000 && jitter.state==State::running);
  uint32_t start = now;
  auto fault = [&](const char *why, Sample s, unsigned dt) {
    Jog j = ready;
    now = start;
    step(j,s,Action::hold,dt);
    assert(!strcmp(j.status,why));
    step(j,still,Action::hold,1000);
    assert(!strcmp(j.status,why) && j.state==State::ended);
  };
  fault("ENCODER",{false,0},1000);
  fault("LOOP_GAP",still,LOOP_US+1);
  Jog delayedLoop=ready;
  delayedLoop.tick(start+1000,still,Action::none,0);
  assert(delayedLoop.state==State::running && delayedLoop.maxLoopUs==1000);
  delayedLoop.tick(start+2014,still,Action::none,0);
  assert(!strcmp(delayedLoop.status,"LOOP_GAP") && delayedLoop.maxLoopUs==1014 &&
         delayedLoop.faultUs==1014 && delayedLoop.limitUs==1000 && !delayedLoop.volts);
  fault("LOOP_GAP",still,SAMPLE_US+1);
  Jog late=ready;
  late.checkSample(SAMPLE_US+1);
  assert(!strcmp(late.status,"RUN_SAMPLE") && !strcmp(late.faultStage,"RUNNING"));
  assert(late.faultUs==SAMPLE_US+1 && late.limitUs==SAMPLE_US && !late.volts);
  fault("STEP",{true,19},1000);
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
  // The two approaches end at the same angle with identical motion.
  assert(RotorPhase::alignField(0)==2*RotorPhase::probe);
  for(unsigned t=0;t<=350000;t+=1000) {
    const float a=RotorPhase::alignField(800000+t);
    assert(a==RotorPhase::alignField(1550000+t));
    assert(a>=RotorPhase::probe && a<=2*RotorPhase::probe);
  }
  assert(RotorPhase::alignField(1200000)==RotorPhase::probe);
  assert(RotorPhase::alignField(1550000)==2*RotorPhase::probe);
  // Both failed starts on 0911E7331B2F had signed legs of -123 and
  // -235 counts. Approach samples must not qualify either probe leg.
  RotorPhase failedProbe;
  for(unsigned t=0;t<START_US;t+=2000)
    failedProbe.observe(t,t<800000 ? 235 : t<1200000 ? 0 : t<1550000 ? -123 : -358);
  assert(!strcmp(failedProbe.calibrate(3017,-358),"ALIGN_TRAVEL"));
  assert(!failedProbe.locked && failedProbe.outbound==-123 && failedProbe.returning==-235);
  // Calibrate across wrap in both directions. A fixed encoder angle must
  // give a fixed field after the torque blend, even as reference speed rises.
  for (int sign:{-1,1}) {
    for(int raw:{2,953,3363,3364,4090}) {
      RotorPhase phase;
      for(unsigned us=0;us<START_US;us+=2000)
        phase.observe(us,sign*int(shaft(us)*4096/7));
      assert(!phase.calibrate(raw,-sign*195) && phase.direction==sign && phase.locked);
      assert(fabsf(phase.field(START_US,raw,0)-1.f/3)<.00001f);
      const float q=phase.field(START_US+RotorPhase::riseUs,raw,0);
      assert(fabsf(q-(1.f/3+.25f))<.001f);
      assert(fabsf(phase.field(6000000,raw,0)-q)<.00001f);
      const int shifted=(raw+sign*16+4096)%4096;
      assert(fabsf(phase.field(START_US+200000,shifted,0)-q-16*7.f/4096)<.00001f);
      assert(fabsf(phase.field(6000000,raw,.01f)-q-.01f)<.00001f);
    }
    for(int profile=0;profile<5;++profile) {
      Jog invalid=ready;
      for(unsigned i=1;i<=START_US/1000;++i) {
        Sample s=still;
        int counts=int(shaft(i*1000)*4096/7);
        if(profile==0) counts=0;                   // stuck
        if(profile==1 && i>1550) counts=0;       // no return
        if(profile==2 && i>1750) counts+=(i-1750)/2; // drifting
        if(profile==3 && i>1750) counts+=int(fmin(60.,i-1750.)); // hysteresis
        if(profile==4) counts*=4;                  // slipped pole
        s.raw=(4090+4096+sign*counts)%4096;
        const unsigned t=start+i*1000;
        invalid.tick(t,s,i%35?Action::none:Action::hold,t,0,400+i);
        if(i<START_US/1000) assert(invalid.state==State::running && !invalid.phase.locked);
      }
      assert(invalid.state==State::ended && !invalid.phase.locked && !invalid.volts);
      assert(!strcmp(invalid.status,profile==2?"ALIGN_UNSTABLE":
                                    profile==3?"ALIGN_RETURN":"ALIGN_TRAVEL"));
    }
    Jog moved=ready;
    int wraps=0;
    for(unsigned i=1;i<=END_US/1000;++i) {
      Sample s=still;
      s.raw=(4090+sign*int(shaft(i*1000)*4096/7)+TRAVEL_COUNTS)%4096;
      const unsigned t=start+i*1000;
      const float lastAngle=moved.radians;
      moved.tick(t,s,i%35?Action::none:Action::hold,t,0,400+i);
      if(i==1050) assert(moved.confirmed && !moved.phase.locked);
      if(i==START_US/1000) {
        assert(moved.phase.locked && moved.phase.direction==sign && moved.rotation.started);
        assert(fabsf(moved.radians-lastAngle)<.0001f);
        Jog stuck=moved;
        assert(moved.velocity.requestV==moved.volts);
        stuck.volts=.30f;
        stuck.velocity.begin(stuck.volts);
        for(unsigned j=1;j<=200;++j)
          stuck.tick(t+j*1000,s,j%25?Action::none:Action::hold,t+j*1000,0,400+i+j);
        assert(!strcmp(stuck.status,"STALL") && !stuck.volts);
        assert(stuck.elapsed==START_US+160000 && stuck.velocity.requestV>.30f);
        assert(stuck.reset(fixture,true,true) && !stuck.phase.locked && !stuck.phase.a.n);
        assert(!stuck.velocity.requestV && !stuck.velocity.integralV && !stuck.velocity.peakAssistV && !stuck.velocity.feedforwardV);
      }
      if(i==START_US/1000+200 || i==HANDOFF_US/1000+200) {
        Jog reverse=moved;
        Sample backwards=s;
        backwards.raw=(s.raw-sign*16+4096)%4096;
        reverse.tick(t+1000,backwards,Action::none,0);
        assert(!strcmp(reverse.status,"REVERSED") && !reverse.volts);
      }
      if(i<END_US/1000) {
        assert(moved.state==State::running && moved.volts<=fixture.ceiling());
        const float ms=i<200 ? i*i/400.f : i-100.f;
        assert(moved.volts<=moved.available && moved.volts<=.24f*ms/1000+.00001f);
        if (i<=START_US/1000) assert(fabs(moved.volts-fminf(.175f,.24f*ms/1000))<.00001f);
        assert(moved.radians>=0 && moved.radians<TWOPI_F);
        if(i<START_US/1000) continue;
        if (moved.radians<lastAngle) ++wraps;
        const float change=moved.radians-lastAngle+(moved.radians<lastAngle?TWOPI_F:0.f);
        assert(change>=0 && change<.23f);
        if(i>(START_US+RotorPhase::riseUs)/1000) {
          assert(moved.phase.locked && moved.phase.direction==sign);
          assert(fabs(change-referenceRpm(i*1000)*7./60000*TWOPI_F)<.012f);
        }
      }
    }
    assert(moved.state==State::ended && !moved.volts && moved.elapsed==END_US);
    assert(wraps==230 && moved.peakCommandUv>=ALIGNMENT_MV*1000 && moved.peakCommandUv<=fixture.commandMv*1000 && moved.rotation.completed==WINDOWS);
    assert(moved.log.count==179 && moved.log.points[178].us==END_US);
    const auto &ph=moved.log.points[48];
    assert(fabs(ph.mrad-1000*TWOPI_F*fmod(shaft(2399000)+2./3+.25,1.))<12);
    assert(moved.log.onset.us==815000 && moved.log.onset.counts==-sign*16);
    assert(!strcmp(moved.status,"SUSTAINED"));
    for (unsigned j=0;j<6;++j)
      assert(fabs(moved.rotation.counts[j]*sign-(j+1)*50.*4096/60)<1.);
    assert(moved.reset(fixture,true,true) && !moved.phase.direction && !moved.phase.zero);
    assert(!moved.phase.locked && !moved.volts && !moved.active());
  }
  assert(END_US==14400000 && referenceRpm(END_US)==300);
  // No voltage step at lock, no hidden integral during slew or clipping.
  VelocityLoop pi;
  pi.begin(.2f);
  assert(pi.requestV==.2f && !pi.feedforwardV && !pi.assistV);
  const float entry=referenceRpm(START_US);
  const float ff25=(25.f-entry)*.0016f, ff50=ff25+.050f;
  assert(VelocityLoop::feedforward(0)==0 && VelocityLoop::feedforward(entry)==0);
  assert(fabsf(VelocityLoop::feedforward(15)-(15-entry)*.0016f)<1e-6f);
  assert(fabsf(VelocityLoop::feedforward(25)-ff25)<1e-6f);
  assert(fabsf(VelocityLoop::feedforward(25.5f)-ff25-.001f)<1e-6f);
  assert(fabsf(VelocityLoop::feedforward(300)-.58085714f)<1e-6f);
  for (int i=1;i<=3000;++i) {
    float at=VelocityLoop::feedforward(i*.1f);
    float change=at-VelocityLoop::feedforward((i-1)*.1f);
    assert(change>=0 && change<.000201f && at+.175f<.760f);
  }
  assert(!pi.update(50,50,20000,.2f,.36f) && fabs(pi.requestV-.2f-ff50)<1e-6f);
  assert(!pi.update(50,70,20000,.27f,.36f) && fabs(pi.requestV-.176f-ff50)<1e-6f);
  assert(!pi.update(50,30,20000,pi.requestV,.36f) && fabs(pi.requestV-.220f-ff50)<1e-6f);
  const float pending=pi.integralV;
  for(int i=0;i<100;++i) assert(!pi.update(50,30,20000,.28f,.36f));
  assert(pi.integralV==pending);
  for(int i=0;i<100;++i) assert(!pi.update(300,100,20000,.44f,.44f));
  assert(pi.integralV==pending && pi.requestV==.44f && pi.recovery==1);
  assert(!pi.update(50,100,20000,.44f,.36f) && pi.requestV<.25f && !pi.recovery);
  assert(!strcmp(pi.update(300,361,20000,.4f,.76f),"OVERSPEED"));
  // Allow feedback to cancel feedforward under sustained overspeed.
  for(int i=0;i<100;++i) assert(!pi.update(300,350,20000,pi.requestV,.76f));
  assert(!pi.requestV);
  // A fresh low-speed deficit gets a bounded boost after lead blending.
  VelocityLoop launch;
  launch.begin(.175f);
  assert(!launch.update(10,0,20000,.175f,.36f,false) && !launch.assistV && !launch.recovery);
  assert(!launch.update(15,0,20000,.16f,.36f) && fabs(launch.assistV-.025f)<1e-6f);
  assert(launch.recovery==1 && launch.requestV>.22f);
  assert(fabs(VoltageControl::update(.16f,.36f,1000,true,&launch)-.16048f)<1e-6f);
  assert(VoltageControl::update(.16f,.36f,1000,false,&launch)==.16f);
  assert(!launch.update(16,6,20000,.17f,.36f) && fabs(launch.assistV-.0125f)<1e-6f);
  assert(!launch.update(16,12,20000,.185f,.36f) && !launch.assistV);
  assert(!launch.update(16,18,20000,.185f,.36f) && !launch.assistV && !launch.recovery);
  assert(!launch.update(16,-1,20000,.185f,.36f) && !launch.assistV && !launch.recovery);
  assert(!launch.update(50,2,20000,.185f,.36f) && !launch.assistV && launch.recovery==1);
  for (float ref : {49.99f,50.f,50.01f}) {
    assert(!launch.update(ref,ref-6,20000,.2f,.36f));
    assert(fabsf(launch.recovery-.6f)<.001f && !launch.assistV);
    assert(fabsf(VoltageControl::update(.2f,.36f,1000,true,&launch)-.200384f)<1e-6f);
    assert(VoltageControl::update(.2f,.36f,1000,false,&launch)==.2f);
  }
  assert(!launch.update(50,51,20000,.2f,.36f) && !launch.recovery);
  assert(!launch.update(100,90,20000,.36f,.424f) && fabsf(launch.recovery-.16f)<1e-6f);
  assert(fabs(launch.peakAssistV-.025f)<1e-6f);
  // Synthetic first-order speed response. Verify closed-loop correction
  // after a load step at constant reference with unchanged shunt feedback.
  {
    VelocityLoop loop;
    float volts=.2f, rpm=0;
    loop.begin(volts);
    for(unsigned i=1;i<=6000;++i) {
      const float drag=i<=3000 ? .15f : .20f;
      rpm+=(fmaxf(0.f,500*(volts-drag))-rpm)*.01f;
      if(i%20==0) assert(!loop.update(100,rpm,20000,volts,.44f));
      volts=VoltageControl::update(volts,.44f,1000,true,&loop);
      assert(volts>=0 && volts<=.44f);
      if (i==3000 || i==6000) {
        assert(fabs(rpm-100)<1 && fabs(volts-(.2f+drag))<.002f);
        printf("PASS synthetic 100 rpm, %.1f mV command, %.2f rpm feedback\n",volts*1000,rpm);
      }
    }
  }
  // The speed loop must back off above target and restore drive as the rotor lags.
  // Then hold 80 rpm through the remaining steps. Lag alone cannot abort
  // commutation, nor can persistent underspeed count as a successful run.
  for (int sign:{-1,1}) {
    Jog lagging=ready;
    double turns=0;
    float handoffVolts=0, reducedVolts=0;
    for(unsigned ms=1;ms<=END_US/1000;++ms) {
      if(ms<=HANDOFF_US/1000) turns=shaft(ms*1000)/7.;
      else turns+=(ms<=3700 ? 65. : ms<=4900 ? 40. : 80.)/60000;
      Sample s=still;
      s.raw=(4090+TRAVEL_COUNTS+sign*int(turns*4096))%4096;
      const unsigned t=start+ms*1000;
      lagging.tick(t,s,ms%25?Action::none:Action::hold,t,0,400+ms);
      if(ms<END_US/1000) assert(lagging.state==State::running);
      if(ms==HANDOFF_US/1000) handoffVolts=lagging.volts;
      if(ms==3700) {
        const auto &last=lagging.log.points[lagging.log.count-1];
        assert(last.requestMv<handoffVolts*1000 && last.rpmTenths*sign>630);
        reducedVolts=lagging.volts;
        assert(reducedVolts<handoffVolts-.02f);
      }
      if(ms==6400) assert(fabs(lagging.velocity.requestV-lagging.available)<.002f && lagging.phase.locked &&
                         lagging.volts>reducedVolts+.02f);
    }
    assert(!strcmp(lagging.status,"OFF_SPEED") && !lagging.volts);
    assert(lagging.highSpeed.total==10000000 && lagging.highSpeed.recovery && lagging.highSpeed.ceiling);
    assert(lagging.reset(fixture,true,true) && !lagging.phase.direction);
    assert(!lagging.highSpeed.total && !lagging.highSpeed.recovery && !lagging.highSpeed.ceiling);
    assert(!lagging.velocity.integralV && lagging.speed.rpm==0);
  }
  assert(stepLimit(50,4000)==24 && stepLimit(300,1700)==46 && stepLimit(300,8000)==93);
  Speed speed;
  assert(speed.ceiling(300,1)==.36f);
  speed.rpm=300;
  assert(speed.ceiling(300,0)==.36f && speed.ceiling(300,-1)==.36f);
  assert(speed.ceiling(50,1)==.36f && speed.ceiling(300,1)==.76f);
  speed.rpm=-100;
  assert(speed.ceiling(300,-1)==.44f && speed.ceiling(300,1)==.36f);
  // Independent loop and encoder clocks. Repeated angles are the same
  // observation until another 1.7 ms acquisition finishes 300 us later.
  for(int sign:{-1,1}) {
    Jog sampled=ready;
    for(unsigned us=CONTROL_PERIOD_US;us<=END_US;us+=CONTROL_PERIOD_US) {
      const unsigned stamp=(us-300)/1700*1700, age=us-stamp;
      Sample s=still;
      // Integrate the independent stepped reference on the encoder clock.
      double turns=shaft(stamp);
      s.raw=(4090+TRAVEL_COUNTS+sign*int(turns*4096/7))%4096;
      const unsigned t=start+us;
      sampled.tick(t,s,us%25000?Action::none:Action::hold,t,0,400+us/1000,age);
      if(us<END_US) assert(sampled.state==State::running);
      if(us==13500000) {
        // Accurate speed needs no forced rise to the voltage ceiling.
        assert(fabsf(sampled.speed.rpm*sign-300)<1 && sampled.available>.75f);
        assert(sampled.volts>.74f && sampled.volts<=sampled.available && fabsf(sampled.volts-sampled.velocity.requestV)<.002f);
        Jog delayed=sampled;
        delayed.tick(t+LOOP_US+1,s,Action::none,0,0,0,age+LOOP_US+1);
        assert(!strcmp(delayed.status,"LOOP_GAP") && !delayed.volts);
        Jog jump=sampled;
        s.raw=(s.raw+100)%4096;
        jump.tick(t+500,s,Action::none,0);
        assert(!strcmp(jump.status,"STEP") && !jump.volts);
      }
    }
    assert(!strcmp(sampled.status,"SUSTAINED") && !sampled.volts);
    for(unsigned j=0;j<6;++j)
      assert(fabs(sampled.rotation.counts[j]*sign*60./4096-(j+1)*50.)<1.);
  }
  for(int sign:{-1,1}) {
    Jog limit=ready;
    limit.travel=sign*(TRAVEL_COUNTS-8);
    Sample s=still;
    s.raw=(4090+4096+sign*8)%4096;
    limit.tick(start+1000,s,Action::none,0);
    assert(limit.travel==sign*34*4096 && !strcmp(limit.status,"TRAVEL") && !limit.volts);
  }
  // A significant reversal inside a single positive window cannot pass.
  Rotation backtrack;
  backtrack.record(START_US,0);
  backtrack.record(START_US+100000,80);
  backtrack.record(START_US+200000,60);
  for(unsigned i=0;i<2*WINDOWS;++i) backtrack.record(HANDOFF_US+i*WINDOW_US,100+i*100);
  assert(backtrack.completed==6 && !backtrack.sustained());
  // A long-running attempt still stops on encoder loss or Stop.
  for(int stop=0;stop<2;++stop) {
    Jog j=ready;
    for(unsigned i=1;i<=4000;++i) {
      const unsigned t=start+i*1000;
      Sample s=still;
      s.raw=trackingRaw(i);
      if(i==4000 && !stop) s.valid=false;
      j.tick(t,s,i==4000 && stop?Action::stop:(i%35?Action::none:Action::hold),t,0,400+i);
    }
    assert(!j.volts && !strcmp(j.status,stop?"STOPPED":"ENCODER"));
    assert(j.resettable() && !j.reset(fixture,true,false) && !j.reset(fixture,false,true));
    assert(j.reset(fixture,true,true) && j.state==State::checking && !j.resettable());
    assert(!j.startup.loaded && !j.log.count && !j.elapsed && !j.maxLoopUs);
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
    lateStop.tick(t,{true,4090},i==1100?Action::stop:(i%35?Action::none:Action::hold),t);
  }
  assert(!strcmp(lateStop.status,"STOPPED") && !lateStop.volts);
  puts("PASS Stage 4A sustained rotation, wrap, stall, reversal, onset, pacing, Stop and encoder faults");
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
  unsigned count=0,last=0;
  assert(reopened.inventory(count,last) && count==2 && last==0);
  const char *newId="fedcba9876543210-0000000001";
  const std::string seq="{\"history_seq\":42,\"attempt\":1}";
  assert(reopened.append(newId,seq.c_str(),seq.size()));
  assert(reopened.inventory(count,last) && count==3 && last==42);
  auto verified=[&](FILE *in) {
    char block[512];
    std::string bytes;
    while (const size_t n=fread(block,1,sizeof block,in)) bytes.append(block,n);
    return bytes==first+"\n";
  };
  assert(!reopened.retire(id,20,verified));
  assert(!reopened.retire("../bad",21,verified));
  assert(!reopened.retire(newId,21,verified));
  assert(!reopened.retire(id,21,[](FILE*){return true;}));
  assert(reopened.retire(id,21,verified));
  assert(!reopened.retire(id,21,verified));
  assert(reopened.inventory(count,last) && count==2 && last==42);
  puts("PASS terminal history, sequence recovery, unsynced retention and verified retirement");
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
