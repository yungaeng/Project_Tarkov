"""Local proportions and feminine mannequin silhouette pass on the existing mesh."""
import bpy, os, math, bmesh, json
from mathutils import Vector,Quaternion

ROOT=r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\FacilitiesEngineer'
OUT=os.path.join(ROOT,'BodyFit');os.makedirs(OUT,exist_ok=True)
scene=bpy.context.scene;body=bpy.data.objects['Engineer_BaseBody_A']
with bpy.data.libraries.load(os.path.join(ROOT,'BaseBody','engineer-base-reference-v3.blend'),link=False) as (src,dst):dst.objects=['Engineer_BaseBody_A']
original=dst.objects[0];body.data=original.data.copy();body.matrix_world=original.matrix_basis.copy();bpy.data.objects.remove(original,do_unlink=True)

def g(v,c,w):return math.exp(-((v-c)/w)**2)
def smooth(t):
    t=max(0,min(1,t));return t*t*(3-2*t)

def interpolate(x,knots):
    # Monotone cubic Hermite interpolation; no abrupt ring or joint boundaries.
    if x<=knots[0][0]:return knots[0][1]+x-knots[0][0]
    if x>=knots[-1][0]:return knots[-1][1]+x-knots[-1][0]
    ds=[(knots[i+1][1]-knots[i][1])/(knots[i+1][0]-knots[i][0]) for i in range(len(knots)-1)]
    slopes=[ds[0]]+[2*ds[i-1]*ds[i]/(ds[i-1]+ds[i]) if ds[i-1]*ds[i]>0 else 0 for i in range(1,len(ds))]+[ds[-1]]
    for i in range(len(knots)-1):
        if knots[i][0]<=x<=knots[i+1][0]:
            a,b=knots[i],knots[i+1];h=b[0]-a[0];t=(x-a[0])/h
            return (2*t**3-3*t*t+1)*a[1]+(t**3-2*t*t+t)*h*slopes[i]+(-2*t**3+3*t*t)*b[1]+(t**3-t*t)*h*slopes[i+1]

length=[(0,0),(.10,.10),(.46,.515),(.775,.825),(.99,1.01),(1.25,1.25),(1.315,1.315)]
arm_z=[(.70,.70),(.72,.72),(.87,.890),(1.09,1.020),(1.25,1.25),(1.30,1.30)]
old_centers=[(.70,.35),(.72,.35),(.87,.340),(1.09,.232),(1.25,.14),(1.30,.11)]
new_centers=[(.70,.300),(.72,.300),(.87,.277),(1.09,.214),(1.25,.134),(1.30,.11)]
inv=body.matrix_world.inverted()
for v in body.data.vertices:
    old=body.matrix_world@v.co;x,y,z=old;side=1 if x>=0 else -1;ax=abs(x)
    arm=smooth((ax-(.125+.12*max(0,1.25-z)))/.05)*(1-smooth((z-1.27)/.045))
    limb=old.copy()
    if arm>0:
        limb.z=interpolate(z,arm_z)
        limb.x=side*(interpolate(z,new_centers)+(ax-interpolate(z,old_centers))*.94)
    fitted=old.copy()
    if z<1.315:
        fitted.z=interpolate(z,length)
        torso=1-arm
        # Narrow the ribcage, soften the waist, preserve shoulder attachments.
        fitted.x*=1-.065*g(z,1.17,.105)-.095*g(z,.995,.075)
        # Controlled hip width and a softer upper-thigh contour.
        fitted.x*=1+.040*g(z,.875,.090)
        if z<.82:
            legcenter=.090
            shrink=.10*g(z,.67,.15)
            fitted.x=side*(legcenter+(abs(fitted.x)-legcenter)*(1-shrink)) if ax>.025 else fitted.x
        # Rounded chest surface replaces the planar pectoral shelf.
        chest=g(z,1.171,.065)*smooth((-y-.045)/.050)
        target=-.106-.025*g(ax,.052,.035)
        fitted.y=y+(target-y)*chest*.75
        # Two soft gluteal volumes with a gradual lumbar transition.
        rear=smooth((y-.005)/.055)
        fitted.y+=.036*g(z,.840,.095)*g(ax,.068,.070)*rear
        fitted.y+=.009*g(z,.905,.090)*rear
    v.co=inv@fitted.lerp(limb,arm)

# Local surface relaxation removes muscular/boxy ridges without replacing topology.
neighbors={v.index:[] for v in body.data.vertices}
for e in body.data.edges:
    a,b=e.vertices;neighbors[a].append(b);neighbors[b].append(a)
for _ in range(3):
    coords=[v.co.copy() for v in body.data.vertices]
    for v in body.data.vertices:
        x,y,z=coords[v.index]
        arm=smooth((abs(x)-(.125+.12*max(0,1.25-z)))/.05)
        w=(.16*g(z,1.16,.095)+.13*g(z,.73,.15)+.10*g(z,.91,.09))*(1-arm)
        if w>.02:
            average=sum((coords[i] for i in neighbors[v.index]),Vector())/len(neighbors[v.index])
            v.co=coords[v.index].lerp(average,w)
# Add one local ring subdivision to the posterior hip contour, then relax it.
# This rounds the silhouette itself, rather than relying only on smooth normals.
bm=bmesh.new();bm.from_mesh(body.data)
edges=[e for e in bm.edges if all(.79<v.co.z<1.02 and v.co.y>-.005 and abs(v.co.x)<.165 for v in e.verts)]
bmesh.ops.subdivide_edges(bm,edges=edges,cuts=1,use_grid_fill=True)
for _ in range(6):
    coords={v:v.co.copy() for v in bm.verts}
    for v in bm.verts:
        x,y,z=coords[v]
        weight=.34*g(z,.90,.11)*smooth((y+.005)/.045)
        if weight>.015 and .77<z<1.05 and abs(x)<.17:
            average=sum((coords[e.other_vert(v)] for e in v.link_edges),Vector())/len(v.link_edges)
            v.co=coords[v].lerp(average,weight)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(body.data);bm.free()
body.data.update()
for p in body.data.polygons:
    center=sum((body.data.vertices[i].co for i in p.vertices),Vector())/len(p.vertices)
    # Smooth curved chest, hips and thighs; retain the low-poly editable cage.
    p.use_smooth=True
body['proportion_pass']='Longer lower legs, higher pelvis, shorter torso, lowered elbows/wrists; soft ribcage/waist/chest/thighs; fuller posterior hips.'
body['rig_status']='No rig or skin weights; connected A-pose modeling base.'
for o in scene.objects:
    if o.type=='MESH':
        in_hair=any(c.name=='04_HAIR_LOW_POLY' for c in o.users_collection)
        if not in_hair:o.hide_set(False);o.hide_render=False
        o.select_set(o==body)
bpy.context.view_layer.objects.active=body
scene.camera.data.ortho_scale=1.80;scene.camera.location=(0,-4,.82);scene.camera.rotation_euler=(Vector((0,0,.82))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=800;scene.render.resolution_y=1100;scene.world.color=(1,1,1)
scene.display.shading.show_shadows=True
for w in bpy.context.window_manager.windows:
    if w.screen:
        for a in w.screen.areas:
            if a.type=='VIEW_3D':
                a.spaces.active.region_3d.view_location=Vector((0,0,.82));a.spaces.active.region_3d.view_distance=2.4;a.spaces.active.region_3d.view_rotation=Quaternion((1,0,0),1.57079632679);a.spaces.active.region_3d.view_perspective='ORTHO'
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,'engineer-bodyfit-v1.blend'))
print('Body proportions pass saved.')
