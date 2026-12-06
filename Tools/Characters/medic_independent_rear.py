"""Retain both independently drawn front/rear cell graphs and reconcile their seams."""
import bpy,bmesh,json,math,ast
import numpy as np
from pathlib import Path
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Bald')
data=json.loads((OUT/'medic-source-cells.json').read_text(encoding='utf-8'))
S=bpy.context.scene;masks=np.load(str(OUT/'source_masks.npz'))
tree=ast.parse((OUT.parents[4]/'Tools/Characters/review_medic_lowpoly.py').read_text(encoding='utf-8'))
for node in tree.body:
    if isinstance(node,ast.FunctionDef) and node.name in ('span','depth','save_image'):
        exec(compile(ast.Module(body=[node],type_ignores=[]),'review helpers','exec'))
im=next(i for i in bpy.data.images if i.packed_file and i.size[:]==(1536,1024))
source=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1]
def prepared(name):
    pp=data[name]['points'];ff=data[name]['faces']
    # A centroid-in-mask test alone can bridge an arm/thigh gap. Reject any
    # inferred face edge that crosses the original silhouette background.
    mask=masks[name];x0=50 if name=='Front' else 740
    padded=np.pad(mask,3)
    safe=np.logical_or.reduce([padded[y:y+mask.shape[0],x:x+mask.shape[1]] for y in range(7) for x in range(7)])
    valid=[]
    for f in ff:
        good=True
        for a,b in zip(f,f[1:]+f[:1]):
            p=np.array(pp[a]);q=np.array(pp[b]);distance=float(np.linalg.norm(q-p))
            if distance<12:continue
            t=np.linspace(0,1,max(4,int(distance/2)))
            xy=np.rint(p[None,:]*(1-t[:,None])+q[None,:]*t[:,None]).astype(int)
            xx=np.clip(xy[:,0]-x0,0,safe.shape[1]-1);yy=np.clip(xy[:,1]-20,0,safe.shape[0]-1)
            if np.mean(~safe[yy,xx])>.12:good=False;break
        if good:valid.append(f)
    ff=valid
    inc={i:[] for i in range(len(pp))}
    for fi,f in enumerate(ff):
        for i in f:inc[i].append(fi)
    for i,fids in inc.items():
        pending=set(fids);fans=[]
        while pending:
            fan={pending.pop()};todo=list(fan)
            while todo:
                fi=todo.pop();a=set(ff[fi])-{i}
                for fj in list(pending):
                    if a & (set(ff[fj])-{i}):pending.remove(fj);fan.add(fj);todo.append(fj)
            fans.append(fan)
        for fan in fans[1:]:
            j=len(pp);pp.append(pp[i][:])
            for fi in fan:ff[fi]=[j if v==i else v for v in ff[fi]]
    used=sorted({i for f in ff for i in f});remap={i:j for j,i in enumerate(used)}
    pp=[pp[i] for i in used];ff=[[remap[i] for i in f] for f in ff]
    ec={}
    for f in ff:
        for a,b in zip(f,f[1:]+f[:1]):
            key=tuple(sorted((a,b)));ec[key]=ec.get(key,0)+1
    edges={e for e,c in ec.items() if c==1};adj={}
    for a,b in edges:adj.setdefault(a,[]).append(b);adj.setdefault(b,[]).append(a)
    loops=[]
    while edges:
        a,b=next(iter(edges));loop=[a];prev=a;cur=b;edges.remove(tuple(sorted((a,b))))
        while cur!=a:
            loop.append(cur);candidates=[j for j in adj[cur] if tuple(sorted((cur,j))) in edges]
            if not candidates:break
            nxt=candidates[0];edges.remove(tuple(sorted((cur,nxt))));prev,cur=cur,nxt
        loops.append(loop)
    vs=[]
    for px,py in pp:
        x=(px-279)/550 if name=='Front' else (976-px)/550
        # Profile width is taken from the same original view whose cells are retained.
        row=masks[name][int(np.clip(round(py)-20,0,975))]
        if not row.any():
            yi=int(np.clip(round(py)-20,0,975));valid=np.flatnonzero(masks[name].any(axis=1))
            row=masks[name][valid[np.argmin(abs(valid-yi))]]
        xs=np.flatnonzero(row)+({'Front':50,'Back':740}[name])
        gs=[g for g in np.split(xs,np.flatnonzero(np.diff(xs)>3)+1) if len(g)>0]
        g=min(gs,key=lambda g:max(g[0]-px,px-g[-1],0))
        cx=(g[0]+g[-1])/2;rx=max(2,(g[-1]-g[0])/2)
        a,b=depth(py);cy=(a+b)/2;ry=(b-a)/2
        origin=279 if name=='Front' else 976
        if 210<py<558 and abs(cx-origin)>82:cy=14;ry=min(ry,rx*.95)
        u=float(np.clip((px-cx)/rx,-1,1));d=max(.35,ry*math.sqrt(max(0,1-u*u)))
        y=cy-d if name=='Front' else cy+d
        if name=='Front' and 235<py<325 and abs(cx-origin)<40:
            y+=(1-math.exp(-((abs(px-origin)-34)/22)**2))*14*math.sin(math.pi*(py-235)/90)**1.3*(1-u*u)**1.5
        if name=='Back' and 405<py<500 and abs(cx-origin)<40:
            y-=8*math.sin(math.pi*(py-405)/95)*math.exp(-((px-origin)/16)**2)
        vs.append([x,y/550,(987-py)/550])
    return vs,ff,loops
