"""Deform the existing connected mesh to independent four-plane silhouettes.

No reference vertices, mesh topology, or face normals are replaced. Horizontal
triangle sections measure the actual planar meshes; front/rear and left/right
are equally weighted where the drawings disagree. Pre-edit coordinates remain
in a shape key. Flat shading is retained.
"""
import bpy,bmesh,math,json,hashlib
import numpy as np
from pathlib import Path
from mathutils import Vector
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\02_Trainer_Bald')
base=bpy.data.objects['Trainer_Bald.ConnectedMesh']
if bpy.context.object and bpy.context.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')

def fingerprint(ob):
    ar=np.array([v.co[:] for v in ob.data.vertices],dtype=np.float64)
    return hashlib.sha256(ar.tobytes()).hexdigest()
refs={n:bpy.data.objects[n+'.FlatTrace'] for n in ['Front','Back','Left','Right']}
hashes={n:fingerprint(ob) for n,ob in refs.items()}
if base.data.shape_keys is None:
    base.shape_key_add(name='Before four-plane fit')
    base.shape_key_add(name='Four-plane projection fit')
old=np.array([v.co[:] for v in base.data.shape_keys.key_blocks[0].data],dtype=float)
for v,p in zip(base.data.vertices,old):v.co=p
base.data.update()

def triangles(ob):
    ob.data.calc_loop_triangles()
    verts=np.array([v.co[:] for v in ob.data.vertices])
    return verts[np.array([t.vertices[:] for t in ob.data.loop_triangles])]

def intervals(tris,z,axis,gap):
    a=tris;b=np.roll(tris,-1,axis=1)
    cross=((a[:,:,2]<=z)&(b[:,:,2]>z))|((b[:,:,2]<=z)&(a[:,:,2]>z))
    valid=cross.sum(axis=1)>=2
    if not valid.any():return []
    aa=a[valid];bb=b[valid];cc=cross[valid]
    den=bb[:,:,2]-aa[:,:,2]
    t=np.divide(z-aa[:,:,2],den,out=np.zeros_like(den),where=np.abs(den)>1e-12)
    x=aa[:,:,axis]+t*(bb[:,:,axis]-aa[:,:,axis])
    lo=np.min(np.where(cc,x,np.inf),axis=1);hi=np.max(np.where(cc,x,-np.inf),axis=1)
    order=np.argsort(lo);merged=[]
    for l,h in zip(lo[order],hi[order]):
        if merged and l<=merged[-1][1]+gap:merged[-1][1]=max(merged[-1][1],float(h))
        else:merged.append([float(l),float(h)])
    return [g for g in merged if g[1]-g[0]>.001]

tr={n:triangles(ob) for n,ob in refs.items()};bt=triangles(base)
rows=np.arange(.001,1.781,.004)
front=[];rear=[];left=[];right=[];sx=[];sy=[]
for z in rows:
    front.append(intervals(tr['Front'],z,0,.012))
    rear.append(intervals(tr['Back'],z,0,.012))
    left.append(intervals(tr['Left'],z,1,.012))
    right.append(intervals(tr['Right'],z,1,.012))
    sx.append(intervals(bt,z,0,.001))
    sy.append(intervals(bt,z,1,.001))

def extrema(groups):return (groups[0][0],groups[-1][1]) if groups else None
def blended(g0,g1):
    if not g0:return g1
    if not g1:return g0
    if len(g0)==len(g1):return [[(a+c)/2,(b+d)/2] for (a,b),(c,d) in zip(g0,g1)]
    return g0
targetx=[blended(f,r) for f,r in zip(front,rear)]
targety=[]
for l,r in zip(left,right):
    a=extrema(l);b=extrema(r)
    if a and b:targety.append(((a[0]+b[0])/2,(a[1]+b[1])/2))
    else:targety.append(a or b)

def transfer(x,src,dst):
    if not src or not dst:return x
    if len(src)==len(dst):
        # Select its projected connected interval. Internal limb gaps remain gaps.
        k=min(range(len(src)),key=lambda i:max(src[i][0]-x,x-src[i][1],0))
        a,b=src[k];c,d=dst[k]
    else:
        containing=min(src,key=lambda g:max(g[0]-x,x-g[1],0))
        nearest=min(dst,key=lambda g:max(g[0]-x,x-g[1],0))
        # A fingertip may extend below the drawing's last finger row. Never
        # drag that interval across the open hand/thigh gap to the nearest leg.
        if max(nearest[0]-x,x-nearest[1],0)>.035:return x
        # At a shoulder/crotch branching level use the outside envelope rather
        # than fabricate correspondence between unrelated drawing-cell islands.
        a,b=extrema(src);c,d=extrema(dst)
    ratio=np.clip((d-c)/max(b-a,.002),.48,1.8)
    return (c+d)/2+(x-(a+b)/2)*ratio

