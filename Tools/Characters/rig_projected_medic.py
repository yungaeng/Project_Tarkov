"""Rig the current medic without changing its authored A-pose or hair.

Exports only CombatMedic, retaining inventory garment tags and the common
TKRIG01 skeleton. Run inside the final medic source scene.
"""
import bpy, bmesh, hashlib, json, math, shutil, struct, sys
from pathlib import Path
from collections import Counter
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'Assets/ArtSource/Characters/ProjectedFive/MedicRigged'
DEST = ROOT/'Assets/Models/Player/CombatMedic'
sys.path.insert(0, str(Path(__file__).parent))
from export_six_head_runtime import png_palette
from audit_six_head_runtime import load_mesh

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def geometry_sha(o): return hashlib.sha256(repr([tuple(v.co) for v in o.data.vertices]).encode()).hexdigest()
def blend(a,b,x):
    t=max(0.,min(1.,(x-a)/(b-a))); return t*t*(3-2*t)
def normalized(w):
    p=sorted(((n,v) for n,v in w.items() if v>1e-7),key=lambda p:-p[1])[:4]
    total=sum(v for _,v in p)
    assert total>0
    return {n:v/total for n,v in p}
def mix(a,b,t):
    return normalized({n:a.get(n,0)*(1-t)+b.get(n,0)*t for n in a.keys()|b.keys()})
def game(p): return Vector((p.x*100,p.z*100,-p.y*100))
def native(p): return Vector((p.x*.01,-p.z*.01,p.y*.01))