fv,ff,fl=prepared('Front');rv,rf,rl=prepared('Back');offset=len(fv)
vertices=fv+rv;faces=ff+[[i+offset for i in reversed(f)] for f in rf]
def area(loop):
    return sum(vertices[a][0]*vertices[b][2]-vertices[b][0]*vertices[a][2] for a,b in zip(loop,loop[1:]+loop[:1]))
fl.sort(key=len,reverse=True);rl=[[i+offset for i in l] for l in rl];rl.sort(key=len,reverse=True)
used=set()
for li,left in enumerate(fl):
    center=np.mean([vertices[i] for i in left],axis=0)
    choices=[j for j in range(len(rl)) if j not in used]
    if not choices:faces.append(left);continue
    j=min(choices,key=lambda j:np.linalg.norm(center-np.mean([vertices[i] for i in rl[j]],axis=0)))
    other=np.mean([vertices[i] for i in rl[j]],axis=0)
    if li>0 and np.linalg.norm((center-other)[[0,2]])>.035:
        faces.append(left);continue
    right=rl[j][:];used.add(j)
    if area(left)*area(right)<0:right.reverse()
    # Align a stable top landmark then march along each source boundary.
    k=max(range(len(left)),key=lambda k:vertices[left[k]][2]);left=left[k:]+left[:k]
    k=min(range(len(right)),key=lambda k:np.linalg.norm(np.array(vertices[left[0]])[[0,2]]-np.array(vertices[right[k]])[[0,2]]));right=right[k:]+right[:k]
    # Global monotone correspondence avoids a greedy seam jumping from wrist to hip.
    m,n=len(left),len(right)
    a=np.array([vertices[i] for i in left+[left[0]]])[:,[0,2]]
    b=np.array([vertices[i] for i in right+[right[0]]])[:,[0,2]]
    cost=np.full((m+1,n+1),np.inf);prev=np.zeros((m+1,n+1),np.int8);cost[0,0]=0
    for ii in range(m+1):
        for jj in range(n+1):
            if ii==jj==0:continue
            d=float(np.sum((a[ii]-b[jj])**2))
            opts=[cost[ii-1,jj-1] if ii and jj else np.inf,
                  cost[ii-1,jj]+.000001 if ii else np.inf,
                  cost[ii,jj-1]+.000001 if jj else np.inf]
            k=int(np.argmin(opts));cost[ii,jj]=opts[k]+d;prev[ii,jj]=k
    ii,jj=m,n
    while ii or jj:
        k=prev[ii,jj];pi=ii-int(k in (0,1));pj=jj-int(k in (0,2))
        va,vb=left[pi%m],right[pj%n]
        if k==0:faces.append([va,vb,right[jj%n],left[ii%m]])
        elif k==1:faces.append([va,vb,left[ii%m]])
        else:faces.append([va,vb,right[jj%n]])
        ii,jj=pi,pj
