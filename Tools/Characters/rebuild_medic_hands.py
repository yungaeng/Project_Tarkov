"""Local anatomical hands: connected palm, opposed thumb, four articulated fingers.
Replace only the defective distal hand region and bridge it to the existing wrist.
"""
import bpy,bmesh,numpy as np,math,json,hashlib
from pathlib import Path
from mathutils import Vector
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Hair')
S=bpy.context.scene;body=bpy.data.objects['Medic.Body']
if body.data.is_editmode:body.update_from_editmode()
backup=body.data.copy();backup.name='Medic.Body.BeforeHandReconstruction';backup.use_fake_user=True
protected={name:hashlib.sha256(np.array([v.co[:] for v in bpy.data.objects[name].data.vertices],dtype=np.float64).tobytes()).hexdigest() for name in ['Medic.Head','Medic.Hair']}
bm=bmesh.new();bm.from_mesh(body.data)
existing_open=[e for e in bm.edges if e.is_boundary]
if existing_open:
    filled=bmesh.ops.holes_fill(bm,edges=existing_open,sides=0)['faces']
    ngons=[f for f in filled if len(f.verts)>4]
    if ngons:bmesh.ops.triangulate(bm,faces=ngons,quad_method='BEAUTY',ngon_method='BEAUTY')
def boundary_loops(edges):
    remaining=set(edges);adj={}
    for e in edges:
        for v in e.verts:adj.setdefault(v,[]).append(e)
    loops=[]
    while remaining:
        e=remaining.pop();start=e.verts[0];v=e.verts[1];loop=[start]
        for _ in range(1000):
            if v==start:break
            loop.append(v);options=[e for e in adj[v] if e in remaining]
            if not options:raise RuntimeError('Open wrist boundary; stop before attaching hand.')
            e=options[0];remaining.remove(e);v=e.other_vert(v)
        loops.append(loop)
    return loops
def bridge(a,b):
    # Align ring winding in the transverse X/Y plane, then use a monotone match.
    center=sum((v.co for v in a),Vector())/len(a)
    normal=Vector((0,0,-1))
    def area(loop):return sum((u.co-center).cross(v.co-center).dot(normal) for u,v in zip(loop,loop[1:]+loop[:1]))
    if area(a)*area(b)<0:b=list(reversed(b))
    k=min(range(len(a)),key=lambda i:(a[i].co-b[0].co).length);a=a[k:]+a[:k]
    m,n=len(a),len(b);cost=np.full((m+1,n+1),np.inf);previous=np.zeros((m+1,n+1),np.int8);cost[0,0]=0
    for i in range(m+1):
        for j in range(n+1):
            if i==j==0:continue
            d=(a[i%m].co-b[j%n].co).length_squared
            choices=[cost[i-1,j-1] if i and j else np.inf,cost[i-1,j]+.000002 if i else np.inf,cost[i,j-1]+.000002 if j else np.inf]
            k=int(np.argmin(choices));cost[i,j]=choices[k]+d;previous[i,j]=k
    i,j=m,n
    while i or j:
        k=previous[i,j];pi=i-int(k in (0,1));pj=j-int(k in (0,2))
        verts=[a[pi%m],b[pj%n]]
        if k in (0,2):verts.append(b[j%n])
        if k in (0,1):verts.append(a[i%m])
        if len(set(verts))>=3:bm.faces.new(verts)
        i,j=pi,pj
