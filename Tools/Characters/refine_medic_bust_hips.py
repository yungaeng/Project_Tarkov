"""Local paired breast/glute correction using immutable orthographic body frames."""
import bpy,bmesh,numpy as np,math,json,hashlib
from pathlib import Path
ROOT=Path(r'F:\Git Repository\Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Hair'
MS=np.load(str(ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Bald/source_masks.npz'))
body=bpy.data.objects['Medic_Bald.FourViewLowPoly']
if body.get('before_volume_mesh') in bpy.data.meshes:body.data=bpy.data.meshes[body['before_volume_mesh']].copy()
old=np.array([v.co[:] for v in body.data.vertices])
backup=body.data.copy();backup.name='Medic.Body.BeforeBustHipCorrection';backup.use_fake_user=True
def span(name,py):
    cx,x0={'Left':(600,515),'Right':(1305,1220)}[name];row=MS[name][int(np.clip(round(py)-20,0,975))]
    xs=np.flatnonzero(row)+x0
    return ((xs[0]-cx)/550,(xs[-1]-cx)/550) if name=='Left' else ((cx-xs[-1])/550,(cx-xs[0])/550)
def depth(py):
    return np.mean([span('Left',py+d) for d in (-2,0,2)]+[span('Right',py+d) for d in (-2,0,2)],axis=0)
def radius(py):
    row=MS['Front'][int(np.clip(round(py)-20,0,975))];xs=np.flatnonzero(row)+50
    xs=xs[(xs>169)&(xs<389)]
    if py<385 and len(xs):
        groups=[g for g in np.split(xs,np.flatnonzero(np.diff(xs)>1)+1) if len(g)>2]
        if groups:xs=min(groups,key=lambda g:max(g[0]-279,279-g[-1],0))
    return max(.06,(xs[-1]-xs[0])/1100) if len(xs) else .12
def window(py,a,b,fade=15):
    return min(1,max(0,(py-a)/fade))*min(1,max(0,(b-py)/fade))
new=old.copy();regions={'bust':[],'hips':[]}
for i,(x,y,z) in enumerate(old):
    py=987-z*550
    if not 220<py<520 or abs(x)>.19:continue
    front,back=depth(py);cy=(front+back)/2;ry=(back-front)/2;rx=radius(py);u=np.clip(x/rx,-1,1)
    if 225<py<330 and y<cy and abs(x)<rx*1.02:
        w=window(py,225,330,20);peak=min(.057,rx*.49)
        pair=math.exp(-((abs(x)-peak)/.035)**2)
        # Compensate the ellipse attenuation at the two actual breast peaks.
        # The old field recessed the sternum without restoring those peaks.
        gain=ry*(1-math.sqrt(max(0,1-(peak/rx)**2)))
        target=cy-ry*math.sqrt(max(0,1-u*u))-gain*pair
        sternum=.014*math.sin(math.pi*(py-225)/105)**1.2*math.exp(-(x/.023)**2)
        target+=sternum
        new[i,1]=y+np.clip((target-y)*w,-.035,.035);regions['bust'].append(i)
    elif 385<py<520 and y>cy and abs(x)<rx*1.03:
        w=window(py,385,520,22);peak=min(.065,rx*.43)
        pair=math.exp(-((abs(x)-peak)/.045)**2)
        gain=ry*(1-math.sqrt(max(0,1-(peak/rx)**2)))
        target=cy+ry*math.sqrt(max(0,1-u*u))+gain*pair
        target-=.010*math.sin(math.pi*(py-385)/135)**1.2*math.exp(-(x/.015)**2)
        new[i,1]=y+np.clip((target-y)*w,-.035,.035);regions['hips'].append(i)
for v,p in zip(body.data.vertices,new):v.co=p
body.data.update();bm=bmesh.new();bm.from_mesh(body.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(body.data);bm.free()
body['bust_hips_correction']='Paired anterior/posterior volumes fitted to immutable lateral source curves. Frontal/rear x/z positions and topology unchanged.'
body['before_volume_mesh']=backup.name
audit={'vertices':len(old),'regions':{k:len(v) for k,v in regions.items()},'front_rear_vertex_coordinates_preserved':bool(np.array_equal(old[:,[0,2]],new[:,[0,2]])),
       'max_depth_change_mm':float(np.max(abs(new[:,1]-old[:,1]))*1000),'reference_frames_changed':False}
(OUT/'body-bust-hips-correction.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-body-bust-hips-corrected.blend'))
print('LOCAL_BODY_CORRECTION',json.dumps(audit))
