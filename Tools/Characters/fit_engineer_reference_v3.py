"""Reference proportion pass, continuous elbows, faceted long hair, removable glasses."""
import bpy, math, os, json, bmesh
from mathutils import Vector

OUT=r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\FacilitiesEngineer\BaseBody'
BASE=os.path.join(OUT,'engineer-base-apose-v2.blend')
scene=bpy.context.scene
names=['Engineer_BaseBody_A','Eye_R','Eye_L','Iris-1','Iris1','Catchlight-1','Catchlight1','Brow-1','Brow1','Mouth opening']
if bpy.data.filepath==BASE:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'engineer-base-reference-v3.blend'))
with bpy.data.libraries.load(BASE,link=False) as (src,dst):dst.objects=list(names)
for name,loaded in zip(names,dst.objects):
    ob=bpy.data.objects[name];ob.data=loaded.data.copy();ob.matrix_world=loaded.matrix_basis.copy()
    bpy.data.objects.remove(loaded,do_unlink=True)
body=bpy.data.objects['Engineer_BaseBody_A']

def collection(name):
    c=bpy.data.collections.get(name)
    if c:
        for o in list(c.objects):bpy.data.objects.remove(o,do_unlink=True)
    else:c=bpy.data.collections.new(name);scene.collection.children.link(c)
    return c

haircol=collection('04_HAIR_LOW_POLY');glasscol=collection('05_GLASSES_REMOVABLE')

def mat(name,col,rough=.7):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*col,1)
    n=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');n.inputs['Base Color'].default_value=(*col,1);n.inputs['Roughness'].default_value=rough
    return m

clay=mat('V3 seamless warm grey mannequin',(.66,.63,.57))
skin=mat('V3 face warm peach',(.94,.66,.45))
hairm=[mat('V3 hair dark chestnut',(.105,.061,.043)),mat('V3 hair mid chestnut',(.132,.078,.055)),mat('V3 hair highlight',(.16,.096,.067))]
frame=mat('V3 glasses dark bronze',(.065,.047,.032),.35)

# Undo the accidental torso deformation that reached the inner elbow vertices.
with bpy.data.libraries.load(os.path.join(OUT,'engineer-base-apose-v1.blend'),link=False) as (src,dst):dst.meshes=['GEO-body_female_stylized.001']
baseline=dst.meshes[0]
for v,orig in zip(body.data.vertices,baseline.vertices):
    if abs(orig.co.x)>.15 and .94<orig.co.z<1.29:v.co=orig.co
neighbors={v.index:[] for v in body.data.vertices}
for e in body.data.edges:
    a,b=e.vertices;neighbors[a].append(b);neighbors[b].append(a)
for _ in range(5):
    coords=[v.co.copy() for v in body.data.vertices]
    for v in body.data.vertices:
        x,y,z=coords[v.index]
        w=.38*math.exp(-((abs(x)-.232)/.055)**2-((z-1.095)/.07)**2)
        if w>.015:
            avg=sum((coords[i] for i in neighbors[v.index]),Vector())/len(neighbors[v.index])
            v.co=coords[v.index].lerp(avg,w)

# The reference's head is smaller relative to the full body than the base library head.
def head_fit(p):
    p=Vector(p);w=max(0,min(1,(p.z-1.285)/.035));f=1-.17*w
    return Vector((p.x*f,-.02+(p.y+.02)*f,1.30+(p.z-1.30)*f))

for name in names:
    ob=bpy.data.objects[name]
    inv=ob.matrix_world.inverted()
    for v in ob.data.vertices:
        world=ob.matrix_world@v.co
        if name.startswith('Iris'):
            sign=-1 if name.endswith('-1') else 1
            dx=(world.x-sign*.04378)*1.18;dz=(world.z-1.46703124)*1.12
            world.x=sign*.04378+dx;world.z=1.46703124+dz
            world.y=-.0804038867-math.sqrt(max(.00001,.0384**2-dx*dx-dz*dz))-.0007
        torso_or_leg=(world.z<1.0 and abs(world.x)<.22) or (1.0<=world.z<1.29 and abs(world.x)<.15)
        if name==names[0] and torso_or_leg:
            world.x*=1-.23*math.exp(-((world.z-.88)/.18)**2)
            world.y*=1-.08*math.exp(-((world.z-.88)/.16)**2)
        v.co=inv@head_fit(world)
    ob.data.update()

body.data.materials.clear();body.data.materials.append(clay);body.data.materials.append(skin)
for p in body.data.polygons:
    p.material_index=int(sum(body.data.vertices[i].co.z for i in p.vertices)/len(p.vertices)>1.315)
    # Continuous normals over elbows retain the surrounding low-poly surface.
    cx=sum(abs(body.data.vertices[i].co.x) for i in p.vertices)/len(p.vertices)
    cz=sum(body.data.vertices[i].co.z for i in p.vertices)/len(p.vertices)
    p.use_smooth=(cz>1.315) or (.15<cx and 1.0<cz<1.29)

