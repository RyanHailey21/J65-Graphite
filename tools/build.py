from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
for key,suf in [('R',''),('B','-Bold')]:fm.registerFont(TTFont(key,'/usr/share/fonts/truetype/dejavu/DejaVuSans'+suf+'.ttf'))
c=Canvas('docs/J65-guide.pdf',pagesize=(612,792))
c.setTitle('J65  |  PETG actuator development guide')
ink='#142d43';blue='#006883';red='#a3451a';page=0
def txt(x,y,t,size=10,font='R',color=ink):
 c.setFont(font,size);c.setFillColor(color);c.drawString(x,y,t)
def start(title,sub):
 global y,page
 if page:print(page,y);c.showPage()
 page+=1
 txt(40,753,'J65    /    ACTUATOR ENGINEERING                                   PROTOTYPE    •    REV E',9,'B',blue)
 txt(40,711,title,23,'B');txt(40,689,sub,10,'R',blue)
 c.setStrokeColor('#b5cbd4');c.line(40,673,572,673);c.line(40,44,572,44)
 txt(40,25,'5010   /   360 KV      +      DUAL AS5600      •      5 N·m DUTY UNVERIFIED',8,'B',ink);txt(544,25,'%02d'%page,9,'B');y=652
def h(t,color=blue):
 global y
 y-=6;txt(40,y,t,13,'B',color);y-=19
def p(t):
 global y
 for line in simpleSplit(t,'R',10,528):txt(40,y,line);y-=14
 y-=7
def row(a,b):
 global y
 txt(40,y,a,9,'B',blue)
 for line in simpleSplit(b,'R',9.5,375):txt(195,y,line,9.5);y-=13
 y-=5
def photo(file,height):
 global y
 c.drawImage(file,40,y-height,532,height,preserveAspectRatio=True);y-=height+18
