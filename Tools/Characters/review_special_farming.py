"""Review every CharacterVisual farming/bed branch on the three installed assets.

Offline reproduction of ApplyMotion, ApplyWaistMotion, AimBoneDirection,
SolveArm and ApplyModelSpaceMotion. Does not claim world placement/IK acceptance.
Writes separate review libraries, preserving the ordinary rig libraries.
"""
import bpy,json,math,sys,hashlib
import numpy as np
from pathlib import Path
from bisect import bisect_right
from mathutils import Matrix,Vector,Quaternion
ROOT=Path(r'F:/Git Repository/Project_Tarkov')
BASE=ROOT/'Assets/ArtSource/Characters/RemainingCharactersFinal20261211'
sys.path.insert(0,str(ROOT/'Tools/Characters'))
from audit_six_head_runtime import load_mesh
CASES=[('corpse-search','CorpseLoot.anim','CorpseSearch.anim','waist'),
 ('hideout-kneel','HideoutKneel.anim',None,'local'),
 ('bed-enemy','BedLootEnemy.anim',None,'enemy'),
 ('bed-player','BedLootPlayer.anim','BedLootPlayerLoop.anim','player'),
 ('bed-third','BedLootThird.anim',None,'model'),
 ('bed-fourth','BedLootFourth.anim',None,'model'),
 ('bed-third-target','BedLootThirdTarget.anim',None,'model'),
 ('bed-fourth-target','BedLootFourthTarget.anim',None,'model'),
 ('bed-rest','Death.anim',None,'rest')]

def read_clip(filename):
    tracks={}
    for line in (ROOT/'Assets/Animations/Characters'/filename).read_text().splitlines():
        fields=line.split('#')[0].split()
        if not fields:continue
        assert len(fields)==8,(filename,line)
        tracks.setdefault(fields[0],[]).append(tuple(map(float,fields[1:])))
    return tracks
def sample(tracks,name,t):
    keys=tracks.get(name)
    if not keys:return [0]*6
    if t<=keys[0][0]:return keys[0][1:]
    if t>=keys[-1][0]:return keys[-1][1:]
    i=bisect_right([k[0] for k in keys],t)-1;a=(t-keys[i][0])/(keys[i+1][0]-keys[i][0]);a=a*a*(3-2*a)
    return [x*(1-a)+y*a for x,y in zip(keys[i][1:],keys[i+1][1:])]
def rotation(v):
    return (Quaternion((0,0,1),math.radians(v[5]))@Quaternion((0,1,0),math.radians(v[4]))@Quaternion((1,0,0),math.radians(v[3]))).normalized()
def model_rotation(tracks,name,t):
    keys=tracks[name]
    if t<=keys[0][0]:return rotation(keys[0][1:])
    if t>=keys[-1][0]:return rotation(keys[-1][1:])
    i=bisect_right([k[0] for k in keys],t)-1;a=(t-keys[i][0])/(keys[i+1][0]-keys[i][0]);a=a*a*(3-2*a)
    return rotation(keys[i][1:]).slerp(rotation(keys[i+1][1:]),a).normalized()
def duration(tracks):return max(k[-1][0] for k in tracks.values())
def globals_(nodes,local):
    result=[]
    for i,n in enumerate(nodes):result.append((result[n['parent']] if n['parent']>=0 else Matrix.Identity(4))@local[i])
    return result

