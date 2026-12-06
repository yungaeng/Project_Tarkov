"""Close visible crown gaps beneath edited hair and fair the axillary transition."""
import bpy,bmesh,numpy as np,math,json
from pathlib import Path
from mathutils import Vector
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Hair')
def commit(ob,bm):
    if ob.data.is_editmode:
        temp=bpy.data.meshes.new('Medic.Finish.Commit');bm.to_mesh(temp);live=bmesh.from_edit_mesh(ob.data);live.clear();live.from_mesh(temp)
        bmesh.update_edit_mesh(ob.data,loop_triangles=True,destructive=True);ob.update_from_editmode();bpy.data.meshes.remove(temp)
    else:bm.to_mesh(ob.data)
    ob.data.update()
reports={}
# Repair exact coincident scalp seam vertices without changing the head's shape.
head=bpy.data.objects['Medic.Head']
if head.data.is_editmode:head.update_from_editmode()
bm=bmesh.new();bm.from_mesh(head.data);fixed=0
for _ in range(6):
    zero=[f for f in bm.faces if f.calc_area()<1e-10]
    if not zero:break
    patch={q for f in zero for v in f.verts for q in v.link_faces if q not in zero and len(q.verts)>3}
    if patch:bmesh.ops.triangulate(bm,faces=list(patch),quad_method='BEAUTY',ngon_method='BEAUTY')
    done=False
    for f in zero:
        for e in sorted(f.edges,key=lambda e:e.calc_length()):
            if e.calc_length()>.00001 or len(e.link_faces)!=2 or not all(len(q.verts)==3 for q in e.link_faces):continue
            a,b=e.verts;na={q.other_vert(a) for q in a.link_edges};nb={q.other_vert(b) for q in b.link_edges};op={v for q in e.link_faces for v in q.verts if v not in (a,b)}
            if na&nb!=op:continue
            checkpoint=bm.copy();bmesh.ops.collapse(bm,edges=[e],uvs=False)
            if any(not q.is_manifold for q in bm.edges):bm.free();bm=checkpoint
            else:checkpoint.free();fixed+=1;done=True
            break
        if done:break
    if not done:break
bmesh.ops.recalc_face_normals(bm,faces=bm.faces);reports['head_degenerate_seams_removed']=fixed
commit(head,bm);bm.free()
# A thin inner crown follows measured sections of the ACTUAL edited hair, so it
# covers inter-patch gaps without replacing or moving any manual exterior vertices.
hair=bpy.data.objects['Medic.Hair']
if hair.data.is_editmode:hair.update_from_editmode()
hair.data.calc_loop_triangles();points=np.array([v.co[:] for v in hair.data.vertices]);tris=points[np.array([t.vertices[:] for t in hair.data.loop_triangles])]
def hull(points):
    pp=sorted(set((float(p[0]),float(p[1])) for p in points))
    def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    low=[]
    for p in pp:
        while len(low)>1 and cross(low[-2],low[-1],p)<=0:low.pop()
        low.append(p)
    up=[]
    for p in reversed(pp):
        while len(up)>1 and cross(up[-2],up[-1],p)<=0:up.pop()
        up.append(p)
    return np.array(low[:-1]+up[:-1])
def section(z):
    a=tris;b=np.roll(tris,-1,axis=1);crossing=((a[:,:,2]<=z)&(b[:,:,2]>z))|((b[:,:,2]<=z)&(a[:,:,2]>z))
    denom=b[:,:,2]-a[:,:,2];t=np.divide(z-a[:,:,2],denom,out=np.zeros_like(denom),where=abs(denom)>1e-12)
    q=a+(b-a)*t[:,:,None];return hull(q[crossing][:,:2])
