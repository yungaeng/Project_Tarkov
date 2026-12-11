"""Tailor a sleeveless sports bra and continuous thong to the actual medic body.

Only garment tags 3/4 and their skin-coverage policy change. All body, head,
hair, joints and other garment records remain byte-identical.
"""
import bpy, bmesh, hashlib, json, shutil, struct, sys, traceback
from collections import Counter
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/MedicRigged'
AUDIT=ROOT/'.build/medic-underwear-20261207'
DEST=ROOT/'Assets/Models/Player/CombatMedic'
sys.path.insert(0,str(Path(__file__).parent))
from audit_six_head_runtime import load_mesh

def norm(w):
    pairs=sorted(((i,v) for i,v in w.items() if v>1e-8),key=lambda t:-t[1])[:4]
    total=sum(v for _,v in pairs);return {i:v/total for i,v in pairs}

def lerp(a,b,t):
    return (a[0].lerp(b[0],t),a[1].lerp(b[1],t).normalized(),norm({i:a[2].get(i,0)*(1-t)+b[2].get(i,0)*t for i in a[2].keys()|b[2].keys()}))

def clip(poly,distance):
    result=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        da,db=distance(a[0]),distance(b[0])
        if da>=-1e-8:result.append(a)
        if (da>=0)!=(db>=0):result.append(lerp(a,b,da/(da-db)))
    return result

def stable_hash(records):return hashlib.sha256(b''.join(struct.pack('<8f4I4fI',*v) for v in records)).hexdigest()

