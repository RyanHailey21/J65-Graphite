"""Render the actual Graphite STEP meshes. Run Blender in the build directory."""
import bpy as b, math, json, os, sys
from pathlib import Path
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
mono='mono' in args
proof='proof' in args
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES'
s.cycles.samples=8 if proof or mono else 14
s.cycles.max_bounces=4
s.cycles.use_denoising=True
s.render.resolution_percentage=100
s.render.resolution_x=1080 if proof or mono else 1440
s.render.resolution_y=890 if proof or mono else 1180
s.world=b.data.worlds.new('Studio')
s.world.color=(.38,.42,.50)
s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=-.45

def linear(x):
    return ((x/255+.055)/1.055)**2.4

def finish(name,hexcode,metal=0,rough=.38):
    mat=b.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*map(linear,bytes.fromhex(hexcode.strip('#'))),1)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    if name!='Ground':
        bevel=nt.nodes.new('ShaderNodeBevel')
        bevel.inputs['Radius'].default_value=.11
        bevel.samples=2
        nt.links.new(bevel.outputs[0],bs.inputs['Normal'])
    return mat

colors={}
for cmd in json.loads(Path('cad/J65.json').read_text())['commands']:
    if cmd['command']=='appearance.assign':
        p=cmd['params']
        for name in p.get('bodies',[]):colors[name]=p['color']
ivory=finish('Paint fill','F8F4E5',0,.42)
palette={}
for path in sorted(Path('geo').glob('*.stl')):
    name=path.stem
    b.ops.wm.stl_import(filepath=str(path.resolve()))
    o=b.context.object
    o.name=name
    me=o.data
    printed=name.startswith('P') and name[1:3].isdigit()
    code='353C44' if printed and mono else colors[name]
    if 'screw' in name:code='434953'
    if code not in palette:
        palette[code]=finish(name,code,.04 if printed else .74,.37 if printed else .25)
    me.materials.append(palette[code])
    for poly in me.polygons:poly.use_smooth=True
    me.set_sharp_from_angle(angle=.39)
    if name.startswith(('P04','P10')) and not mono:
        link=name.startswith('P10')
        me.materials.append(ivory if link else finish('Home','F16A25',0,.42))
        me.materials.append(finish('Ink','202831',0,.42))
        for poly in me.polygons:
            if abs(poly.center.z-(94.36 if link else 83.36))<.001 and poly.normal.z>.99:
                poly.material_index=2 if link and poly.center.x<10 else 1
assert len(colors)==156
b.ops.mesh.primitive_plane_add(size=6000,location=(0,0,-45.61))
ground=b.context.object
ground.data.materials.append(finish('Ground','D1D5D9',0,.68))
b.ops.object.camera_add()
cam=b.context.object
s.camera=cam
cam.data.type='ORTHO'
cam.data.clip_end=4000

def softbox(pos,width,height,power,tint):
    b.ops.object.light_add(type='AREA',location=pos)
    o=b.context.object
    o.data.shape='RECTANGLE'
    o.data.size=width
    o.data.size_y=height
    o.data.energy=power
    o.data.color=tint
    o.rotation_euler=(Vector((0,0,28))-o.location).to_track_quat('-Z','Y').to_euler()
softbox((-180,-120,350),205,235,1900000,(1,.97,.92))
softbox((72,215,250),170,80,1900000,(.87,.93,1))
softbox((270,-90,75),78,260,660000,(.88,.94,1))
softbox((-190,-60,38),68,155,195000,(1,.97,.90))
def photo(name,center,ray,width):
    cam.location=Vector(center)+Vector(ray).normalized()*560
    cam.rotation_euler=(-Vector(ray)).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=width
    s.render.filepath=os.path.abspath(name+'.png')
    b.ops.render.render(write_still=True)
photo('Proof' if proof else ('Single-color' if mono else 'Graphite'),(-13,0,39),(.53,-1,1.12) if not mono else (-.35,-1,.84),246)
