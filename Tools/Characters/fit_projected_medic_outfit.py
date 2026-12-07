"""Fit existing wardrobe categories to the new trainer's actual skin topology."""
import bpy, bmesh, json, struct, sys, hashlib
from pathlib import Path
from collections import Counter
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/MedicRigged'
DEST=ROOT/'Assets/Models/Player/CombatMedic'
sys.path.insert(0,str(Path(__file__).parent))
from audit_six_head_runtime import load_mesh

def run():
    joints,vs,ix=load_mesh(DEST/'character.mesh');names=[j['name'] for j in joints]
    rig=bpy.data.objects['CombatMedic.Rig'];body=bpy.data.objects['CombatMedic.Body'];src=bpy.data.objects['Medic.Body']
    bm=bmesh.new();bm.from_mesh(body.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(body.data);bm.free();body.data.update();body.data.calc_loop_triangles()
    weights=[{g.group:g.weight for g in v.groups if g.weight>0} for v in body.data.vertices]
    def anatomy(p):
        x=abs(p.x);z=p.z
        if x>.275 and z<1.015:return 'hand' if z<.976 else 'arm'
        if z>1.01 and x>max(.13,.330+(.976-z)*.46-.065):return 'arm'
        return 'leg' if z<.93 else 'core'
    kinds=[anatomy(v.co) for v in src.data.vertices]
    def normalized(w):
        pairs=sorted(w.items(),key=lambda p:-p[1])[:4];s=sum(v for _,v in pairs);return {j:v/s for j,v in pairs if v>1e-7}
    def interp(a,b,t):
        w={j:a[2].get(j,0)*(1-t)+b[2].get(j,0)*t for j in a[2].keys()|b[2].keys()}
        return (a[0].lerp(b[0],t),a[1].lerp(b[1],t).normalized(),normalized(w))
    def clip(poly,axis,value,above):
        out=[]
        for a,b in zip(poly,poly[1:]+poly[:1]):
            ina=a[0][axis]>=value if above else a[0][axis]<=value;inb=b[0][axis]>=value if above else b[0][axis]<=value
            if ina:out.append(a)
            if ina!=inb:out.append(interp(a,b,(value-a[0][axis])/(b[0][axis]-a[0][axis])))
        return out
    rules={1:({'core','arm','leg'},1.02,1.45,.006),2:({'core','leg'},.12,1.04,.007),
           3:({'core'},1.17,1.41,.004),6:({'core'},1.04,1.41,.018),8:({'leg'},0,.25,.011),10:({'core','leg'},.80,1.04,.007)}
    slots={1:0,2:1,3:2,4:3,6:4,7:5,8:6,10:7}
    generated={}
    for tag,(allowed,lo,hi,offset) in rules.items():
        records=[];coords=[];ws=[];faces=[]
        for tri in body.data.loop_triangles:
            if Counter(kinds[i] for i in tri.vertices).most_common(1)[0][0] not in allowed:continue
            poly=[(body.data.vertices[i].co.copy(),body.data.vertices[i].normal.copy(),weights[i]) for i in tri.vertices]
            poly=clip(poly,2,lo,True);poly=clip(poly,2,hi,False)
            if tag==1:poly=clip(clip(poly,0,-.43,True),0,.43,False)
            if len(poly)<3:continue
            for j in range(1,len(poly)-1):
                pts=[(p+n*offset,w) for p,n,w in [poly[0],poly[j],poly[j+1]]]
                a,b,c=[p for p,w in pts];normal=(b-a).cross(c-a)
                if normal.length<1e-10:continue
                normal.normalize();start=len(coords)
                for p,w in pts:
                    if tag==8:p.z=max(p.z,.001)
                    coords.append(p);ws.append(w);pairs=list(w.items());ids=[i for i,v in pairs]+[0]*(4-len(pairs));vals=[v for i,v in pairs]+[0.]*(4-len(pairs))
                    records.append([p.x*100,p.z*100,-p.y*100,normal.x,normal.z,-normal.y,(slots[tag]+.5)/8,.5,*ids,*vals,tag])
                faces.append((start,start+1,start+2))
        generated[tag]=records
        name='CombatMedic.Garment.%d'%tag;old=bpy.data.objects.get(name)
        if old:bpy.data.objects.remove(old,do_unlink=True)
        me=bpy.data.meshes.new(name);me.from_pydata(coords,[],faces);me.update();o=bpy.data.objects.new(name,me);rig.users_collection[0].objects.link(o);o.parent=rig;o['garment']=tag
        me.materials.append(bpy.data.materials['CombatMedic.EquipmentPalette']);uv=me.uv_layers.new()
        for loop in me.loops:uv.data[loop.index].uv=((slots[tag]+.5)/8,.5)
        for n in names:o.vertex_groups.new(name=n)
        for i,w in enumerate(ws):
            for j,v in w.items():o.vertex_groups[j].add([i],v,'REPLACE')
        mod=o.modifiers.new('Humanoid skin','ARMATURE');mod.object=rig;o.hide_render=tag not in (1,2,8);o.hide_set(o.hide_render)
    head=bpy.data.objects['CombatMedic.Head']
    hr=[v.co for v in head.data.vertices if v.co.z>1.62]
    cx=(min(v.x for v in hr)+max(v.x for v in hr))/2
    cy=(min(v.y for v in hr)+max(v.y for v in hr))/2
    helmet=[v for v in vs if v[16]==7]
    if helmet:
        oldlo=[min(v[a] for v in helmet) for a in range(3)];oldhi=[max(v[a] for v in helmet) for a in range(3)]
        lo=[(cx-.108)*100,164.,(-cy-.110)*100];hi=[(cx+.108)*100,176.5,(-cy+.110)*100]
        revised=[]
        for v in helmet:
            q=list(v)
            for a in range(3):q[a]=lo[a]+(v[a]-oldlo[a])/max(oldhi[a]-oldlo[a],1e-5)*(hi[a]-lo[a])
            q[8:12]=[names.index('Head'),0,0,0];q[12:16]=[1.,0.,0.,0.];revised.append(q)
        generated[7]=revised
    records=[vs[i] for k in range(0,len(ix),3) if vs[ix[k]][16] in (0,4) for i in ix[k:k+3]]
    for tag,new in generated.items():records.extend(new)
    payload=bytearray(b'TKCHAR08'+struct.pack('<III',len(joints),len(records),len(records)))
    for j in joints:
        raw=j['name'].encode();payload+=struct.pack('<I',len(raw))+raw+struct.pack('<3fi',*j['pos'],j['parent'])
    for v in records:payload+=struct.pack('<8f4I4fI',*v)
    payload+=struct.pack('<'+'I'*len(records),*range(len(records)))
    (OUT/'character.mesh').write_bytes(payload);load_mesh(OUT/'character.mesh');(DEST/'character.mesh').write_bytes(payload)
    path=OUT/'runtime-manifest.json';m=json.loads(path.read_text(encoding='utf-8'));m['triangles']=len(records)//3;m['sha256']=hashlib.sha256(payload).hexdigest()
    m['garment_triangles']={str(k):v//3 for k,v in Counter(v[16] for v in records).items()};m['wardrobe']='Existing equipment palette/categories; fitted shells share new body topology and weights; retained fitted thong and helmet'
    path.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Fitted wardrobe',m['garment_triangles'])
    from fit_projected_helmets import run as fit_helmet
    fit_helmet('CombatMedic')
    from repair_medic_underwear import run as tailor_underwear
    tailor_underwear()

if __name__=='__main__':run()