reports={}
angles=[-3*math.pi/4,-math.pi/2,-math.pi/4,0,math.pi/4,math.pi/2,3*math.pi/4,math.pi]
for label,sign in [('L',1),('R',-1)]:
    initial_count=len(bm.verts);D=Vector((sign*.43,0,-math.sqrt(1-.43*.43)));C=Vector((sign*.333,.026,.981))
    faces=[f for f in bm.faces if f.calc_center_median().x*sign>.275 and f.calc_center_median().z<1.065]
    es={e for f in faces for e in f.edges};vs={v for f in faces for v in f.verts}
    bmesh.ops.bisect_plane(bm,geom=list(vs)+list(es)+faces,dist=.000001,plane_co=C,plane_no=D,clear_outer=True,clear_inner=False)
    edges=[e for e in bm.edges if e.is_boundary and all(v.co.x*sign>.27 and .93<v.co.z<1.025 for v in e.verts)]
    loops=boundary_loops(edges)
    if len(loops)!=1:raise RuntimeError(f'{label}: expected one wrist loop, got {len(loops)}')
    wrist=loops[0];center=sum((v.co for v in wrist),Vector())/len(wrist)
    center.z-=.008;U=Vector((sign,0,0));V=Vector((0,0,-1));B=Vector((0,1,0))
    width0=float(np.clip(max(v.co.x for v in wrist)-min(v.co.x for v in wrist),.033,.043))
    depth=float(np.clip(max(v.co.y for v in wrist)-min(v.co.y for v in wrist),.021,.029));center.y=np.mean([v.co.y for v in wrist])
    palm_length=.086;vrows=[0,.014,.024,.035,.060,palm_length];nu=9;grid={};hand_vertices=[]
    def width(v):return width0+(.058-width0)*min(1,v/.055)
    def coord(u,v,layer):
        # Metacarpal arch, thenar pad and a mild wrist-to-palm turn.
        half=depth/2*(1-.20*v/palm_length)
        edge=math.sqrt(max(.13,1-(2*u-1)**2)) if v<.014 else .88+.12*math.cos((u-.5)*math.pi)
        y=(layer-1)*half*edge
        if layer==0:
            y-=.0038*math.exp(-((u-.20)/.28)**2)*math.sin(math.pi*v/palm_length)
            y-=.0020*math.exp(-((u-.88)/.22)**2)*math.sin(math.pi*v/palm_length)
            y+=.0023*math.exp(-((u-.55)/.25)**2)*math.sin(math.pi*v/palm_length)
        drift=.011*min(1,v/palm_length)
        arch=(.004*math.sin(math.pi*u)-.007*u*u)*(v/palm_length)**3
        return center+U*((u-.5)*width(v)+drift)+V*(v+arch)+B*y
    def vertex(p):
        v=bm.verts.new(p);hand_vertices.append(v);return v
    for j,v in enumerate(vrows):
        for i in range(nu):
            u=i/8
            for layer in (0,2):grid[i,j,layer]=vertex(coord(u,v,layer))
        for i in (0,8):grid[i,j,1]=vertex(coord(i/8,v,1))
    for j in range(len(vrows)-1):
        for i in range(8):
            bm.faces.new([grid[i,j,0],grid[i+1,j,0],grid[i+1,j+1,0],grid[i,j+1,0]])
            bm.faces.new([grid[i,j,2],grid[i,j+1,2],grid[i+1,j+1,2],grid[i+1,j,2]])
        for i in (0,8):
            if i==0 and j in (1,2):continue
            for layer in (0,1):bm.faces.new([grid[i,j,layer],grid[i,j+1,layer],grid[i,j+1,layer+1],grid[i,j,layer+1]])
    # Keep the forearm boundary unchanged; stitch to the twenty-node wrist rim.
    root=[grid[i,0,0] for i in range(9)]+[grid[8,0,1]]+[grid[i,0,2] for i in reversed(range(9))]+[grid[0,0,1]]
    bridge(wrist,root)
    def extrude_digit(root,centers,radii):
        previous=root
        for k,(p,rx,ry,A) in enumerate(zip(centers,[r[0] for r in radii],[r[1] for r in radii],[r[2] for r in radii])):
            ring=[vertex(p+A*(rx*math.cos(t))+B*(ry*math.sin(t))) for t in angles]
            for i in range(8):bm.faces.new([previous[i],previous[(i+1)%8],ring[(i+1)%8],ring[i]])
            previous=ring
        bm.faces.new(list(reversed(previous)))
    finger_lengths=[.070,.079,.074,.056];finger_names=['Index','Middle','Ring','Little']
    for finger,(length,fname) in enumerate(zip(finger_lengths,finger_names)):
        a,b=finger*2,(finger+1)*2;j=len(vrows)-1
        for i in (a,b):
            if (i,j,1) not in grid:grid[i,j,1]=vertex(coord(i/8,vrows[j],1))
        root=[grid[a,j,0],grid[a+1,j,0],grid[b,j,0],grid[b,j,1],grid[b,j,2],grid[a+1,j,2],grid[a,j,2],grid[a,j,1]]
        base=sum((v.co for v in root),Vector())/8
        half_width=(root[2].co-root[0].co).length/2;half_depth=min((root[5].co-root[1].co).length/2,half_width*.80)
        centers=[];radii=[]
        for t,factor in [(0.10,.98),(.36,.90),(.62,.82),(.83,.74),(.96,.55),(1.,.24)]:
            # Relaxed fingers: small splay, then a gentle palmar curl.
            splay=(finger-1.4)*.0015*t
            lateral=-.006*t*t+splay
            curl=-.023*max(0,(t-.35)/.65)**1.6
            centers.append(base+V*(length*t)+U*lateral+B*curl)
            radii.append((half_width*factor,half_depth*factor,U))
        extrude_digit(root,centers,radii)
    # True thumb opening in the radial side of the palm, with an opposed CMC turn.
    thumb_root=[grid[0,1,0],grid[0,2,0],grid[0,3,0],grid[0,3,1],grid[0,3,2],grid[0,2,2],grid[0,1,2],grid[0,1,1]]
    base=sum((v.co for v in thumb_root),Vector())/8
    local=[(-.006,.005,-.002),(-.013,.025,-.007),(-.014,.051,-.014),(-.009,.075,-.020),(-.006,.084,-.022)]
    centers=[];radii=[];thumb_rx=(vrows[3]-vrows[1])/2;thumb_ry=depth/2
    for k,(u,v,y) in enumerate(local):
        p=base+U*u+V*v+B*y;centers.append(p)
        before=(0,0,0) if k==0 else local[k-1];after=local[min(k+1,len(local)-1)]
        du,dv=after[0]-before[0],after[1]-before[1];A=(U*dv-V*du).normalized()
        factor=[.95,.84,.72,.51,.17][k];radii.append((thumb_rx*factor,thumb_ry*factor,A))
    extrude_digit(thumb_root,centers,radii)
    loose=[v for v in hand_vertices if v.is_valid and not v.link_faces]
    if loose:bmesh.ops.delete(bm,geom=loose,context='VERTS')
    reports[label]={'fingers':['Thumb']+finger_names,'wrist_ring_vertices':len(wrist),'net_added_vertices':len(bm.verts)-initial_count,
        'palm_width_m':.058,'middle_finger_length_m':.079,'construction':'Shared quad palm, four webbed finger roots, side thumb root, closed tip pads; wrist stitched to existing body.'}
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
nonmanifold=sum(not e.is_manifold for e in bm.edges);boundary=sum(e.is_boundary for e in bm.edges)
if nonmanifold or boundary:
    bad=[{'a':list(e.verts[0].co),'b':list(e.verts[1].co),'faces':len(e.link_faces)} for e in bm.edges if not e.is_manifold]
    (OUT/'hand-build-debug.json').write_text(json.dumps({'bad':bad,'boundary':boundary,'nonmanifold':nonmanifold}),encoding='utf-8')
    print('HAND_BUILD_INVALID',nonmanifold,boundary);bm.free();raise RuntimeError('Hand reconstruction did not pass closed-mesh checks; original body retained.')
