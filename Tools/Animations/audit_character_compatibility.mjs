// Read-only asset audit. Does not load the game, compile C++, or alter models.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const read = p => fs.readFileSync(path.join(root, p));
const hash = b => crypto.createHash('sha256').update(b).digest('hex');
const requireThat = (value, message) => { if (!value) throw new Error(message); };
const required = ['Hips','Spine','Spine1','Spine2','Neck','Head',
  ...['Left','Right'].flatMap(s => ['Shoulder','Arm','ForeArm','Hand','UpLeg','Leg','Foot','ToeBase'].map(n => s+n))];
const rigPath = 'Assets/Models/Player/humanoid.rig';
const rigBytes = read(rigPath);
const lines = rigBytes.toString('utf8').trim().split(/\r?\n/);
const nodes = lines.slice(1).map(l => { const a=l.split(/\s+/); return {name:a[0],parent:Number(a[1])}; });
requireThat(lines[0] === `TKRIG01 ${nodes.length}`, 'Invalid rig header');
const rigNames = new Set(nodes.map(n=>n.name));
for (const n of required) requireThat(rigNames.has(n), `Missing required joint: ${n}`);
const roles = ['KoreanSurvivor','CombatMedic','FacilitiesEngineer','FitnessTrainer','GoldenMerchant'];
const manifest = JSON.parse(read('Assets/ArtSource/Characters/SixHead/runtime-manifest.json'));
const wardrobePath = path.join(root,'Assets/ArtSource/Characters/SixHead/wardrobe-manifest.json');
const wardrobe = fs.existsSync(wardrobePath) ? JSON.parse(fs.readFileSync(wardrobePath)) : null;
requireThat(hash(read(manifest.motion_reference.source))===manifest.motion_reference.sha256,'Motion reference hash differs from export manifest');
const models = roles.map(role => {
  const b=read(`Assets/Models/Player/${role}/character.mesh`); let offset=8;
  const u=()=>{const v=b.readUInt32LE(offset);offset+=4;return v;};
  requireThat(b.subarray(0,8).toString()==='TKCHAR08', `${role}: format`);
  const jointCount=u(), vertexCount=u(), indexCount=u(); const joints=[];
  for(let j=0;j<jointCount;j++) {
    const len=u();const name=b.toString('ascii',offset,offset+len);offset+=len;
    const pos=[0,4,8].map(i=>b.readFloatLE(offset+i));offset+=12;
    const parent=b.readInt32LE(offset);offset+=4;
    requireThat(pos.every(Number.isFinite)&&parent<j&&parent>=-1, `${role}: joint ${name}`);
    if(j<nodes.length) requireThat(name===nodes[j].name&&parent===nodes[j].parent,`${role}: rig hierarchy ${name}`);
    else requireThat(name.startsWith('Hair.')&&parent>=0&&(joints[parent].name==='Head'||joints[parent].name.startsWith('Hair.')),`${role}: hair parent ${name}`);
    joints.push({name,parent,pos});
  }
  requireThat(new Set(joints.map(j=>j.name)).size===jointCount,`${role}: duplicate joint`);
  for(let v=0;v<vertexCount;v++,offset+=68) {
    const values=Array.from({length:8},(_,i)=>b.readFloatLE(offset+i*4));
    const ids=Array.from({length:4},(_,i)=>b.readUInt32LE(offset+32+i*4));
    const weights=Array.from({length:4},(_,i)=>b.readFloatLE(offset+48+i*4));
    requireThat(values.every(Number.isFinite)&&ids.every(i=>i<jointCount)&&weights.every(w=>Number.isFinite(w)&&w>=0)&&Math.abs(weights.reduce((a,c)=>a+c,0)-1)<.001,`${role}: vertex ${v}`);
    requireThat([0,1,2,3,4,6,7,8,10].includes(b.readUInt32LE(offset+64)),`${role}: unexpected garment`);
  }
  requireThat(indexCount%3===0&&offset+indexCount*4===b.length,`${role}: file length`);
  for(let i=0;i<indexCount;i++)requireThat(b.readUInt32LE(offset+i*4)<vertexCount,`${role}: index`);
  const clothed=wardrobe?.characters.find(c=>c.role===role);
  requireThat((clothed?.after_sha256 ?? manifest.characters.find(c=>c.role===role)?.sha256)===hash(b),`${role}: manifest hash`);
  if(clothed)requireThat(clothed.before_sha256===manifest.characters.find(c=>c.role===role)?.sha256,`${role}: wardrobe base hash`);
  const point=n=>joints.find(j=>j.name===n).pos;
  const distance=(a,c)=>Math.hypot(...a.map((v,i)=>v-c[i]));
  return {role,jointCount,vertexCount,triangles:indexCount/3,sha256:hash(b),
    armLengthCm:Object.fromEntries(['Left','Right'].map(s=>[s,distance(point(s+'Arm'),point(s+'ForeArm'))+distance(point(s+'ForeArm'),point(s+'Hand'))]))};
});

