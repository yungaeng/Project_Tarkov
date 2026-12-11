"""Exact-fit feasibility check; do not label an approximate volume as matched.

For an opaque hair mesh above its occluder's highest point, opposite orthographic
silhouettes must agree after reflection. Translation cannot change row widths.
"""
import bpy,bmesh,numpy as np,json,hashlib
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:/Git Repository/Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/SurvivorHair20261211'
S=bpy.context.scene
m=np.load(OUT/'hair_source_masks.npz');f=m['Front'];b=m['Back']
ft=int(np.where(f)[0].min());bt=int(np.where(b)[0].min())
offsets=[0,10,15,20,30,40,45,50,60]
widths={}
for name in ['Front','Left','Back','Right']:
 a=m[name];top=int(np.where(a)[0].min())
 widths[name]={'top_y':top,'widths_px':{str(t):int(np.ptp(xs))+1 if len(xs:=np.flatnonzero(a[top+t])) else 0 for t in offsets}}
body=bpy.data.objects['Survivor.Body.Reference_UNCHANGED']
body_top=max(v.co.z for v in body.data.vertices)
head_top_pixel=3270-body_top*1750
report={'exact_four_view_match_possible_under_current_registration':False,
 'reason':'Opposite orthographic hair silhouettes above the head disagree. This necessary silhouette condition fails before internal polygon matching.',
 'uniform_pixels_per_metre':1750,'original_frames_unwarped':True,'hair_source_sha256':hashlib.sha256((ROOT/'docs/img/새 폴더/05_survivor_hair_v2.png').read_bytes()).hexdigest(),
 'body_unchanged':hashlib.sha256(np.array([v.co[:] for v in body.data.vertices],dtype=np.float64).tobytes()).hexdigest()==body['original_geometry_sha256'],
 'body_highest_source_y':head_top_pixel,'top_aligned_row_offset_px':20,
 'front_row_width_px':widths['Front']['widths_px']['20'],'rear_row_width_px':widths['Back']['widths_px']['20'],
 'difference_px':abs(widths['Front']['widths_px']['20']-widths['Back']['widths_px']['20']),
 'source_row_width_measurements':widths,'central_hair_status':'REJECTED STUDY: not an exact match; hidden by default.'}
(OUT/'exact-match-feasibility.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
# Preserve the original full reference while producing a comparison-only overlay.
height=450;width=800;pad=400
fm=np.zeros((height,width),dtype=bool);bm=np.zeros_like(fm)
for target,a,top,x0,cx,sign in [(fm,f,ft,0,280,1),(bm,b,bt,1100,1360,-1)]:
 yy,xx=np.where(a);yy=yy-top;xx=pad+sign*(xx+x0-cx)
 ok=(yy>=0)&(yy<height)&(xx>=0)&(xx<width);target[yy[ok],xx[ok]]=True
# Find the best horizontal translation in the head-free upper strip; retain no
# spurious exact-fit verdict from hand-picked panel centre coordinates.
trials=[]
for shift in range(-100,101):
 shifted=np.roll(bm,shift,axis=1);trials.append((int(np.count_nonzero(fm[:61]^shifted[:61])),shift))
error,shift=min(trials);bm=np.roll(bm,shift,axis=1)
overlay=np.full((height,width,4),.04,dtype=np.float32);overlay[:,:,3]=1
overlay[fm,:3]=(.08,.70,.92);overlay[bm,:3]=(.95,.25,.12);overlay[fm&bm,:3]=(.72,.74,.76)
# Mark the sampled horizontal row in a separate line without altering reference data.
overlay[20,20:115,:3]=(.08,.70,.92);overlay[20,width-115:width-20,:3]=(.95,.25,.12)
img=bpy.data.images.new('CHECK ONLY | Front cyan Rear orange - top aligned',width=width,height=height,alpha=True)
img.pixels.foreach_set(overlay[::-1].ravel());img.filepath_raw=str(OUT/'front-rear-outline-conflict.png');img.file_format='PNG';img.save()
report['best_upper_strip_horizontal_shift_px']=shift;report['upper_strip_xor_pixels_after_best_shift']=error
(OUT/'exact-match-feasibility.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

# Keep both the initial trial and the cleaned study recoverable, clearly rejected.
hair=bpy.data.objects['Survivor.Hair.Separate_LowPoly']
hair.name='Survivor.Hair.REJECTED_Approximation_NotMatched'
hair['exact_four_view_polygon_match']=False
hair['status']='Reference consistency failed. Not a completed hair asset.'
hair.hide_render=True;hair.hide_set(True)
c=bpy.data.collections['04 | Separate low-poly hair'];c.name='04 | REJECTED volume study - hidden, NOT matched';c.hide_render=True;c.hide_viewport=True
bpy.data.collections['02 | ORIGINAL hair planar mesh frames'].hide_viewport=False
bpy.data.collections['03 | ORIGINAL unwarped image planes'].hide_viewport=True
S.name='SURVIVOR | Original frames - exact-fit conflict'
S['exact_four_view_polygon_match']=False
S['verification_result']='Front vs rear upper silhouette widths: 128px vs 190px, 20px below their aligned tops. Above the actual head, occlusion cannot explain this difference.'
S['required_for_exact_work']='Consistent orthographic references, or explicit authorization to change conflicting drawings. Current original frames remain unchanged.'
for ob in S.objects:ob.select_set(False)
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  sp=area.spaces.active;sp.region_3d.view_location=(0,0,1.66);sp.region_3d.view_distance=1.15
  sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y');sp.region_3d.view_perspective='ORTHO';sp.overlay.show_extras=False
  sp.overlay.show_floor=False;sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'survivor-hair-reference-check.blend'))
print('EXACT_MATCH_CHECK',json.dumps(report),flush=True)
