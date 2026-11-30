"""Local proportions/face edit of the accepted A-pose base; keeps its topology."""
import bpy, math, os, json, bmesh
from mathutils import Vector

OUT = r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\FacilitiesEngineer\BaseBody'
SOURCE = os.path.join(OUT, 'engineer-base-apose-v1.blend')
body = bpy.data.objects['Engineer_BaseBody_A']
scene = bpy.context.scene
# Always derive the pass from the accepted mesh, making reruns deterministic.
with bpy.data.libraries.load(SOURCE, link=False) as (src, dst):
    dst.meshes = ['GEO-body_female_stylized.001']
body.data = dst.meshes[0]
body.data = body.data.copy()

def g(t, center, width):
    return math.exp(-((t-center)/width)**2)

for v in body.data.vertices:
    x,y,z = v.co
    # Less exaggerated waist/hip contrast; preserve hands and A-pose shoulders.
    if z < 1.28:
        if abs(x) < .22:
            x *= 1 - .09*g(z,.88,.15) + .105*g(z,1.08,.10)
            y *= 1 - .08*g(z,.87,.17)
    # Keep the existing head and modify its landmarks locally.
    blend = max(0,min(1,(z-1.29)/.07))
    x *= 1 - .075*blend
    if z > 1.31:
        front = max(0,min(1,(-y-.025)/.06))
        # A gentler lower face with a small mouth and pointed chin.
        jaw = g(z,1.355,.043)*front
        x *= 1-.12*jaw
        mouth = g(z,1.382,.024)*g(x,0,.045)*front
        x *= 1-.60*mouth
        y += .012*mouth
        z += (1.382-z)*.55*mouth
        nose = g(z,1.415,.034)*g(x,0,.025)*front
        x *= 1-.42*nose
        y += .012*nose
        y += .020*g(z,1.339,.029)*g(x,0,.060)*front
        # Enlarge eye openings in the original continuous facial surface.
        for sign in (-1,1):
            cx = sign*.04378
            influence = g(x,cx,.039)*g(z,1.4633,.037)*front
            x += (x-cx)*.15*influence
            z += (z-1.4633)*.20*influence
    v.co = (x,y,z)
# Relax the original detailed nose/lip loops into the simpler reference forms.
neighbors={v.index:[] for v in body.data.vertices}
for e in body.data.edges:
    a,b=e.vertices;neighbors[a].append(b);neighbors[b].append(a)
for _ in range(8):
    coords=[v.co.copy() for v in body.data.vertices]
    for v in body.data.vertices:
        x,y,z=coords[v.index]
        if 1.325<z<1.445 and y<-.045:
            weight=.48*g(z,1.391,.045)*g(x,0,.075)
            avg=sum((coords[i] for i in neighbors[v.index]),Vector())/len(neighbors[v.index])
            v.co=coords[v.index].lerp(avg,weight)
for v in body.data.vertices:
    x,y,z=v.co
    if abs(x)>.09 and 1.385<z<1.50:
        w=min(1,(abs(x)-.09)/.025)
        v.co.x=math.copysign(.09+(abs(x)-.09)*.65,x)
        v.co.z += (1.444-z)*.20*w
body.data.update()

def material(name, color, rough=.75):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes=True; m.diffuse_color=(*color,1)
    p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=rough
    return m

skin=material('Base skin - warm peach',(.94,.68,.49))
white=material('Eyes - ivory',(.92,.88,.79),.3)
brown=material('Iris - chestnut',(.22,.085,.025),.3)
amber=material('Iris - warm inner ring',(.38,.17,.055),.3)
black=material('Pupils',(.012,.007,.005),.3)
hair=material('Eyebrows - dark brown',(.055,.027,.016))
body.data.materials.clear();body.data.materials.append(skin)
for p in body.data.polygons:
    p.use_smooth=all(body.data.vertices[i].co.z>1.30 for i in p.vertices)

detailcol=bpy.data.collections.get('03_FACE_DETAILS')
if not detailcol:
    detailcol=bpy.data.collections.new('03_FACE_DETAILS');scene.collection.children.link(detailcol)