// FBX metadata only: skip numeric arrays (including compressed keyframes).
// This checks hierarchy/track availability, not evaluated poses or Assimp output.
function fbxMetadata(b) {
  requireThat(b.toString('ascii',0,18)==='Kaydara FBX Binary','Expected binary FBX');
  const wide=b.readUInt32LE(23)>=7500;let p=27;
  const uint=()=>{const n=wide?Number(b.readBigUInt64LE(p)):b.readUInt32LE(p);p+=wide?8:4;return n;};
  const all=[];
  function node(){
    const end=uint(),count=uint();uint();const len=b[p++];
    if(end===0)return false;
    const name=b.toString('utf8',p,p+len);p+=len;const props=[];
    for(let i=0;i<count;i++) {
      const type=String.fromCharCode(b[p++]);
      if(type==='S'||type==='R'){const n=b.readUInt32LE(p);p+=4;props.push(type==='S'?b.toString('utf8',p,p+n):null);p+=n;}
      else if('fdlibc'.includes(type)){const bytes=b.readUInt32LE(p+8);p+=12+bytes;props.push(null);}
      else {const sizes={Y:2,C:1,I:4,F:4,D:8,L:8};requireThat(sizes[type],`Unsupported FBX property ${type}`);props.push(type==='L'?b.readBigInt64LE(p).toString():null);p+=sizes[type];}
    }
    all.push({name,props});
    while(p<end)if(!node())break;
    p=end;return true;
  }
  while(p<b.length-(wide?25:13))if(!node())break;
  const models=all.filter(n=>n.name==='Model');
  const names=new Set(models.map(n=>String(n.props[1]).split('\0')[0].split(':').at(-1)));
  const modelIds=new Map(models.map(n=>[n.props[0],String(n.props[1]).split('\0')[0].split(':').at(-1)]));
  const curveIds=new Set(all.filter(n=>n.name==='AnimationCurveNode').map(n=>n.props[0]));
  const tracks=new Set(all.filter(n=>n.name==='C'&&curveIds.has(n.props[1])&&modelIds.has(n.props[2])).map(n=>modelIds.get(n.props[2])));
  return {names,tracks,takes:all.filter(n=>n.name==='AnimationStack').length};
}
const motionDir='Assets/Animations/Characters/Imported/Mixamo';
const motions=fs.readdirSync(path.join(root,motionDir)).filter(n=>n.endsWith('.fbx')).sort().map(file=>{
  const b=read(`${motionDir}/${file}`),m=fbxMetadata(b);
  const missing=required.filter(n=>!m.names.has(n));
  requireThat(missing.length===0&&m.takes>0&&m.tracks.has('Hips'),`${file}: missing hierarchy or tracks: ${missing}`);
  return {file,takes:m.takes,matchingBodyNodes:required.length,animatedBodyNodes:required.filter(n=>m.tracks.has(n)).length,sha256:hash(b)};
});
const glbPath='Assets/Animations/Characters/Imported/Quaternius/UAL1_Standard.glb';
const glb=read(glbPath);requireThat(glb.toString('ascii',0,4)==='glTF','Invalid Quaternius GLB');
const gltf=JSON.parse(glb.toString('utf8',20,20+glb.readUInt32LE(12)).trim());
const visual=read('Project_Tarkov/src/Animation/CharacterVisual.cpp').toString();
const quatSection=visual.slice(visual.indexOf('"unarmed_idle","Idle_Loop"'),visual.indexOf('static std::unordered_map<std::string, std::weak_ptr<Assets>>'));
const takes=[...quatSection.matchAll(/\{"[^"]+","([^"]+)"\}/g)].map(m=>m[1]);
// The first pair is introduced as an explicit std::pair initializer.
if(!takes.includes('Idle_Loop'))takes.unshift('Idle_Loop');
const available=new Set(gltf.animations.map(a=>a.name));
for(const take of takes)requireThat(available.has(take),`Missing Quaternius take ${take}`);
const canonical=n=>{
  const central={pelvis:'Hips',spine_01:'Spine',spine_02:'Spine1',spine_03:'Spine2',neck_01:'Neck',head:'Head'};
  if(central[n])return central[n];
  const limb={clavicle:'Shoulder',upperarm:'Arm',lowerarm:'ForeArm',hand:'Hand',thigh:'UpLeg',calf:'Leg',foot:'Foot',ball:'ToeBase'};
  const m=n.match(/^(.*)_([lr])$/);
  return m&&limb[m[1]]?(m[2]==='l'?'Left':'Right')+limb[m[1]]:n;
};
const quatNames=new Set(gltf.nodes.map(n=>canonical(n.name||'')));
for(const n of required)requireThat(quatNames.has(n),`Missing Quaternius retarget joint ${n}`);
const quatTracks=takes.map(take=>{
  const animation=gltf.animations.find(a=>a.name===take);
  const joints=new Set(animation.channels.map(c=>canonical(gltf.nodes[c.target.node]?.name||'')));
  requireThat(joints.has('Hips'),`${take}: missing pelvis track`);
  return {take,animatedBodyNodes:required.filter(n=>joints.has(n)).length};
});
const catalog=read('Project_Tarkov/src/Core/AssetCatalog.h').toString();
const additive=[...catalog.matchAll(/Animations_(Characters|Weapons)_\w+\s*=\s*"([^"]+\.anim)"/g)].map(m=>{
  const file='Assets/'+m[2],tracks=new Map();
  for(const line of read(file).toString().split(/\r?\n/)) {
    const a=line.trim().split(/\s+/);if(!a[0]||a[0].startsWith('#'))continue;
    const values=a.slice(1).map(Number),previous=tracks.get(a[0]);
    requireThat(values.length===7&&values.every(Number.isFinite)&&values[0]>=0&&
      (previous===undefined?values[0]===0:values[0]>previous),`${file}: invalid keys`);
    if(m[1]==='Characters')requireThat(a[0]==='Root'||rigNames.has(a[0]),`${file}: unknown joint ${a[0]}`);
    tracks.set(a[0],values[0]);
  }
  requireThat(tracks.size>0,`${file}: empty motion`);
  return {file,tracks:[...tracks.keys()],sha256:hash(read(file))};
});
const report={date:process.argv[2]??'2026-12-01',scope:'Static binary/hierarchy/track inventory; no C++ build, game, IK solving, or pose quality acceptance',
  rig:{path:rigPath,nodes:nodes.length,sha256:hash(rigBytes)},models,mixamo:motions,
  quaternius:{path:glbPath,requiredTakes:takes,bodyTracks:quatTracks,sha256:hash(glb)},additive,
  remaining:['Assimp runtime clip evaluation and retargeting','All animated poses, hand grips, reload, equip/holster and first-person ADS in game','Frame time and input latency comparison']};
const output=path.resolve(root,process.argv[3]??'.build/character-compatibility-20261201/static-assets.json');
fs.mkdirSync(path.dirname(output),{recursive:true});fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({output,models:models.length,mixamo:motions.length,quaterniusTakes:takes.length,additiveFiles:additive.length,armLengths:models.map(m=>({role:m.role,cm:m.armLengthCm}))},null,2));