def run():
    if bpy.data.objects.get('CombatMedic.Rig'):
        raise RuntimeError('Open medic-final-for-rigging.blend before exporting; the rigged copy is not an authoring input.')
    OUT.mkdir(parents=True,exist_ok=True)
    backup=OUT/'PreviousRuntime';backup.mkdir(exist_ok=True)
    for p in DEST.iterdir():
        if p.is_file() and not (backup/p.name).exists(): shutil.copy2(p,backup/p.name)
    other={str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'Assets/Models/Player').glob('*/*') if p.is_file() and p.parent!=DEST}
    rig_hash=sha(ROOT/'Assets/Models/Player/humanoid.rig')
    oldj,oldv,oldi=load_mesh(backup/'character.mesh')
    names=[j['name'] for j in oldj]; ids={n:i for i,n in enumerate(names)}
    source=bpy.data.objects['Medic.Body']
    hair=[bpy.data.objects[n] for n in ('Medic.Head','Medic.Hair')]
    originals=[source]+hair
    hashes={o.name:geometry_sha(o) for o in originals}
    reference_hashes={o.name:geometry_sha(o) for o in bpy.data.objects if o.type=='MESH' and (o.name.startswith('Hair.Frame.') or o.name.startswith('BodyDesign.HairFrame.'))}
    col=bpy.data.collections.new('MEDIC_04_Runtime_Rigged');bpy.context.scene.collection.children.link(col)
    A={'RootNode':Vector((0,0,0)),'Hips':Vector((0,.025,.965)),
       'Spine':Vector((0,.02,1.10)),'Spine1':Vector((0,.02,1.23)),
       'Spine2':Vector((0,.025,1.355)),'Neck':Vector((0,.025,1.45)),
       'Head':Vector((0,.015,1.565)),'HeadTop_End':Vector((0,.015,1.735))}
    finger_segments={}
    for side,sign in [('Left',1),('Right',-1)]:
        A.update({side+'Shoulder':Vector((sign*.065,.03,1.422)),
          side+'Arm':Vector((sign*.143,.035,1.392)),side+'ForeArm':Vector((sign*.224,.026,1.183)),
          side+'Hand':Vector((sign*.330,.027,.976)),side+'UpLeg':Vector((sign*.087,.025,.965)),
          side+'Leg':Vector((sign*.085,.015,.585)),side+'Foot':Vector((sign*.100,.035,.135)),
          side+'ToeBase':Vector((sign*.100,-.063,.040)),side+'Toe_End':Vector((sign*.100,-.108,.018))})
        # Match the exact metacarpal roots and digit paths authored by rebuild_medic_hands.py.
        candidates=[v.co for v in source.data.vertices if v.co.x*sign>.28 and .971<v.co.z<.975]
        center=sum(candidates,Vector())/len(candidates)
        U=Vector((sign,0,0));V=Vector((0,0,-1));B=Vector((0,1,0))
        for finger,(digit,length) in enumerate(zip(['Index','Middle','Ring','Pinky'],[.070,.079,.074,.056])):
            u=(finger*2+1)/8
            base=center+U*((u-.5)*.058+.011)+V*(.086+.004*math.sin(math.pi*u)-.007*u*u)
            ps=[]
            for k,t in enumerate([0,.36,.72,1.]):
                q=base+V*(length*t)+U*(-.006*t*t+(finger-1.4)*.0015*t)+B*(-.023*max(0,(t-.35)/.65)**1.6)
                A[side+'Hand'+digit+str(k+1)]=q;ps.append(q)
            finger_segments[side,digit]=ps
        # Thumb root is opposed on the radial edge, separate from the four finger lanes.
        base=center-U*.024+V*.024
        ps=[base+U*u+V*v+B*y for u,v,y in [(0,0,0),(-.013,.025,-.007),(-.014,.051,-.014),(-.006,.084,-.022)]]
        for k,q in enumerate(ps):A[side+'HandThumb'+str(k+1)]=q
        finger_segments[side,'Thumb']=ps
    for i,j in enumerate(oldj):
        n=j['name']
        if n not in A:
            parent=oldj[j['parent']]['name'] if j['parent']>=0 else None
            A[n]=A[parent]+native(j['pos']-oldj[j['parent']]['pos'])*.75 if parent else native(j['pos'])
    # Current hair is attached rigidly to Head; retain existing helper IDs for
    # wardrobe compatibility without redesigning hair or introducing physics.
    for side,sign in [('L',1),('R',-1)]:
        for k,z in [('01',1.66),('02',1.51)]:
            if 'Hair.side.'+side+'.'+k in A:A['Hair.side.'+side+'.'+k]=Vector((sign*.105,.025,z))
    for k,p in enumerate([(0,.10,1.75),(0,.16,1.70),(0,.17,1.55),(0,.15,1.40)],1):
        if 'Hair.tail.%02d'%k in A:A['Hair.tail.%02d'%k]=Vector(p)
    transforms={n:Matrix.Identity(4) for n in names}
    for side,sign in [('Left',1),('Right',-1)]:
        arm,elbow,wrist=[A[side+s] for s in ['Arm','ForeArm','Hand']]
        d=elbow-arm;angle=math.atan2(d.z,abs(d.x))*sign
        upper=Matrix.Translation(arm)@Matrix.Rotation(angle,4,'Y')@Matrix.Translation(-arm)
        e=upper@elbow;d=wrist-elbow;angle=math.atan2(d.z,abs(d.x))*sign
        lower=Matrix.Translation(e)@Matrix.Rotation(angle,4,'Y')@Matrix.Translation(-elbow)
        transforms[side+'Arm']=upper
        for n in names:
            if n.startswith(side+'ForeArm') or n.startswith(side+'Hand'):transforms[n]=lower
    T={n:transforms[n]@p for n,p in A.items()}
    def anatomy(p):
        x=abs(p.x);z=p.z
        if x>.275 and z<1.015:return 'hand' if z<.976 else 'arm'
        # The armpit boundary follows the actual torso width, not a height-only cut.
        threshold=max(.13,.330+(.976-z)*.46-.065)
        if z>1.01 and x>threshold:return 'arm'
        if z<.93:return 'leg'
        return 'core'
    def weights(v):
        p=v.co;z=p.z;side='Left' if p.x>=0 else 'Right'
        kind=anatomy(p)
        if kind=='ear':return {'Head':1.}
        if kind=='core':
            levels=[(.965,'Hips'),(1.10,'Spine'),(1.23,'Spine1'),(1.355,'Spine2'),(1.45,'Neck'),(1.565,'Head')]
            if z<=levels[0][0]:return {'Hips':1.}
            for (za,na),(zb,nb) in zip(levels,levels[1:]):
                if z<=zb:return mix({na:1},{nb:1},blend(za,zb,z))
            return {'Head':1.}
        if kind=='leg':
            if z>.87:return mix({side+'UpLeg':1},{'Hips':1},blend(.87,.97,z))
            if z>.65:return {side+'UpLeg':1}
            if z>.53:return mix({side+'Leg':1},{side+'UpLeg':1},blend(.53,.65,z))
            if z>.20:return {side+'Leg':1}
            if z>.11:return mix({side+'Foot':1},{side+'Leg':1},blend(.11,.20,z))
            return mix({side+'Foot':1},{side+'ToeBase':1},blend(.02,.11,-p.y))
        if kind=='arm':
            if z>1.345:return mix({side+'Arm':1},{side+'Shoulder':.5,'Spine2':.5},blend(1.345,1.43,z))
            if z>1.235:return {side+'Arm':1}
            if z>1.13:return mix({side+'ForeArm':1},{side+'Arm':1},blend(1.13,1.235,z))
            return mix({side+'Hand':1},{side+'ForeArm':1},blend(.96,1.025,z)) if z<1.025 else {side+'ForeArm':1}
        if z>.895 and abs(p.x)>.315:return {side+'Hand':1}
        best=None
        for digit,ps in [(d,ps) for (s,d),ps in finger_segments.items() if s==side]:
            for k,(a,b) in enumerate(zip(ps,ps[1:])):
                d=b-a;t=max(0,min(1,(p-a).dot(d)/max(d.length_squared,1e-10)));dist=(p-a-d*t).length
                if best is None or dist<best[0]:best=(dist,digit,k,t)
        dist,digit,k,t=best;n=side+'Hand'+digit
        w=mix({n+str(k+1):1},{n+str(k+2):1},blend(.35,.9,t))
        root=finger_segments[side,digit][0]
        return mix(w,{side+'Hand':1},blend(root.z-.012,root.z+.02,z))
    bw=[weights(v) for v in source.data.vertices]
    def hair_weights(p):
        if p.z>1.67:return {'Head':1.}
        sides=mix({'Hair.side.L.01':1},{'Hair.side.R.01':1},blend(-.025,.025,-p.x))
        tips=mix({'Hair.side.L.02':1},{'Hair.side.R.02':1},blend(-.025,.025,-p.x))
        return mix({'Head':1.},mix(sides,tips,1-blend(1.51,1.64,p.z)),1-blend(1.59,1.69,p.z))
    adj=[set() for _ in bw]
    for e in source.data.edges:
        a,b=e.vertices;adj[a].add(b);adj[b].add(a)
    for _ in range(4):
        nw=[]
        for i,ns in enumerate(adj):
            if not ns:nw.append(bw[i]);continue
            avg={}
            for j in ns:
                for n,w in bw[j].items():avg[n]=avg.get(n,0)+w/len(ns)
            nw.append(mix(bw[i],avg,.30))
        bw=nw
    bodyT=[sum((transforms[n]@v.co*w for n,w in bw[v.index].items()),Vector()) for v in source.data.vertices]
    source.data.calc_loop_triangles();triangles=[tuple(t.vertices) for t in source.data.loop_triangles]
    bvh=BVHTree.FromPolygons(bodyT,triangles,all_triangles=True)
    def surface_weights(p,tri):
        a,b,c=[bodyT[i] for i in tri]
        q=barycentric_transform(p,a,b,c,Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)))
        q=[max(0,min(1,x)) for x in q];total=sum(q) or 1;w={}
        for i,t in zip(tri,q):
            for n,val in bw[i].items():w[n]=w.get(n,0)+val*t/total
        return normalized(w)
    # Read the common bind axes exactly as the engine does, without rewriting it.
    nodes=[];globals=[]
    for line in (ROOT/'Assets/Models/Player/humanoid.rig').read_text().splitlines()[1:]:
        f=line.split();m=Matrix([[float(x) for x in f[2+i:6+i]] for i in range(0,16,4)]);parent=int(f[1])
        nodes.append(dict(name=f[0],parent=parent,local=m));globals.append((globals[parent] if parent>=0 else Matrix.Identity(4))@m)
    bind=[];rotations={}
    for i,n in enumerate(names):
        parent=oldj[i]['parent'];R=globals[i].to_3x3().normalized() if i<len(globals) else (bind[parent].to_3x3().normalized() if parent>=0 else Matrix.Identity(3))
        m=R.to_4x4();m.translation=game(T[n]);bind.append(m);rotations[n]=R
    records=[];indices=[];colors=[];material_slots={};objects=[]
    def add_record(p,normal,uv,w,tag):
        w=normalized(w);pairs=list(w.items());js=[ids[n] for n,_ in pairs]+[0]*(4-len(pairs));ws=[x for _,x in pairs]+[0.]*(4-len(pairs))
        indices.append(len(records));records.append([*game(p),*Vector((normal.x,normal.z,-normal.y)),*uv,*js,*ws,tag])
    def make_native(name,coords,faces,ws,tag,materials=None):
        me=bpy.data.meshes.new(name);me.from_pydata(coords,[],faces);me.update();o=bpy.data.objects.new(name,me);col.objects.link(o);o['garment']=tag
        for m in materials or []:me.materials.append(m)
        for n in names:o.vertex_groups.new(name=n)
        for i,w in enumerate(ws):
            for n,value in w.items():o.vertex_groups[n].add([i],value,'REPLACE')
        return o
    body_native=make_native('CombatMedic.Body',bodyT,[tuple(p.vertices) for p in source.data.polygons],bw,0,list(source.data.materials))
    native_objects=[body_native]
    for src in originals:
        coords=bodyT if src==source else [src.matrix_world@v.co for v in src.data.vertices]
        ws=bw if src==source else [hair_weights(p) if src.name=='Medic.Hair' else {'Head':1.} for p in coords]
        if src!=source:native_objects.append(make_native('CombatMedic.'+src.name.removeprefix('Medic.'),coords,[tuple(p.vertices) for p in src.data.polygons],ws,0,list(src.data.materials)))
        me=src.data.copy();bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free();me.calc_loop_triangles();start=len(records)
        for tri in me.loop_triangles:
            mat=me.materials[tri.material_index];key=mat.name
            if key not in material_slots:
                node=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if mat.use_nodes else None
                material_slots[key]=len(colors);colors.append(list(node.inputs['Base Color'].default_value if node else mat.diffuse_color))
            a,b,c=[coords[i] for i in tri.vertices];normal=(b-a).cross(c-a)
            if normal.length<1e-10:continue
            normal.normalize()
            for i in tri.vertices:add_record(coords[i],normal,(material_slots[key],.5),ws[i],0)
        objects.append(dict(source=src.name,triangles=(len(records)-start)//3));bpy.data.meshes.remove(me)
    slots=len(colors)
    for v in records:v[6]=(v[6]+.5)/slots
    # Refit the existing inventory shells onto the actual new body. Preserve tag,
    # UV and equipment palette. New surface weights follow the same skin triangle.
    preferred={'Hips':'Spine','Spine':'Spine1','Spine1':'Spine2','Spine2':'Neck','Neck':'Head','Head':'HeadTop_End'}
    for side in ['Left','Right']:
        for a,b in [('Arm','ForeArm'),('ForeArm','Hand'),('UpLeg','Leg'),('Leg','Foot'),('Foot','ToeBase')]:preferred[side+a]=side+b
    donor_mats={}
    for i,n in enumerate(names):
        dest=preferred.get(n);R=Matrix.Identity(3);scale=1.
        if dest:
            a=oldj[ids[dest]]['pos']-oldj[i]['pos'];b=game(T[dest])-game(T[n])
            if a.length>.001 and b.length>.001:R=a.rotation_difference(b).to_matrix();scale=b.length/a.length
        elif n.startswith('Hair.') or n=='HeadTop_End':scale=.85
        m=(R*scale).to_4x4();m.translation=game(T[n])-m.to_3x3()@oldj[i]['pos'];donor_mats[n]=m
    garment_data={}
    for k in range(0,len(oldi),3):
        tri=[oldv[oldi[k+j]] for j in range(3)];tag=tri[0][16]
        if tag==0:continue
        out=[]
        for v in tri:
            p=Vector(v[:3]);p=native(sum((donor_mats[names[j]]@p*w for j,w in zip(v[8:12],v[12:16]) if w),Vector()))
            hit,normal,face,dist=bvh.find_nearest(p)
            w=surface_weights(hit,triangles[face]);offset={1:.006,2:.007,3:.003,4:.003,6:.018,7:.014,8:.011,10:.006}[tag]
            # A helmet follows the cranial shell, never a face/nose hit.
            if tag==7 and hit.z<1.64:
                p.z=max(p.z,1.64);hit,normal,face,dist=bvh.find_nearest(p);w={'Head':1.}
            p=hit+normal*offset
            if p.z<.001:p.z=.001
            out.append((p,v[6:8],w))
        a,b,c=[p for p,_,_ in out];normal=(b-a).cross(c-a)
        if normal.length<1e-10:continue
        normal.normalize();data=garment_data.setdefault(tag,dict(coords=[],faces=[],weights=[],uv=[]))
        start=len(data['coords'])
        for p,uv,w in out:
            add_record(p,normal,uv,w,tag);data['coords'].append(p);data['weights'].append(w);data['uv'].append(uv)
        data['faces'].append((start,start+1,start+2))
    equip=bpy.data.materials.new('CombatMedic.EquipmentPalette');equip.use_nodes=True
    tex=equip.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(DEST/'equipment.png'),check_existing=True);tex.image.pack()
    bs=next(n for n in equip.node_tree.nodes if n.type=='BSDF_PRINCIPLED');equip.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    for tag,d in garment_data.items():
        o=make_native('CombatMedic.Garment.%d'%tag,d['coords'],d['faces'],d['weights'],tag,[equip]);uv=o.data.uv_layers.new()
        for loop in o.data.loops:uv.data[loop.index].uv=d['uv'][loop.vertex_index]
        o.hide_render=tag not in {1,2,8};o.hide_set(tag not in {1,2,8});native_objects.append(o)
    # A real editable armature uses the same world bind axes as the runtime.
    arm=bpy.data.armatures.new('CombatMedic.Humanoid');rig=bpy.data.objects.new('CombatMedic.Rig',arm);col.objects.link(rig)
    bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig;bpy.ops.object.mode_set(mode='EDIT')
    C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
    for i,n in enumerate(names):
        eb=arm.edit_bones.new(n);m=(C@rotations[n]).to_4x4();m.translation=T[n]
        eb.head=T[n];eb.tail=T[n]+m.to_3x3().col[1]*.035;eb.matrix=m;eb.length=.035
        parent=oldj[i]['parent']
        if parent>=0:eb.parent=arm.edit_bones[names[parent]]
    bpy.ops.object.mode_set(mode='OBJECT');rig.show_in_front=True
    for o in native_objects:
        o.parent=rig;mod=o.modifiers.new('Humanoid skin','ARMATURE');mod.object=rig
    for o in originals:o.hide_set(True);o.hide_render=True
    for o in bpy.data.objects:
        if o.name.startswith(('Hair.Frame.','BodyDesign.HairFrame.')):o.hide_set(True)
    payload=bytearray(b'TKCHAR08'+struct.pack('<III',len(names),len(records),len(indices)))
    for i,n in enumerate(names):
        raw=n.encode('ascii');payload+=struct.pack('<I',len(raw))+raw+struct.pack('<3fi',*game(T[n]),oldj[i]['parent'])
    for v in records:payload+=struct.pack('<8f4I4fI',*v)
    payload+=struct.pack('<'+'I'*len(indices),*indices)
    # Validate a staged file before installing it at the stable runtime path.
    staged=OUT/'character.mesh';staged.write_bytes(payload);load_mesh(staged)
    png_palette(OUT/'character.png',colors)
    shutil.copy2(staged,DEST/'character.mesh');shutil.copy2(OUT/'character.png',DEST/'character.png')
    for path,h in other.items():assert sha(ROOT/path)==h,path
    assert sha(ROOT/'Assets/Models/Player/humanoid.rig')==rig_hash
    assert all(geometry_sha(bpy.data.objects[n])==h for n,h in hashes.items())
    assert all(geometry_sha(bpy.data.objects[n])==h for n,h in reference_hashes.items())
    report=dict(source='04_Medic_Hair/medic-final-for-rigging.blend',runtime='Assets/Models/Player/CombatMedic',
        joints=len(names),triangles=len(indices)//3,garment_triangles={str(k):v//3 for k,v in Counter(v[16] for v in records).items()},
        source_geometry_unchanged=True,reference_geometry_unchanged=True,common_rig_unchanged=True,other_characters_unchanged=True,
        hair='User-edited geometry preserved; Head and four side-chain bones; independent head/body/hair parts',body_weights='Anatomical regions, blended joints, individual finger chains; four normalized influences',
        rest='Authored A-pose preserved; rigged game copy baked to T-pose',objects=objects,
        sha256=sha(DEST/'character.mesh'),original_sha256=sha(backup/'character.mesh'),
        game_build_run=False,pending='Offline pose inspection; in-game movement, garment switching and grip acceptance')
    (OUT/'runtime-manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    from fit_projected_medic_outfit import run as fit_outfit
    fit_outfit()
    bpy.context.scene['trainer_runtime_manifest']=str(OUT/'runtime-manifest.json')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-rigged.blend'))
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':run()
