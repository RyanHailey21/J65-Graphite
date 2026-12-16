"""Render the saved J65 model in SolidCraft and stage the captioned team video under build/."""
import subprocess as sp
from pathlib import Path
import json,subprocess,os
import shutil, tempfile, zipfile
root=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(root))
from cad.drive import ACTIVE as D
ff=shutil.which(os.getenv("FFMPEG","ffmpeg"))
if not ff:
    raise SystemExit("Set FFMPEG or install ffmpeg with libass and libx264")
(root/"build").mkdir(exist_ok=True)
work=tempfile.TemporaryDirectory(dir=root/"build")
os.chdir(work.name)
cli=shutil.which("solidcraft-cli") or Path(os.environ["LOCALAPPDATA"])/"Programs/SolidCraft/solidcraft-cli.exe"
model=root/'cad/J65.sc'
names=[b['name'] for b in json.loads((root/'reports/measure.json').read_text())['bodies']]
internal=('Track dowel','625ZZ','Follower axle','P07 ','P08 ','P11 ','P12 ','6005 crank inner (Crank:1/Cycloid','6005 crank outer (Disc:1/Cycloid','M3x8 screw')
def cmd(command,**params):return dict(command=command,params=params)
def run(commands):
 subprocess.run([cli,'run','-','--in',model,'--results','--json-out','result.json'],input=json.dumps(dict(commands=commands)),text=True,check=True,stdout=subprocess.DEVNULL)
 result=json.loads(Path('result.json').read_text(encoding='utf8'))[-1]
 if result['frames']!=commands[-1]['params']['samples'] or result['stopped_at'] is not None:
  raise RuntimeError(result)
 print('Rendered', result['frames'], 'frames',flush=True)
def study(name,steps,angles):
 return cmd('motion.study',name=name,steps=steps,keys=[dict(joint='Input',points=[[round(i*steps/(len(angles)-1)),a] for i,a in enumerate(angles)],easings=['ease_in_out']*(len(angles)-1))])
def export(name,path,n,w,h,camera):
 return cmd('motion.export_animation',study=name,path=str(Path(path).resolve()),samples=n,width=w,height=h,grid=False,axes=False,camera=camera,fps=25)
hide=cmd('browser.visibility',items=[b for b in names if not b.startswith(internal)],visible=False)
whole=dict(target=[-15,0,47],yaw=.29,pitch=.90,distance=346,fov=.68)
drive=dict(target=[0,0,31],yaw=.18,pitch=1.40,distance=221,fov=.68)


home=dict(target=[5,0,89],yaw=0,pitch=1.570796,distance=112,fov=.68)
def clip(name,n,points,cam,extra=[]):
 run([study(name,n-1,points),*extra,export(name,name,n,1200,1080,cam)])

clip('Sweep',217,[0,50*D.ratio,0,-50*D.ratio,0],whole)
clip('Drive',181,[0,1800],drive,[hide])
clip('Home',91,[1800,0],home)

with zipfile.ZipFile(model) as archive:
 views=json.loads(archive.read('document.json'))['named_views']
camera=next(v.copy() for v in views if v['name']=='Assembly overview')
camera.pop('name')
run([cmd('motion.export_animation',view='Axial stack',camera=camera,path=str(Path('Assembly').resolve()),
         width=1920,height=768,samples=106,axes=False,grid=False)])
ass=r"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Base,Segoe UI,40,&H00F8F9FA,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def stamp(t): return f'0:00:{t:05.2f}'
white='F5F7FA'; muted='B4C3CE'; orange='FF904C'; dim='43505F'
def draw(start,end,x,y,txt,size=40,color=white,font='Segoe UI',effect=''):
 global ass
 bgr=bytes.fromhex(color)[::-1].hex()
 ass+=fr'Dialogue: 0,{stamp(start)},{stamp(end)},Base,,0,0,0,,{{\pos({x},{y})\fn{font}\fs{size}\c&H{bgr}&{effect}}}{txt}'+'\n'
def rect(start,end,x,y,w,h,color):
 draw(start,end,x,y,f'm 0 0 l {w} 0 {w} {h} 0 {h}',color=color,effect=r'\p1')
def label(t0,t1,x,y,s,color=muted):
 draw(t0,t1,x,y,s,29,color,'Consolas',r'\fsp2')