def mesh(name,vs,fs,col,mats,idx=None):
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
    ob=bpy.data.objects.new(name,me);col.objects.link(ob)
    for m in mats:me.materials.append(m)
    if idx:
        for p,k in zip(me.polygons,idx):p.material_index=k%len(mats)
    return ob

# All hair control points are authored around the original head then transformed together.
def lock(name,pts,widths,depths,phase=0):
    if len(pts)>=6:
        controls=[Vector(p) for p in pts];newpts=[];neww=[];newd=[]
        for j in range(len(pts)-1):
            p0=controls[max(0,j-1)];p1=controls[j];p2=controls[j+1];p3=controls[min(len(pts)-1,j+2)]
            for t in [0,.5]:
                newpts.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t*t*t))
                neww.append(widths[j]*(1-t)+widths[j+1]*t);newd.append(depths[j]*(1-t)+depths[j+1]*t)
        pts=newpts+[controls[-1]];widths=neww+[widths[-1]];depths=newd+[depths[-1]]
    vs=[];N=6
    for j,p in enumerate(pts):
        for i in range(N):
            a=2*math.pi*i/N+math.pi/6+.14*math.sin(j*1.8+phase)
            vs.append(head_fit(Vector(p)+Vector((widths[j]*math.cos(a),depths[j]*math.sin(a),0))))
    fs=[tuple(reversed(range(N)))];idx=[0]
    for j in range(len(pts)-1):
        for i in range(N):
            a=j*N+i;b=j*N+(i+1)%N;c=(j+1)*N+(i+1)%N;d=(j+1)*N+i
            if (i+j)%2:
                fs.extend([(a,b,c),(a,c,d)]);idx.extend([(i+j+phase)%3,(i+j+phase+1)%3])
            else:fs.append((a,b,c,d));idx.append((i+j+phase)%3)
    fs.append(tuple((len(pts)-1)*N+i for i in range(N)));idx.append(0)
    return mesh(name,vs,fs,haircol,hairm,idx)

# Scalp cap follows the skull, open at the face and extended down the back.
vs=[];fs=[];idx=[];N=16;R=6
for j in range(R):
    for i in range(N):
        phi=2*math.pi*i/N;front=max(0,-math.sin(phi));back=max(0,math.sin(phi))
        limit=1.72-.43*front+.48*back
        theta=.035+(limit-.035)*j/(R-1)
        x=.130*math.sin(theta)*math.cos(phi);y=-.019+.129*math.sin(theta)*math.sin(phi);z=1.49+.155*math.cos(theta)
        vs.append(head_fit((x,y,z)))
for j in range(R-1):
    for i in range(N):
        a=j*N+i;b=j*N+(i+1)%N;c=(j+1)*N+(i+1)%N;d=(j+1)*N+i
        if (i+j)%3==0:fs.extend([(a,b,c),(a,c,d)]);idx.extend([1,2])
        else:fs.append((a,b,c,d));idx.append((i+j)%3)
fs.append(tuple(reversed(range(N))));idx.append(1)
mesh('Hair scalp - fitted faceted cap',vs,fs,haircol,hairm,idx)

# Layered long locks: broad volumes rather than thin strands or repeated cones.
for i in range(9):
    u=(i-4)/4;xx=.108*u;yy=.063+.052*(1-u*u)
    z0=1.57-.035*abs(u);zend=.925+.095*abs(u)+.030*math.sin(i*1.8)
    pts=[(xx*.65,yy*.5,z0),(xx+.012*math.sin(i),yy+.008,1.46),(xx+.025*math.sin(i+.5),yy+.045,1.32),(xx-.028*math.cos(i+.3),yy+.014,1.19),(xx+.030*math.sin(i+.7),yy+.052,1.07),(xx-.020*math.cos(i),yy+.005,zend)]
    lock('Hair rear long lock %02d'%i,pts,[.026,.036,.034,.029,.022,.0015],[.022,.029,.026,.024,.018,.0015],i)
# Broad diagonal layers sweep from the crown into the long back locks.
for sign in [-1,1]:
    for k in range(2):
        pts=[(sign*.025,.028+k*.022,1.627-k*.025),(sign*.082,.090+k*.022,1.565-k*.025),(sign*.108,.137+k*.018,1.465-k*.035),(sign*.060,.163+k*.016,1.372-k*.025),(sign*.012,.156+k*.012,1.305-k*.04)]
        lock('Hair crown diagonal layer %d %d'%(sign,k),pts,[.012,.036,.043,.029,.0015],[.010,.020,.024,.019,.001],k)
