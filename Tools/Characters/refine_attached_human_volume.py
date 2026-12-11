"""Anatomical volume correction; retain original four planar grids unchanged."""
import bpy,bmesh,numpy as np,json,math
from pathlib import Path
from mathutils import Vector
OUT=Path(r'F:/Git Repository/Project_Tarkov/Assets/ArtSource/Characters/ReferenceHuman20261211')
bpy.ops.wm.open_mainfile(filepath=str(OUT/'reference-human-fourview.blend'))
S=bpy.data.scenes['REFERENCE HUMAN | Four View Construction'];bpy.context.window.scene=S
old=bpy.data.objects['REFERENCE_HUMAN.Central_SourceCell_Mesh'];old.hide_render=True;old.hide_set(True)
for ob in list(S.objects):
    if ob.name.startswith('REFERENCE_HUMAN.Anatomical_LowPoly') or any(c.name.startswith('06 | Anatomical') for c in ob.users_collection):
        bpy.data.objects.remove(ob,do_unlink=True)
for c in list(bpy.data.collections):
    if c.name.startswith('06 | Anatomical'):bpy.data.collections.remove(c)
masks=np.load(OUT/'source_masks.npz')
col=bpy.data.collections.new('06 | Anatomical editable section sources');S.collection.children.link(col)
parts=[]
def spans(name,y):
    xs=np.flatnonzero(masks[name][int(np.clip(round(y),0,1023))]);return [(float(g[0]),float(g[-1])) for g in np.split(xs,np.where(np.diff(xs)>2)[0]+1) if len(g)>2]
def depth(y):
    a=spans('Left',y);b=spans('Right',y)
    if not a or not b:return -3,3
    la,lb=max(a,key=lambda p:p[1]-p[0]);ra,rb=max(b,key=lambda p:p[1]-p[0])
    return (la-624+1327-rb)/2,(lb-624+1327-ra)/2
def loft(name,rows,side=1,n=16):
    vs=[];fs=[]
    for py,cx,rx,cy,ry in rows:
        for j in range(n):
            t=2*math.pi*j/n
            vs.append((side*(cx-273+rx*math.cos(t))/550,(cy+ry*math.sin(t))/550,(987-py)/550))
    for k in range(len(rows)-1):
        for j in range(n):fs.append((k*n+j,k*n+(j+1)%n,(k+1)*n+(j+1)%n,(k+1)*n+j))
    fs.extend([tuple(reversed(range(n))),tuple((len(rows)-1)*n+j for j in range(n))])
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
    ob=bpy.data.objects.new(name,me);col.objects.link(ob)
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
    parts.append(ob);return ob
rows=[]
for y,rx in [(24,2),(27,16),(34,29),(45,37),(60,42),(76,44),(90,43),(105,41),(120,36),(135,29),(147,20),(153,15),
             (161,29),(174,31),(185,45),(196,68),(208,90),(225,96),(249,88),(280,80),(314,74),(349,68),(381,68),(413,73),(443,86),(470,98),(491,94),(505,20),(513,2)]:
    f,b=depth(y)
    # Head profile is sampled independently from the two profiles; ears are separate.
    if y<154:
        f=float(np.interp(y,[24,34,45,60,76,90,105,120,135,147,153],[-4,-33,-45,-53,-57,-59,-57,-49,-43,-30,-16]))
        b=float(np.interp(y,[24,34,45,60,76,90,105,120,135,147,153],[4,34,49,58,61,60,54,42,32,24,20]))
    rows.append((y,273,rx,(f+b)/2,(b-f)/2))
