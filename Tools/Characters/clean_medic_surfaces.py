"""Close skin defects and remove wire fragments, retaining manual hair shape."""
import bpy,bmesh,numpy as np,json,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Hair')
S=bpy.context.scene;reports={}
def commit(ob,bm):
    if ob.data.is_editmode:
        temp=bpy.data.meshes.new('Medic.CleanSurface.Commit');bm.to_mesh(temp)
        live=bmesh.from_edit_mesh(ob.data);live.clear();live.from_mesh(temp)
        bmesh.update_edit_mesh(ob.data,loop_triangles=True,destructive=True);ob.update_from_editmode();bpy.data.meshes.remove(temp)
    else:bm.to_mesh(ob.data)
    ob.data.update()
def split_touching_fans(bm):
    bm.verts.ensure_lookup_table();bm.verts.index_update()
    points=[v.co.copy() for v in bm.verts];faces=[[v.index for v in f.verts] for f in bm.faces];mats=[f.material_index for f in bm.faces]
    inc={i:[] for i in range(len(points))}
    for fi,f in enumerate(faces):
        for i in f:inc[i].append(fi)
    added=0
    def ns(f,i):
        k=f.index(i);return {f[k-1],f[(k+1)%len(f)]}
    for i,ids in inc.items():
        pending=set(ids);fans=[]
        while pending:
            fan={pending.pop()};todo=list(fan)
            while todo:
                fi=todo.pop();neighbours=ns(faces[fi],i)
                for fj in list(pending):
                    if neighbours&ns(faces[fj],i):pending.remove(fj);fan.add(fj);todo.append(fj)
            fans.append(fan)
        for fan in fans[1:]:
            j=len(points);points.append(points[i].copy());added+=1
            for fi in fan:faces[fi]=[j if k==i else k for k in faces[fi]]
    result=bmesh.new();vs=[result.verts.new(p) for p in points]
    for f,mat in zip(faces,mats):
        if len(set(f))<3:continue
        try:face=result.faces.new([vs[i] for i in f]);face.material_index=mat
        except ValueError:pass
    return result,added
for name in ['Medic.Head','Medic.Body','Medic.Hair']:
    ob=bpy.data.objects[name]
    if ob.data.is_editmode:ob.update_from_editmode()
    backup=ob.data.copy();backup.name=name+'.BeforeSurfaceCleanup';backup.use_fake_user=True
    bm=bmesh.new();bm.from_mesh(ob.data);original_points=np.array([v.co[:] for v in bm.verts])
    before={'vertices':len(bm.verts),'faces':len(bm.faces),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)}
    wire=[e for e in bm.edges if not e.link_faces]
    if wire:bmesh.ops.delete(bm,geom=wire,context='EDGES')
    loose=[v for v in bm.verts if not v.link_faces]
    if loose:bmesh.ops.delete(bm,geom=loose,context='VERTS')
    # Tiny isolated panels left by deleted strokes are not useful hair strands.
    removed_panels=0
    if name=='Medic.Hair':
        pending=set(bm.faces);drop=[]
        while pending:
            todo=[pending.pop()];group=[]
            while todo:
                f=todo.pop();group.append(f)
                for e in f.edges:
                    for other in e.link_faces:
                        if other in pending:pending.remove(other);todo.append(other)
            if len(group)<=2:
                pts=np.array([v.co[:] for f in group for v in f.verts])
                if np.linalg.norm(pts.max(0)-pts.min(0))<.022:drop.extend(group)
        if drop:removed_panels=len(drop);bmesh.ops.delete(bm,geom=drop,context='FACES')
    split=0
    if any(e.is_boundary or not e.is_manifold for e in bm.edges):
        cleaned,split=split_touching_fans(bm);bm.free();bm=cleaned
    open_edges=[e for e in bm.edges if e.is_boundary]
    closed_faces=[]
    # New interior nodes avoid triangulation diagonals reusing unrelated existing
    # strand edges. Original manual boundary coordinates remain untouched.
    remaining=set(open_edges);adj={}
    for e in open_edges:
        for v in e.verts:adj.setdefault(v,[]).append(e)
    while remaining:
        e=remaining.pop();start=e.verts[0];v=e.verts[1];loop=[start];edges=[e]
        for _ in range(10000):
            if v==start:break
            loop.append(v);choices=[e for e in adj[v] if e in remaining]
            if not choices:break
            e=choices[0];remaining.remove(e);edges.append(e);v=e.other_vert(v)
        if v!=start or len(loop)<3:continue
        center=sum((q.co for q in loop),Vector())/len(loop)
        c=bm.verts.new(center)
        for a,b in zip(loop,loop[1:]+loop[:1]):closed_faces.append(bm.faces.new([a,b,c]))
    if name=='Medic.Body':
        # Bounded fairing of raster-width spikes outside the reconstructed hands.
        candidates=set()
        for f in bm.faces:
            c=f.calc_center_median()
            if abs(c.x)>.275 and c.z<1.065:continue
            longest=max(e.calc_length() for e in f.edges)
            if longest>.012 and f.calc_area()<longest*longest*.035:candidates.update(f.verts)
        start={v:v.co.copy() for v in candidates}
        for _ in range(3):
            change={}
            for v in candidates:
                ns=[e.other_vert(v) for e in v.link_edges]
                if not ns:continue
                mean=sum((n.co for n in ns),Vector())/len(ns);delta=(mean-v.co)*.18
                p=v.co+delta;base=start[v]
                for ax in range(3):p[ax]=np.clip(p[ax],base[ax]-.003,base[ax]+.003)
                change[v]=p
            for v,p in change.items():v.co=p
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    after={'vertices':len(bm.verts),'faces':len(bm.faces),'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),
        'loose_vertices':sum(not v.link_faces for v in bm.verts),'loose_edges':sum(not e.link_faces for e in bm.edges)}
    reports[name]={'before':before,'after':after,'wire_edges_removed':len(wire),'small_panels_removed':removed_panels,
        'touching_corners_split':split,'open_edges_closed':len(open_edges),'new_hole_faces':len(closed_faces),'manual_hair_vertex_positions_changed':False if name=='Medic.Hair' else None}
    if after['boundary_edges'] or after['nonmanifold_edges']:
        (OUT/'surface-cleanup-debug.json').write_text(json.dumps({'name':name,'before':before,'after':after,'split':split,
            'bad_edges':[{'a':list(e.verts[0].co),'b':list(e.verts[1].co),'faces':len(e.link_faces)} for e in bm.edges if not e.is_manifold]},indent=2),encoding='utf-8')
        bm.free();raise RuntimeError(name+' remains open; candidate not committed: '+json.dumps(after))
    commit(ob,bm);bm.free()
    for p in ob.data.polygons:p.use_smooth=False
    ob['surface_cleanup']='Closed surface defects, no loose wires or isolated stroke fragments. Existing manual hair coordinates preserved.'
counts={n:len(bpy.data.objects[n].data.vertices) for n in reports}
reports['total_vertices']=sum(counts.values());reports['part_vertices']=counts;reports['parts_separate']=True
(OUT/'final-surface-cleanup-audit.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-hands-cleaned.blend'))
print('CLEAN_SURFACES',json.dumps(reports))
