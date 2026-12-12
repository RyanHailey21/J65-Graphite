import bpy as b,os
from mathutils import Vector
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES'
s.cycles.samples=20
s.cycles.max_bounces=3
s.cycles.use_denoising=False
s.render.resolution_x=1760
s.render.resolution_y=890
s.render.resolution_percentage=100
s.world=b.data.worlds.new('Studio')
s.world.color=(.48,.55,.65)
s.view_settings.look='AgX - Medium High Contrast'
def mat(c,m=.5,r=.29):
 a=b.data.materials.new('Finish');a.use_nodes=True
 p=a.node_tree.nodes.get('Principled BSDF')
 for k,v in [('Base Color',(*c,1)),('Metallic',m),('Roughness',r)]:p.inputs[k].default_value=v
 return a
steel=mat((.49,.57,.67),.77);blue=mat((.018,.22,.49),.55);gold=mat((.93,.37,.045),.68);base=mat((.062,.094,.146));silver=mat((.35,.45,.58),.65);dark=mat((.12,.15,.19))

from mathutils import Matrix
import glob
bodies=[]
green=mat((.02,.41,.25),.1)
black=mat((.018,.023,.032),.12)
for path in sorted(glob.glob('geo/*.stl')):
 b.ops.wm.stl_import(filepath=os.path.abspath(path))
 o=b.context.object;bodies.append(o);n=o.name=os.path.basename(path)[:-4]
 o.data.materials.append(green if 'PCB' in n else black if n.startswith(('5010','Shell screw','Arm screw','P07')) else blue if n.startswith(('P09')) else gold if n.startswith(('P08','Drive pin','P10')) or 'magnet' in n else base if n.startswith('P') else steel)
b.ops.mesh.primitive_plane_add(size=4000,location=(0,0,-450))
b.context.object.data.materials.append(mat((.84,.89,.96),0,.85))
b.ops.object.camera_add(location=(0,0,760));s.camera=b.context.object;s.camera.data.type='ORTHO';s.camera.data.clip_end=2500
def lights(scale):
 for o in list(s.objects):
  if o.type=='LIGHT':b.data.objects.remove(o,do_unlink=True)
 for pos,w,h,e in [((-100,160,175),250,130,560000),((70,-95,165),180,45,200000),((210,90,45),80,185,330000),((-190,-60,50),65,95,120000)]:
  b.ops.object.light_add(type='AREA');a=b.context.object;a.location=Vector(pos)*scale;a.rotation_euler=(-a.location).to_track_quat('-Z','Y').to_euler();a.data.shape='RECTANGLE';a.data.size=w*scale;a.data.size_y=h*scale;a.data.energy=e*scale**2
def save(name,width,height,span):
 s.render.resolution_x=width;s.render.resolution_y=height;s.camera.data.ortho_scale=span
 s.render.filepath=os.path.abspath('docs/'+name+'.png');b.ops.render.render(write_still=True)
T=lambda x,y,z:Matrix.Translation((x,y,z))
R=lambda a,axis:Matrix.Rotation(a,4,axis)
s.cycles.samples=12

lights(1.45);s.cycles.samples=18
for o in bodies:
 n=o.name
 o.matrix_world=T(-75,0,0)@R(-.83,'X')@R(1.14,'Z')@T(0,0,-30)
 if n.startswith(('P04','P05','P09','P10','Link screw','6005 out','Load','Arm screw','Shell screw')):continue
 t=o.copy();s.collection.objects.link(t);t.matrix_world=T(75,0,0)@R(-.31,'X')@R(.1,'Z')@T(0,0,-23)
save('J65',1900,1250,312)
for o in list(s.objects):
 if o.type=='MESH' and o not in bodies and o.name!='Plane':b.data.objects.remove(o,do_unlink=True)
lights(1.9)
for o in bodies:
 n=o.name
 extra=next(v for k,v in [('P03',-193),('Motor PCB',-181),('Motor AS',-181),('Rear sensor',-205),('P06',-151),('Motor magnet',-151),('P02',-132),('Motor base',-132),('Cradle',-134),('5010',-98),('Rear shaft',-98),('Rotor shaft',-98),('P07',-64),('Bell screw',-64),('6005 crank',-53),('6005 out',122),('P10',175),('Link screw',184),('P01',-28),('P08',36),('6005',24),('Drive pin',73),('P09',91),('6812',127),('P04',154),('Shell screw',172),('P05',201),('Arm screw',206),('Load magnet',91),('Load PCB',198),('Load AS',198)] if n.startswith(k))
 o.matrix_world=R(-.30,'Z')@R(1.04,'Y')@R(-.7,'Z')@T(0,0,extra-22)
save('J65-exploded',2200,1180,588)