core=loft('Human.Core_Head_Neck_Torso',rows)
for side,label in [(1,'Left'),(-1,'Right')]:
    rows=[(440,235,20,18,30),(460,224,35,18,48)]
    for y in [475,492,512,535,563,594,625,652,674,696,720,746,772,800,830,860,891,921]:
        gs=spans('Front',y)
        lo,hi=min(gs,key=lambda a:max(a[0]-215,215-a[1],0))
        lo=max(lo,145);hi=min(hi,267)
        if y<512:hi=267
        cx=(lo+hi)/2;rx=(hi-lo)/2
        f,b=depth(y);rows.append((y,cx,rx,(f+b)/2,(b-f)/2))
    # Feet have full soles and continuous ankle sections; no collapsed contour ribbon.
    for y,cx,rx in [(937,188,22),(951,184,28),(966,180,30),(979,180,29),(984,180,27)]:
        f,b=depth(y);rows.append((y,cx,rx,(f+b)/2,max(4,(b-f)/2)))
    loft(label+'.LegAndFoot',rows,side=side)
    arm=[(190,220,5,16,7),(198,200,20,18,22),(210,180,29,20,30),(226,169,28,24,33),(249,159,27,27,34),(280,146,25,27,32),
         (314,131,24,25,29),(347,113,22,22,24),(369,102,23,19,24),(393,87,23,17,23),
         (417,73,20,14,20),(441,62,17,10,17),(459,55,14,6,14),(475,51,13,3,12)]
    fitted=[]
    for y,cx,rx,cy,ry in arm:
        if y>=280:
            gs=[g for g in spans('Front',y) if g[1]<205]
            if gs:
                lo,hi=min(gs,key=lambda a:max(a[0]-cx,cx-a[1],0));cx=(lo+hi)/2;rx=(hi-lo)/2
        elif y==249:cx=170
        if y==280:cx=160;rx=28
        fitted.append((y,cx,rx,cy,min(ry,rx*1.15)))
    arm=fitted
    loft(label+'.Arm',arm)
    loft(label+'.Palm',[(461,55,13,5,12),(475,51,17,2,14),(489,50,18,0,14),(501,48,16,0,12),(509,46,12,0,10)],side=side)
    # Four fingers are distributed across palm depth as well as image width.
    for j,(x,cy,end) in enumerate([(36,-8,543),(41,-3,553),(47,3,555),(53,8,546)]):
        rr=5 if j<3 else 4.5
        pts=[(499,x,rr,cy,rr),(515,x-1,rr,cy-1,rr),(end-15,x+1,rr*.9,cy-4,rr*.9),
             (end-5,x+5,rr*.75,cy-6,rr*.75),(end,x+7,rr*.35,cy-6,rr*.35)]
        loft(label+'.Finger'+str(j+1),pts,side,n=8)
    loft(label+'.Thumb',[(478,62,8,-5,7),(490,69,7,-8,7),(503,71,6,-9,6),(516,69,4,-9,4),(520,67,1,-9,1)],side,n=8)
    loft(label+'.Ear',[(85,317,3,0,4),(92,320,7,0,9),(105,320,7,0,10),(117,316,5,0,7),(122,313,1,0,2)],side,n=10)
    # Nasal bridge is a real continuous projection, centred on the face.
loft('Human.Nose',[(92,273,3,-49,8),(101,273,4,-54,10),(111,273,6,-57,13),(119,273,5,-53,9),(124,273,2,-47,5)],n=10)
# Correct the left arm too (construction side is explicitly mirrored).
for ob in parts:
    if ob.name=='Right.Arm':
        for v in ob.data.vertices:v.co.x=-v.co.x
        bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(ob.data);bm.free()
for o in S.objects:o.select_set(False)
base=core.copy();base.data=core.data.copy();bpy.data.collections['04 | CENTRAL closed human mesh'].objects.link(base)
base.name='REFERENCE_HUMAN.Anatomical_LowPoly';base.select_set(True);bpy.context.view_layer.objects.active=base
for ob in parts[1:]:
    mod=base.modifiers.new('Continuous anatomical junction','BOOLEAN');mod.operation='UNION';mod.solver='EXACT';mod.object=ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
