"""Exterior details for the centered 65:1 carrier. All dimensions in mm."""
from math import sin, cos, radians

FINISHES = {
    'P01':('Compact graphite','#3A424D'),
    'P02':('Motor cradle','#424B55'),
    'P03':('Rear cap','#222A33'),
    'P04':('Titanium grey','#75818B'),
    'P06':('Magnet seat','#38404B'),
    'P07':('Eccentric','#D96029'),
    'P08':('Disc','#D39436'),
    'P09':('Output hub','#28343E'),
    'P10':('Signal orange','#F16A25'),
    'P11':('Bearing bridge','#44606A'),
    'screw':('Socket heads','#212730'),
    '5010':('Bell','#242A32'),
}

def radius(add,body,title,size,edges):
    add('solid.fillet',body=body,name=title,radius=size,edges=edges)

def bevel(add,body,title,size,edges):
    add('solid.chamfer',body=body,name=title,distance=size,edges=edges)

def corners(x0,x1,y,z):
    return [[x,s*y,z] for x in (x0,x1) for s in (-1,1)]

def engrave(add,body,z,loops,label):
    add('sketch.create',plane='XY',offset=z)
    for points in loops:
        add('sketch.line',points=points,closed=True)
    add('sketch.finish')
    add('solid.extrude',distance=1,operation='cut',targets=[body],name=label)

def index_marks(add,body):
    marks=[]
    for i in range(-10,11):
        a=radians(180+i*10)
        inner=52.8 if i%3==0 else 54.15
        w=.68 if i==0 else .46
        marks.append([[r*cos(a)-v*sin(a),r*sin(a)+v*cos(a)]
                      for r,v in [(inner,-w),(55.35,-w),(55.35,w),(inner,w)]])
    engrave(add,body,52.45,marks,'Recessed arc • 10 degree intervals')

def signature(add,body):
    # Chamfered block lettering. The closed second loop leaves the counter of the 6.
    j=[(-10.8,-.8),(-8.9,-.8),(-8.9,-2),(-8.3,-2.6),(-6.7,-2.6),(-6.1,-2),
       (-6.1,4.5),(-4.2,4.5),(-4.2,-2.9),(-5.8,-4.5),(-9.2,-4.5),(-10.8,-2.9)]
    six=[(3.2,4.5),(-1.7,4.5),(-3.2,3),(-3.2,-3),(-1.7,-4.5),(1.8,-4.5),
         (3.3,-3),(3.3,-.4),(1.9,1),(-1.4,1),(-1.4,2.1),(-.8,2.7),(3.2,2.7)]
    eye=[(-1.4,-.7),(1,-.7),(1.5,-1.2),(1.5,-2.2),(1,-2.7),(-.9,-2.7),(-1.4,-2.2)]
    five=[(10.7,4.5),(4.5,4.5),(4.5,-.7),(8.4,-.7),(9,-1.3),(9,-2.1),(8.4,-2.7),
          (4.5,-2.7),(4.5,-4.5),(9.3,-4.5),(10.8,-3),(10.8,-.4),(9.4,1),(6.3,1),
          (6.3,2.7),(10.7,2.7)]
    engrave(add,body,84.36,[[[x*.75,y*.48] for x,y in loop] for loop in (j,six,eye,five)],'J65 • recessed signature')


# Millimetres along Z in the saved exploded view. Keep each body under
# its original motion group, including the two races of a shared bearing.
layers=[
 ('Sensor',-335,('P03 ','Rear sensor','Motor PCB','Motor AS5600','Motor magnet','P06 ')),
 ('Motor',-265,('P02 ','Cradle screw','5010 ','Motor base','Rotor shaft','Rear shaft')),
 ('Cam',-196,('P07 ','Bell screw','6005 crank inner')),
 ('Case',-90,('P01 ','Track dowel','6005 crank outer')),
 ('Bridge',22,('P11 ','625ZZ','Follower axle')),
 ('Cycloid',122,('P08 ','6005 inner','6005 outer')),
 ('Carrier',216,('P09 ','Bridge screw','6005 out inner')),
 ('Cover',307,('P04 ','6005 out outer','Shell screw')),
 ('Arm',381,('P10 ','Link screw'))]

def presentation(add, commands):
    groups = {}
    for step in commands:
        params = step['params']
        if step['command'] == 'component.create':
            parent = params['name']
        body = params.get('body_name')
        if body:
            matches = [name for name, _, prefixes in layers if body.startswith(prefixes)]
            if len(matches) != 1:
                raise ValueError(f"Expected one exploded group for {body}")
            groups.setdefault((matches[0], parent), []).append(body)
    moves = []
    for group, z, _ in layers:
        for (layer, parent), bodies in groups.items():
            if layer != group:
                continue
            key = f"{group} - {parent}"
            add('component.create', parent=parent, activate=False, name=key)
            add('component.move_bodies', component=key, bodies=bodies)
            moves.append(dict(occurrence=key+':1', translate=[0,0,z]))
    add('explode.create', name='Axial stack', moves=moves)
    add('view.save', name='Assembly overview',
        camera=dict(target=[0,0,96], yaw=-.64, pitch=.45, roll=1.570796, distance=1920, fov=.19))