if body.data.is_editmode:
    temp=bpy.data.meshes.new('Medic.HandReconstruction.Commit');bm.to_mesh(temp)
    live=bmesh.from_edit_mesh(body.data);live.clear();live.from_mesh(temp)
    bmesh.update_edit_mesh(body.data,loop_triangles=True,destructive=True);body.update_from_editmode();bpy.data.meshes.remove(temp)
else:bm.to_mesh(body.data)
bm.free();body.data.update()
for p in body.data.polygons:p.use_smooth=False
body['hands']='Both hands rebuilt locally: five articulated fingers, opposed thumb, palm arch, webbing and continuous wrist. No Boolean union.'
body['before_hands_mesh']=backup.name
for name,h in protected.items():assert h==hashlib.sha256(np.array([v.co[:] for v in bpy.data.objects[name].data.vertices],dtype=np.float64).tobytes()).hexdigest()
report={'hands':reports,'body_vertices':len(body.data.vertices),'body_faces':len(body.data.polygons),'preexisting_boundary_edges_closed':len(existing_open),'boundary_edges':boundary,'nonmanifold_edges':nonmanifold,'head_and_user_hair_preserved':True}
(OUT/'hand-reconstruction-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hands-refined.blend'))
print('HANDS_REBUILT',json.dumps(report))