for j,l in enumerate(rl):
    if j not in used:faces.append(list(reversed(l)))
me=bpy.data.meshes.new('Medic.IndependentFrontRear.SourceCells');me.from_pydata(vertices,[],faces);me.update()
me.materials.append(bpy.data.materials['Medic neutral clay'])
old=bpy.data.objects['Medic_Bald.SourceCellLowPoly'];old.hide_render=True;old.hide_set(True)
ob=bpy.data.objects.new('Medic_Bald.FourViewLowPoly',me);bpy.data.collections['04_MEDIC_Central_Connected_Mesh'].objects.link(ob)
bm=bmesh.new();bm.from_mesh(me)
bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
for p in me.polygons:p.use_smooth=False
ob.show_wire=True;ob.show_all_edges=True
ob['source_front_cells']='Original Front graph, no rescale or artistic redraw.'
ob['source_rear_cells']='Independent original Back graph, no mirrored front topology.'
ob['remaining']='Lateral edge topology differs from the independent side drawings. Their original planes remain immutable.'
for o in S.objects:
    o.select_set(False)
    if o.type=='MESH':o.hide_render=o!=ob
ob.select_set(True);bpy.context.view_layer.objects.active=ob
print('INDEPENDENT',len(vertices),len(faces),'loops',list(map(len,fl)),list(map(len,rl)))
# Re-render the actual new mesh with unwarped source overlays.
tiles=[];metrics={}
S.render.resolution_x=512;S.render.resolution_y=1024
for name,cx in [('Front',279),('Left',600),('Back',976),('Right',1305)]:
    S.camera=bpy.data.objects['Medic.Review.'+name];path=OUT/('medic-'+name.lower()+'.png');S.render.filepath=str(path)
    bpy.ops.render.render(write_still=True);img=bpy.data.images.load(str(path),check_existing=False)
    ren=np.array(img.pixels[:],dtype=np.float32).reshape(1024,512,4)[::-1]
    yy,xx=np.indices((1024,512));sy=np.clip(np.rint(yy-18.35).astype(int),0,1023);sx=np.clip(np.rint(xx-256+cx).astype(int),0,1535)
    ref=source[sy,sx].copy();alpha=ren[:,:,3:4]
    overlay=ref.copy();overlay[:,:,:3]=ref[:,:,:3]*(1-alpha*.66)+ren[:,:,:3]*alpha*.66;overlay[:,:,3]=1
    save_image('overlay-'+name.lower()+'.png',overlay);tiles.append(overlay)
    x0={'Front':50,'Left':515,'Back':740,'Right':1220}[name];m=masks[name];rx=sx-x0;ry=sy-20
    valid=(rx>=0)&(rx<m.shape[1])&(ry>=0)&(ry<m.shape[0]);target=np.zeros((1024,512),bool);target[valid]=m[ry[valid],rx[valid]];actual=ren[:,:,3]>.5
    metrics[name]={'silhouette_iou':round(float((target&actual).sum()/max(1,(target|actual).sum())),4)}
save_image('medic-fourview-overlays.png',np.concatenate(tiles,axis=1))
S.camera=bpy.data.objects['Medic.Review.Perspective'];S.render.resolution_x=850;S.render.resolution_y=1000
S.render.filepath=str(OUT/'medic-lowpoly-perspective.png');bpy.ops.render.render(write_still=True)
bm=bmesh.new();bm.from_mesh(me);metrics['mesh']={'vertices':len(bm.verts),'faces':len(bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)};bm.free()
(OUT/'fourview-review.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-bald-source-cell-lowpoly.blend'))
print('FOUR_VIEW_REVIEW',json.dumps(metrics))