for sign in [-1,1]:
    for i in range(3):
        x=sign*(.105+i*.014);y=-.080+i*.060
        pts=[(sign*.082,y,1.59),(x,y-.015,1.47),(x+sign*(.032+.005*i),y-.025,1.37-i*.013),(x+sign*.006,y+.025,1.275-i*.018),(x+sign*(.044+.005*i),y-.015,1.185-i*.01),(x+sign*.010,y+.034,1.09-i*.014),(x+sign*.036,y+.006,1.025-i*.01),(x-sign*.008,y+.020,.94+i*.055)]
        lock('Hair side cascade %d %d'%(sign,i),pts,[.022,.029,.025,.023,.022,.019,.014,.001],[.018,.024,.022,.020,.021,.017,.012,.001],i)
# Swept fringe leaves both eye openings unobscured.
bangs=[([(.025,-.075,1.631),(-.014,-.127,1.59),(-.055,-.145,1.535),(-.084,-.139,1.480)],[.012,.033,.025,.0015]),
       ([(-.012,-.075,1.631),(.031,-.132,1.582),(.064,-.147,1.538),(.084,-.139,1.495)],[.011,.028,.020,.0015]),
       ([(-.018,-.085,1.622),(-.018,-.144,1.574),(-.008,-.153,1.533),(.010,-.151,1.497)],[.011,.020,.014,.001]),
       ([(.067,-.070,1.609),(.092,-.114,1.55),(.105,-.124,1.482),(.095,-.123,1.433)],[.027,.027,.021,.0015]),
       ([(-.072,-.067,1.608),(-.099,-.11,1.55),(-.11,-.12,1.48),(-.099,-.117,1.423)],[.026,.027,.021,.0015])]
for i,(pts,w) in enumerate(bangs):
    pts[0]=(pts[0][0],-.055,1.635-.42*abs(pts[0][0]));w[0]=.011
    lock('Hair fringe %d'%i,pts,w,[.010,.018,.013,.001],i)
lock('Hair ahoge',[(.008,-.015,1.635),(.014,-.012,1.684),(-.024,-.01,1.704),(-.066,-.009,1.69),(-.087,-.008,1.678)],[.010,.009,.008,.005,.0007],[.007,.006,.005,.003,.0007])

# Lens-free round frame preserves clear eye visibility in both viewport and game.
def tube(name,pts,r=.0015,closed=False):
    vs=[];fs=[];N=6
    for j,p in enumerate(pts):
        tangent=Vector(pts[(j+1)%len(pts)])-Vector(pts[j-1 if j else (len(pts)-1 if closed else 0)])
        if tangent.length<1e-6:tangent=Vector((1,0,0))
        tangent.normalize();axis=tangent.cross(Vector((0,1,0)))
        if axis.length<.01:axis=tangent.cross(Vector((0,0,1)))
        axis.normalize();other=tangent.cross(axis).normalized()
        for i in range(N):vs.append(Vector(p)+r*(axis*math.cos(2*math.pi*i/N)+other*math.sin(2*math.pi*i/N)))
    for j in range(len(pts) if closed else len(pts)-1):
        for i in range(N):fs.append((j*N+i,j*N+(i+1)%N,((j+1)%len(pts))*N+(i+1)%N,((j+1)%len(pts))*N+i))
    return mesh(name,vs,fs,glasscol,[frame])

for sign in [-1,1]:
    pts=[head_fit((sign*.046+.036*math.cos(2*math.pi*i/32),-.160+.006*abs(math.cos(2*math.pi*i/32)),1.461+.035*math.sin(2*math.pi*i/32))) for i in range(32)]
    tube('Glasses round rim '+str(sign),pts,.0013,True)
    tube('Glasses temple '+str(sign),[head_fit(p) for p in [(sign*.082,-.154,1.47),(sign*.102,-.09,1.47),(sign*.113,-.025,1.465),(sign*.11,.008,1.448)]],.0014)
tube('Glasses bridge',[head_fit(p) for p in [(-.010,-.160,1.465),(0,-.163,1.470),(.010,-.160,1.465)]],.0013)

body['revision']='v3 reference: smaller proportional head, seamless clay body, continuous elbows, long faceted hair, separate round glasses.'
body['reference']=r'C:\Users\kys10\AppData\Local\Temp\codex-clipboard-439c0c2c-cf0e-4b0e-a2d5-4ac28f730657.png'
body['equipment_visibility']='Hide 05_GLASSES_REMOVABLE to unequip glasses instantly.'
scene.camera.data.ortho_scale=1.80;scene.camera.location=(0,-4,.81);scene.camera.rotation_euler=(Vector((0,0,.81))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=800;scene.render.resolution_y=1100;scene.display.shading.show_cavity=False
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'engineer-base-reference-v3.blend'))
print('Saved reference v3, including elbow repair, smaller head, long hair and glasses.')