col.hide_render=True;col.hide_viewport=True
bm=bmesh.new();bm.from_mesh(base.data)
bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.000001)
bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.000001)
for _ in range(10):
    junction=[v for v in bm.verts if (180<(987-v.co.z*550)<255 and abs(v.co.x)>.09) or 435<(987-v.co.z*550)<535 or 143<(987-v.co.z*550)<190]
    bmesh.ops.smooth_vert(bm,verts=junction,factor=.38,use_axis_x=True,use_axis_y=True,use_axis_z=True)
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
bm.to_mesh(base.data);bm.free();base.data.materials.append(bpy.data.materials['Neutral human clay'])
base.show_wire=True;base.show_all_edges=True
base['reference_frames']='Unwarped original image/stroke/cell meshes retained in collections 01-03.'
base['topology_note']='Anatomical sections repair the collapsed source-cell volume; source grids are independently inconsistent.'
bm=bmesh.new();bm.from_mesh(base.data);seen=set();comps=[]
for v in bm.verts:
    if v in seen:continue
    todo=[v];seen.add(v);c=[]
    while todo:
        q=todo.pop();c.append(q)
        for e in q.link_edges:
            r=e.other_vert(q)
            if r not in seen:seen.add(r);todo.append(r)
    comps.append(len(c))
audit={'vertices':len(bm.verts),'faces':len(bm.faces),'triangles':sum(len(f.verts)-2 for f in bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges),'components':sorted(comps,reverse=True)}
bm.free();(OUT/'audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8');print('AUDIT',audit,flush=True)
for name in ['Front','Left','Back','Right','Perspective']:
    S.camera=bpy.data.objects['Human.Compare.'+name]
    if name in ['Left','Right']:
        cam=S.camera;cam.location.x=5 if name=='Left' else -5
        target=Vector((0,0,(987-512)/550))
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.location.y=((540+730)/2-624)/550 if name=='Left' else -((1248+1430)/2-1327)/550
        target=Vector((0,cam.location.y,(987-512)/550))
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    S.render.resolution_x={'Front':520,'Left':190,'Back':505,'Right':182,'Perspective':600}[name]
    S.render.filepath=str(OUT/(name.lower()+'.png'));bpy.ops.render.render(write_still=True)
S.camera=bpy.data.objects['Human.Compare.Perspective']
S['construction_limit']='Original front/back and side arm poses differ; source grids conflict. Exact all-view polygon correspondence is not claimed.'
# Source and actual rendered mesh next to each other; cyan source/red mesh contour overlay.
src=bpy.data.images.load(str(OUT/'original-turnaround.png'),check_existing=True)
rgba=np.array(src.pixels[:],dtype=np.float32).reshape(1024,1535,4)[::-1]
panels=[]
for name,x0,x1 in [('Front',15,535),('Left',540,730),('Back',740,1245),('Right',1248,1430)]:
    ri=bpy.data.images.load(str(OUT/(name.lower()+'.png')),check_existing=False)
    ra=np.array(ri.pixels[:],dtype=np.float32).reshape(1024,x1-x0,4)[::-1]
    ref=rgba[:,x0:x1];bg=np.full_like(ref,.055);bg[:,:,3]=1
    a=ref[:,:,3:4];left=ref*a+bg*(1-a);left[:,:,3]=1
    a=ra[:,:,3:4];right=ra*a+bg*(1-a);right[:,:,3]=1
    panel=np.concatenate([left,right],axis=1);panels.append(panel)
    sm=masks[name][:,x0:x1];rm=ra[:,:,3]>.5
    overlap=np.full_like(ref,.055);overlap[:,:,3]=1
    overlap[sm,:3]=(.12,.6,.68);overlap[rm,:3]=(.85,.30,.24);overlap[sm&rm,:3]=(.56,.61,.65)
    def save_array(name,a):
        hh,ww=a.shape[:2];im=bpy.data.images.new(name,width=ww,height=hh,alpha=True)
        im.pixels.foreach_set(a[::-1].ravel());im.filepath_raw=str(OUT/(name+'.png'));im.file_format='PNG';im.save()
    save_array(name.lower()+'-overlay',overlap)
save_array('four-view-comparison',np.concatenate(panels,axis=1))
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'reference-human-fourview.blend'))
print('REFINED_SAVED',flush=True)
