"""Lift original medic bob polygon graphs into four complementary curved patches."""
import bpy,bmesh,numpy as np,math,json,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(r'F:\Git Repository\Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Hair'
S=bpy.context.scene;SCALE=1700.;ANCHOR=3089.45
data=json.loads((OUT/'original-hair-cell-graphs.json').read_text(encoding='utf-8'))
A=np.load(str(OUT/'source-alpha.npz'))['alpha']
body=bpy.data.objects['Medic_Bald.FourViewLowPoly'];bodyhash=hashlib.sha256(np.array([v.co[:] for v in body.data.vertices],dtype=np.float64).tobytes()).hexdigest()
bvh=BVHTree.FromPolygons([v.co[:] for v in body.data.vertices],[p.vertices[:] for p in body.data.polygons])
def hit(axis,sign,u,z):
    origin=(u,sign*2,z) if axis==1 else (sign*2,u,z)
    direction=(0,-sign,0) if axis==1 else (-sign,0,0)
    h=bvh.ray_cast(Vector(origin),Vector(direction),4)[0]
    return h[axis] if h is not None else None
def groups(name,py):
    d=data[name];x0,_,x1,_=d['crop'];yy=int(np.clip(round(py),0,723))
    xs=np.flatnonzero(A[yy,x0:x1])+x0
    return [(g[0],g[-1]) for g in np.split(xs,np.flatnonzero(np.diff(xs)>6)+1) if len(g)>2]
def envelope(name,py):
    gs=groups(name,py)
    if not gs:
        for delta in (1,-1,2,-2,4,-4,8,-8):
            gs=groups(name,py+delta)
            if gs:break
    return (gs[0][0],gs[-1][1]) if gs else (data[name]['cx']-8,data[name]['cx']+8)
def lateral(py):
    l=envelope('Left',py);r=envelope('Right',py)
    return np.mean([[(l[0]-790)/SCALE,(l[1]-790)/SCALE],[(1930-r[1])/SCALE,(1930-r[0])/SCALE]],axis=0)
def radius(py):
    f=envelope('Front',py);b=envelope('Back',py)
    return max(.006,np.mean([(f[1]-f[0])/2,(b[1]-b[0])/2])/SCALE)
col=bpy.data.collections.get('HAIR_03_Separate_LowPoly_SourceCell_Volumes')
if col:
    for old in list(col.objects):bpy.data.objects.remove(old,do_unlink=True)
else:
    col=bpy.data.collections.new('HAIR_03_Separate_LowPoly_SourceCell_Volumes');S.collection.children.link(col)
mat=bpy.data.materials.new('Medic Hair Neutral Clay');mat.diffuse_color=(.29,.32,.37,1);mat.use_nodes=True
bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED');bs.inputs['Base Color'].default_value=(.29,.32,.37,1);bs.inputs['Roughness'].default_value=.72
objects=[];audit={}
for name,d in data.items():
    pp=np.array(d['points']);vs=[]
    for px,py in pp:
        z=(ANCHOR-py)/SCALE;lo,hi=lateral(py);cy=(lo+hi)/2;ry=max(.004,(hi-lo)/2);rx=radius(py)
        if name in ('Front','Back'):
            x=(px-d['cx'])/SCALE*(1 if name=='Front' else -1)
            u=float(np.clip(x/rx,-1,1));factor=math.sqrt(max(.012,1-u*u))
            y=cy+(-1 if name=='Front' else 1)*ry*factor
            surface=hit(1,-1 if name=='Front' else 1,x,z)
            if surface is not None:y=min(y,surface-.0035) if name=='Front' else max(y,surface+.0035)
        else:
            y=(px-d['cx'])/SCALE*(1 if name=='Left' else -1)
            u=float(np.clip((y-cy)/ry,-1,1));x=(1 if name=='Left' else -1)*rx*math.sqrt(max(.012,1-u*u))
            surface=hit(0,1 if name=='Left' else -1,y,z)
            if surface is not None:x=max(x,surface+.0035) if name=='Left' else min(x,surface-.0035)
        vs.append((float(x),float(y),float(z)))
    # Complementary angular regions prevent four opaque full-head duplicates.
    # The front keeps the asymmetric fringe and both face-framing locks intact.
    fs=[];newvs=[];vertex_ids={}
    def value(p,which):
        py=ANCHOR-p[2]*SCALE;lo,hi=lateral(py);cy=(lo+hi)/2
        xn=p[0]/radius(py);yn=(p[1]-cy)/max(.004,(hi-lo)/2)
        return {'Front':[-yn-xn,-yn+xn],'Back':[yn-xn,yn+xn],
                'Left':[xn-yn,xn+yn],'Right':[-xn-yn,-xn+yn]}[name][which]
    def addpoint(p):
        key=tuple(round(float(x),7) for x in p)
        if key not in vertex_ids:vertex_ids[key]=len(newvs);newvs.append(tuple(float(x) for x in p))
        return vertex_ids[key]
    for f in d['faces']:
        poly=[np.array(vs[i]) for i in f]
        for which in (0,1):
            result=[]
            for p,q in zip(poly,poly[1:]+poly[:1]):
                a,b=value(p,which),value(q,which)
                if a>=0:result.append(p)
                if (a>=0)!=(b>=0):result.append(p+(q-p)*(a/(a-b)))
            poly=result
            if len(poly)<3:break
        ids=list(dict.fromkeys(addpoint(p) for p in poly))
        if len(ids)>2:fs.append(ids)
    incident={i:[] for i in range(len(newvs))}
    for fi,f in enumerate(fs):
        for i in f:incident[i].append(fi)
    def neighbours(f,i):
        k=f.index(i);return {f[k-1],f[(k+1)%len(f)]}
    for i,faceids in incident.items():
        pending=set(faceids);fans=[]
        while pending:
            fan={pending.pop()};todo=list(fan)
            while todo:
                fi=todo.pop();ns=neighbours(fs[fi],i)
                for fj in list(pending):
                    if ns&neighbours(fs[fj],i):pending.remove(fj);fan.add(fj);todo.append(fj)
            fans.append(fan)
        for fan in fans[1:]:
            j=len(newvs);newvs.append(newvs[i])
            for fi in fan:fs[fi]=[j if v==i else v for v in fs[fi]]
    me=bpy.data.meshes.new('Medic.Hair.'+name+'.SourceCellSurface');me.from_pydata(newvs,[],fs);me.update()
    ob=bpy.data.objects.new('Medic.Hair.Volume.'+name,me);col.objects.link(ob);me.materials.append(mat)
    bm=bmesh.new();bm.from_mesh(me)
    loose=[v for v in bm.verts if not v.link_faces]
    if loose:bmesh.ops.delete(bm,geom=loose,context='VERTS')
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
    bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    # Explicit inward thickness preserves the external drawing-derived vertices.
    mod=ob.modifiers.new('Inward strand thickness','SOLIDIFY');mod.thickness=.0015;mod.offset=-1;mod.use_even_offset=False
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for f in me.polygons:f.use_smooth=False
    ob.show_wire=True;ob.show_all_edges=True
    ob['source_view']=name;ob['method']='Original polygon-cell surface; only unobserved depth inferred from opposing original views and immutable scalp.'
    ob['primary_projection']='Original source coordinates before body-clearance correction; full references unchanged.'
    objects.append(ob);audit[name]={'vertices':len(me.vertices),'faces':len(me.polygons)}
    ob.select_set(False)
root=bpy.data.objects.new('Medic.Hair.Placement',None);col.objects.link(root);root.empty_display_type='PLAIN_AXES';root.empty_display_size=.025
for o in objects:o.parent=root
for o in S.objects:o.select_set(False)
for o in objects:o.select_set(True)
bpy.context.view_layer.objects.active=objects[0]
# Independent hair object retained separately from the unchanged body.
bpy.ops.object.join();hair=bpy.context.object;hair.name='Medic.Hair.SeparateLowPoly';hair.parent=None
hair['source_sha256']=hashlib.sha256((ROOT/'docs/img/새 폴더/04_medic_hair_v2.png').read_bytes()).hexdigest()
hair['stage']='Separate hair volume; orthographic fit and scalp clearance review pending.'
unfitted=hair.data.copy();unfitted.name='Medic.Hair.UnfittedSourceDepth';unfitted.use_fake_user=True
hair['uncorrected_mesh']=unfitted.name
assert bodyhash==hashlib.sha256(np.array([v.co[:] for v in body.data.vertices],dtype=np.float64).tobytes()).hexdigest()
for o in S.objects:
    if o.type=='MESH':o.hide_render=o not in (body,hair)
# Dedicated head cameras use the source pixel coordinate scale directly.
cams=bpy.data.collections.new('HAIR_04_Head_and_Mounted_Review');S.collection.children.link(cams)
center=(0,.025,(ANCHOR-325)/SCALE)
for name,loc in [('Front',(0,-4,center[2])),('Back',(0,4,center[2])),('Left',(4,.025,center[2])),('Right',(-4,.025,center[2])),('ThreeQuarter',(2,-4,2.2)),('Top',(0,.025,4))]:
    cd=bpy.data.cameras.new('Medic.Hair.Review.'+name);cd.type='ORTHO';cd.ortho_scale=.36
    cam=bpy.data.objects.new(cd.name,cd);cams.objects.link(cam);cam.location=loc;cam.rotation_euler=(Vector(center)-cam.location).to_track_quat('-Z','Y').to_euler()
S.camera=bpy.data.objects['Medic.Hair.Review.ThreeQuarter'];S.render.resolution_x=900;S.render.resolution_y=900
S.display.shading.show_cavity=True;S.render.film_transparent=True
S['medic_body_preserved_hash']=bodyhash
(OUT/'hair-separate-build.json').write_text(json.dumps({'patches':audit,'body_coordinates_preserved':True,'method':'Source polygon planes -> complementary curved source-cell patches -> 2mm inward volume'},indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hair-02-separate-lowpoly.blend'))
print('SEPARATE_HAIR',len(hair.data.vertices),len(hair.data.polygons))
