"""Place the unmodified character at the centre of four unmodified reference planes.

Only object placement/display changes: no rescaling or fitting either drawing to
the generated mesh. Equal source pixel heights remain directly comparable.
"""
import bpy, json
from pathlib import Path
from mathutils import Vector
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\02_Trainer_Bald')
base=bpy.data.objects['Trainer_Bald.ConnectedMesh']
if bpy.context.object and bpy.context.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
base.location=(0,0,0)
base['comparison_status']='Unfitted initial reconstruction. Reference mismatch remains; no conformance claim.'
positions={'Front':(0,-.60,0),'Back':(0,.60,0),'Left':(-.65,0,0),'Right':(.65,0,0)}
for name,loc in positions.items():
    ob=bpy.data.objects[name+'.FlatTrace'];ob.location=loc
    ob.hide_set(False);ob.hide_viewport=False;ob.hide_render=False
    for c in ob.users_collection:c.hide_viewport=False;c.hide_render=False
    ob.display_type='WIRE';ob.show_wire=True;ob.show_all_edges=True;ob.show_in_front=True
    ob['alignment']='Source axes unchanged. 500 pixels/metre; common source floor y=984. Translation only.'
    ob['comparison_role']='Independent reference, preserved without fitting or rescaling.'
base.display_type='SOLID';base.show_wire=False
for ob in bpy.context.scene.objects:ob.select_set(False)
base.select_set(True);bpy.context.view_layer.objects.active=base
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
        sp.overlay.show_extras=False
        sp.region_3d.view_location=(0,0,.89)
        sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y')
        sp.region_3d.view_distance=3.0;sp.region_3d.view_perspective='ORTHO'
bpy.context.scene['comparison_note']='Four independently traced source meshes surround central initial reconstruction. Compare in orthographic views; source arms use differing poses.'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-bald-04-central-fourview-check.blend'))
print('CENTRAL_MESH',tuple(base.location))
print('PLANES',[(n,tuple(bpy.data.objects[n+'.FlatTrace'].location)) for n in positions])
