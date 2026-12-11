"""Offline unarmed walk and corpse-search poses, following SkeletalAnimation.cpp.

Uses the shipped GLB take and .anim channels, not invented combat substitutes.
World corpse placement/contact IK is outside this asset-only review.
"""
import json, struct, math
from bisect import bisect_right
from mathutils import Matrix, Vector, Quaternion

def merchant_motion_sampler(root, nodes, locals_, bind):
    path=root/'Assets/Animations/Characters/Imported/Quaternius/UAL1_Standard.glb'
    raw=path.read_bytes(); count=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+count]); start=20+count
    size,kind=struct.unpack_from('<II',raw,start); binary=raw[start+8:start+8+size]
    def accessor(index):
        a=doc['accessors'][index];v=doc['bufferViews'][a['bufferView']]
        assert a['componentType']==5126
        width={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
        offset=v.get('byteOffset',0)+a.get('byteOffset',0);stride=v.get('byteStride',width*4)
        return [struct.unpack_from('<'+'f'*width,binary,offset+i*stride) for i in range(a['count'])]
    def quat(v):return Quaternion((v[3],v[0],v[1],v[2])).normalized()
    source=doc['nodes'];parents={c:i for i,n in enumerate(source) for c in n.get('children',[])}
    order=[]
    def visit(i):
        order.append(i)
        for c in source[i].get('children',[]):visit(c)
    for i in range(len(source)):
        if i not in parents:visit(i)
    rest={}
    for i,n in enumerate(source):
        assert 'matrix' not in n,'Explicit GLB matrix requires decomposition'
        rest[i]=(Vector(n.get('translation',(0,0,0))),quat(n.get('rotation',(0,0,0,1))),Vector(n.get('scale',(1,1,1))))
    def globals_(local):
        result=[]
        for i,n in enumerate(nodes):result.append((result[n['parent']] if n['parent']>=0 else Matrix.Identity(4))@local[i])
        return result
    def src_globals(t=None):
        result={}
        for i in order:
            p,q,s=rest[i];p=p.copy();q=q.copy();s=s.copy()
            for channel in tracks.get(i,[]) if t is not None else []:
                kind,times,values,interp=channel;j=max(0,min(len(times)-2,bisect_right(times,t)-1))
                a=0 if len(times)==1 else max(0,min(1,(t-times[j])/(times[j+1]-times[j])))
                if interp=='STEP':a=0
                value=values[j] if len(times)==1 else (values[j].slerp(values[j+1],a) if kind=='rotation' else values[j].lerp(values[j+1],a))
                if kind=='translation':p=value
                elif kind=='rotation':q=value
                else:s=value
            result[i]=(result[parents[i]] if i in parents else Matrix.Identity(4))@Matrix.LocRotScale(p,q,s)
        return result
    take=next(a for a in doc['animations'] if a['name']=='Walk_Loop');tracks={};duration=0
    for channel in take['channels']:
        sampler=take['samplers'][channel['sampler']];kind=channel['target']['path'];times=[v[0] for v in accessor(sampler['input'])]
        interp=sampler.get('interpolation','LINEAR');assert interp in ('LINEAR','STEP')
        values=[quat(v) if kind=='rotation' else Vector(v) for v in accessor(sampler['output'])]
        tracks.setdefault(channel['target']['node'],[]).append((kind,times,values,interp));duration=max(duration,times[-1])
    def canonical(n):
        center={'pelvis':'Hips','spine_01':'Spine','spine_02':'Spine1','spine_03':'Spine2','neck_01':'Neck','head':'Head'}
        if n in center:return center[n]
        limb={'clavicle':'Shoulder','upperarm':'Arm','lowerarm':'ForeArm','hand':'Hand','thigh':'UpLeg','calf':'Leg','foot':'Foot','ball':'ToeBase'}
        for suffix,side in [('_l','Left'),('_r','Right')]:
            if not n.endswith(suffix):continue
            stem=n[:-2]
            if stem in limb:return side+limb[stem]
            for f in ('thumb','index','middle','ring','pinky'):
                for j in range(1,4):
                    if stem==f+'_0'+str(j):return side+'Hand'+f.title()+str(j)
        return n
    ids={n['name']:i for i,n in enumerate(nodes)};mapping={ids[canonical(n.get('name',''))]:i for i,n in enumerate(source) if canonical(n.get('name','')) in ids}
    assert len(mapping)>=20
    sr=src_globals();source_rest={i:g.to_quaternion().normalized() for i,g in sr.items()}
    inverse_root=bind[0].inverted();target_rest=[(inverse_root@g).to_quaternion().normalized() for g in bind]
    children={'Hips':'Spine','Spine':'Spine1','Spine1':'Spine2','Spine2':'Neck','Neck':'Head'}
    for side in ('Left','Right'):
        children.update({side+a:side+b for a,b in [('Shoulder','Arm'),('Arm','ForeArm'),('ForeArm','Hand'),('Hand','HandMiddle1'),('UpLeg','Leg'),('Leg','Foot'),('Foot','ToeBase')]})
    for i,j in mapping.items():
        c=ids.get(children.get(nodes[i]['name']))
        if c is None or c not in mapping:continue
        a=(inverse_root@bind[c]).translation-(inverse_root@bind[i]).translation;b=sr[mapping[c]].translation-sr[j].translation
        if min(a.length,b.length)>1e-5:target_rest[i]=(a.rotation_difference(b)@target_rest[i]).normalized()
    def retarget(t):
        sg=src_globals(t);global_q=[];out=[]
        for i,n in enumerate(nodes):
            p,q,s=locals_[i].decompose();parent=global_q[n['parent']] if n['parent']>=0 else inverse_root.to_quaternion()
            if i in mapping:
                j=mapping[i];desired=sg[j].to_quaternion().normalized()@source_rest[j].conjugated()@target_rest[i]
                q=(parent.conjugated()@desired).normalized()
            global_q.append((parent@q).normalized());out.append(Matrix.LocRotScale(p,q,s))
        return out
    frame_count=min(18000,max(2,math.ceil(duration*30)+1));walk=[retarget(duration*i/(frame_count-1)) for i in range(frame_count)]
    def motion_file(name):
        result={}
        for line in (root/'Assets/Animations/Characters'/name).read_text().splitlines():
            fields=line.split('#')[0].split()
            if len(fields)==8:result.setdefault(fields[0],[]).append(tuple(map(float,fields[1:])))
        return result
    base_tracks=motion_file('CorpseLoot.anim');search_tracks=motion_file('CorpseSearch.anim')
    def apply(local,channels,t):
        result=[m.copy() for m in local]
        for name,keys in channels.items():
            if name not in ids:continue
            keys=sorted(keys);j=max(0,min(len(keys)-2,bisect_right([k[0] for k in keys],t)-1));a=0 if len(keys)==1 else max(0,min(1,(t-keys[j][0])/(keys[j+1][0]-keys[j][0])));a=a*a*(3-2*a)
            v=keys[j][1:] if len(keys)==1 else [x*(1-a)+y*a for x,y in zip(keys[j][1:],keys[j+1][1:])]
            p,q,s=result[ids[name]].decompose();r=Quaternion((0,0,1),math.radians(v[5]))@Quaternion((0,1,0),math.radians(v[4]))@Quaternion((1,0,0),math.radians(v[3]))
            result[ids[name]]=Matrix.LocRotScale(p+Vector(v[:3]),(q@r).normalized(),s)
        return result
    from review_special_farming import Poses
    base=Poses(nodes,locals_,bind).prepare(base_tracks,'waist');base_global=globals_(base)
    def sample(clip,time):
        if clip=='unarmed walk':
            f=(time%duration)/duration*(frame_count-1);i=min(frame_count-2,int(f));a=f-i;local=[]
            for m,n in zip(walk[i],walk[i+1]):
                p,q,s=m.decompose();pp,qq,ss=n.decompose();local.append(Matrix.LocRotScale(p.lerp(pp,a),q.slerp(qq,a),s.lerp(ss,a)))
            return globals_(local)
        local=apply(base,search_tracks,time);animated=globals_(local)
        for name in ('LeftUpLeg','RightUpLeg'):
            i=ids[name];local[i]=animated[nodes[i]['parent']].inverted()@base_global[i]
        animated=globals_(local)
        for side in ('Left','Right'):
            for part in ('UpLeg','Leg','Foot','ToeBase'):
                i=ids[side+part];assert max(abs(a-b) for ra,rb in zip(animated[i],base_global[i]) for a,b in zip(ra,rb))<.0001
        return animated
    return sample
