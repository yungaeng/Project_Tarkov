"""Reference-style eye makeup and subtle face colors; preserves face/body topology."""
import bpy,math,os,bmesh,numpy as np
from mathutils import Vector
OUT=r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\FacilitiesEngineer\FaceMakeup'
os.makedirs(OUT,exist_ok=True)
scene=bpy.context.scene;body=bpy.data.objects['Engineer_BaseBody_A']
col=bpy.data.collections.get('06_FACE_MAKEUP')
if col:
    for o in list(col.objects):bpy.data.objects.remove(o,do_unlink=True)
else:col=bpy.data.collections.new('06_FACE_MAKEUP');scene.collection.children.link(col)

def mat(name,color):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    n=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');n.inputs['Base Color'].default_value=(*color,1);n.inputs['Roughness'].default_value=.78
    return m
liner=mat('Makeup - soft espresso liner',(.020,.010,.007))
lower=mat('Makeup - warm lower lash',(.20,.105,.065))
brow=mat('Makeup - natural dark brown brow',(.075,.035,.019))

def mesh(name,vs,fs,material):
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
    bm=bmesh.new();bm.from_mesh(me)
    for f in bm.faces:
        if f.normal.y>0:f.normal_flip()
    bm.to_mesh(me);bm.free()
    o=bpy.data.objects.new(name,me);col.objects.link(o);me.materials.append(material)
    return o

def skin_y(x,z):
    inv=body.matrix_world.inverted();hit,co,normal,idx=body.ray_cast(inv@Vector((x,-.5,z)),Vector((0,1,0)))
    return (body.matrix_world@co).y if hit else -.10

cx=.0363374;cz=1.438636;cy=-.070735;r=.031872
def surface_y(x,z,center):
    d2=(x-center)**2+(z-cz)**2
    eye=cy-math.sqrt(max(.000001,r*r-d2)) if d2<r*r else 1
    return min(skin_y(x,z),eye)-.00055

def lid_profile(center,sign):
    result=[]
    for i in range(43):
        dx=-.029+.060*i/42;x=center+sign*dx;visible=[]
        for j in range(101):
            z=cz-r+2*r*j/100;d2=(x-center)**2+(z-cz)**2
            if d2>=r*r:continue
            ey=cy-math.sqrt(r*r-d2)
            if skin_y(x,z)>ey+.00015:visible.append(z)
        if visible:result.append((x,max(visible),min(visible)))
    return result

for sign in [-1,1]:
    center=sign*cx;vs=[];profile=lid_profile(center,sign);steps=len(profile)-1
    params=np.linspace(0,1,len(profile));top_fit=np.polyfit(params,[p[1] for p in profile],4);bottom_fit=np.polyfit(params,[p[2] for p in profile],4)
    depths=[min(skin_y(p[0],p[1]+.0045),surface_y(p[0],p[1],center))-.0008 for p in profile]
    depth_fit=np.polyfit(params,depths,4)
    # Tapered upper liner follows the lid, with a restrained outward flick.
    for i in range(steps+1):
        u=i/steps;x=profile[i][0];z=float(np.polyval(top_fit,u))-.0005
        thick=.0004+.0033*math.sin(math.pi*u*.88)**1.4
        for dz in [0,thick]:vs.append((x,surface_y(x,z+dz,center)-.0006,z+dz))
    fs=[(2*i,2*i+1,2*i+3,2*i+2) for i in range(steps)]
    mesh('Upper eyeliner '+str(sign),vs,fs,liner)
    # Small two-point outer lashes, fitted to the corner rather than floating.
    outer=profile[-1][0];z=float(np.polyval(top_fit,1));y=surface_y(outer,z,center)-.0006
    mesh('Outer lash flick '+str(sign),[(outer-sign*.003,y-.0002,z+.0005),(outer,y-.0003,z+.002),(outer+sign*.004,y+.001,z+.0055),(outer+sign*.0015,y+.0005,z+.0003)],[(0,1,2),(0,2,3)],liner)
    # Light lower contour only on the outer half of the lid.
    vs=[]
    start=int(len(profile)*.40);lower_profile=profile[start:]
    for i,(x,upper_z,raw_z) in enumerate(lower_profile):
        z=float(np.polyval(bottom_fit,(start+i)/steps));y=surface_y(x,z,center)
        for dz in [0,-.00055]:vs.append((x,y,z+dz))
    mesh('Lower lash contour '+str(sign),vs,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(lower_profile)-1)],lower)
    ob=bpy.data.objects['Brow'+str(sign)];ob.data.materials.clear();ob.data.materials.append(brow)

def g(v,c,w):return math.exp(-((v-c)/w)**2)
def mix(a,b,t):return tuple(a[i]*(1-t)+b[i]*t for i in range(3))
def paint_face(base,p):
    x,y,z=p
    front=max(0,min(1,(-y-.025)/.045))
    color=base
    cheeks=.20*(g(x,.052,.023)+g(x,-.052,.023))*g(z,1.402,.016)*front
    color=mix(color,(.95,.37,.30),min(.22,cheeks))
    lids=.10*(g(x,cx,.022)+g(x,-cx,.022))*g(z,1.462,.010)*front
    color=mix(color,(.49,.26,.16),min(.12,lids))
    nose=.055*g(x,0,.009)*g(z,1.394,.010)*front
    color=mix(color,(.95,.43,.31),nose)
    lip=.32*g(x,0,.010)*(g(z,1.371,.0035)+.85*g(z,1.365,.0035))*front
    color=mix(color,(.66,.29,.245),min(.36,lip))
    return (*color,1)

# Corner colors preserve iris material boundaries and export as real mesh data.
ATTRIBUTE='ReferenceMakeup'
for ob in scene.objects:
    if ob.type!='MESH' or ob.hide_render:continue
    me=ob.data;attr=me.color_attributes.get(ATTRIBUTE)
    if not attr:attr=me.color_attributes.new(name=ATTRIBUTE,type='FLOAT_COLOR',domain='CORNER')
    me.color_attributes.active_color=attr
    for poly in me.polygons:
        material=me.materials[min(poly.material_index,len(me.materials)-1)] if me.materials else None
        base=tuple(material.diffuse_color[:3]) if material else (.6,.6,.6)
        for li in poly.loop_indices:
            p=ob.matrix_world@me.vertices[me.loops[li].vertex_index].co
            attr.data[li].color=paint_face(base,p) if ob==body and poly.material_index==1 else (*base,1)

# The face shader uses the same colors in a material render or an export.
skin=body.data.materials[1].copy();skin.name='Face - reference makeup vertex color';skin.use_nodes=True
n=next(n for n in skin.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
vc=skin.node_tree.nodes.new('ShaderNodeVertexColor');vc.layer_name=ATTRIBUTE
skin.node_tree.links.new(vc.outputs['Color'],n.inputs['Base Color']);body.data.materials[1]=skin
scene.display.shading.color_type='VERTEX'
body['makeup']='Espresso upper eyeliner and small outer lashes; soft lower line, warm lids, subtle peach blush, muted rose lips. Face geometry unchanged.'
scene.camera.location=(0,-4,1.448);scene.camera.rotation_euler=(Vector((0,0,1.448))-scene.camera.location).to_track_quat('-Z','Y').to_euler();scene.camera.data.ortho_scale=.405
scene.render.resolution_x=900;scene.render.resolution_y=1000
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'engineer-face-makeup-v1.blend'))
print('Reference makeup applied to face colors and fitted lash geometry.')