class Poses:
    def __init__(self,nodes,local,bind):
        self.nodes=nodes;self.local=local;self.bind=bind;self.ids={n['name']:i for i,n in enumerate(nodes)}
        self.scene=bind[0];self.inverse=self.scene.inverted()
    def apply(self,tracks,t):
        result=[m.copy() for m in self.local]
        for name in tracks:
            if name not in self.ids:continue
            i=self.ids[name];p,q,s=result[i].decompose();v=sample(tracks,name,t)
            result[i]=Matrix.LocRotScale(p+Vector(v[:3]),(q@rotation(v)).normalized(),s)
        return result
    def aim(self,local,name,child,direction):
        g=globals_(self.nodes,local);i=self.ids[name];j=self.ids[child]
        a=g[j].translation-g[i].translation;b=self.scene.to_3x3()@Vector(direction)
        if min(a.length,b.length)<1e-5:return
        delta=a.rotation_difference(b);parent=self.nodes[i]['parent'];pq=g[parent].to_quaternion() if parent>=0 else Quaternion()
        p,q,s=local[i].decompose();local[i]=Matrix.LocRotScale(p,(pq.conjugated()@delta@pq@q).normalized(),s)
    def pos(self,local,name):return (self.inverse@globals_(self.nodes,local)[self.ids[name]]).translation
    def solve(self,local,side,target,pole,palm):
        shoulder=self.pos(local,side+'Arm');elbow=self.pos(local,side+'ForeArm');wrist=self.pos(local,side+'Hand')
        a=(elbow-shoulder).length;b=(wrist-elbow).length;distance=(target-shoulder).length
        if min(a,b,distance)<.001:return
        forward=(target-shoulder).normalized();reach=max(abs(a-b)+.001,min(a+b-.001,distance));bend=pole-shoulder;bend-=forward*bend.dot(forward)
        if bend.length<.001:bend=forward.cross(Vector((0,1,0)))
        if bend.length<.001:bend=forward.cross(Vector((1,0,0)))
        along=(a*a-b*b+reach*reach)/(2*reach)
        e=shoulder+forward*along+bend.normalized()*math.sqrt(max(0,a*a-along*along))
        self.aim(local,side+'Arm',side+'ForeArm',e-shoulder)
        self.aim(local,side+'ForeArm',side+'Hand',shoulder+forward*reach-self.pos(local,side+'ForeArm'))
        self.aim(local,side+'Hand',side+'HandMiddle1',palm)
    def prepare(self,tracks,mode):
        local=self.apply(tracks,duration(tracks) if mode=='rest' else 0)
        if mode=='waist':
            for a,b,d in [('Hips','Spine',(0,.8,.6)),('Spine','Spine1',(0,.15,.99)),('Spine1','Spine2',(0,.15,.99)),('Spine2','Neck',(0,.15,.99)),('Neck','Head',(0,.8,.2))]:self.aim(local,a,b,d)
            for side in ('Left','Right'):
                self.aim(local,side+'UpLeg',side+'Leg',(0,-1,0));self.aim(local,side+'Leg',side+'Foot',(0,.10,-1));self.aim(local,side+'Foot',side+'ToeBase',(0,0,-1))
        if mode in ('enemy','player'):
            enemy=mode=='enemy'
            for joint,child,e,p in [('Hips','Spine',(0,.12,1),(0,1,.08)),('Spine','Spine1',(0,0,1),(0,1,.15)),('Spine1','Spine2',(0,0,1),(0,1,.15)),('Spine2','Neck',(0,.08,1),(0,1,.1)),('Neck','Head',(0,.4,1),(0,1,.1))]:self.aim(local,joint,child,e if enemy else p)
            for side in ('Left','Right'):
                spread=(.2 if side=='Left' else -.2) if enemy else 0
                self.aim(local,side+'UpLeg',side+'Leg',(spread,-.98,.08))
                self.aim(local,side+'Leg',side+'Foot',(0,.12,-1));self.aim(local,side+'Foot',side+'ToeBase',(0,-.15,-1))
            if enemy:
                knee_y=(self.pos(local,'LeftLeg').y+self.pos(local,'RightLeg').y)*.5
                for side in ('Left','Right'):
                    shoulder=self.pos(local,side+'Arm');elbow=self.pos(local,side+'ForeArm');length=(elbow-shoulder).length+(self.pos(local,side+'Hand')-elbow).length
                    target=Vector((shoulder.x,knee_y,shoulder.z+length*.22));pole=shoulder+Vector(((.3 if side=='Left' else -.3)*length,-.5*length,-.2*length))
                    self.solve(local,side,target,pole,Vector((0,0,1)))
        return local
    def pose(self,base,tracks,loop,mode,t):
        if mode=='model':
            posed=[]
            for i,n in enumerate(self.nodes):
                parent=posed[n['parent']] if n['parent']>=0 else Matrix.Identity(4)
                if n['name'] in tracks:
                    v=sample(tracks,n['name'],t);delta=Matrix.LocRotScale(Vector(v[:3]),model_rotation(tracks,n['name'],t),Vector((1,1,1)))
                    local=parent.inverted()@self.scene@delta@self.inverse@self.bind[i]
                    p,q,s=local.decompose();local=Matrix.LocRotScale(p,q,s)
                else:local=self.local[i]
                posed.append(parent@local)
            return posed
        if not loop:return globals_(self.nodes,base)
        local=[m.copy() for m in base];before=globals_(self.nodes,base)
        for name in ('Hips','Spine'):
            i=self.ids[name];p,q,s=local[i].decompose();local[i]=Matrix.LocRotScale(p,(q@rotation(sample(loop,name,t))).normalized(),s)
        animated=globals_(self.nodes,local)
        for side in ('Left','Right'):
            i=self.ids[side+'UpLeg'];local[i]=animated[self.nodes[i]['parent']].inverted()@before[i]
        result=globals_(self.nodes,local)
        for side in ('Left','Right'):
            for part in ('UpLeg','Leg','Foot','ToeBase'):
                i=self.ids[side+part];assert np.max(np.abs(np.array(result[i])-np.array(before[i])))<.0001
        return result

