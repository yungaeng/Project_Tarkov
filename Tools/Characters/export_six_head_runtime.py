"""Blender: export the approved five-character source to the C++ runtime.

Run with Blender Python (or the live Blender MCP). Only bpy, standard Python and
the project's Assimp DLL are used. Saves the editable A-pose before temporarily
baking arms to the motion reference's T-pose. No game build/run is performed.
"""
import bpy, bmesh, ctypes as C, hashlib, json, math, os, struct, zlib
from pathlib import Path
from mathutils import Matrix, Vector

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'Assets/ArtSource/Characters/SixHead'
RUNTIME=ROOT/'Assets/Models/Player'
VARIANTS=[('KoreanSurvivor','Male.Rig'),('GoldenMerchant','Male_Blond.Rig'),
          ('CombatMedic','Female_Bob.Rig'),('FacilitiesEngineer','Female_Long.Rig'),
          ('FitnessTrainer','Female_Pony.Rig')]

def motion_reference():
    class String(C.Structure):_fields_=[('length',C.c_uint),('data',C.c_char*1024)]
    class Node(C.Structure):pass
    Node._fields_=[('name',String),('matrix',C.c_float*16),('parent',C.POINTER(Node)),
                  ('count',C.c_uint),('children',C.POINTER(C.POINTER(Node)))]
    class Scene(C.Structure):_fields_=[('flags',C.c_uint),('root',C.POINTER(Node))]
    dll=ROOT/'vcpkg_installed/x64-windows/bin'
    handle=os.add_dll_directory(str(dll));lib=C.CDLL(str(dll/'assimp-vc143-mt.dll'))
    lib.aiCreatePropertyStore.restype=C.c_void_p
    lib.aiSetImportPropertyInteger.argtypes=[C.c_void_p,C.c_char_p,C.c_int]
    lib.aiReleasePropertyStore.argtypes=[C.c_void_p]
    lib.aiImportFileFromMemoryWithProperties.argtypes=[C.c_void_p,C.c_uint,C.c_uint,C.c_char_p,C.c_void_p]
    lib.aiImportFileFromMemoryWithProperties.restype=C.POINTER(Scene)
    lib.aiReleaseImport.argtypes=[C.POINTER(Scene)]
    path=ROOT/'Assets/Animations/Characters/Imported/Mixamo/idle.fbx';raw=path.read_bytes()
    props=lib.aiCreatePropertyStore();lib.aiSetImportPropertyInteger(props,b'IMPORT_FBX_PRESERVE_PIVOTS',0)
    scene=lib.aiImportFileFromMemoryWithProperties(raw,len(raw),0,b'fbx',props)
    lib.aiReleasePropertyStore(props)
    if not scene:raise RuntimeError('Cannot read licensed motion-reference skeleton')
    nodes=[]
    def visit(ptr,parent,world):
        n=ptr.contents;values=list(n.matrix);local=Matrix([values[j:j+4] for j in range(0,16,4)])
        world=world@local;idx=len(nodes)
        nodes.append(dict(name=n.name.data.decode('utf-8').split(':')[-1],parent=parent,local=values,world=world))
        for i in range(n.count):visit(n.children[i],idx,world)
    try:visit(scene.contents.root,-1,Matrix.Identity(4))
    finally:lib.aiReleaseImport(scene);handle.close()
    assert len({n['name'] for n in nodes})==len(nodes)
    return nodes,dict(source=str(path.relative_to(ROOT)).replace('\\','/'),sha256=hashlib.sha256(raw).hexdigest(),
                      use='Skeleton transforms only; no old character mesh or texture')

def png_palette(path,colors):
    def srgb(x):return round(255*(12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055))
    row=b''.join(bytes([srgb(max(0,min(1,c))) for c in color[:3]]+[255])*32 for color in colors)
    width=len(colors)*32;height=32
    def chunk(name,data):return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,6,0,0,0))+
                     chunk(b'sRGB',b'\0')+chunk(b'IDAT',zlib.compress((b'\0'+row)*height))+chunk(b'IEND',b''))

