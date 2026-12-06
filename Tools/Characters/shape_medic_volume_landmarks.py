"""Add the missing lateral bust/glute landmarks without changing silhouette axes."""
import bpy,bmesh,numpy as np,math,json
from pathlib import Path
ROOT=Path(r'F:\Git Repository\Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Hair'
S=bpy.context.scene;body=bpy.data.objects['Medic.Body'];MS=np.load(str(ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Bald/source_masks.npz'))
def depth(py):
    vals=[]
    for delta in (-2,0,2):
        yy=int(np.clip(round(py+delta)-20,0,975))
        l=np.flatnonzero(MS['Left'][yy])+515;r=np.flatnonzero(MS['Right'][yy])+1220
        vals.extend([((l[0]-600)/550,(l[-1]-600)/550),((1305-r[-1])/550,(1305-r[0])/550)])
    return np.mean(vals,axis=0)
def radius(py):
    row=MS['Front'][int(np.clip(round(py)-20,0,975))];xs=np.flatnonzero(row)+50;xs=xs[(xs>169)&(xs<389)]
    if py<385:
        groups=[g for g in np.split(xs,np.flatnonzero(np.diff(xs)>1)+1) if len(g)>2]
        if groups:xs=min(groups,key=lambda g:max(g[0]-279,279-g[-1],0))
    return max(.06,(xs[-1]-xs[0])/1100)
bm=bmesh.new();bm.from_mesh(body.data);start=len(bm.verts)
for py,front in [(276,True),(294,True),(454,False),(476,False)]:
    z=(987-py)/550;faces=[]
    for f in bm.faces:
        c=f.calc_center_median();zs=[v.co.z for v in f.verts]
        if min(zs)<z<max(zs) and abs(c.x)<(.13 if front else .17) and (c.y<-.015 if front else c.y>.035):faces.append(f)
    edges={e for f in faces for e in f.edges};verts={v for f in faces for v in f.verts}
    if faces:bmesh.ops.bisect_plane(bm,geom=list(verts)+list(edges)+faces,dist=.000001,plane_co=(0,0,z),plane_no=(0,0,1),clear_inner=False,clear_outer=False)
for v in bm.verts:
    x,y,z=v.co;py=987-z*550
    if not (235<py<319 or 405<py<501):continue
    front,back=depth(py);cy=(front+back)/2;ry=(back-front)/2;rx=radius(py);u=np.clip(x/rx,-1,1)
    if 235<py<319 and y<cy and abs(x)<rx*.99:
        peak=min(.057,rx*.49);pair=math.exp(-((abs(x)-peak)/.035)**2);gain=ry*(1-math.sqrt(max(0,1-(peak/rx)**2)))
        target=cy-ry*math.sqrt(max(0,1-u*u))-gain*pair+.014*math.sin(math.pi*(py-225)/105)**1.2*math.exp(-(x/.023)**2)
        w=min(1,(py-235)/10,(319-py)/10);v.co.y=y+np.clip(target-y,-.027,.027)*max(0,w)
    elif 405<py<501 and y>cy and abs(x)<rx*.99:
        peak=min(.065,rx*.43);pair=math.exp(-((abs(x)-peak)/.045)**2);gain=ry*(1-math.sqrt(max(0,1-(peak/rx)**2)))
        target=cy+ry*math.sqrt(max(0,1-u*u))+gain*pair-.010*math.sin(math.pi*(py-385)/135)**1.2*math.exp(-(x/.015)**2)
        w=min(1,(py-405)/12,(501-py)/12);v.co.y=y+np.clip(target-y,-.027,.027)*max(0,w)
# Remove only short raster-width slivers in the anterior shoulder/groin region.
# Main source cell edges and distant anatomy are retained.
thin=[]
for f in bm.faces:
    c=f.calc_center_median();py=987-c.z*550
    if (200<py<280 and .07<abs(c.x)<.20 and c.y<.04) or (390<py<500 and abs(c.x)>.12):
        longest=max(e.calc_length() for e in f.edges)
        if f.calc_area()<longest*longest*.07:thin.append(f)
if thin:bmesh.ops.triangulate(bm,faces=thin,quad_method='BEAUTY',ngon_method='BEAUTY')
collapsed=0
for iteration in range(60):
    candidates=[]
    for e in bm.edges:
        if len(e.link_faces)!=2 or not all(len(f.verts)==3 for f in e.link_faces) or e.calc_length()>.007:continue
        c=(e.verts[0].co+e.verts[1].co)/2;py=987-c.z*550
        if not ((200<py<285 and .07<abs(c.x)<.20 and c.y<.04) or (390<py<500 and abs(c.x)>.12)):continue
        a,b=e.verts;na={q.other_vert(a) for q in a.link_edges};nb={q.other_vert(b) for q in b.link_edges}
        opposite={v for f in e.link_faces for v in f.verts if v not in (a,b)}
        if na&nb==opposite:candidates.append(e)
    if not candidates:break
    e=min(candidates,key=lambda e:e.calc_length());point=(e.verts[0].co+e.verts[1].co)/2
    for v in e.verts:v.co=point
    bmesh.ops.collapse(bm,edges=[e],uvs=False);collapsed+=1
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
report={'before_vertices':start,'after_vertices':len(bm.verts),'polygons':len(bm.faces),'collapsed_raster_slivers':collapsed,
    'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges)}
bm.to_mesh(body.data);bm.free();body.data.update()
for p in body.data.polygons:p.use_smooth=False
(OUT/'volume-landmarks-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
for name in ['Front','Back','Side','ThreeQuarter']:
    S.camera=bpy.data.objects['Medic.Anatomy.'+name];S.render.resolution_x=900;S.render.resolution_y=1000
    S.render.filepath=str(OUT/('anatomy-after-'+name.lower()+'.png'));bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-separated-parts.blend'))
print('VOLUME_LANDMARKS',json.dumps(report))
