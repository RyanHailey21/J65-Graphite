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
  void tick(int raw,Action action=Action::none,int degrees=0) {
    now+=500;
    jog.tick(now,{true,raw&4095},action,now,0,(now-clicked)/1000,0,degrees);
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
static void cycle(int target,int sign,float friction) {
  Trial t;
  t.ready(target);
  t.start();
  auto &j=t.jog;
  float counts=0, rpm=0;
  int polarity=0;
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
    t.tick(t.zero+int(lroundf(counts)),i%50==0?Action::hold:Action::none);
    assert(j.volts<=j.available && j.volts>=0 && j.volts<=fixture.ceiling());
    peakRef=fmaxf(peakRef,fabsf(j.servo.reference));
    peakRpm=fmaxf(peakRpm,fabsf(j.speed.rpm));
    assert(peakRef<=stage5::Servo::maxRpm);
  }
  assert(j.servo.peakRef==peakRef && j.servo.peakMeasured==peakRpm);
  if(abs(target)==90) {
    assert(peakRef==300.f && peakRpm>250.f);
    assert(j.log.count>SweepLog::initial && j.log.count<SweepLog::capacity);
    assert(j.elapsed-j.log.points[j.log.count-1].us<=100000);
  }
  if(strcmp(j.status,"POSITIONED"))
    fprintf(stderr,"%d %d %s at %.3f, reached %d, elapsed %u\n",target,sign,j.status,j.servo.position,j.servo.reachedMdeg,j.elapsed);
  assert(!strcmp(j.status,"POSITIONED") && !j.volts);
  assert(abs(j.servo.reachedMdeg-target*1000)<=300 && fabsf(j.servo.position)<=.3f);
  assert(j.servo.reachedUs>START_US && j.elapsed-j.servo.reachedUs>400000);
  assert(j.reset(fixture,true,true) && !j.servo.joint.homed() && !j.servo.excursion);
}
int main() {
  assert(!authorized && stage5::enabled);
  for(const char *bad:{"","0","+5","-30a","--5","31","5.0","-0"}) assert(!stage5::Servo::parse(bad));
  assert(stage5::Servo::parse("-15")==-15 && stage5::Servo::parse("-90")==-90);
  assert(stage5::Servo::parse("90")==90 && !stage5::Servo::parse("91"));
  assert(cycleUs(30)==14400000 && cycleUs(-90)==20000000);
  for(int sign:{1,-1}) for(int target:{-30,-15,-5,5,15,30,-90,90})
    for(float loss:{.105f,.125f,.175f}) cycle(target,sign,loss);
  puts("PASS 48 simulated servo round trips including inverse commutation and encoder wraps");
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
  assert(!strcmp(s.update(361,20000,0,0,.36f,pi),"OVERSPEED"));
  assert(!s.update(0,20000,0,0,.36f,pi)); // release neutral before applying voltage
  for(int i=0;i<29;i++) assert(!s.update(0,20000,0,.18f,.36f,pi));
  const char *fault=s.update(0,20000,0,.18f,.36f,pi);
  assert(fault && !strcmp(fault,"STALL"));
}
