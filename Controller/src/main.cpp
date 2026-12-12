// J65 supervised bench controller. Default is sensor-only. Read the commissioning guide.
#include <Arduino.h>
#include <Wire.h>
#include <driver/gpio.h>

#include <SimpleFOC.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
constexpr int RATIO=65; // matched J65 track, cam and disc
constexpr bool METER_VERIFIED=false; // external validation required
constexpr float OHMS=.010f, GAIN=50.0f; // replace with actual shunt and gain
constexpr float SIGN_A=-1, SIGN_B=-1; // confirm wiring and signs independently
constexpr bool POWER_STAGE=false; // change only after checks, unloaded
constexpr float IQ_MAX=0.5f;     // commissioning ceiling, not a continuous rating
constexpr int CENTER_RAW=-1;     // measured at mechanical midstroke, 0..4095. No automatic home.
constexpr int LOAD_SIGN=1;       // set for increasing load angle with positive motor velocity
constexpr float TWOPI_F=6.28318530718f;
bool healthy=true,ready=false,driving=false,driverReady=false;
void releasePhases(){
 for(int p: {32,33,25,26,27,14}){gpio_reset_pin((gpio_num_t)p);pinMode(p,INPUT);}
}
void busSetup(){
 Wire.begin(19,18,400000);Wire1.begin(23,5,400000);
 Wire.setTimeOut(2);Wire1.setTimeOut(2);
}
bool sample(uint8_t n,uint16_t &raw){
 TwoWire &bus=n?Wire1:Wire;
 bus.beginTransmission(0x36);bus.write(0x0b);
 if(bus.endTransmission(false)!=0 || bus.requestFrom((uint16_t)0x36,(uint8_t)3,true)!=3)return false;
 int flags=bus.read(),hi=bus.read(),lo=bus.read();
 if(flags<0||hi<0||lo<0||(flags&0x38)!=0x20)return false;
 raw=((hi&15)<<8)|lo;return true;
}
class Rotor: public Sensor{
public:
 void begin(){Sensor::init();}
 float getSensorAngle() override{
  uint16_t u;
  if(!sample(0,u)){healthy=false;return -1;}
  return TWOPI_F*u/4096.f;
 }
} rotor;
BLDCMotor motor(7);
BLDCDriver3PWM drv(32,33,25);
InlineCurrentSense cs(OHMS,GAIN,39,36);
uint32_t lastCommand=0,lastSense=0,lastTick=0,lastPrint=0;
uint16_t loadRaw=0;
float ref=0,cmd=0,delivered=0,lastLoad=0,loadRate=0,integ=0;
char mode='S';
float startRotor=0,startLoad=0;
float wrap(float a){return atan2f(sinf(a),cosf(a));}
float jointAngle(){return wrap(LOAD_SIGN*(int(loadRaw)-CENTER_RAW)*TWOPI_F/4096.f);}
bool centered(){return CENTER_RAW>=0 && CENTER_RAW<4096;}
void off(){
 if(driverReady){releasePhases();ready=false;healthy=false;}
 mode='S';driving=false;ref=cmd=integ=delivered=0;
}
void fault(){off();healthy=false;releasePhases();}
void alignBench(){
 if(!METER_VERIFIED||!centered()||fabsf(jointAngle())>.15f||!POWER_STAGE||!healthy||ready||driverReady)return;
 drv.voltage_power_supply=12;drv.voltage_limit=4;
 if(IQ_MAX>4.9f || IQ_MAX*OHMS*GAIN>1.30f || !drv.init()){fault();return;}
 driverReady=true;
 motor.linkDriver(&drv);motor.linkSensor(&rotor);
 cs.linkDriver(&drv);
 if(!cs.init()){fault();return;}
 cs.gain_a*=SIGN_A;cs.gain_b*=SIGN_B;cs.skip_align=true;
 motor.linkCurrentSense(&cs);
 motor.controller=MotionControlType::torque;
 motor.torque_controller=TorqueControlType::foc_current;
 motor.voltage_sensor_align=.25f;motor.voltage_limit=4;motor.current_limit=IQ_MAX;
 motor.PID_current_q.P=motor.PID_current_d.P=.12f;
 motor.PID_current_q.I=motor.PID_current_d.I=20.f;
 motor.LPF_current_q.Tf=motor.LPF_current_d.Tf=.0005f;
 motor.init();if(!motor.initFOC()||!healthy){fault();return;}
 if(!sample(1,loadRaw)||fabsf(jointAngle())>.25f){fault();return;}
 lastLoad=jointAngle();startLoad=lastLoad;startRotor=rotor.getAngle();
 lastSense=lastTick=micros();lastCommand=millis();ready=driving=true;mode='I';ref=cmd=delivered=integ=0;
 Serial.println("ALIGNED ACTIVE ZERO");
}
void parse(char *line){
 if(!strcmp(line,"S")){off();return;}
 if(!strcmp(line,"ALIGN")){if(!ready)alignBench();return;}
 if(!ready||!healthy||line[1]!=' '||!strchr("IVP",line[0])){off();return;}
 char *end;float x=strtof(line+2,&end);
 if(end==line+2||*end||!isfinite(x)){off();return;}
 float lim=line[0]=='I'?IQ_MAX:(line[0]=='V'?5.f:85.f);
 if(fabsf(x)>lim){off();return;}
 if(!driving){fault();return;}
 if(mode!=line[0])integ=0;
 ref=x;mode=line[0];lastCommand=millis();
}
void setup(){
 releasePhases();Serial.begin(115200);
 busSetup();
 delay(100);rotor.begin();rotor.update();
 if(!sample(1,loadRaw)||!healthy){fault();return;}
 lastLoad=jointAngle();lastSense=micros();
}
void loop(){
 if(!healthy){delay(250);Serial.println("FAULT: power off, inspect, reset");return;}
 static char buf[32];static uint8_t used=0;
 if(Serial.available()){
  char a=Serial.read();
  if(a=='\n'){buf[used]=0;if(used)parse(buf);used=0;}
  else if(a!='\r'){if(used>=31){fault();return;}buf[used++]=a;}
 }
 if(!healthy)return;
 uint32_t now=micros();
 if(driving&&(millis()-lastCommand>250)){off();return;}
 if(driving&&now-lastTick>1500){fault();return;}
 float dt=(now-lastTick)*1e-6f;lastTick=now;
 if(driving)motor.loopFOC();else rotor.update();
 if(!healthy){fault();return;}
 if(now-lastSense>=5000){
  if(!sample(1,loadRaw)){fault();return;}
  float times=(now-lastSense)*1e-6f;lastSense=now;
  float pos=jointAngle();
  float delta=wrap(pos-lastLoad);lastLoad=pos;
  loadRate+=.18f*(delta/times-loadRate);
  if(driving){
   if(fabsf(pos)>=95.f*TWOPI_F/360.f||fabsf(wrap(pos-startLoad-(rotor.getAngle()-startRotor)*float(motor.sensor_direction)/float(RATIO)))>.05236f||fabsf(delta)>.15f||fabsf(loadRate)>1.6f){fault();return;}
   float speed=mode=='P'?constrain(3.f*(ref*TWOPI_F/360-pos),-.524f,.524f):ref*TWOPI_F/60;
   float err=speed-loadRate;
   // Slow targets near travel limits. Independent external stops still required.
   float allowed=constrain(4.f*(1.5707963f-fabsf(pos)),0.f,.524f);
   if(pos*speed>0.f)err=constrain(speed,-allowed,allowed)-loadRate;
   if(mode!='I')integ=constrain(integ+1.8f*err*times,-IQ_MAX,IQ_MAX);
   cmd=mode=='I'?ref:constrain(.6f*err+integ,-IQ_MAX,IQ_MAX);
  }
 }
 if(driving){
  if(fabsf(lastLoad)>=1.5707963f && (lastLoad*cmd>0 || lastLoad*delivered>0)){fault();return;}
  if(fabsf(cmd)>IQ_MAX||!isfinite(motor.current.q)||!isfinite(motor.current.d)||fabsf(motor.current.q)>IQ_MAX+0.75f||fabsf(motor.current.d)>IQ_MAX+.75f||fabsf(motor.shaft_velocity)>float(RATIO)*.80f){fault();return;}
  delivered+=constrain(cmd-delivered,-dt*2,dt*2);motor.move(delivered);
 }
 if(millis()-lastPrint>=100&&Serial.availableForWrite()>44){
  lastPrint=millis();Serial.print(mode);Serial.print(',');Serial.print(rotor.getMechanicalAngle(),3);
  Serial.print(',');Serial.print(loadRaw);Serial.print(',');Serial.print(loadRate*60/TWOPI_F,2);
  Serial.print(',');Serial.print(delivered,2);Serial.print(',');Serial.println(driving?motor.current.q:0.f,2);
 }
}
