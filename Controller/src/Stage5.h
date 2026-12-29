#pragma once
#include "JointReference.h"
#include <cstring>

namespace stage5 {
// A separate bench target shares the Stage 4A hardware and inner speed loop.
#ifdef J65_STAGE5
constexpr bool enabled=true;
#else
constexpr bool enabled=false;
#endif
struct Servo {
  static constexpr int maxRpm=300, accelRpmS=120, settleMs=400, toleranceMdeg=300;
  // 90 degrees needs at least 11 seconds of travel plus two dwells,
  // alignment and the return from neutral. Preserve the short move deadline.
  static constexpr uint32_t longUs=20000000;
  static constexpr int longDegrees=90;
  static constexpr float rpmPerDegS=RATIO/6.f;
  JointReference joint;
  int excursion=0, polarity=0, reachedMdeg=0;
  float reference=0, position=0, peakRef=0, peakMeasured=0;
  uint32_t quietUs=0, stalledUs=0, reachedUs=0;
  bool returning=false, tracking=false;
  int goal() const { return returning ? 0 : excursion; }
  static constexpr bool longMove(int degrees) {
    return degrees==longDegrees || degrees==-longDegrees;
  }
  static int parse(const char *value) {
    const int sign=*value=='-' ? -1 : 1;
    if (sign<0) ++value;
    if (!strcmp(value,"5")) return sign*5;
    if (!strcmp(value,"15")) return sign*15;
    if (!strcmp(value,"30")) return sign*30;
    if (!strcmp(value,"90")) return sign*longDegrees;
    return 0;
  }
  bool home(int degrees,uint32_t stamp) {
    if (excursion || (degrees!=5 && degrees!=-5 && degrees!=15 && degrees!=-15 &&
                      degrees!=30 && degrees!=-30 && !longMove(degrees)) || !joint.home(stamp)) return false;
    excursion=degrees;
    return true;
  }
  bool inRange() const {
    const float along=excursion>0 ? position : -position;
    return along>=-2.f && along<=fabsf(float(excursion))+2.f;
  }

  // Signed references are in raw encoder coordinates. Electrical polarity
  // comes from the alignment probe and is independent of joint direction.
  template<class SpeedLoop>
  const char *update(float measured,uint32_t dt,uint32_t elapsed,float applied,
                     float ceiling,SpeedLoop &pi) {
    peakMeasured=fmaxf(peakMeasured,fabsf(measured));
    if (fabsf(measured)>maxRpm*1.2f) return "OVERSPEED";
    const float error=goal()-position;
    const bool near=fabsf(error)<=toleranceMdeg*.001f;
    const float distance=fabsf(error)*rpmPerDegS;
    const float braking=sqrtf(2.f*accelRpmS*distance);
    const float speed=fminf(maxRpm,fminf(braking,4.f*distance));
    const float desired=near ? 0.f : (error>0 ? -speed : speed);
    const float delta=accelRpmS*dt*1e-6f;
    reference+=fmaxf(-delta,fminf(delta,desired-reference));
    peakRef=fmaxf(peakRef,fabsf(reference));

    // Unwind at the target and wait for neutral before changing quadrature.
    // Do not carry the previous leg's integral across a reversal.
    const int sign=desired>0 ? 1 : -1;
    if (near || sign*reference<=0 || (sign!=polarity && (applied>0 || fabsf(measured)>3.f))) {
      tracking=false;
      pi=SpeedLoop{};
      stalledUs=0;
      quietUs=near && fabsf(measured)<=3.f && applied==0 ? quietUs+dt : 0;
      if (quietUs>=settleMs*1000) {
        if (returning) return "POSITIONED";
        returning=true;
        reachedMdeg=int(lroundf(position*1000.f));
        reachedUs=elapsed;
        quietUs=0;
        reference=0;
      }
      return nullptr;
    }
    quietUs=0;
    if (!tracking) {
      tracking=true;
      polarity=sign;
      pi.begin(.14f);
    }
    // A return starts at neutral. The normal voltage ramp takes 730 ms
    // to reach alignment amplitude. Count stalled time under drive, not
    // during the initial slew. The overall deadline always runs.
    stalledUs=sign*measured<2.f && applied>=.14f ? stalledUs+dt : 0;
    if (stalledUs>=600000) return "STALL";
    return pi.update(fabsf(reference),sign*measured,dt,applied,ceiling,false);
  }
};
} // namespace stage5
