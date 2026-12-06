import bpy,bmesh,numpy as np,json,hashlib
from pathlib import Path
ROOT=Path(r'F:\Git Repository\Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Hair'
S=bpy.context.scene;hair=bpy.data.objects.get('Medic.Hair') or bpy.data.objects['Medic.Hair.SeparateLowPoly']
body=bpy.data.objects.get('Medic_Bald.FourViewLowPoly')
im=next(i for i in bpy.data.images if i.name=='04_medic_hair_v2.png');P=np.array(im.pixels[:],dtype=np.float32).reshape(724,2172,4)[::-1]
def save(name,a):
    h,w=a.shape[:2];i=bpy.data.images.new(name,width=w,height=h,alpha=True);i.pixels.foreach_set(np.ascontiguousarray(a[::-1]).ravel());i.filepath_raw=str(OUT/name);i.file_format='PNG';i.save()
S.render.engine='BLENDER_WORKBENCH';S.render.resolution_x=900;S.render.resolution_y=900;S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG';S.render.film_transparent=True
S.display.shading.color_type='MATERIAL';S.display.shading.light='STUDIO';S.display.shading.show_cavity=True
panels=[]
for name,cx in [('Front',296),('Left',832.5),('Back',1367),('Right',1887.5)]:
    S.camera=bpy.data.objects['Medic.Hair.Review.'+name];S.render.filepath=str(OUT/('mounted-'+name.lower()+'.png'))
    bpy.ops.render.render(write_still=True)
    img=bpy.data.images.load(S.render.filepath,check_existing=False);ren=np.array(img.pixels[:],dtype=np.float32).reshape(900,900,4)[::-1]
    yy,xx=np.indices((900,900));sx=np.clip(np.rint(cx+(xx-450)*.68).astype(int),0,2171);sy=np.clip(np.rint(325+(yy-450)*.68).astype(int),0,723)
    ref=P[sy,sx].copy();ref[:,:,:3]=ref[:,:,:3]*ref[:,:,3:4]+.14*(1-ref[:,:,3:4]);ref[:,:,3]=1
    actual=ren.copy();actual[:,:,:3]=ren[:,:,:3]*ren[:,:,3:4]+.14*(1-ren[:,:,3:4]);actual[:,:,3]=1
    overlay=actual.copy();ink=(P[sy,sx,3]>.5)&(P[sy,sx,:3].mean(2)<.4)
    overlay[ink,:3]=overlay[ink,:3]*.25+np.array([.08,.58,.75])*.75
    save('overlay-hair-'+name.lower()+'.png',overlay)
    panels.append(np.concatenate([ref,actual],axis=1))
save('hair-fourview-source-vs-mounted.png',np.concatenate(panels,axis=0))
for name in ['ThreeQuarter','Top']:
    S.camera=bpy.data.objects['Medic.Hair.Review.'+name];S.render.filepath=str(OUT/('mounted-'+name.lower()+'.png'));bpy.ops.render.render(write_still=True)
S.camera=bpy.data.objects['Medic.Hair.Review.ThreeQuarter']
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print('HAIR_FOUR_VIEW_RENDERED')