rect(0,30,74,65,11,35,orange)
draw(0,30,101,53,'J65   /   CYCLOIDAL DRIVE',42,white,'Segoe UI Semibold',r'\fsp2')
for a,b in [(0,7.2),(19.2,30)]:rect(a,b,74,169,572,2,dim)
for a,b in [(0,7.2),(19.2,30)]: label(a,b,74,973,'SOLIDCRAFT   /   MOTION STUDY')
for i,(start,end,kicker,a,b,lines,value,detail) in enumerate([
(0,7.2,'OUTPUT MOTION','Cycloidal','robot joint',['A single reduction stage turns','the orange output arm.'],'±50°','Simulated sweep'),
(19.2,25.2,'INSIDE THE DRIVE',f'{D.ratio}:1','reduction',[f'The eccentric moves a {D.ratio}-lobe',f'disc against {D.lands} fixed pins.'],'5 motor turns',f'The arm turns {1800/D.ratio:.1f}° the other way.'),
(25.2,30,'MANUAL HOMING','Setting','zero',['Align the two triangles by hand,','then send HOME to the controller.'],'1 encoder','Arm angle is estimated from turns.')]):
 if i:i+=1
 label(start,end,74,236,f'0{i+1}   /   '+kicker,orange)
 for j,line in enumerate([a,b]):draw(start,end,68,302+j*108,line,118,white,'Segoe UI Semibold',r'\fad(180,0)')
 for j,line in enumerate(lines):draw(start,end,74,580+j*48,line,42,muted)
 draw(start,end,71,755,value,70,orange,'Segoe UI Semibold')
 draw(start,end,74,839,detail,36,white)
 for k in range(4):rect(start,end,74+145*k,932,137,5,orange if k==i else dim)

label(7.2,19.2,1440,61,'02   /   EXPLODED VIEW',orange)
draw(7.2,19.2,960,75,'How the joint fits together',58,white,'Segoe UI Semibold',r'\an5')
for x,y,name,top in [(85,182,'Motor encoder',1),(161,255,'5010 motor',0),(257,190,'Eccentric',1),(363,284,'Pin housing',0),(476,156,'Axle bridge + rollers',1),(586,278,'Cycloidal disc',0),(704,153,'Output carrier',1),(821,292,'Front cover',0),(955,113,'Arm',1)]:
 x=round(x*1920/1050)
 y=156+round(y*768/420)
 line=282 if top else 800
 color='27394A'
 rect(10.7,15.7,x-1,min(y,line),3,abs(y-line),color)
 rect(10.7,15.7,x-6,y-6,12,12,orange)
 draw(10.7,15.7,x,line+(-36 if top else 35),name,40,color,'Segoe UI Semibold',r'\an5\fad(140,140)')
for start,end,text in [
 (7.2,10.7,'The motor and encoder sit behind the pin housing.'),
 (10.7,15.7,'The bridge and carrier support both ends of all six roller axles.'),
 (15.7,19.2,'The output carrier turns the arm through the front cover.')]:
 draw(start,end,74,979,text,43,white,'Segoe UI',r'\fad(180,180)')
for k in range(4):rect(7.2,19.2,1510+84*k,1000,76,5,orange if k==1 else dim)
Path('titles.ass').write_text(ass,encoding='utf8')
args=[ff,'-loglevel','error','-y']
for src in ['Sweep','Drive','Home','Assembly']:args+=['-framerate','30','-i',f'{src}/frame-%04d.png']
filters='[0:v]trim=end_frame=216,setpts=PTS-STARTPTS[a];[1:v]trim=end_frame=180,setpts=PTS-STARTPTS[b];[2:v]tpad=stop_mode=clone:stop=53[c];[3:v]split=2[open][close];[open]tpad=stop_mode=clone:stop=148[hold];[close]reverse[back];[hold][back]concat=n=2:v=1:a=0,pad=1920:1080:0:156:color=0x17212C[d];[a]pad=1920:1080:720:0:color=0x17212C[aa];[b]pad=1920:1080:720:0:color=0x17212C[bb];[c]pad=1920:1080:720:0:color=0x17212C[cc];[aa][d][bb][cc]concat=n=4:v=1:a=0,ass=titles.ass,format=yuv420p[out]'
sp.run(args+['-filter_complex',filters,'-map','[out]','-c:v','libx264','-threads','6','-crf','16','-preset','fast','-movflags','+faststart','J65-Assembly.mp4'],check=True)

sp.run([ff,'-v','error','-y','-ss','7.2','-t','12','-i','J65-Assembly.mp4','-filter_complex',
        'fps=15,scale=960:540:flags=lanczos,split[x][y];[x]palettegen[p];[y][p]paletteuse=dither=bayer',
        '-loop','0','Exploded.gif'],check=True)
for output in ('J65-Assembly.mp4','Exploded.gif'):
 Path(output).replace(root/'build'/output)
os.chdir(root)
work.cleanup()