def run():
    replacements=ROOT/'Assets/ArtSource/Characters/ProjectedFive'
    if any((replacements/d/'runtime-manifest.json').exists() for d in ('TrainerRigged','MedicRigged')):
        raise RuntimeError('Medic/trainer now use projected sources. Use rig_projected_medic.py or rig_projected_trainer.py for those roles, and restore_wardrobe_remaining.py for the three wardrobe roles. The legacy batch export would overwrite the installed replacements.')
    SOURCE.mkdir(parents=True,exist_ok=True);RUNTIME.mkdir(parents=True,exist_ok=True)
    scene=bpy.context.scene
    for _,name in VARIANTS:
        if not bpy.data.objects.get(name):raise RuntimeError('Open the approved five-character Blender file first')
    # The final source is the maintenance input. Retired scenes and orphan assets
    # are removed from this new copy, while the approved visible characters stay.
    for other in list(bpy.data.scenes):
        if other!=scene:bpy.data.scenes.remove(other)
    bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE/'characters.blend'))
    nodes,provenance=motion_reference()
    with (RUNTIME/'humanoid.rig').open('w',encoding='ascii',newline='\n') as f:
        f.write('TKRIG01 '+str(len(nodes))+'\n')
        for n in nodes:f.write(n['name']+' '+str(n['parent'])+' '+' '.join(format(v,'.9g') for v in n['local'])+'\n')
    common={'pelvis':'Hips','spine':'Spine','chest':'Spine2','neck':'Neck','head':'Head','root':'Hips'}
    for side,dest in [('L','Left'),('R','Right')]:
        for src,suffix in [('clavicle','Shoulder'),('upper_arm','Arm'),('forearm','ForeArm'),('hand','Hand'),('thigh','UpLeg'),('shin','Leg'),('foot','Foot')]:common[src+'.'+side]=dest+suffix
    report=[]
    for role,name in VARIANTS:
        rig=bpy.data.objects[name];centre=-.57 if name.startswith('Male') else .57
        saved={p.name:p.matrix_basis.copy() for p in rig.pose.bones}
        def point(p):return Vector(((p.x-centre)*100,p.z*100,-p.y*100))
        try:
            for side in ['L','R']:
                pb=rig.pose.bones['upper_arm.'+side];direction=pb.tail-pb.head
                # Rigid arm rotation in model space; the source mesh is unchanged.
                angle=math.atan2(direction.z,direction.x)
                if side=='R':angle=math.atan2(-direction.z,-direction.x)
                pivot=pb.head.copy();pb.matrix=Matrix.Translation(pivot)@Matrix.Rotation(angle,4,'Y')@Matrix.Translation(-pivot)@pb.matrix
                bpy.context.view_layer.update()
            positions={}
            for bone,target in common.items():
                if bone!='root':positions[target]=point(rig.pose.bones[bone].head)
            positions['Spine1']=(positions['Spine']+positions['Spine2'])*.5
            for side,dest in [('L','Left'),('R','Right')]:positions[dest+'ToeBase']=point(rig.pose.bones['foot.'+side].tail)
            inverseRoot=nodes[0]['world'].inverted()
            refpos={n['name']:(inverseRoot@n['world']).translation for n in nodes}
            for n in nodes:
                key=n['name']
                if key in positions:continue
                parent=nodes[n['parent']]['name'] if n['parent']>=0 else None
                positions[key]=(positions[parent]+(refpos[key]-refpos[parent])*.7) if parent else refpos[key]
            joints=[dict(name=n['name'],parent=n['parent'],pos=positions[n['name']]) for n in nodes]
            ids={j['name']:i for i,j in enumerate(joints)}
            mapping=dict(common)
            for pb in rig.pose.bones:
                if pb.name.startswith('hair.'):
                    key='Hair.'+pb.name[5:];parent='Hair.'+pb.parent.name[5:] if pb.parent.name.startswith('hair.') else 'Head'
                    ids[key]=len(joints);joints.append(dict(name=key,parent=ids[parent],pos=point(pb.head)));mapping[pb.name]=key
            records=[];indices=[];colors=[];objects=[];material_ids={}
            deps=bpy.context.evaluated_depsgraph_get()
            for obj in sorted(rig.children,key=lambda o:o.name):
                if obj.type not in {'MESH','CURVE'} or obj.hide_render:continue
                ev=obj.evaluated_get(deps);me=ev.to_mesh(preserve_all_data_layers=True,depsgraph=deps)
                if not me:continue
                try:
                    # Some original descending lofts have inward winding. Reorient
                    # every closed component before exporting to back-face culling.
                    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
                    me.calc_loop_triangles();transform=rig.matrix_world.inverted()@ev.matrix_world
                    coords=[point(transform@v.co) for v in me.vertices]
                    weights=[]
                    for v in me.vertices:
                        w={}
                        for g in v.groups:
                            if g.group>=len(obj.vertex_groups):continue
                            key=mapping.get(obj.vertex_groups[g.group].name)
                            if key and g.weight>1e-7:w[ids[key]]=w.get(ids[key],0)+g.weight
                        if not w:
                            if obj.type!='CURVE':raise RuntimeError('Unweighted mesh vertex: '+obj.name)
                            w={ids['Head']:1.0}
                        pairs=sorted(w.items(),key=lambda x:-x[1])[:4];total=sum(v for _,v in pairs)
                        weights.append(([j for j,_ in pairs]+[0]*(4-len(pairs)),[v/total for _,v in pairs]+[0.]*(4-len(pairs))))
                    start=len(records)
                    for tri in me.loop_triangles:
                        mat=me.materials[tri.material_index]
                        if mat.name not in material_ids:
                            node=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
                            material_ids[mat.name]=len(colors);colors.append(list(node.inputs['Base Color'].default_value))
                        slot=material_ids[mat.name]
                        a,b,c=[coords[i] for i in tri.vertices];normal=(b-a).cross(c-a)
                        if normal.length<1e-10:continue
                        normal.normalize()
                        for idx in tri.vertices:
                            js,ws=weights[idx];indices.append(len(records));records.append([*coords[idx],*normal,slot,0,*js,*ws,0])
                    objects.append(dict(name=obj.name,vertices=len(records)-start))
                finally:ev.to_mesh_clear()
            dest=RUNTIME/role;dest.mkdir(parents=True,exist_ok=True)
            png_palette(dest/'character.png',colors)
            with (dest/'character.mesh').open('wb') as f:
                f.write(b'TKCHAR08');f.write(struct.pack('<III',len(joints),len(records),len(indices)))
                for j in joints:
                    raw=j['name'].encode('ascii');f.write(struct.pack('<I',len(raw))+raw+struct.pack('<3fi',*j['pos'],j['parent']))
                for v in records:
                    v[6]=(v[6]+.5)/len(colors);v[7]=.5
                    assert abs(sum(v[12:16])-1)<1e-5
                    f.write(struct.pack('<8f4I4fI',*v))
                f.write(struct.pack('<'+'I'*len(indices),*indices))
            mins=[min(v[i] for v in records) for i in range(3)];maxs=[max(v[i] for v in records) for i in range(3)]
            report.append(dict(role=role,source_rig=name,vertices=len(records),triangles=len(indices)//3,joints=len(joints),
                               hair_joints=len(joints)-len(nodes),bounds_cm=[mins,maxs],materials=material_ids,objects=objects,
                               sha256=hashlib.sha256((dest/'character.mesh').read_bytes()).hexdigest()))
        finally:
            for key,matrix in saved.items():rig.pose.bones[key].matrix_basis=matrix
            bpy.context.view_layer.update()
    (SOURCE/'runtime-manifest.json').write_text(json.dumps(dict(format='TKCHAR08',rig='TKRIG01',source='characters.blend',
        motion_reference=provenance,characters=report),ensure_ascii=False,indent=2),encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE/'characters.blend'))
    print(json.dumps([dict(role=r['role'],triangles=r['triangles'],joints=r['joints'],height=r['bounds_cm'][1][1]-r['bounds_cm'][0][1]) for r in report]))

if __name__=='__main__':run()
