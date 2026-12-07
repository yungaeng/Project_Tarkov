"""Export only the three requested roles from the exact wardrobe-front source.

Run in Blender. Medic and trainer packages are protected by hashes.
"""
import bpy, hashlib, json, shutil, struct, sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).parent))
from audit_six_head_runtime import load_mesh
from export_six_head_runtime import png_palette
BASE=ROOT/'Assets/Models/Player'
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/RuntimeReplacement'
ROLES=('KoreanSurvivor','GoldenMerchant','FacilitiesEngineer')

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def run():
    OUT.mkdir(parents=True,exist_ok=True)
    protected={str(p):digest(p) for r in ('CombatMedic','FitnessTrainer') for p in (BASE/r).iterdir() if p.is_file()}
    report=[]
    with bpy.data.libraries.load(str(ROOT/'Assets/ArtSource/Characters/SixHead/wardrobe.blend'),link=False) as (src,dst):
        dst.objects=[n for n in src.objects if any(n.startswith(r+'.') for r in ROLES)]
    imported=[o for o in dst.objects if o and o.type=='MESH']
    approved=json.loads((ROOT/'Assets/ArtSource/Characters/SixHead/runtime-manifest.json').read_text(encoding='utf-8'))
    with bpy.data.libraries.load(str(ROOT/'Assets/ArtSource/Characters/SixHead/characters.blend'),link=False) as (src,dst):
        material_names=list(src.materials);dst.materials=material_names.copy()
    materials=dict(zip(material_names,dst.materials))
    for role in ROLES:
        package=BASE/role;backup=OUT/'PreviousRuntime'/role;backup.mkdir(parents=True,exist_ok=True)
        for p in package.iterdir():
            if p.is_file() and not (backup/p.name).exists():shutil.copy2(p,backup/p.name)
        joints,_,_=load_mesh(ROOT/'.build/wardrobe-sights-20261202/before-wardrobe'/(role+'.mesh'))
        ids={j['name']:i for i,j in enumerate(joints)};records=[]
        objects=sorted((o for o in imported if o.get('role')==role),key=lambda o:o['garment'])
        assert objects,role
        for o in objects:
            tag=int(o['garment']);me=o.data;me.calc_loop_triangles()
            for tri in me.loop_triangles:
                a,b,c=[me.vertices[i].co for i in tri.vertices];n=(b-a).cross(c-a)
                if n.length<1e-10:continue
                n.normalize()
                for vi,li in zip(tri.vertices,tri.loops):
                    v=me.vertices[vi];p=v.co;uv=me.uv_layers.active.data[li].uv
                    weights=sorted(((ids[o.vertex_groups[g.group].name],g.weight) for g in v.groups if g.weight>1e-7),key=lambda t:-t[1])[:4]
                    total=sum(w for _,w in weights);assert total>0
                    js=[j for j,_ in weights]+[0]*(4-len(weights));ws=[w/total for _,w in weights]+[0.]*(4-len(weights))
                    records.append([p.x*100,p.z*100,-p.y*100,n.x,n.z,-n.y,*uv,*js,*ws,tag])
        raw=bytearray(b'TKCHAR08'+struct.pack('<III',len(joints),len(records),len(records)))
        for j in joints:
            name=j['name'].encode('ascii');raw+=struct.pack('<I',len(name))+name+struct.pack('<3fi',*j['pos'],j['parent'])
        for v in records:raw+=struct.pack('<8f4I4fI',*v)
        raw+=struct.pack('<'+'I'*len(records),*range(len(records)))
        staged=OUT/(role+'.mesh');staged.write_bytes(raw);load_mesh(staged)
        shutil.copy2(staged,package/'character.mesh')
        entry=next(e for e in approved['characters'] if e['role']==role)
        colors=[]
        for name,slot in sorted(entry['materials'].items(),key=lambda p:p[1]):
            node=next(n for n in materials[name].node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            colors.append(list(node.inputs['Base Color'].default_value))
        png_palette(package/'character.png',colors)
        colors=[(.15,.21,.12,1),(.12,.16,.10,1),(.035,.045,.055,1),(.028,.032,.04,1),(.09,.12,.065,1),(.11,.15,.075,1),(.018,.022,.017,1),(.055,.065,.075,1)]
        if role=='GoldenMerchant':colors[0]=(.025,.04,.065,1);colors[1]=(.09,.065,.045,1)
        png_palette(package/'equipment.png',colors)
        (package/'surface.coverage').write_text('TKSHELL1 '+str(int(role!='FacilitiesEngineer'))+' '+('8.5 7.5 ' if role=='GoldenMerchant' else '25 12 ')+' '.join(str(ids[n]) for n in ('Head','Neck','LeftUpLeg','RightUpLeg'))+' '+str(next((i for i,j in enumerate(joints) if j['name'].startswith('Hair.')),len(joints)))+'\n',encoding='ascii')
        report.append(dict(role=role,source='SixHead/wardrobe.blend',joints=len(joints),triangles=len(records)//3,sha256=digest(package/'character.mesh')))
    assert all(digest(Path(p))==h for p,h in protected.items())
    for o in imported:bpy.data.objects.remove(o,do_unlink=True)
    (OUT/'remaining-roles.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))

if __name__=='__main__':run()
