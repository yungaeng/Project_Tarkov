"""Read-only audit of installed clothing geometry, weapon parts and sight openings."""
from pathlib import Path
import hashlib,json,math,struct
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'.build/wardrobe-sights-20261202'
def digest(b):return hashlib.sha256(b).hexdigest()
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def hit(origin,direction,tri):
    a,b,c=tri;e1=sub(b,a);e2=sub(c,a);p=cross(direction,e2);det=dot(e1,p)
    if abs(det)<1e-13:return None
    inv=1/det;t=sub(origin,a);u=dot(t,p)*inv
    if u<0 or u>1:return None
    q=cross(t,e1);v=dot(direction,q)*inv
    if v<0 or u+v>1:return None
    distance=dot(e2,q)*inv
    return distance if distance>0 else None
def obj(path):
    points=[];uvs=[];normals=[];triangles=[];groups=set();name=''
    for line in path.read_text().splitlines():
        s=line.split()
        if not s:continue
        if s[0]=='o':name=s[1];groups.add(name)
        elif s[0] in ('v','vt','vn'):
            values=tuple(map(float,s[1:]));assert all(math.isfinite(v) for v in values)
            {'v':points,'vt':uvs,'vn':normals}[s[0]].append(values)
        elif s[0]=='f':
            indices=[]
            for token in s[1:]:
                fields=token.split('/');index=int(fields[0])-1;assert 0<=index<len(points);indices.append(index)
                if len(fields)>1 and fields[1]:assert 0<int(fields[1])<=len(uvs)
                if len(fields)>2 and fields[2]:assert 0<int(fields[2])<=len(normals)
            for i in range(1,len(indices)-1):triangles.append((name,[points[j] for j in (indices[0],indices[i],indices[i+1])]))
    assert points and triangles
    return points,triangles,groups
def run():
    wardrobe=json.loads((ROOT/'Assets/ArtSource/Characters/SixHead/wardrobe-manifest.json').read_text())
    characters=[]
    for c in wardrobe['characters']:
        role=c['role'];base=(OUT/'before-wardrobe'/(role+'.mesh')).read_bytes();current=(ROOT/'Assets/Models/Player'/role/'character.mesh').read_bytes()
        assert digest(base)==c['before_sha256'] and digest(current)==c['after_sha256']
        nj,nv,ni=struct.unpack_from('<III',current,8);offset=20
        for _ in range(nj):n,=struct.unpack_from('<I',current,offset);offset+=4+n+16
        assert base[20:offset]==current[20:offset]
        original_count=c['base_vertices_preserved'];edited=[]
        for i in range(original_count):
            old=base[offset+i*68:offset+(i+1)*68];new=current[offset+i*68:offset+(i+1)*68]
            assert old[24:]==new[24:], 'Body UVs, weights or tags changed'
            if old[:12]!=new[:12]:
                a=struct.unpack('<3f',old[:12]);b=struct.unpack('<3f',new[:12])
                assert role not in ('KoreanSurvivor','GoldenMerchant') and 119<a[1]<146 and a[2]>10.5 and abs(a[0])<22
                assert a[:2]==b[:2] and 0<a[2]-b[2]<4
                edited.append(i)
        assert edited==c.get('chest_vertex_indices',[])
        for i in range(original_count):
            if base[offset+i*68+12:offset+i*68+24]!=current[offset+i*68+12:offset+i*68+24]:
                assert any(j in edited for j in range(i//3*3,i//3*3+3)), 'Normals changed outside the requested chest faces'
        counts={}
        for i in range(nv):
            v=struct.unpack_from('<8f4I4fI',current,offset+i*68)
            assert all(math.isfinite(n) for n in v[:8]+v[12:16]) and abs(sum(v[12:16])-1)<.001
            assert all(j<nj for j in v[8:12]);counts[v[16]]=counts.get(v[16],0)+1
        expected=(0,1,2,8) if role=='GoldenMerchant' else (0,1,2,3,4,6,7,8,10)
        assert all(counts.get(t,0)>0 for t in expected)
        if role=='GoldenMerchant':assert not any(counts.get(t,0) for t in (6,7))
        assert all((ROOT/'Assets/Models/Player'/role/name).is_file() for name in ('character.mesh','character.png','equipment.png','surface.coverage'))
        assert len(current)==offset+nv*68+ni*4
        for index in struct.unpack_from('<'+'I'*ni,current,offset+nv*68):assert index<nv
        characters.append(dict(role=role,outside_requested_chest_preserved=True,chest_vertices_softened=len(edited),tag_vertices=counts,missing=[]))
    manifest=json.loads((ROOT/'Assets/ArtSource/Weapons/ServiceSights/manifest.json').read_text())
    weapons=[]
    for kind,parts in [('K2',['Rifle','Magazine','Bolt','MuzzleFlash']),('K5',['Pistol','PistolSlide','PistolMagazine','PistolMuzzleFlash'])]:
        tris=[];groups=set()
        for part in parts:
            path=ROOT/'Assets/Models/Weapons'/(part+'.obj');assert digest(path.read_bytes())==manifest['files'][part]
            _,t,g=obj(path);groups|=g
            if not part.endswith('MuzzleFlash'):tris+=t
        rear=manifest['sights'][kind]['rear'];front=manifest['sights'][kind]['front'];delta=sub(front,rear);length=math.sqrt(dot(delta,delta));direction=tuple(v/length for v in delta)
        origin=tuple(rear[i]-direction[i]*.18+(0.00005 if i==1 else 0) for i in range(3))
        blocked=[]
        for name,tri in tris:
            distance=hit(origin,direction,tri)
            if distance is not None and distance<length+.18-.00001:blocked.append(name)
        assert not blocked,(kind,blocked)
        post='K2_Front_post' if kind=='K2' else 'K5_Front_post'
        post_points=[p for name,tri in tris if name==post for p in tri]
        assert abs(max(p[1] for p in post_points)-front[1])<1e-7
        if kind=='K2':assert {'K2_Front_round_hood','K2_Rear_day_aperture','K2_Front_green_marker'}<=groups
        else:
            assert {'K5_Rear_notch_shoulder_-1','K5_Rear_notch_shoulder_1','K5_Slide_roof_front'}<=groups
            assert not any(n.startswith(('Safety_lever','Selector_pin')) for n in groups), 'Removed pistol lugs reappeared'
        weapons.append(dict(model=kind,parts=parts,clear_sight_passage=True,front_tip_matches_ads=True))
    handle,_,_=obj(ROOT/'Assets/Models/Weapons/Bolt.obj')
    assert sum(p[0] for p in handle)/len(handle)<0, 'K2 charging handle must appear on screen-right when looking along +Z'
    world=[]
    for name in ('WorldRifle','WorldRifleInsertedMagazine','WorldMagazine','WorldPistol','WorldPistolInsertedMagazine','WorldPistolMagazine'):
        points,triangles,_=obj(ROOT/'Assets/Models/Items'/(name+'.obj'));world.append(dict(name=name,triangles=len(triangles)))
        if name in ('WorldRifle','WorldMagazine','WorldPistol','WorldPistolMagazine'):assert min(p[1] for p in points)>=-.20001
    assert 'Assets\\Models\\Player\\*\\equipment.png' in (ROOT/'Project_Tarkov/src/Project_Tarkov.vcxproj').read_text(encoding='utf-8-sig')
    report=dict(characters=characters,weapons=weapons,world=world,missing_meshes=[],scope='Installed geometry, palette references, body preserved outside requested chest edit, open sight line and build asset-copy rule')
    (OUT/'asset-audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':run()
