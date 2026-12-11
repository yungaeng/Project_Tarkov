"""Replace checkpoint review masses with real windowed, walk-in guard huts."""
import bpy
import runpy
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Environment/CoastalCity20261211'


def main():
    cb=runpy.run_path(str(ROOT/'Tools/Environment/build_coastal_city_preview.py'),run_name='guard_huts')
    col=bpy.data.collections['DraftCityPlan'];bpy.context.window.scene=bpy.data.scenes['CITY_Function_Plan']
    for key in ['olive','steel','darkglass','concrete']:cb['MATERIALS'][key]=bpy.data.materials[key]
    targets=[o for o in col.objects if o.get('role')=='guard-booth' or o.name=='secondary_guard_booth']
    for i,old in enumerate(targets):
        p=list(old['runtime_box']);origin=(p[0],0,p[2]);yaw=p[6]
        bpy.data.objects.remove(old,do_unlink=True)
        created=[]
        def box(name,center,size,material='olive'):
            ob=cb['box'](f'guardhut_{i}_{name}',center,size,material,col,'checkpoint-architecture');ob['runtime_decompose']=True;created.append(ob);return ob
        box('floor',(0,.05,0),(3.1,.1,3.1),'concrete')
        for side in [-1,1]:
            wall=box('front_wall',(0,1.4,side*1.5),(3,2.8,.14))
            if side==1:cb['cut'](wall,'hut_door',(0,1.125,1.5),(1.1,2.25,.5),col)
            else:
                cb['cut'](wall,'hut_front_window',(0,1.65,-1.5),(1.9,.95,.5),col)
                box('front_glass',(0,1.65,-1.5),(1.88,.93,.025),'darkglass')
                box('front_sill',(0,1.14,-1.5),(2.1,.12,.35),'steel')
            wall=box('side_wall',(side*1.5,1.4,0),(.14,2.8,3.14))
            cb['cut'](wall,'hut_side_window',(side*1.5,1.65,0),(.5,.95,1.2),col)
            box('side_glass',(side*1.5,1.65,0),(.025,.93,1.18),'darkglass')
        box('roof',(0,2.88,0),(3.4,.16,3.4),'steel')
        box('counter',(0,.9,-1.1),(2.5,.12,.5),'concrete')
        for ob in created:
            ob.location=cb['vec'](origin);ob.rotation_euler.z=math.radians(yaw)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'coastal-city-source.blend'),copy=True)
    print('Built',len(targets),'functional guard huts; no review masses remain.')


if __name__=='__main__':main()