def run(role='CombatMedic',audit_folder=None):
    if role not in ('CombatMedic','FitnessTrainer'):raise ValueError(role)
    OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive'/('MedicRigged' if role=='CombatMedic' else 'TrainerRigged')
    AUDIT=ROOT/'.build'/(audit_folder or ('medic-underwear-20261207' if role=='CombatMedic' else 'trainer-underwear-20261211'))
    DEST=ROOT/'Assets/Models/Player'/role
    native_name='medic-underwear-fixed.blend' if role=='CombatMedic' else 'trainer-underwear-fixed.blend'
    AUDIT.mkdir(parents=True,exist_ok=True);backup=AUDIT/'before-package';backup.mkdir(exist_ok=True)
    for p in DEST.iterdir():
        if p.is_file() and not (backup/p.name).exists():shutil.copy2(p,backup/p.name)
    joints,vs,ix=load_mesh(DEST/'character.mesh');names=[j['name'] for j in joints]
    preserved=[vs[i] for k in range(0,len(ix),3) if vs[ix[k]][16] not in (3,4) for i in ix[k:k+3]]
    before_hash=stable_hash(preserved)
    body=bpy.data.objects[role+'.Body'];rig=bpy.data.objects[role+'.Rig']
    me=body.data;me.update();me.calc_loop_triangles()
    body_hash=hashlib.sha256(repr([tuple(v.co) for v in me.vertices]).encode()).hexdigest()
    coords=[Vector((v.co.x*100,v.co.z*100,-v.co.y*100)) for v in me.vertices]
    normals=[Vector((v.normal.x,v.normal.z,-v.normal.y)).normalized() for v in me.vertices]
    weights=[norm({names.index(body.vertex_groups[g.group].name):g.weight for g in v.groups if g.weight>0}) for v in me.vertices]
    # The exported A->T bake can use a different diagonal from Blender's
    # later triangulation of nonplanar quads. Fit the exact installed triangles,
    # otherwise fabric can pass through skin despite sharing the source quad.
    manifest=json.loads((OUT/'runtime-manifest.json').read_text(encoding='utf-8'))
    body_source='Medic.Body' if role=='CombatMedic' else 'Trainer_Bald.ConnectedMesh'
    body_triangles=next(o['triangles'] for o in manifest['objects'] if o['source']==body_source)
    body_records=[vs[i] for i in ix if vs[i][16]==0][:body_triangles*3]
    averaged={}
    def key(p):return tuple(round(x,5) for x in p)
    for k in range(0,len(body_records),3):
        tri=body_records[k:k+3];a,b,c=[Vector(v[:3]) for v in tri];n=(b-a).cross(c-a)
        for v in tri:
            q=key(v[:3]);averaged[q]=averaged.get(q,Vector())+n
    surface=[]
    for k in range(0,len(body_records),3):
        surface.append([(Vector(v[:3]),averaged[key(v[:3])].normalized(),norm({j:w for j,w in zip(v[8:12],v[12:16]) if w>0})) for v in body_records[k:k+3]])
    # Cut panels from skin triangles in bind space. Front/back and separate
    # panel/strap domains are disjoint, so no duplicate fabric layers are added.
    bra=[
        [lambda p:p.y-123.,lambda p:129.5-p.y],
        [lambda p:p.z+2.,lambda p:p.y-129.5,lambda p:135.+.32*abs(p.x)-p.y,lambda p:139.7-p.y,lambda p:147.8-.9*abs(p.x)-p.y,lambda p:12.6-abs(p.x)],
        [lambda p:-2.-p.z,lambda p:p.y-129.5,lambda p:137.-p.y,lambda p:8.-.75*(p.y-129.5)-abs(p.x)],
        [lambda p:p.z+2.,lambda p:p.y-135.-.32*abs(p.x),lambda p:abs(p.x)-6.7,lambda p:9.5-abs(p.x)],
        [lambda p:-2.-p.z,lambda p:p.y-137.,lambda p:abs(p.x)-(1.+.72*(p.y-137.)),lambda p:3.8+.72*(p.y-137.)-abs(p.x)],
    ]
    thong=[
        [lambda p:p.y-104.95-.14*abs(p.x),lambda p:106.05+.14*abs(p.x)-p.y],
        [lambda p:104.95+.14*abs(p.x)-p.y,lambda p:p.z+2.5,lambda p:.9+.37*(p.y-90.5)-abs(p.x)],
        [lambda p:104.95+.14*abs(p.x)-p.y,lambda p:-2.5-p.z,lambda p:.65-abs(p.x)],
    ]
    def design_coordinate(p,tag):
        if role=='CombatMedic':return p
        # Retain the medic's panel/strap design, fitted to the trainer's own
        # wider ribcage and pelvis. No body or medic geometry is rescaled.
        if tag==4:return Vector((p.x/1.20,90.5+(p.y-90.5)*(15.5/17.5),p.z))
        anchors=[(125.,123.),(136.,135.5),(150.,145.)]
        a,b=anchors[:2] if p.y<136. else anchors[1:]
        y=a[1]+(p.y-a[0])*(b[1]-a[1])/(b[0]-a[0])
        return Vector((p.x/1.10,y,p.z))
    generated={};counts={}
    for tag,domains in [(3,bra),(4,thong)]:
        verts=[];vnorm=[];ws=[];faces=[];lookup={}
        def vertex(p,n,w):
            p=p+n*.45;key=tuple(round(x,5) for x in p)
            if key not in lookup:lookup[key]=len(verts);verts.append(p);vnorm.append(n);ws.append(w)
            return lookup[key]
        for triangle in surface:
            for domain in domains:
                poly=triangle
                # Split at the centreline so abs(x) cuts stay linear within a polygon.
                for sign in (-1,1):
                    part=clip(poly,lambda p:sign*p.x)
                    planes=[lambda p:14.-abs(p.x),lambda p:p.y-(123. if tag==3 else 90.5),lambda p:(146.5 if tag==3 else 109.)-p.y]+domain
                    for plane in planes:
                        if part:part=clip(part,lambda p,plane=plane:plane(design_coordinate(p,tag)))
                    for k in range(1,len(part)-1):
                        a,b,c=[part[i] for i in (0,k,k+1)]
                        if (b[0]-a[0]).cross(c[0]-a[0]).length<1e-6:continue
                        f=tuple(vertex(*v) for v in (a,b,c))
                        if len(set(f))==3:faces.append(f)
        faces=list(dict.fromkeys(faces));outer_count=len(verts)
        edges=Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]))
        boundary=[(a,b) for f in faces for a,b in zip(f,f[1:]+f[:1]) if edges[tuple(sorted((a,b)))]==1]
        verts.extend([p-n*.20 for p,n in zip(verts[:],vnorm)])
        ws.extend([w.copy() for w in ws[:]])
        faces+= [tuple(i+outer_count for i in reversed(f)) for f in faces[:]]
        for a,b in boundary:faces.extend([(b,a,a+outer_count),(b,a+outer_count,b+outer_count)])
        name=role+'.Garment.'+str(tag);old=bpy.data.objects.get(name)
        if old:bpy.data.objects.remove(old,do_unlink=True)
        mesh=bpy.data.meshes.new(name);mesh.from_pydata([(p.x*.01,-p.z*.01,p.y*.01) for p in verts],[],faces);mesh.update()
        bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));closed=sum(e.is_boundary for e in bm.edges);bm.to_mesh(mesh);bm.free()
        obj=bpy.data.objects.new(name,mesh);rig.users_collection[0].objects.link(obj);obj.parent=rig;obj['garment']=tag
        mesh.materials.append(bpy.data.materials[role+'.EquipmentPalette']);uv=mesh.uv_layers.new();u=((2 if tag==3 else 3)+.5)/8
        for l in mesh.loops:uv.data[l.index].uv=(u,.5)
        for n in names:obj.vertex_groups.new(name=n)
        for i,w in enumerate(ws):
            for j,value in w.items():obj.vertex_groups[j].add([i],value,'REPLACE')
        mod=obj.modifiers.new('Humanoid skin','ARMATURE');mod.object=rig
        obj.hide_render=False;obj.hide_set(False)
        mesh.calc_loop_triangles();records=[]
        for tri in mesh.loop_triangles:
            a,b,c=[verts[i] for i in tri.vertices];normal=(b-a).cross(c-a)
            if normal.length<1e-7:continue
            normal.normalize()
            for i in tri.vertices:
                pairs=list(ws[i].items());js=[j for j,_ in pairs]+[0]*(4-len(pairs));values=[w for _,w in pairs]+[0.]*(4-len(pairs))
                records.append([*verts[i],*normal,u,.5,*js,*values,tag])
        generated[tag]=records;counts[tag]={'triangles':len(records)//3,'boundary_edges':closed}
    records=preserved+generated[3]+generated[4]
    raw=bytearray(b'TKCHAR08'+struct.pack('<III',len(joints),len(records),len(records)))
    for j in joints:
        n=j['name'].encode();raw+=struct.pack('<I',len(n))+n+struct.pack('<3fi',*j['pos'],j['parent'])
    for v in records:raw+=struct.pack('<8f4I4fI',*v)
    raw+=struct.pack('<'+'I'*len(records),*range(len(records)))
    staged=AUDIT/'character.mesh';staged.write_bytes(raw);load_mesh(staged)
    assert stable_hash([v for v in records if v[16] not in (3,4)])==before_hash
    assert hashlib.sha256(repr([tuple(v.co) for v in me.vertices]).encode()).hexdigest()==body_hash
    (DEST/'character.mesh').write_bytes(raw);(OUT/'character.mesh').write_bytes(raw)
    fields=(DEST/'surface.coverage').read_text().split();fields[0]='TKSHELL2'
    (DEST/'surface.coverage').write_text(' '.join(fields[:9]+['0'])+'\n',encoding='ascii')
    for o in rig.children:
        if 'Garment.' in o.name:o.hide_render=o.get('garment') not in (3,4);o.hide_set(o.hide_render)
    report={'tags':counts,'all_non_underwear_records_preserved':True,'non_underwear_sha256':before_hash,'body_geometry_unchanged':True,'skin_coverage':'Intact shoulders, arms and torso beneath open bra areas; no rectangular bra skin deletion','design':'Sleeveless scoop-front sports bra, shoulder straps and racerback; continuous waist band, tapered front and narrow rear thong strip','sha256':hashlib.sha256(raw).hexdigest()}
    report['role']=role
    if role=='FitnessTrainer':
        report['reference']='CombatMedic underwear panels; fitted on exact trainer runtime skin triangles, ribcage width x1.10, pelvis width x1.20, body landmark height mapping'
        report['date']='2026-12-11'
        report['game_build_run']=False
    (AUDIT/'geometry-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    mpath=OUT/'runtime-manifest.json';m=json.loads(mpath.read_text(encoding='utf-8'));m['sha256']=report['sha256'];m['triangles']=len(records)//3
    for tag in (3,4):m['garment_triangles'][str(tag)]=counts[tag]['triangles']
    m['underwear_repair']=report;m['current_native']=native_name;mpath.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/native_name))
    print(json.dumps(report))

if __name__=='__main__':
    AUDIT.mkdir(parents=True,exist_ok=True)
    try:run();(AUDIT/'geometry-status.txt').write_text('done',encoding='utf-8')
    except Exception:(AUDIT/'geometry-status.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