start('J65   /   Single-stage robot joint','65 to 1    •    Direct eccentric    •    PETG    •    5010 motor    •    Limited travel')
photo('docs/J65.png',262)
h('One reduction, from motor bell to arm')
p('The motor drives a 0.60 mm eccentric. The 65-lobe disc orbits against 66 rounded lands printed directly into the stationary housing. Each motor turn moves the disc back 1/65 turn. Six integral PETG posts in oversized holes transmit that rotation to the blue carrier while accommodating the orbit. The posts transmit at unity ratio.')
row('Joint envelope','Ø132 × 146.2 mm with sensor caps and screw heads. Allow extra clearance for leads, link, motor guard and fixed mounting structure.')
row('Parts per joint','10 PETG pieces, 4 gearbox bearings, 25 M3 screws, motor, 2 boards and 2 magnets. External electronics and mounting hardware listed separately.')
row('Material estimate','0.869 kg of PETG if solid at 1.27 g/cm³, before hardware. Slice to estimate actual mass. Leave enough for supports. Integral lands reduce purchases but wear requires replacing the housing.')
row('Operating range','±85° position commands. CAD evaluated to ±100°. Use independent travel stops before interference with the fixed output sensor arm.')
h('Release status',red)
p('Prototype for a supported bench joint. Continuous 5 N·m, service life, stiffness and off-axis load capacity remain unqualified. Assume no holding torque on power loss.')
start('Assembly and mating faces','Dimensions in mm    /    z = 0 at the rear face of the track housing    /    +z toward the link')
photo('docs/J65-exploded.png',199)
h('01    Confirm the exact motor before printing',red)
p('Check Ø50 × 21.3 body, four M3 bell holes on Ø12 pitch, front Ø4 × 4.7 shaft, rear M3 pairs at 16 and 19 spacing. Verify thread depth and screw clearance to windings. P06 assumes an exposed rotating Ø5 × 1.5 rear shaft end. If absent, revise the rotor pickup before building. A stationary shaft cannot provide motor feedback.')
h('02    Prepare and seat')
p('Print in mm. Start with 0.16 mm layers, six walls and solid load-bearing regions. Check fit coupons on your printer for each bearing and pilot. Finish bores to measured parts. Tap Ø2.55 pilots M3. CAD represents tapped threads at pilot size. Prove retention on coupons before using interference or PETG-compatible adhesive. Keep adhesive out of bearings.')
p('Press a 6005ZZ into P01 from the rear to z 0–12. Insert the long concentric end of P07 from the front through the bearing. Its offset end cannot pass through the bore. Leave 5 mm protruding rearward. Fit motor to P02 with four M3 × 6. Align motor and secure P02 with three M3 × 40. Bolt P07 to the bell through its front recesses with four M3 × 8. Support the fitted race and check free rotation and axial clearance.')
p('Seat the 6005 from the Ø47 opening of P08 to its shoulder at z 33. Fit the disc onto the eccentric with opening toward motor. Lubricate the track and follower holes with PETG-compatible grease. Check the entire orbit by hand.')
start('Output and dual feedback','Stationary cables on both sides    /    Separately mounted motor controller')
h('03    Build the output')
p('Check all six integral Ø16 posts on P09 for distortion, voids and cracks. Jig two 6005ZZ bearings between the P09 journal and P04 at z 53–65 and 66–78. Maintain the 1 mm gap. Verify axial retention under reversed loads. These seats rely on fitted joints. Do not suspend an unsupported load.')
p('Align posts with the six Ø17.60 windows on Ø76 pitch. Skip the smaller Ø14 lightening holes. Seat P04 and fit six M3 × 16. Check the 0.5 mm disc-to-carrier gap and the 1 mm link-to-bearing gap. Inspect all screw seats for cracking and creep. P04 has a thin flange. Check deflection under load.')
row('Frame','M3 on Ø106 pitch, six positions 60° apart. Three M3 × 16 in alternating holes assumed for the 9 mm bench plate. Inspect the thin webs beside the ventilation holes. Verify fixture loads independently.')
row('Robot link','Fasten P10 to P09 with four M3 × 16 at radius 8.5, starting at 45°. Recess all heads. Load hole Ø8.2 at radius 100. At 5 N·m, equal sharing means 147 N per screw, about 7.4 MPa on the 6.6 mm link grip. A single loaded hole would see about 30 MPa. Test for slip before powered use.')
h('04    Fit both AS5600 modules')
p('Bond Ø6 × 2.5 diametrically magnetized magnets to P06 and in P10. Center each within 0.2 mm. Fit P06 on the rotating tail. Bond the bare 23 × 23 × 1.6 boards to P03 and P05 with chips toward magnets. Check actual packages, solder pads, lead exits and nominal 1.5 mm face gaps. Fit P03 with two M3 × 16 and P05 with two M3 × 25. Secure wiring away from the link and bell.')
p('Use the integrated Makerbase MKS ESP32 FOC board only after confirming V1.0 pin compatibility. Wire the motor AS5600 to SDA 19 and SCL 18, the output AS5600 to SDA 23 and SCL 5. Each uses 3.3 V, common ground and address 0x36 on a separate bus. Check pull-ups, DIR settings, status and direction. Keep sensor wires clear of phase wiring and moving parts.')
h('05    Driver checks before applying power',red)
p('Use motor channel 0 only. PWM pins 32, 33, 25 and current inputs 39, 36 are assumed. Leave channel 1 motor outputs disconnected. Use the original motor leads. Independently verify the exact shunt, gain, ADC offset, polarity and phase mapping. The schematic labels INA181A1 while the example uses gain 50. Do not assume interchangeability. Measure the transfer function, including clipping at both ends.')
p('Use a supported, guarded and unloaded fixture with travel stops. Supply fused current-limited 12 V power with regeneration handling, independent thermal and overcurrent shutdown, and physical power isolation. PWM pin release is unqualified on this board. A software stop alone cannot guarantee torque removal.')
start('Drive and thermal qualification','MKS ESP32 FOC    /    Bench firmware, default sensing only    /    5 rpm design point')
h('Firmware release gates')
p('Run pio run in Controller. The default build uses J65 with power inhibited and a 0.5 A commissioning limit. Both sensor and power builds compiled. No board was flashed. Observe serial at 115200 baud, newline terminated. Telemetry reports mode, rotor rad, load raw count, filtered rpm, commanded and measured current. Set CENTER_RAW at midstroke. Set LOAD_SIGN for increasing indicated output with positive signed motor motion after direction calibration.')
p('Check against an independent meter and scope. Only after verification set METER_VERIFIED and POWER_STAGE true and rebuild. Verify OHMS, GAIN, SIGN_A and SIGN_B. With the arm near center, ALIGN starts a moving sensor alignment, then active zero current. Alignment uses voltage control. Use an external limit. Send I 0 after ALIGNED ACTIVE ZERO, then refresh commands every 50 ms. Do not queue motion during alignment.')
row('Commands','I in q-axis amperes, V in output rpm up to ±5, P in degrees to ±85. S, a 250 ms timeout or fault requests pin release and latches off. Isolate power and inspect before reset. Test 95° travel and 3° mismatch faults at low energy.')
row('Current headroom','At 10 mΩ and gain 50, the software ceiling of 1.30 V swing permits 2.60 A. This falls short of the target. See page 6. Require independent proof of thermal capability. The stated 6 A per-channel maximum is a peak value. No continuous rating is inferred.')
h('Prove holding and moving duty separately',red)
p('Measure unloaded drag, backlash and tracking before incrementally applying a calibrated brake. Use a separately supported fixture and independent torque sensor. At 100 mm radius, 50 N perpendicular to the link gives 5 N·m. Test each direction for at least one hour at center. Log signed force, measured arm distance and torque uncertainty in Test-log.csv. Run python tools/test-duty.py FILE.csv per hold.')
p('Require measured torque minus uncertainty ≥5 N·m, drift ≤1°, no faults and <2 °C spread in the last 15 minutes. Sample at least every 10 seconds. Provisional independent stop temperatures are 45 °C PETG, 65 °C motor and 70 °C driver, subject to lower component limits. Verify winding temperature. Continue until stable.')
p('Repeat loaded ±60° strokes at 5 rpm on steady legs. Cover reversal, stationary holding and the intended service life. Stop for rising play, current clipping, layer separation, bearing migration, profile wear or heat. No load, thermal or wear result has been measured.')
start('Print the fit pair first','Same scale below    /    Dark blue housing and colored disc    /    Dimensions in mm')
photo('docs/profiles.png',132)
h('What changed')
p('J65 keeps the Ø132 housing envelope. The ring now has 66 lands of radius 1.50 on a Ø117 pitch circle. The 65 lobes have 2.5 times the old rise. The tightest sampled STEP radius on the disc is 1.603 mm. Nominal clearance increased from 0.11 to 0.18 mm, which can increase lost motion on reversal.')
h('01    Print both Trial files flat at 100%')
p('Use dry PETG and your calibrated printer profile. Set a 0.4 mm nozzle, 0.16 mm layers, 0.20 mm first layer, six walls, 0.42 mm outer lines and 22 mm/s outer speed. Start with 0.15 mm elephant foot compensation. Inspect the first layer and seam. Keep the seam off the working flank where possible.')
p('The 2.4 mm slices use about 28.6 g together. Let them cool flat. Place the disc inside the ring on a flat plate. Gently roll it along the inside with the centers offset. The disc should rotate slightly backward as the center orbits. Trace the entire ring in both directions. Never force it or try to spin it in place.')
p('Reject binding, lifting, blobs or flattened crests. Check first-layer flare, flow, seam and XY calibration before changing geometry. A free trial only screens fit. Recheck with the actual 0.60 mm eccentric, bearings and posts before powering. Measure reversal play separately.')
h('02    Slice the production parts')
p('PrusaSlicer 2.8.1 preserved 65 disc cycles and 66 lands in sampled external paths on the trials and full parts. Median peak minus valley on the disc path was 1.196 mm. These are nozzle coordinates. Printed dimensions still depend on flow, cooling, shrinkage and runout.')
p('Use 60% gyroid on P01–05 and solid P06–10. The estimate uses build plate supports on P04 and P09. Review bridges, overhangs and support removal before printing. Ten parts total 845 g sliced, about 874 g with trials. Keep the working track free of support marks. All ten meshes passed the edge checks.')
start('What the checks establish','5 N·m at 5 rpm   /   Engineering estimates and purchase conditions')
h('The controller is the first decision',red)
p('The same 360 KV motor now needs more current. At 65% efficiency, 325 motor rpm and 0.118 N·m give 5 N·m at the joint. Using 60/(2π × 360) gives a current estimate of 4.46 A. At 50% efficiency it rises to 5.80 A. Confirm the actual torque constant and phase current convention on a fixture.')
p('At a 1.30 V sensing limit, 4.46 A requires at most 0.291 V/A. The assumed 10 mΩ and gain 50 combination gives 0.50 V/A, limiting operation to 2.60 A or about 2.9 N·m at 65%. Reject that combination for this target. Changing the software gain alone cannot extend the hardware range.')
p('Verify usable range in both directions. A 10 mΩ shunt at gain 20 would pass the range check. Confirm continuous thermal capability separately. Even at the firmware guard of 4.9 A, the moving target needs about 59.2% efficiency. Keep power disabled until the checks on pages 3–4 pass.')
h('Geometry and load checks')
row('Motion','41 poses through ±100° with no reported solid overlaps or skipped pairs. Ideal linked joints impose the ratio. A separate 720-position profile sweep gives 0.180 mm minimum nominal gap.')
row('Contact sensitivity','At 4,000 N/mm assumed local stiffness the ideal track shared load across at least six lands. With seeded ±0.06 mm errors the minimum fell to two, and peak force rose from 30 to 128 N. This is a sensitivity study, not a measured material law.')
row('Pressure and wear','A single 129 N contact gives a simplified Hertz estimate of 33 MPa over 25 mm width or 65 MPa over 6.25 mm. Check for local wear, creep and tilt. Estimated eccentric reaction is 197 N.')
row('Losses','Output power is 2.62 W. The assumed 65% efficiency allows 1.41 W of mechanical loss. A friction estimate at μ = 0.10 uses 0.93 W for track and posts alone. Test both holding and moving duty.')
h('Cost remains conditional',red)
p('The previous five Amazon pack prices total $59.36 before tax and delivery with motor, leads, grease, adhesive and bench equipment supplied. The compatible controller revision at that price is unconfirmed. Confirm it and the exact motor interfaces before committing to the full build.')
print(page,y);c.save()
