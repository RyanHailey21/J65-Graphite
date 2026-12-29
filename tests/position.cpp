// Simulated encoder and load. Never connects to hardware.
#define J65_STAGE5
#include "../Controller/src/Stage4.h"
#include <cassert>
#include <initializer_list>
using namespace stage4;

constexpr Bench fixture={true,true,12300,false};
struct Trial {
  Jog jog{fixture,true};
  uint32_t now=0xffe00000u, clicked=0;
  int zero=4088;
  void tick(int raw,Action action=Action::none,int degrees=0,uint32_t age=0) {
    now+=500;
    jog.tick(now,{true,raw&4095},action,now,0,(now-clicked)/1000,age,degrees);
    if (jog.startup.requested && !jog.startup.loaded) jog.startup.record(now);
  }
  void ready(int degrees) {
    for(int i=0;i<4200;i++) tick(zero);
    assert(jog.state==State::ready);
    clicked=now;
    tick(zero,Action::hold);
    assert(jog.state==State::ready && !jog.volts);
    tick(zero,Action::home,31);
    assert(!jog.servo.joint.homed());
    tick(zero,Action::home,degrees);
    tick(zero,Action::home,-degrees);
    assert(jog.servo.excursion==degrees && !jog.volts && !jog.active());
  }
  void start() {
    clicked=now;
    while(jog.state!=State::running) {
      assert(now-clicked<1100000);
      tick(zero,Action::hold);
    }
    assert(!jog.volts);
  }
};
static void cycle(int target,int sign,float friction,bool delayed=false) {
  Trial t;
  t.ready(target);
  t.start();
  auto &j=t.jog;
  float counts=0, rpm=0;
  int polarity=0, sensed=t.zero;
  uint32_t age=0;
  unsigned due=2;
  bool jittered=false, advanced=false;
  float peakRef=0, peakRpm=0;
  for(unsigned i=0;i<stage4::MAX_CYCLE_US/500+1 && j.active();++i) {
    if(!j.phase.locked) {
      counts=sign*(RotorPhase::alignField(j.elapsed)-2*RotorPhase::probe)/RotorPhase::turnsPerCount;
    } else {
      // Crude viscous + breakaway model. Derive drive polarity from the
      // actual commutation angle, not the requested position or PI output.
      const float angle=TWOPI_F*(sign*counts*RotorPhase::turnsPerCount+2*RotorPhase::probe);
      const float torque=sign*sinf(j.radians-angle)*j.volts;
      const float terminal=copysignf(fmaxf(0,fabsf(torque)-friction)/.002f,torque);
      rpm+=(terminal-rpm)*.025f;
      counts+=rpm*4096.f/120000.f;
      if (polarity && polarity!=j.servo.polarity) assert(j.volts<.001f);
      polarity=j.servo.polarity;
    }
    // Sample every 1.5 ms with a single extra 5 ms delay at speed.
    age+=500;
    if (!delayed || i==due) {
      sensed=t.zero+int(lroundf(counts));
      age=0;
      due=i+3;
      if (delayed && !jittered && fabsf(j.speed.rpm)>520) {
        due+=10;
        jittered=true;
      }
    }
    t.tick(sensed,i%50==0?Action::hold:Action::none,0,age);
    if (age==1000 && fabsf(j.speed.rpm)>500 && fabsf(j.servo.reference)>450) {
      const float shift=j.radians/TWOPI_F-j.phase.rotor(sensed&4095)-j.phase.lead;
      assert((shift-roundf(shift))*j.phase.direction*j.servo.polarity>0);
      advanced=true;
    }
    if (j.volts>.760f) {
      assert(j.phase.locked && fabsf(j.servo.reference)>300 && j.servo.polarity*j.speed.rpm>175);
    }
    assert(j.volts<=j.available && j.volts>=0 && j.volts<=fixture.ceiling());
    peakRef=fmaxf(peakRef,fabsf(j.servo.reference));
    peakRpm=fmaxf(peakRpm,fabsf(j.speed.rpm));
    assert(peakRef<=stage5::Servo::maxRpm);
  }
  if (delayed) assert(jittered && advanced);
  assert(j.servo.peakRef==peakRef && j.servo.peakMeasured==peakRpm);
  if(abs(target)==90) {
    assert(peakRef==600.f);
    // The previous speed-dependent envelope trapped the 175 mV loss
    // case near 263 rpm. Exercise that case in both directions.
    assert(peakRpm>500.f && j.peakCommandUv>760000);
    assert(j.log.count>SweepLog::initial && j.log.count<SweepLog::capacity);
    assert(j.elapsed-j.log.points[j.log.count-1].us<=100000);
  }
  if(strcmp(j.status,"POSITIONED"))
    fprintf(stderr,"%d %d %s at %.3f, reached %d, elapsed %u\n",target,sign,j.status,j.servo.position,j.servo.reachedMdeg,j.elapsed);
  assert(!strcmp(j.status,"POSITIONED") && !j.volts);
  assert(abs(j.servo.reachedMdeg-target*1000)<=300 && fabsf(j.servo.position)<=.3f);
  assert(j.servo.firstBandUs[0]>START_US && j.servo.firstBandUs[0]<j.servo.reachedUs);
  assert(j.servo.firstBandUs[1]>j.servo.reachedUs && j.servo.firstBandUs[1]<j.elapsed);
  assert(j.servo.reachedUs>START_US && j.elapsed-j.servo.reachedUs>400000);
  assert(j.reset(fixture,true,true) && !j.servo.joint.homed() && !j.servo.excursion);
}
// A slow, moving shaft avoids STALL but cannot reach its target in time.
static void timeout(int target,uint32_t deadline) {
  Trial t;
  t.ready(target);
  t.start();
  auto &j=t.jog;
  float counts=0;
  for (uint32_t us=500;us<=deadline;us+=500) {
    assert(j.state==State::running);
    if (!j.phase.locked)
      counts=(RotorPhase::alignField(j.elapsed)-2*RotorPhase::probe)/RotorPhase::turnsPerCount;
    else counts+=4*4096.f/120000.f;
    t.tick(t.zero+int(lroundf(counts)),us%25000==0?Action::hold:Action::none);
  }
  assert(!strcmp(j.status,"POSITION_TIMEOUT") && !j.volts && j.elapsed==deadline);
  assert(j.log.count==SweepLog::initial+(deadline-HANDOFF_US)/(2*SweepLog::period)+1);
  assert(j.log.count<SweepLog::capacity && j.log.points[j.log.count-1].us==deadline);
}
// Replay the 204/205-count boundary from run 4 on both legs.
static void settle(int sign) {
  stage5::Servo s;
  VelocityLoop pi;
  s.excursion=sign*90;
  uint32_t now=0;
  auto tick=[&](float error,float rpm=0,float volts=0) {
    s.position=s.goal()-sign*error;
    now+=20000;
    return s.update(rpm,20000,now,volts,.36f,pi);
  };
  assert(!tick(.35f) && !s.settling && !s.quietUs);
  assert(!tick(.29f) && s.settling);
  assert(!tick(.35f) && s.quietUs==40000);
  assert(!tick(.41f) && !s.settling && !s.quietUs && s.settleRetries==1);
  assert(!tick(.35f) && !s.settling);
  for (int leg=0;leg<2;++leg) {
    assert(!tick(.29f,0,.03f) && s.settling && !s.quietUs);
    assert(!tick(.35f,4) && s.settling && !s.quietUs);
    for (int i=0;i<20;++i) {
      const char *result=tick((204+i%2)*6.f/4096.f);
      assert(!pi.requestV);
      if (i<19) assert(!result && s.returning==bool(leg));
      else if (!leg) assert(!result && s.returning && !s.settling && !s.quietUs);
      else assert(result && !strcmp(result,"POSITIONED"));
    }
  }
}
// The +30 degree bench run reached 0.29 degrees at 6.9 rpm, then
// relaxed by roughly 0.16 degrees on release. Model that relaxation
// on both legs. Only continued inbound movement can earn the margin.
static void approach(int sign,bool returning) {
  stage5::Servo s;
  s.excursion=sign*30;
  s.returning=returning;
  s.polarity=returning ? sign : -sign;
  s.tracking=true;
  s.reference=s.polarity*12.f;
  VelocityLoop pi;
  pi.begin(.14f);
  uint32_t now=0;
  auto tick=[&](float error,float inbound,float volts) {
    s.position=s.goal()+s.polarity*error;
    now+=20000;
    return s.update(s.polarity*inbound,20000,now,volts,.36f,pi);
  };
  for (float inbound:{-5.f,0.f,3.f,13.f,30.f}) {
    auto probe=s;
    auto loop=pi;
    probe.position=s.goal()+s.polarity*.29f;
    assert(!probe.update(s.polarity*inbound,20000,20000,.15f,.36f,loop));
    assert(probe.settling && !probe.finishUntil && !loop.requestV);
  }
  auto bounded=s;
  auto loop=pi;
  for (unsigned i=0;i<=10;++i) {
    bounded.position=bounded.goal()+bounded.polarity*(.29f-.008f*i);
    assert(!bounded.update(s.polarity*4.f,20000,20000*(i+1),.15f,.36f,loop));
    assert((loop.requestV>0)==(i<10));
  }
  float gap=.29f;
  for (int i=0;i<=10;++i) {
    assert(!tick(gap,6.9f,.15f));
    if (!pi.requestV) break;
    assert(pi.requestV<=.17501f && !s.quietUs && s.returning==returning);
    gap-=6.9f*.020f/stage5::Servo::rpmPerDegS;
  }
  assert(!pi.requestV && gap<.18f && !s.finishUntil);
  assert(!tick(gap,4,.05f) && !pi.requestV);
  const char *result=nullptr;
  for (int i=1;i<=20;++i) {
    result=tick(gap+.008f*i,-2.f,0);
    assert(!pi.requestV && !s.settleRetries);
    if (i<20) assert(!result && s.returning==returning);
  }
  assert(s.returning && s.firstBandUs[returning]==20000);
  if (returning) assert(result && !strcmp(result,"POSITIONED"));
  else assert(!result && s.reachedUs==now);
}
int main() {
  assert(!authorized && stage5::enabled);
  static_assert(stage5::Servo::maxRpm==600 && stage5::Servo::accelRpmS==480,"servo profile");
  static_assert(VoltageControl::servoRiseMvS==960,"running slew");
  for (int sign:{1,-1}) {
    settle(sign);
    for (bool returning:{false,true}) approach(sign,returning);
    Speed speed;
    speed.rpm=sign*175;
    assert(speed.ceiling(600,sign)==.760f);
    speed.rpm=sign*200;
    assert(speed.ceiling(600,sign)==.860f);
    speed.rpm=sign*300;
    assert(speed.ceiling(600,sign)==1.060f);
    speed.rpm=sign*50;
    assert(speed.ceiling(600,sign)==.360f);
    speed.rpm=sign*75;
    assert(speed.ceiling(600,sign)==.440f && speed.ceiling(75,sign)==.400f);
    speed.rpm=sign*263;
    assert(speed.ceiling(600,sign)==.986f && speed.ceiling(250,sign)==.680f);
    speed.rpm=sign*450;
    assert(speed.ceiling(600,sign)==1.360f && speed.ceiling(300,sign)==.760f);
    speed.rpm=sign*700;
    assert(speed.ceiling(50,sign)==.360f && speed.ceiling(600,-sign)==.360f);
    assert(speed.ceiling(600,sign)==1.360f && speed.ceiling(700,sign)==1.360f);
  }
  for(const char *bad:{"","0","+5","-30a","--5","31","5.0","-0"}) assert(!stage5::Servo::parse(bad));
  assert(stage5::Servo::parse("-15")==-15 && stage5::Servo::parse("-90")==-90);
  assert(stage5::Servo::parse("90")==90 && !stage5::Servo::parse("91"));
  assert(cycleUs(30)==14400000 && cycleUs(-90)==20000000);
  for(int sign:{1,-1}) for(int target:{-30,-15,-5,5,15,30,-90,90})
    for(float loss:{.105f,.125f,.175f}) cycle(target,sign,loss);
  puts("PASS 48 simulated servo round trips including inverse commutation and encoder wraps");
  for(int sign:{1,-1}) for(int target:{-90,90})
    for(float loss:{.125f,.175f}) cycle(target,sign,loss,true);
  assert(stepLimit(300,4400,-313.9f)>=94 && stepLimit(0,2500,150)>=26);
  assert(stepLimit(0,9000,-900)==stepLimit(0,8000,720));
  Trial jump;
  jump.ready(5);
  jump.start();
  jump.tick(jump.zero+150);
  assert(!strcmp(jump.jog.status,"STEP") && !jump.jog.volts);
  Trial stale;
  stale.ready(5);
  stale.start();
  for (uint32_t age=500;age<=8500;age+=500) stale.tick(stale.zero,Action::none,0,age);
  assert(!strcmp(stale.jog.status,"ENCODER_AGE") && !stale.jog.volts);
  timeout(-30,14400000);
  timeout(-90,20000000);
  Heartbeat beat;
  char msg[24];
  for (uint32_t ms=0;ms<=21250;ms+=25) {
    snprintf(msg,sizeof msg,"H%u",unsigned(ms));
    assert(beat.accept(msg,ms*1000));
  }
  assert(!beat.accept("H21251",21251000));
  puts("PASS 8 delayed round trips, endpoint hysteresis, jump rejection, both timeouts, log tails and heartbeat boundary");
  Trial t;
  t.ready(5);
  t.now+=11000;
  t.tick(t.zero);
  assert(!strcmp(t.jog.status,"HOME_LOST"));
  for(bool stop:{false,true}) {
    Trial a; a.ready(-5); a.start();
    for(int i=0;i<550;++i) a.tick(a.zero,stop?Action::stop:Action::none);
    assert(!strcmp(a.jog.status,stop?"STOPPED":"LINK_LOST") && !a.jog.volts);
  }
  stage5::Servo s;
  s.excursion=-5;
  s.position=-7.1f;
  assert(!s.inRange());
  s.position=2.1f;
  assert(!s.inRange());
  s.position=0;
  VelocityLoop pi;
  for (int sign:{1,-1})
    assert(!strcmp(s.update(sign*721,20000,0,0,.36f,pi),"OVERSPEED"));
  assert(!s.update(0,20000,0,0,.36f,pi)); // release neutral before applying voltage
  for(int i=0;i<29;i++) assert(!s.update(0,20000,0,.18f,.36f,pi));
  const char *fault=s.update(0,20000,0,.18f,.36f,pi);
  assert(fault && !strcmp(fault,"STALL"));
}
