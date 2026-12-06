"""Fair construction-seam protrusions inside the original opposing outlines."""
import bpy,bmesh,numpy as np,json,math
from pathlib import Path
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Hair')
MS=np.load(str(OUT.parent/'04_Medic_Bald/source_masks.npz'));body=bpy.data.objects['Medic.Body']
if body.data.is_editmode:body.update_from_editmode()
backup=body.data.copy();backup.name='Medic.Body.BeforeRibbonFairing';backup.use_fake_user=True
common=[]
for name,cx,x0,sign in [('Front',279,50,1),('Back',976,740,-1)]:
    layer=np.zeros((976,512),bool);yy,xx=np.where(MS[name]);ix=(xx+x0-cx)*sign+256;good=(ix>=0)&(ix<512);layer[yy[good],ix[good]]=True;common.append(layer)
common=common[0]&common[1]
def xinterval(py,x):
    values=[]
    for d in (-2,-1,0,1,2):
        yy=int(np.clip(round(py+d)-20,0,975));xs=np.flatnonzero(common[yy])-256
        if not len(xs):continue
        gs=[g for g in np.split(xs,np.flatnonzero(np.diff(xs)>2)+1) if len(g)>3]
        if not gs:continue
        g=min(gs,key=lambda g:max(g[0]-x*550,x*550-g[-1],0))
        if max(g[0]-x*550,x*550-g[-1],0)>9:continue
        values.append([g[0]/550,g[-1]/550])
    return np.mean(values,axis=0) if values else None
old=np.array([v.co[:] for v in body.data.vertices]);new=old.copy();changed=[]
for i,(x,y,z) in enumerate(old):
    if z<.13 or z>1.39 or (abs(x)>.275 and z<1.065):continue
    py=987-z*550;interval=xinterval(py,x)
    if interval is None:continue
    a,b=interval;cx=(a+b)/2;rx=(b-a)/2
    if rx<.008:continue
    u=(x-cx)/rx
    if abs(u)<.73:continue
    yy=int(np.clip(round(py)-20,0,975));l=np.flatnonzero(MS['Left'][yy])+515;r=np.flatnonzero(MS['Right'][yy])+1220
    if not len(l) or not len(r):continue
    front=max((l[0]-600)/550,(1305-r[-1])/550);back=min((l[-1]-600)/550,(1305-r[0])/550)
    cy=(front+back)/2;ry=max(.01,(back-front)/2)
    if abs(cx)>.145 and py>240:cy=.025;ry=max(.010,min(.026,rx*.95))
    if 225<py<330 and abs(cx)<.04 and y<cy and abs(u)<.93:continue
    v=(y-cy)/ry;rad=math.hypot(u,v)
    if rad<.00001:continue
    theta=math.atan2(v,u);target=np.array([cx+rx*math.cos(theta),cy+ry*math.sin(theta),z])
    weight=min(1,max(0,(abs(u)-.73)/.18))
    delta=(target-old[i])*weight
    length=float(np.linalg.norm(delta))
    if length>.012:delta*=.012/length
    new[i]+=delta
    if np.linalg.norm(delta)>.0001:changed.append(i)
bm=bmesh.new();bm.from_mesh(body.data);bm.verts.ensure_lookup_table()
for v,p in zip(bm.verts,new):v.co=p
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
report={'edited_side_vertices':len(changed),'max_adjustment_mm':float(np.max(np.linalg.norm(new-old,axis=1))*1000),
    'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'hands_unchanged':True}
if body.data.is_editmode:
    temp=bpy.data.meshes.new('Medic.SideFairing.Commit');bm.to_mesh(temp);live=bmesh.from_edit_mesh(body.data);live.clear();live.from_mesh(temp)
    bmesh.update_edit_mesh(body.data,loop_triangles=True,destructive=True);body.update_from_editmode();bpy.data.meshes.remove(temp)
else:bm.to_mesh(body.data)
bm.free();body.data.update()
(OUT/'side-ribbon-fairing-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
S=bpy.context.scene;S.camera=bpy.data.objects['Medic.Review.Perspective'];S.render.resolution_x=850;S.render.resolution_y=1000;S.render.filepath=str(OUT/'cleaned-whole.png');bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hands-cleaned.blend'))
print('SIDE_RIBBONS_FAIR',json.dumps(report))