for o in list(detailcol.objects):bpy.data.objects.remove(o,do_unlink=True)

def mesh(name,vs,fs,mats,indices=None):
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
    ob=bpy.data.objects.new(name,me);detailcol.objects.link(ob)
    for m in mats:me.materials.append(m)
    if indices:
        for p,idx in zip(me.polygons,indices):p.material_index=idx
    return ob

for name,sign in [('Eye_R',-1),('Eye_L',1)]:
    eye=bpy.data.objects[name]
    eye.location=(sign*.04378,-.0804038867,1.46703124)
    # Regularize the existing eyeball surface, preserving its mesh connectivity.
    for v in eye.data.vertices:
        d=v.co.normalized();v.co=(d.x*.0384,d.y*.0384,d.z*.0384)
    eye.data.materials.clear();eye.data.materials.append(white)
    for p in eye.data.polygons:p.use_smooth=True
    vs=[];fs=[];inds=[];N=24
    radii=[0,.009,.016,.018]
    for r in radii:
        for i in range(N):
            a=2*math.pi*i/N
            vs.append((eye.location.x+r*math.cos(a),eye.location.y-math.sqrt(.0384**2-r*r)-.0006,eye.location.z+r*math.sin(a)))
    for k in range(3):
        for i in range(N):
            fs.append((k*N+i,k*N+(i+1)%N,(k+1)*N+(i+1)%N,(k+1)*N+i));inds.append([2,1,0][k])
    iris=mesh('Iris'+str(sign),vs,fs,[brown,amber,black],inds)
    # Catchlight is actual small geometry on the front of the eye.
    cx=eye.location.x-.0045;cz=eye.location.z+.0055
    cy=eye.location.y-math.sqrt(.0384**2-.0045**2-.0055**2)-.0012
    mesh('Catchlight'+str(sign),[(cx,cy,cz)]+[(cx+.0024*math.cos(2*math.pi*i/10),cy,cz+.0024*math.sin(2*math.pi*i/10)) for i in range(10)],[(0,1+i,1+(i+1)%10) for i in range(10)],[white])
    # Brow strips conform to the actual forehead surface.
    vs=[]
    for i in range(7):
        u=i/6;xx=sign*(.019+.055*u);zz=1.503+.008*math.sin(math.pi*u)-.006*u
        for dz in [-.0022,.0022]:
            hit,co,normal,idx=body.ray_cast(Vector((xx,-.5,zz+dz-body.location.z)),Vector((0,1,0)))
            vs.append((xx,co.y-.0015 if hit else -.12,zz+dz))
    mesh('Brow'+str(sign),vs,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(6)],[hair])

# Small, neutral mouth opening fitted to the existing lip surface.
vs=[]
for i in range(16):
    a=2*math.pi*i/16;xx=.006*math.cos(a);zz=1.382+.0018*math.sin(a)
    hit,co,normal,idx=body.ray_cast(Vector((xx,-.5,zz-body.location.z)),Vector((0,1,0)))
    vs.append((xx,co.y-.0009,zz))
mesh('Mouth opening',vs,[tuple(range(16))],[material('Mouth - muted rose',(.25,.09,.065))])

body['design_reference']=r'D:\ChatGPT 이미지 2026년 11월 29일 오후 05_38_30.png'
body['revision']='v2: local jaw, nose, mouth and eye-opening edits; less exaggerated waist/hips; brown irises and eyebrows'
body['wardrobe_mode']='Instant visibility toggle on separate future clothing meshes. Full body retained.'
scene.display.shading.show_cavity=False
scene.display.shading.light='STUDIO';scene.display.shading.studio_light='paint.sl';scene.display.shading.color_type='MATERIAL'
scene.display.shading.background_type='WORLD';scene.world.color=(.55,.55,.55)
scene.render.resolution_x=720;scene.render.resolution_y=1000
scene.camera.data.ortho_scale=1.85
scene.camera.location=(0,-4,.805);scene.camera.rotation_euler=(Vector((0,-.02,.805))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'engineer-base-apose-v2.blend'))
print('LOCAL DESIGN PASS SAVED')