def cross2(a,b):return a[0]*b[1]-a[1]*b[0]
bm=bmesh.new();bm.from_mesh(hair.data);N=20;levels=[1.717,1.730,1.743,1.754,1.762,1.766]
outer=[];inner=[];centers=[]
for z in levels:
    poly=section(z);center=poly.mean(0);centers.append(center);rings=[[],[]]
    for j in range(N):
        d=np.array([math.cos(2*math.pi*j/N),math.sin(2*math.pi*j/N)]);dist=[]
        for a,b in zip(poly,np.roll(poly,-1,axis=0)):
            edge=b-a;den=cross2(d,edge)
            if abs(den)<1e-12:continue
            t=cross2(a-center,edge)/den;s=cross2(a-center,d)/den
            if t>0 and -.00001<=s<=1.00001:dist.append(t)
        r=max(dist) if dist else .003
        for layer,inset in enumerate([.0017,.0032]):
            p=center+d*max(.0005,r-inset);rings[layer].append(bm.verts.new((float(p[0]),float(p[1]),z)))
    outer.append(rings[0]);inner.append(rings[1])
for layer in [outer,inner]:
    for a,b in zip(layer,layer[1:]):
        for j in range(N):bm.faces.new([a[j],a[(j+1)%N],b[(j+1)%N],b[j]])
for j in range(N):bm.faces.new([outer[0][j],inner[0][j],inner[0][(j+1)%N],outer[0][(j+1)%N]])
top_xy=points[points[:,2]>points[:,2].max()-.002,:2].mean(0);top_z=float(points[:,2].max()-.0010)
for rings,dz in [(outer,0),(inner,-.0012)]:
    top=bm.verts.new((float(top_xy[0]),float(top_xy[1]),top_z+dz))
    for j in range(N):bm.faces.new([rings[-1][j],rings[-1][(j+1)%N],top])
bmesh.ops.recalc_face_normals(bm,faces=bm.faces);reports['crown_inner_closure_vertices_added']=len(bm.verts)-len(points)
reports['hair_manual_exterior_positions_preserved']=True;commit(hair,bm);bm.free()
hair['crown_closure']='Thin inner closure derived from actual edited hair sections; original exterior vertices untouched.'
# Taubin fairing rounds the anterior deltoid/pectoral/axillary transition without
# narrowing the whole upper arm or touching the reconstructed hands.
body=bpy.data.objects['Medic.Body']
if body.data.is_editmode:body.update_from_editmode()
bm=bmesh.new();bm.from_mesh(body.data);original={v:v.co.copy() for v in bm.verts};weights={}
def window(x,a,b,f):return max(0,min(1,(x-a)/f))*max(0,min(1,(b-x)/f))
for v in bm.verts:
    x,y,z=v.co
    w=window(z,1.20,1.465,.055)*window(abs(x),.065,.265,.05)
    if y>.080:w*=max(0,1-(y-.080)/.025)
    if w>0:weights[v]=w
for _ in range(10):
    for strength in (.46,-.49):
        changes={}
        for v,w in weights.items():
            ns=[e.other_vert(v) for e in v.link_edges]
            if not ns:continue
            mean=sum((n.co for n in ns),Vector())/len(ns);p=v.co+(mean-v.co)*(strength*w);base=original[v]
            delta=p-base
            if delta.length>.013:delta*=.013/delta.length
            changes[v]=base+delta
        for v,p in changes.items():v.co=p
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
reports['shoulder_transition_vertices_faired']=len(weights);reports['shoulder_max_change_mm']=max((v.co-original[v]).length for v in weights)*1000
reports['body_boundary_edges']=sum(e.is_boundary for e in bm.edges);reports['body_nonmanifold_edges']=sum(not e.is_manifold for e in bm.edges)
commit(body,bm);bm.free()
(OUT/'crown-and-shoulders-audit.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')
S=bpy.context.scene
for name,camera,size in [('head','Medic.Hair.Review.ThreeQuarter',(900,900)),('shoulder','Medic.Anatomy.ThreeQuarter',(900,1000)),('whole','Medic.Review.Perspective',(850,1000))]:
    S.camera=bpy.data.objects[camera];S.render.resolution_x,S.render.resolution_y=size;S.render.filepath=str(OUT/('cleaned-'+name+'.png'));bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hands-cleaned.blend'))
print('CROWN_AND_SHOULDERS',json.dumps(reports))
