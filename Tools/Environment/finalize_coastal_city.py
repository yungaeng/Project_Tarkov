"""Add the requested port, central checkpoint islands and mountain gate in Blender.
Run after the approved source is open; preserves all unrelated scenes.
"""
import bpy
import json
import math
import runpy
from pathlib import Path
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Environment/CoastalCity20261211'


def main():
    cb=runpy.run_path(str(ROOT/'Tools/Environment/build_coastal_city_preview.py'),run_name='coastal_final')
    d=json.loads((OUT/'city-design.json').read_text(encoding='utf-8'))
    col=bpy.data.collections['DraftCityPlan']
    scene=bpy.data.scenes['CITY_Function_Plan'];bpy.context.window.scene=scene
    for name in ['concrete','plaster','brick','roof','steel','rust','glass','darkglass','olive','wood','canvas','khaki','yellow','planland','plansea','planroad','planhill']:
        cb['MATERIALS'][name]=bpy.data.materials[name]
    def local(anchor,p):
        a=math.radians(anchor['yaw']);x,y,z=p
        return (anchor['position'][0]+x*math.cos(a)+z*math.sin(a),anchor['position'][1]+y,anchor['position'][2]-x*math.sin(a)+z*math.cos(a))
    added=[]
    layout=json.loads((OUT/'room-layout.json').read_text(encoding='utf-8'))
    def box(name,anchor,p,size,mat='concrete',solid=True,role='facility'):
        ob=cb['box'](name,p,size,mat,col,role)
        # Source vertices are local to the facility; transform once in export.
        ob.location=cb['vec'](anchor['position']);ob.rotation_euler.z=math.radians(anchor['yaw'])
        if solid:ob['runtime_box']=[*local(anchor,p),*size,anchor['yaw']]
        added.append(ob);return ob
    def beam(name,anchor,a,b,r,mat='steel'):
        ob=cb['beam'](name,a,b,r,mat,col,6)
        ob.location=cb['vec'](anchor['position']);ob.rotation_euler.z=math.radians(anchor['yaw']);added.append(ob);return ob
    main_cp=next(cp for cp in d['checkpoints'] if cp['main'])
    harbour=next(cp for cp in d['checkpoints'] if cp['id']=='CP7')
    # Taller than the tallest facade variant (17.1m), without raising urban roads.
    d['hillHeightsMeters']=[36,28]
    for i,ob in enumerate([o for o in col.objects if o.name.startswith('hill')]):
        for v in ob.data.vertices:
            if v.co.z>0:v.co.z=d['hillHeightsMeters'][min(i,1)]
    d['mountainGateHills']=[]
    for side in [-1,1]:
        p=local(main_cp,(side*46,0,-12));rx,rz=29,30;height=52 if side<0 else 58
        # Axis-aligned elliptical mountain matches the exact runtime height fan.
        verts=[(p[0],height,p[2])]+[(p[0]+rx*math.cos(i*math.tau/24),-.08,p[2]+rz*math.sin(i*math.tau/24)) for i in range(24)]
        cb['mesh']('gate_mountain_'+str(side),verts,[(0,i+1,(i+1)%24+1) for i in range(24)],'planhill',col,'terrain')
        d['mountainGateHills'].append([p[0],p[2],rx,rz,height])
    # The same 24-person shells become central road islands at three main junctions.
    # Wide bypass lanes are paved around them; barriers/wire funnel approaches.
    d['checkpointIslands']=[]
    for cp,aid in [(next(c for c in d['checkpoints'] if c['id']=='CP3'),'military_tent_24'),(next(c for c in d['checkpoints'] if c['id']=='CP4'),'military_tent_storage'),(next(c for c in d['checkpoints'] if c['id']=='CP8'),'military_tent_command')]:
        source=bpy.data.collections[aid]
        ob=cb['instance'](col,source,cp['id']+'_central_tent',cp['position'],cp['yaw'])
        d['checkpointIslands'].append(dict(id=cp['id']+'_central_tent',assetId=aid,position=cp['position'],yaw=cp['yaw']))
        layout['instances'].append(dict(id=cp['id']+'_central_tent',assetId=aid,position=cp['position'],rotationDegrees=[0,cp['yaw'],0]))
        cp_index=d['checkpoints'].index(cp)
        for kind,offset in [('jersey_barrier',8),('barbed_wire',10)]:
            for side in [-1,1]:
                inst=next(i for i in layout['instances'] if i['id']==f'{kind}_cp{cp_index}_{side}')
                inst['position']=list(local(cp,(side*offset,0,0)))
            placed=[o for o in col.objects if o.name.startswith(cp['id']+('_barrier' if kind=='jersey_barrier' else '_wire'))]
            for side,o in zip([-1,1],placed):o.location=cb['vec'](local(cp,(side*offset,0,0)))
        box(cp['id']+'_paved_intersection',cp,(0,-.015,0),(23,.03,26),'planroad',False,'road')
        for side in [-1,1]:
            for z in [-7.3,7.3]:
                # Preserve 2.4m tent doors along its long axis and side bypasses.
                box(cp['id']+'_island_corner',cp,(side*4.5,.525,z),(2,1.05,.65),'concrete')
    # Piers are genuinely walkable structures over the sea; cranes/cargo explain use.
    # Keep the quay above the shared terrain face; equal tops cause depth
    # fighting along the waterfront at grazing camera angles.
    box('harbour_quay',harbour,(0,-.155,15),(32,.36,30))
    for x in [-11,11]:
        box('harbour_pier',harbour,(x,.04,43),(7,.44,34))
        for z in [29,43,57]:
            for sx in [-2.5,2.5]:box('pier_pile',harbour,(x+sx,-1.35,z),(.65,2.8,.65),'wood')
        for side in [-1,1]:box('pier_edge_rail',harbour,(x+side*3.35,.75,44),(.14,.9,31),'steel')
    for x in [-22,22]:
        box('quay_edge_rail',harbour,(x,.65,17),(.2,1.1,24),'steel')
    for x,z in [(-8,13),(8,19),(-8,23)]:
        box('port_container',harbour,(x,1.3,z),(5,2.6,2.7),'olive')
        for offset in [-1.8,-.6,.6,1.8]:box('container_rib',harbour,(x+offset,1.3,z-1.38),(.08,2.5,.06),'steel',False)
    for x in [-14,14]:
        box('crane_base',harbour,(x,1,24),(3,2,3),'yellow')
        box('crane_mast',harbour,(x,7.5,24),(.65,13,.65),'yellow')
        box('crane_boom',harbour,(x,13.4,31),(.5,.5,18),'yellow')
        beam('crane_cable',harbour,(x,13.2,38),(x,4,38),.025)
        box('crane_hook',harbour,(x,3.9,38),(.3,.5,.3),'steel',False)
    # Gate exterior: the last road bends behind the ridge, inside world bounds.
    route=[(0,0,2),(0,0,-6),(0,0,-20),(-8,0,-38),(-22,0,-52)]
    d['endingRouteLocal']=[list(p) for p in route]
    world_route=[local(main_cp,p) for p in route]
    cb['ribbon']('outside_valley_road',world_route,12,'planroad',col,y=-.055)
    # A lower secondary post and parked vehicle lights remain visible before the bend.
    box('secondary_guard_booth',main_cp,(-15,1.35,-38),(3,2.7,3),'olive')
    box('secondary_gate_post',main_cp,(-3,1.8,-35),(.25,3.6,.25),'steel')
    box('secondary_gate_arm',main_cp,(-7,3.3,-35),(8,.18,.2),'yellow',False)
    box('outside_truck_body',main_cp,(-24,1.15,-46),(2.5,2.3,5.5),'olive')
    for x in [-24.85,-23.15]:box('truck_headlamp',main_cp,(x,1,-43.2),(.35,.25,.05),'yellow',False)
    for x in [-19,-15]:box('secondary_bollard',main_cp,(x,.45,-40),(.25,.9,.25),'yellow')
    d['runtimeFacilities']=dict(addedMeshes=len(added),port='two walkable finger piers, quay, cranes, cargo containers, railings',exitBeyondGate='curving valley road, secondary post and truck lights; fade after entering bend')
    # New traffic islands and gate mountains reserve real space, not just overlay paint.
    prep=runpy.run_path(str(ROOT/'Tools/Environment/prepare_coastal_city.py'),run_name='city_footprints')
    islands=[prep['footprint'](next(c for c in d['checkpoints'] if c['id']==t['id'].split('_')[0])['pixel'],23,26,t['yaw'],1) for t in d['checkpointIslands']]
    removed=[]
    for b in d['buildings']:
        w,depth=(24.55,16.55) if b['type']==2 else (22.55,18.55);s=b.get('footprintScale',1)
        poly=prep['footprint'](b['pixel'],w*s,depth*s,b['yaw'],.3)
        in_mountain=any(((b['position'][0]-x)/rx)**2+((b['position'][2]-z)/rz)**2<1 for x,z,rx,rz,h in d['mountainGateHills'])
        if in_mountain or any(prep['overlaps'](poly,p) for p in islands):removed.append(b['id'])
    for name in removed:
        ob=col.objects.get(name)
        if ob:bpy.data.objects.remove(ob,do_unlink=True)
    d['buildings']=[b for b in d['buildings'] if b['id'] not in removed]
    layout['instances']=[i for i in layout['instances'] if i['id'] not in removed]
    d['runtimeFacilities']['lotsReservedForNewFacilities']=removed
    (OUT/'room-layout.json').write_text(json.dumps(layout,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    props=json.loads((OUT/'props.json').read_text(encoding='utf-8'))
    for a in props['assets']:a['intendedInstances']=sum(i['assetId']==a['id'] for i in layout['instances'])
    (OUT/'props.json').write_text(json.dumps(props,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (OUT/'city-design.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    # Update existing checkpoint hut masses to readable low-poly hut fixtures.
    for ob in list(col.objects):
        if ob.get('role')=='guard-booth':
            ob['runtime_box']=[*cb['game'](ob.location),3,2.8,3,math.degrees(ob.rotation_euler.z)] if 'game' in cb else [ob.location.x,1.4,-ob.location.y,3,2.8,3,math.degrees(ob.rotation_euler.z)]
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'coastal-city-source.blend'),copy=True)
    print('FINAL_FACILITIES',d['runtimeFacilities'])


if __name__=='__main__':main()
