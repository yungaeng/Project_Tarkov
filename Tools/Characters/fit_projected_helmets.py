"""Replace collapsed donor helmets with closed low-poly shells; preserve all other records."""
import bpy, hashlib, json, math, struct, sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).parent))
from audit_six_head_runtime import load_mesh

def run(role):
    folder=ROOT/'Assets/Models/Player'/role
    out=ROOT/'Assets/ArtSource/Characters/ProjectedFive'/('MedicRigged' if role=='CombatMedic' else 'TrainerRigged')
    joints,vs,ix=load_mesh(folder/'character.mesh');head=next(i for i,j in enumerate(joints) if j['name']=='Head')
    records=[vs[i] for k in range(0,len(ix),3) if vs[ix[k]][16]!=7 for i in ix[k:k+3]]
    preserved=hashlib.sha256(b''.join(struct.pack('<8f4I4fI',*v) for v in records)).hexdigest()
    cy,rx,ry,rz=(164.5,14.5,14.8,14.8) if role=='CombatMedic' else (169.,15.5,17.,16.8)
    coords=[];faces=[];rings=6;segments=32
    for inner in (False,True):
        d=.4 if inner else 0.;start=len(coords);coords.append(Vector((0,cy+ry-d,0)))
        for r in range(1,rings+1):
            angle=1.65*r/rings
            for i in range(segments):
                t=math.tau*i/segments
                coords.append(Vector(((rx-d)*math.sin(angle)*math.cos(t),cy+(ry-d)*math.cos(angle),(rz-d)*math.sin(angle)*math.sin(t))))
        for i in range(segments):faces.append((start,start+1+i,start+1+(i+1)%segments))
        for r in range(rings-1):
            a=start+1+r*segments;b=a+segments
            for i in range(segments):
                k=(i+1)%segments;faces.extend([(a+i,b+i,b+k),(a+i,b+k,a+k)])
        if inner:
            # Inner normals point into the helmet cavity.
            count=segments+(rings-1)*segments*2
            faces[-count:]=[tuple(reversed(f)) for f in faces[-count:]]
    length=1+rings*segments;a=1+(rings-1)*segments;b=a+length
    for i in range(segments):
        k=(i+1)%segments;faces.extend([(a+i,a+k,b+k),(a+i,b+k,b+i)])
    # Orient outer winding analytically, with the inner surface reversed.
    for fi,tri in enumerate(faces):
        a,b,c=[coords[i] for i in tri];n=(b-a).cross(c-a)
        inner=all(i>=length for i in tri)
        if all(i<length for i in tri) or inner:
            outward=(a+b+c)/3-Vector((0,cy,0))
            if (n.dot(outward)<0)!=inner:tri=tri[::-1];a,b,c=[coords[i] for i in tri];n=(b-a).cross(c-a)
        n.normalize();faces[fi]=tri
        for p in (a,b,c):records.append([*p,*n,(5.5/8),.5,head,0,0,0,1.,0.,0.,0.,7])
    raw=bytearray(b'TKCHAR08'+struct.pack('<III',len(joints),len(records),len(records)))
    for j in joints:
        name=j['name'].encode('ascii');raw+=struct.pack('<I',len(name))+name+struct.pack('<3fi',*j['pos'],j['parent'])
    for v in records:raw+=struct.pack('<8f4I4fI',*v)
    raw+=struct.pack('<'+'I'*len(records),*range(len(records)))
    staged=out/'character.mesh';staged.write_bytes(raw);load_mesh(staged);(folder/'character.mesh').write_bytes(raw)
    rig=bpy.data.objects.get(role+'.Rig')
    if rig:
        name=role+'.Garment.7';old=bpy.data.objects.get(name)
        if old:bpy.data.objects.remove(old,do_unlink=True)
        me=bpy.data.meshes.new(name);me.from_pydata([(p.x*.01,-p.z*.01,p.y*.01) for p in coords],[],faces);me.update()
        o=bpy.data.objects.new(name,me);rig.users_collection[0].objects.link(o);o.parent=rig;o['garment']=7
        o.vertex_groups.new(name='Head').add(list(range(len(coords))),1,'REPLACE')
        mod=o.modifiers.new('Humanoid skin','ARMATURE');mod.object=rig
        mat=bpy.data.materials.get(role+'.EquipmentPalette')
        if mat:me.materials.append(mat)
        uv=me.uv_layers.new()
        for l in me.loops:uv.data[l.index].uv=(5.5/8,.5)
        o.hide_render=True
        for scene in bpy.data.scenes:
            if o.name in scene.objects:
                for layer in scene.view_layers:o.hide_set(True,view_layer=layer)
    manifest=out/'runtime-manifest.json';m=json.loads(manifest.read_text(encoding='utf-8'))
    m['sha256']=hashlib.sha256(raw).hexdigest();m['triangles']=len(records)//3
    m['garment_triangles']['7']=len(faces);m['helmet']='Closed 32-segment shell fitted over authored hair; only tag 7 changed'
    m['non_helmet_records_sha256']=preserved
    manifest.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
    print(role,'helmet',len(faces),'triangles; other records preserved')

if __name__=='__main__':
    for role in ('CombatMedic','FitnessTrainer'):run(role)
