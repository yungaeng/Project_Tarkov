import bpy, math, os, json
from mathutils import Vector
scene=bpy.context.scene
OUT=r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\FacilitiesEngineer\Modular'
root=bpy.data.objects['Engineer_Control']
pc=next(c for c in scene.collection.children_recursive if c.name.startswith('04_CARGO_PANTS'))
navy=bpy.data.materials['Workwear - charcoal blue']
# Replace overlapping trouser tubes with a continuous shared crotch and waist mesh.
for o in list(pc.objects):
    if o.name.startswith(('Pants - hip','Cargo leg')):bpy.data.objects.remove(o,do_unlink=True)
verts=[];faces=[]
def v(co):verts.append(co);return len(verts)-1
def bridge(a,b,reverse=False):
    for i in range(len(a)):
        f=(a[i],a[(i+1)%len(a)],b[(i+1)%len(b)],b[i]);faces.append(tuple(reversed(f)) if reverse else f)
N=64
waist=[]
for z,a,b in [(.95,.16,.12),(1.01,.16,.124),(1.078,.154,.125),(1.097,.15,.122),(1.102,.15,.122)]:
    ring=[v((a*math.cos(-math.pi/2+i*math.tau/N),.006+b*math.sin(-math.pi/2+i*math.tau/N),z)) for i in range(N)]
    if waist:bridge(waist[-1],ring)
    waist.append(ring)
inner=[v((0,.006+.12*math.cos(math.pi*j/32),.95-.085*math.sin(math.pi*j/32))) for j in range(1,32)]
for s in [-1,1]:
    outer=([waist[0][i] for i in range(33)] if s==1 else [waist[0][(-i)%N] for i in range(33)])
    previous=outer+inner
    for x,y,z,a,b in [(.083,-.01,.84,.077,.106),(.089,-.017,.76,.075,.097),(.094,-.014,.68,.072,.087),(.098,-.004,.58,.069,.08),(.099,.013,.51,.068,.077),(.098,.025,.44,.065,.074),(.097,.027,.4,.064,.072),(.096,.03,.35,.061,.067),(.095,.032,.29,.058,.065),(.094,.032,.24,.055,.064),(.093,.03,.19,.053,.061),(.093,.03,.16,.056,.064),(.093,.03,.15,.053,.06)]:
        ring=[]
        for i in range(N):
            t=-math.pi/2+i*math.tau/N
            ripple=1+.025*math.sin(5*t+z*65)
            ring.append(v((s*(x+a*math.cos(t)*ripple),y+b*math.sin(t)*ripple,z+.003*math.sin(3*t+z*50))))
        bridge(previous,ring,reverse=s==1);previous=ring
me=bpy.data.meshes.new('Continuous cargo pants topology');me.from_pydata(verts,[],faces);me.update()
ob=bpy.data.objects.new('Cargo pants - continuous waist crotch legs',me);pc.objects.link(ob);me.materials.append(navy)
# Recalculate outward normals rather than depending on the mirrored panel winding.
import bmesh
bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
for p in me.polygons:p.use_smooth=True
m=ob.modifiers.new('Editable cloth smoothing','SUBSURF');m.levels=1;m.render_levels=1
m=ob.modifiers.new('Fabric thickness','SOLIDIFY');m.thickness=.004;m.offset=-1
for field in ['hide_viewport','hide_render']:
    d=ob.driver_add(field).driver;d.expression='not visible';var=d.variables.new();var.name='visible';var.type='SINGLE_PROP';var.targets[0].id=root;var.targets[0].data_path='["show_cargo_pants"]'
# Extend soles below the original feet, and move the belt beyond the jacket shell.
for o in scene.objects:
    if o.name.startswith('Boot sole'):
        for vt in o.data.vertices:vt.co.z-=.022
    if o.name.startswith('Tread'):
        for vt in o.data.vertices:vt.co.z-=.018
    if o.name=='Utility belt':
        for vt in o.data.vertices:vt.co.x*=1.07;vt.co.y=.006+(vt.co.y-.006)*1.13
    if o.name.startswith('Belt buckle') or o.name.startswith('Buckle inset'):
        for vt in o.data.vertices:vt.co.y-=.02
    if o.name=='Hood collar grey rim':o.data.bevel_depth=.012
    if o.name.startswith('Knee reinforced'):
        for vt in o.data.vertices:vt.co.y+=.006
# White camera background with separate moderate environment illumination.
nt=scene.world.node_tree;nt.nodes.clear()
out=nt.nodes.new('ShaderNodeOutputWorld');mix=nt.nodes.new('ShaderNodeMixShader');lp=nt.nodes.new('ShaderNodeLightPath');env=nt.nodes.new('ShaderNodeBackground');bg=nt.nodes.new('ShaderNodeBackground')
env.inputs['Color'].default_value=(.7,.75,.85,1);env.inputs['Strength'].default_value=.35
bg.inputs['Color'].default_value=(1,1,1,1);bg.inputs['Strength'].default_value=5
nt.links.new(lp.outputs['Is Camera Ray'],mix.inputs[0]);nt.links.new(env.outputs[0],mix.inputs[1]);nt.links.new(bg.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],out.inputs['Surface'])
scene.camera.data.ortho_scale=2.02
scene.render.filepath=os.path.join(OUT,'engineer-modular-front.png')
bpy.context.view_layer.update()
bpy.data.libraries.write(os.path.join(OUT,'engineer-modular-v1.blend'),{scene,bpy.data.texts['README - WARDROBE']},fake_user=True)
bpy.ops.render.render(scene=scene.name,write_still=True)
print('Refined pants topology, sole coverage, belt and collar; saved and rendered.')
