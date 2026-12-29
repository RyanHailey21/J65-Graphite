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
  static constexpr int maxRpm=600, accelRpmS=480, settleMs=400, toleranceMdeg=300;
  static constexpr int exitMdeg=400, headroomRpm=150;
  static constexpr int finishMdeg=140, finishMs=200, finishRpm=12, finishMv=175;
  static_assert(finishMdeg<toleranceMdeg, "Finish inside the settling band");
  static_assert(exitMdeg>toleranceMdeg, "Settling requires distinct entry and exit thresholds");
  static constexpr float overspeedRpm=maxRpm*1.2f;
  // Keep the original time budgets for alignment, motion and settling.
  static constexpr uint32_t longUs=20000000;
  static constexpr int longDegrees=90;
  static constexpr float rpmPerDegS=RATIO/6.f;
  JointReference joint;
  int excursion=0, polarity=0, reachedMdeg=0;
  float reference=0, position=0, peakRef=0, peakMeasured=0;
  uint32_t quietUs=0, stalledUs=0, reachedUs=0;
  uint32_t finishUntil=0, firstBandUs[2]={}, settleRetries=0;
  bool returning=false, tracking=false, settling=false;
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
    if (fabsf(measured)>overspeedRpm) return "OVERSPEED";
    const float error=goal()-position;
    const float gap=fabsf(error);
    // On the bench the output estimate relaxed by up to 0.16 degrees
    // after neutral. Finish a slow inbound approach before releasing it.
    // Never restart drive inside the band or push through a reversal.
    if (!settling && gap<=toleranceMdeg*.001f) {
      settling=true;
      if (!firstBandUs[returning]) firstBandUs[returning]=elapsed;
      finishUntil=elapsed+finishMs*1000;
    } else if (settling && gap>=exitMdeg*.001f) {
      settling=false;
      ++settleRetries;
    }
    const float delta=accelRpmS*dt*1e-6f;
    const float inbound=polarity*measured;
    const bool finishing=settling && elapsed<finishUntil && tracking && applied>0 &&
        applied<=finishMv*.001f && polarity*error<0 && polarity*reference>0 &&
        polarity*reference<=finishRpm+delta && gap>finishMdeg*.001f && gap<=toleranceMdeg*.001f &&
        inbound>3.f && inbound<=finishRpm;
    if (!finishing) finishUntil=0;
    const float distance=gap*rpmPerDegS;
    // Allow for speed estimation and coasting before the ramp down.
    // Solve distance = v * lag + v^2 / (2 * acceleration).
    constexpr float lagRpm=.090f*accelRpmS;
    const float braking=sqrtf(lagRpm*lagRpm+2.f*accelRpmS*distance)-lagRpm;
    const float speed=fminf(maxRpm,fminf(braking,4.f*distance));
    const float desired=finishing ? polarity*float(finishRpm) :
                        settling ? 0.f : (error>0 ? -speed : speed);
    reference+=fmaxf(-delta,fminf(delta,desired-reference));
    peakRef=fmaxf(peakRef,fabsf(reference));

    // Unwind at the target and wait for neutral before changing quadrature.
    // Do not carry the previous leg's integral across a reversal.
    const int sign=desired>0 ? 1 : -1;
    if ((settling && !finishing) || sign*reference<=0 || (sign!=polarity && (applied>0 || fabsf(measured)>3.f))) {
      tracking=false;
      pi=SpeedLoop{};
      stalledUs=0;
      quietUs=settling && fabsf(measured)<=3.f && applied==0 ? quietUs+dt : 0;
      if (quietUs>=settleMs*1000) {
        if (returning) return "POSITIONED";
        returning=true;
        settling=false;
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
    if (finishing) ceiling=fminf(ceiling,finishMv*.001f);
    return pi.update(fabsf(reference),sign*measured,dt,applied,ceiling,false);
  }
};
} // namespace stage5
