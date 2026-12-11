"""Install the three reviewed staged packages, preserving recoverable originals.

Run in Blender Python for the shared strict TKCHAR08 parser. No build, game
launch, save modification, or changes to medic/trainer/common rig are performed.
"""
import bpy,json,hashlib,shutil,sys,math,numpy as np
from pathlib import Path
ROOT=Path(r'F:/Git Repository/Project_Tarkov')
BASE=ROOT/'Assets/ArtSource/Characters/RemainingCharactersFinal20261211'
sys.path.insert(0,str(ROOT/'Tools/Characters'))
from audit_six_head_runtime import load_mesh
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def geom(o):return hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()).hexdigest()
NAMES=['Engineer','Merchant','Survivor'];FILES=['character.mesh','character.png','equipment.png','surface.coverage']
plans=[]
for name in NAMES:
 out=BASE/name;m=json.loads((out/'runtime-manifest.json').read_text(encoding='utf-8'));a=json.loads((out/'construction-audit.json').read_text(encoding='utf-8'))
 assert not m['pose_check_pending'] and len(m['offline_pose_review'])==(8 if name=='Merchant' else 4),name
 if name=='Merchant':
  assert m['motion_review_scope']==['unarmed_walk','farming']
  assert {p['clip'] for p in m['offline_pose_review']}=={'unarmed walk','farming'}
 assert len(m['wardrobe_review_captures'])==(8 if name=='Merchant' else 12),name
 assert all(Path(p).is_file() for p in m['wardrobe_review_captures']),name
 assert sha(out/'Runtime/character.mesh')==m['sha256'],name
 with bpy.data.libraries.load(str(out/(name.lower()+'-fourview-work.blend')),link=False) as (src,dst):dst.scenes=src.scenes
 scene=dst.scenes[0];parts=next(c for c in scene.collection.children if 'Separate body' in c.name)
 for label in ('Body','Head','Hair'):
  actual=next(o for o in parts.objects if '.'+label in o.name);expected=next(h for n,h in m['source_geometry_hashes'].items() if '.'+label in n)
  assert geom(actual)==expected,(name,label,'source changed after reviewed export')
 refs=[o for o in scene.objects if o.type=='MESH' and o not in parts.objects[:]]
 assert sorted(geom(o) for o in refs)==sorted(m['reference_geometry_hashes'].values()),(name,'reference frames changed')
 assert a['total_vertices']<10000,(name,a['total_vertices'])
 assert all(p['boundary_edges']==0 and p['nonmanifold_edges']==0 for p in a['parts'].values()),name
 for pose in m['offline_pose_review']:
  assert pose['all_parts_max_error_mm'] and max(pose['all_parts_max_error_mm'].values())<.1,(name,pose)
 for p,h in m['protected_runtime_hashes'].items():assert sha(Path(p))==h,p
 assert sha(ROOT/'Assets/Models/Player/humanoid.rig')==m['common_rig_sha256']
 joints,verts,indices=load_mesh(out/'Runtime/character.mesh')
 required={0,1,2,4,8,10}|({3,6,7} if name=='Engineer' else {6,7} if name=='Survivor' else set())
 assert set(v[16] for v in verts)==required,(name,set(v[16] for v in verts),required)
 fields=(out/'Runtime/surface.coverage').read_text().split();assert fields[0]=='TKSHELL2' and len(fields)==10
 assert all(0<=int(x)<len(joints) for x in fields[4:8]) and 0<=int(fields[8])<=len(joints)
 for filename in FILES:assert (out/'Runtime'/filename).is_file()
 plans.append((name,out,m))
installed=[]
for name,out,m in plans:
 role=m['role'];targets=[('Repository',ROOT/'Assets/Models/Player'/role)]
 for config in ['Debug','Release']:
  build=ROOT/'Project_Tarkov/x64'/config/'Assets'
  if build.is_dir():targets.append((config,build/'Models/Player'/role))
 hashes={}
 for label,target in targets:
  target.mkdir(parents=True,exist_ok=True);backup=out/'BeforeRuntime'/label;backup.mkdir(parents=True,exist_ok=True)
  for filename in FILES:
   dest=target/filename;src=out/'Runtime'/filename
   if dest.is_file() and not (backup/filename).exists():shutil.copy2(dest,backup/filename)
   temporary=target/(filename+'.remaining-new');temporary.write_bytes(src.read_bytes());temporary.replace(dest)
   assert sha(dest)==sha(src),(target,filename);hashes[str(dest.relative_to(ROOT))]=sha(dest)
 joints,verts,indices=load_mesh(ROOT/'Assets/Models/Player'/role/'character.mesh')
 for p,h in m['protected_runtime_hashes'].items():assert sha(Path(p))==h,p
 assert sha(ROOT/'Assets/Models/Player/humanoid.rig')==m['common_rig_sha256']
 m['runtime_installed']=True;m['installed_files_sha256']=hashes;m['pending']='Continuous in-game play was not requested or performed; asset build and offline pose/wardrobe inspection completed.'
 m['game_build_run']=False;m['player_saves_modified']=False;m['final_character_source_vertices']=json.loads((out/'construction-audit.json').read_text(encoding='utf-8'))['total_vertices']
 (out/'runtime-manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
 installed.append({'name':name,'role':role,'joints':len(joints),'triangles':len(indices)//3,'targets':[label for label,target in targets],'sha256':m['sha256'],'source_vertices':m['final_character_source_vertices'],'maximum_skinning_error_mm':max(max(p['all_parts_max_error_mm'].values()) for p in m['offline_pose_review'])})
report={'date':'2026-12-12','characters':installed,'medic_trainer_and_common_rig_preserved':True,'game_build_run':False,'player_saves_modified':False}
(BASE/'installation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('INSTALLED_REVIEWED_CHARACTERS',json.dumps(report,ensure_ascii=False),flush=True)
