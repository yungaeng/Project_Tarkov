"""Inspect the installed trainer bytes with the engine's bind-position correction.

Adds four sampled poses to the editable armature and compares its deformation to
the exported runtime skinning. Asset inspection only; does not build/run the game.
"""
import bpy, json, math, sys
from pathlib import Path
from mathutils import Matrix, Vector
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/MedicRigged'
sys.path.insert(0,str(Path(__file__).parent))
from audit_six_head_runtime import load_mesh

def run():
    joints,verts,indices=load_mesh(ROOT/'Assets/Models/Player/CombatMedic/character.mesh')
    nodes=[]
    for line in (ROOT/'Assets/Models/Player/humanoid.rig').read_text().splitlines()[1:]:
        v=line.split();nodes.append(dict(name=v[0],parent=int(v[1]),local=Matrix([[float(x) for x in v[2+i:6+i]] for i in range(0,16,4)])))
    for j in joints[len(nodes):]:nodes.append(dict(name=j['name'],parent=j['parent'],local=Matrix.Identity(4)))
    bind=[];locals=[]
    for i,(n,j) in enumerate(zip(nodes,joints)):
        parent=bind[n['parent']] if n['parent']>=0 else Matrix.Identity(4)
        p,q,s=n['local'].decompose();p=parent.inverted()@j['pos'];local=Matrix.LocRotScale(p,q,s)
        locals.append(local);bind.append(parent@local)
    rig=bpy.data.objects['CombatMedic.Rig'];rig.animation_data_clear()
    C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
    native=lambda p:Vector((p.x*.01,-p.z*.01,p.y*.01))
    # Establish nonzero-length bones before assigning their matrices. Blender
    # cannot recover the requested direction from a freshly created zero bone.
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for i,n in enumerate(nodes):
        eb=rig.data.edit_bones[n['name']];m=(C@bind[i].to_3x3().normalized()).to_4x4();m.translation=native(bind[i].translation)
        eb.head=m.translation;eb.tail=m.translation+m.to_3x3().col[1]*.035;eb.matrix=m;eb.length=.035
    bpy.ops.object.mode_set(mode='OBJECT')
    source=(ROOT/'Tools/Characters/audit_six_head_runtime.py').read_text(encoding='utf-8')
    helper=source[source.index('def idle_tracks():'):source.index('\ndef run():')]
    # The bundled Assimp adds interpolation after each key value. Vector keys
    # retain their former padded size; quaternion keys grow from 24 to 32 bytes.
    helper=helper.replace("('value',V)]", "('value',V),('interpolation',C.c_uint)]")
    helper=helper.replace("('value',Q)]", "('value',Q),('interpolation',C.c_uint)]")
    helper=helper.replace("Quaternion((k.value.w,k.value.x,k.value.y,k.value.z))", "Quaternion((k.value.w,k.value.x,k.value.y,k.value.z)).normalized()")
    for o in bpy.data.objects:
        if o.type=='MESH':o.hide_render=o.parent!=rig or ('Garment.' in o.name and o.get('garment') not in (1,2,8))
    # Display simple palette materials, the same base colors exported to runtime.
    for o in rig.children:
        if o.type!='MESH' or 'Garment.' in o.name:continue
        for slot in o.material_slots:
            src=slot.material
            if not src:continue
            m=bpy.data.materials.new(src.name+'.RuntimeReview');m.use_nodes=True
            old=next((n for n in src.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if src.use_nodes else None
            node=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            node.inputs['Base Color'].default_value=old.inputs['Base Color'].default_value if old else src.diffuse_color
            slot.material=m
    s=bpy.context.scene;s.render.film_transparent=False;s.world.use_nodes=True
    bg=next(n for n in s.world.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.15,.18,.21,1)
    report=[]
    s=bpy.context.scene;s.render.engine='CYCLES';s.render.resolution_x=900;s.render.resolution_y=1000;s.render.resolution_percentage=100;s.cycles.samples=12
    cam=bpy.data.objects.get('CombatMedic.RigReview.Camera')
    if not cam:
        cam=bpy.data.objects.new('CombatMedic.RigReview.Camera',bpy.data.cameras.new('CombatMedic.RigReview.Camera'));s.collection.objects.link(cam)
    cam.location=(1.8,-5.2,1.9);cam.rotation_euler=(Vector((0,0,.93))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=2.15;s.camera=cam
    # Show ordinary inventory clothing in the review. Alternate shells remain
    # available as separate tagged meshes, hidden to avoid duplicate garments.
    for o in rig.children:
        if o.type=='MESH' and 'Garment.' in o.name:
            visible=o['garment'] in (1,2,8);o.hide_set(not visible);o.hide_render=not visible
    for frame,clip,time in [(1,'idle',.15),(16,'walk forward',.30),(31,'run forward',.22),(46,'idle crouching',.15)]:
        ns={'__file__':str(ROOT/'Tools/Characters/audit_six_head_runtime.py')}
        exec('import ctypes as C, os\nfrom pathlib import Path\nfrom mathutils import Vector, Quaternion\nROOT=Path('+repr(str(ROOT))+')\n'+helper.replace("Mixamo/idle.fbx","Mixamo/"+clip+".fbx").replace('t=.15*','t='+str(time)+'*'),ns)
        tracks=ns['idle_tracks']();animated=[]
        for i,n in enumerate(nodes):
            loc,rot,scale=locals[i].decompose();original=n['local'].translation
            p,q,sc=tracks.get(n['name'],(None,None,None));pos=p+loc-original if p is not None else loc.copy()
            if n['parent']<0 or n['name']=='Hips':pos.x=loc.x;pos.z=loc.z
            parent=animated[n['parent']] if n['parent']>=0 else Matrix.Identity(4)
            animated.append(parent@Matrix.LocRotScale(pos,q or rot,sc or scale))
        s.frame_set(frame)
        desired=[]
        for i,n in enumerate(nodes):
            g=(C@animated[i].to_3x3()).to_4x4();g.translation=native(animated[i].translation);desired.append(g)
            bone=rig.data.bones[n['name']];pb=rig.pose.bones[n['name']];pb.rotation_mode='QUATERNION'
            basis=bone.matrix_local.inverted()@g
            if n['parent']>=0:
                parent=rig.data.bones[nodes[n['parent']]['name']]
                basis=bone.matrix_local.inverted()@parent.matrix_local@desired[n['parent']].inverted()@g
            pb.matrix_basis=basis
            for channel in ('location','rotation_quaternion','scale'):pb.keyframe_insert(data_path=channel,frame=frame,group=n['name'])
        bpy.context.view_layer.update()
        palette=[a@b.inverted() for a,b in zip(animated,bind)]
        body=bpy.data.objects['CombatMedic.Body'];ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get());me=ev.to_mesh()
        errors=[]
        for i,v in enumerate(body.data.vertices):
            expected=Vector()
            for w in v.groups:
                if w.weight>0:expected+=native(palette[w.group]@Vector((v.co.x*100,v.co.z*100,-v.co.y*100)))*w.weight
            errors.append((me.vertices[i].co-expected).length)
        ev.to_mesh_clear();assert max(errors)<.0001,(clip,max(errors))
        marker=s.timeline_markers.new(clip,frame=frame)
        s.render.filepath=str(OUT/('pose-'+clip.replace(' ','-')+'.png'));bpy.ops.render.render(write_still=True)
        report.append(dict(clip=clip,time_seconds=time,frame=frame,native_runtime_max_error_mm=max(errors)*1000))
    s.frame_start=1;s.frame_end=46;s.frame_set(1)
    if rig.animation_data and rig.animation_data.action:rig.animation_data.action.name='CombatMedic.RuntimePoseReview'
    p=OUT/'runtime-manifest.json';manifest=json.loads(p.read_text(encoding='utf-8'));manifest['offline_pose_review']=report
    manifest['pending']='In-game movement, inventory garment switching and weapon-grip acceptance; build/game run not performed'
    p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-rigged.blend'));print(json.dumps(report))

if __name__=='__main__':run()