def run(name):
    out=BASE/name;dest=out/'SpecialFarmingReview';dest.mkdir(exist_ok=True)
    manifest=json.loads((out/'runtime-manifest.json').read_text(encoding='utf-8'))
    runtime=ROOT/'Assets/Models/Player'/manifest['role']/'character.mesh'
    assert hashlib.sha256(runtime.read_bytes()).hexdigest()==manifest['sha256']
    joints,verts,indices=load_mesh(runtime);nodes=[]
    for line in (ROOT/'Assets/Models/Player/humanoid.rig').read_text().splitlines()[1:]:
        v=line.split();nodes.append(dict(name=v[0],parent=int(v[1]),local=Matrix([[float(x) for x in v[2+i:6+i]] for i in range(0,16,4)])))
    for j in joints[len(nodes):]:nodes.append(dict(name=j['name'],parent=j['parent'],local=Matrix.Identity(4)))
    bind=[];local=[]
    for n,j in zip(nodes,joints):
        parent=bind[n['parent']] if n['parent']>=0 else Matrix.Identity(4);p,q,s=n['local'].decompose();p=parent.inverted()@j['pos'];m=Matrix.LocRotScale(p,q,s);local.append(m);bind.append(parent@m)
    poses=Poses(nodes,local,bind)
    with bpy.data.libraries.load(str(out/(name.lower()+'-rigged.blend')),link=False) as (src,dst):dst.scenes=src.scenes
    scene=dst.scenes[0];scene.name=name+' | All special farming poses';previous=bpy.context.window.scene;bpy.context.window.scene=scene
    try:
        rig=next(o for o in scene.objects if o.type=='ARMATURE' and o.get('role')==manifest['role']);rig.animation_data_clear();scene.timeline_markers.clear()
        C=Matrix(((1,0,0),(0,0,-1),(0,1,0)));native=lambda p:Vector((p.x*.01,-p.z*.01,p.y*.01))
        scene.render.engine='BLENDER_WORKBENCH';scene.render.resolution_x=520;scene.render.resolution_y=620;scene.render.resolution_percentage=100;scene.render.film_transparent=False
        scene.display.shading.color_type='MATERIAL';scene.display.shading.show_cavity=True
        meshes=[];ids={n['name']:i for i,n in enumerate(nodes)}
        for o in rig.children:
            if o.type!='MESH':continue
            visible=o.get('garment',0) in (0,1,2,8);o.hide_render=not visible;o.hide_set(not visible)
            coords=np.array([(v.co.x*100,v.co.z*100,-v.co.y*100,1) for v in o.data.vertices]);weights=np.zeros((len(coords),len(nodes)))
            for i,v in enumerate(o.data.vertices):
                for w in v.groups:weights[i,ids[o.vertex_groups[w.group].name]]=w.weight
            meshes.append((o,coords,weights))
        report=[];frame=1
        for case,filename,loopname,mode in CASES:
            tracks=read_clip(filename);loop=read_clip(loopname) if loopname else None;base=poses.prepare(tracks,mode)
            if case=='hideout-kneel':
                posefile=dest/'production-half-kneel-local.txt'
                if not posefile.is_file():posefile=ROOT/'.build/farming-contacts-20261212/final2'/(manifest['role']+'-half-kneel-local.txt')
                assert posefile.is_file(),'Run the production farming-contact fixture before reviewing the corrected kneel'
                base=[Matrix(np.array([float(x) for x in line.split()]).reshape(4,4).tolist()) for line in posefile.read_text().splitlines()]
                assert len(base)==len(nodes)
            length=duration(loop or tracks);length=0 if mode in ('rest','local','enemy') else length
            # Every authored timestamp and every interval midpoint, plus 24 Hz.
            keys=sorted({0.,length}|{k[0] for t in (loop or tracks).values() for k in t if k[0]<=length})
            times=sorted(set(keys)|{(a+b)*.5 for a,b in zip(keys,keys[1:])}|{min(length,i/24) for i in range(math.ceil(length*24)+1)})
            maximum=0.;captures=[];checkpoints=sorted(set([0,length*.25,length*.5,length*.75,length]));alltimes=sorted(set(times+checkpoints))
            for t in alltimes:
                animated=poses.pose(base,tracks,loop,mode,t);assert np.isfinite(np.array(animated)).all()
                palette=np.array([a@b.inverted() for a,b in zip(animated,bind)],dtype=np.float64)
                expected_parts=[]
                for o,coords,weights in meshes:
                    expected=np.einsum('vij,vj->vi',np.einsum('vb,bij->vij',weights,palette),coords)[:,:3]*.01
                    expected=expected[:,[0,2,1]];expected[:,1]*=-1
                    assert np.isfinite(expected).all() and np.abs(expected).max()<10,(name,case,t)
                    expected_parts.append(expected)
                if t not in checkpoints:continue
                scene.frame_set(frame);desired=[]
                # The resting pose depends on the actor Root rotation as well
                # as skeletal channels. Keep it in the saved review and render.
                root_rotation=C@rotation(sample(tracks,'Root',duration(tracks) if mode=='rest' else 0)).to_matrix()@C.inverted()
                rig.rotation_mode='QUATERNION';rig.rotation_quaternion=root_rotation.to_quaternion()
                rig.keyframe_insert(data_path='rotation_quaternion',frame=frame,group='Actor Root')
                for i,n in enumerate(nodes):
                    g=(C@animated[i].to_3x3()).to_4x4();g.translation=native(animated[i].translation);desired.append(g)
                    bone=rig.data.bones[n['name']];pb=rig.pose.bones[n['name']];pb.rotation_mode='QUATERNION';basis=bone.matrix_local.inverted()@g
                    if n['parent']>=0:basis=bone.matrix_local.inverted()@rig.data.bones[nodes[n['parent']]['name']].matrix_local@desired[n['parent']].inverted()@g
                    pb.matrix_basis=basis
                    for channel in ('location','rotation_quaternion','scale'):pb.keyframe_insert(data_path=channel,frame=frame,group=n['name'])
                bpy.context.view_layer.update()
                for (o,coords,weights),expected in zip(meshes,expected_parts):
                    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh();actual=np.empty(len(mesh.vertices)*3);mesh.vertices.foreach_get('co',actual);error=np.linalg.norm(actual.reshape(-1,3)-expected,axis=1).max()*1000;ev.to_mesh_clear();maximum=max(maximum,float(error));assert error<.1,(name,case,t,o.name,error)
                scene.timeline_markers.new(case+' '+str(round(t,4)),frame=frame)
                # Four views at both extrema; fixed poses use four views once.
                if t in (0,length*.25):
                    visible=[p for (o,_,_),p in zip(meshes,expected_parts) if not o.hide_render];points=np.concatenate(visible)@np.array(root_rotation).T;low=points.min(axis=0);high=points.max(axis=0);center=Vector(((low+high)*.5).tolist());cam=scene.camera;cam.data.type='ORTHO';cam.data.ortho_scale=max(1.25,float(np.max(high-low))*1.25)
                    for view,delta in [('front',(0,-5,0)),('left',(5,0,0)),('back',(0,5,0)),('right',(-5,0,0))]:
                        cam.location=center+Vector(delta);cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();path=dest/(case+'-'+str(round(t,4))+'-'+view+'.png');scene.render.filepath=str(path);bpy.ops.render.render(write_still=True);captures.append(str(path.relative_to(out)))
                frame+=1
            report.append(dict(case=case,source=filename,loop_source=loopname,duration_seconds=length,numerical_samples=len(alltimes),native_pose_checkpoints=len(checkpoints),maximum_skinning_error_mm=maximum,captures=captures))
            print('FARMING_CASE',name,case,len(alltimes),maximum,flush=True)
        scene.frame_start=1;scene.frame_end=frame-1;scene.frame_set(1)
        bpy.data.libraries.write(str(out/(name.lower()+'-special-farming.blend')),{scene},fake_user=True,compress=True)
        result=dict(character=name,cases=report,game_run=False,scope='All nine authored farming/bed pose branches; installed mesh, every authored key and midpoint plus 24 Hz; native skin checkpoints and four-view captures.',limitations='No actual world/bed/corpse placement, collision, target-dependent player hand fitting or terrain contact acceptance. Root world offsets are excluded from the isolated mesh renders.',mesh_sha256=manifest['sha256'])
        (dest/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        manifest['special_farming_review']=str((dest/'report.json').relative_to(out));manifest['special_farming_case_count']=len(report)
        (out/'runtime-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    finally:bpy.context.window.scene=previous

if __name__=='__main__':
    for name in ('Merchant','Engineer','Survivor'):run(name)