# A continuous displacement field avoids independent row jumps at the junctions.
dx=np.zeros((len(rows),len(old)));dy=np.zeros_like(dx)
for j,z in enumerate(rows):
    if sx[j] and targetx[j]:
        dx[j]=[transfer(x,sx[j],targetx[j])-x for x in old[:,0]]
    if sy[j] and targety[j]:
        a,b=extrema(sy[j]);c,d=targety[j]
        ratio=np.clip((d-c)/max(b-a,.002),.45,1.8)
        dy[j]=(c+d)/2+(old[:,1]-(a+b)/2)*ratio-old[:,1]
new=old.copy()
for i,(x,y,z) in enumerate(old):
    # Average over 6 mm to reject extraction noise, retaining nose/chin curvature.
    js=np.flatnonzero(np.abs(rows-z)<.0065)
    if not len(js):js=np.array([int(np.argmin(abs(rows-z)))])
    new[i,0]+=float(np.clip(np.mean(dx[js,i]),-.030,.030))
    new[i,1]+=float(np.clip(np.mean(dy[js,i]),-.055,.055))

for v,p in zip(base.data.shape_keys.key_blocks[1].data,new):v.co=p
base.data.shape_keys.key_blocks[1].value=1
for v,p in zip(base.data.vertices,new):v.co=p
for p in base.data.polygons:p.use_smooth=False
base.data.update()
base['method']='Existing mesh vertices deformed by measured sections of the four retained planar meshes. No primitive reconstruction.'
base['comparison_status']='Four-view least-displacement fit; unequal drawings are averaged. See fit audit and orthographic overlays.'
assert hashes=={n:fingerprint(ob) for n,ob in refs.items()},'Reference changed'

# Measure the edited geometry independently, with shape keys evaluated.
deps=bpy.context.evaluated_depsgraph_get();deps.update()
ev=base.evaluated_get(deps);em=ev.to_mesh();em.calc_loop_triangles()
av=np.array([v.co[:] for v in em.vertices]);at=av[np.array([t.vertices[:] for t in em.loop_triangles])]
res={}
for name,groups,axis in [('Front',front,0),('Back',rear,0),('Left',left,1),('Right',right,1)]:
    before=[];after=[]
    for z,gg in zip(rows,groups):
        if not .025<z<1.755 or not gg:continue
        rr=extrema(gg);aa=extrema(intervals(at,z,axis,.001));oo=extrema(intervals(bt,z,axis,.001))
        if aa and oo:
            before.extend([abs(oo[0]-rr[0]),abs(oo[1]-rr[1])])
            after.extend([abs(aa[0]-rr[0]),abs(aa[1]-rr[1])])
    res[name]={'mean_outer_profile_error_mm_before':round(float(np.mean(before))*1000,2),
               'mean_outer_profile_error_mm_after':round(float(np.mean(after))*1000,2),
               'p95_outer_profile_error_mm_after':round(float(np.percentile(after,95))*1000,2)}
ev.to_mesh_clear()
bm=bmesh.new();bm.from_mesh(base.data)
audit={'preserved_reference_hashes':hashes,'projection_residuals':res,
       'vertices':len(bm.verts),'faces':len(bm.faces),
       'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),
       'notes':['Mean of opposing source outlines used where drawings differ.',
                'Source side arms are posed down; frontal A-pose retained.',
                'Interior drawing-cell topology is a reference, not identical output topology.']}
bm.free();(OUT/'four-plane-fit-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
for ob in refs.values():ob.hide_set(False);ob.hide_render=True;ob.select_set(False)
base.select_set(True);bpy.context.view_layer.objects.active=base
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active;sp.region_3d.view_location=(0,0,.89)
        sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y')
        sp.region_3d.view_distance=3.0;sp.region_3d.view_perspective='ORTHO'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-bald-05-projection-fitted.blend'))
print('FIT_AUDIT',json.dumps(audit))
