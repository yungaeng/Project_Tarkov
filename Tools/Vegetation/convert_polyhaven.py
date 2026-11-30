"""Blender background: CC0 originals -> Y-up indexed meshes, RGBA atlases and 2 LODs.
Run with --python-exit-code 1. Originals are never modified.
"""
import bpy
import numpy as np
import struct, zlib, json, hashlib, math
from pathlib import Path
from mathutils import Matrix, Vector

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'Assets/ArtSource/Vegetation/PolyHaven'
OUTPUT=ROOT/'Assets/Models/Vegetation'

def png(path, pixels):
    h,w,_=pixels.shape
    def chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    raw=b''.join(b'\0'+row.tobytes() for row in pixels)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw,6))+chunk(b'IEND',b''))

def read_image(path):
    img=bpy.data.images.load(str(path),check_existing=False)
    img.colorspace_settings.name='Non-Color' # preserve original sRGB bytes
    data=np.empty(img.size[0]*img.size[1]*4,dtype=np.float32)
    img.pixels.foreach_get(data)
    data=data.reshape(img.size[1],img.size[0],4)
    bpy.data.images.remove(img)
    return np.clip(data*255+.5,0,255).astype(np.uint8)

def texture(material, directory, target):
    nodes=[n for n in material.node_tree.nodes if n.type=='TEX_IMAGE' and n.image]
    # Layered trunk materials have both bark and trunk images; prefer trunk's own diffuse.
    diff=[n.image.name.split('.')[0] for n in nodes if '_diff' in n.image.name]
    alpha=[n.image.name.split('.')[0] for n in nodes if '_alpha' in n.image.name]
    own=material.name.replace('_branches','_branch')+'_diff'
    if material.name=='tree_small_02_trunk': own='tree_small_02_diff'
    choice=next((s for s in diff if s==own),diff[-1])
    def locate(stem):
        matches=list((directory/'textures').glob(stem+'_1k.*'))
        if not matches: raise RuntimeError('Missing image '+stem)
        return matches[0]
    rgba=read_image(locate(choice))
    if alpha: rgba[:,:,3]=read_image(locate(alpha[0]))[:,:,0]
    # OpenGL's v=0 is the bottom row; PNG decoder uploads top-first.
    # Source image arrays here are bottom-first; keep them to match exported UVs.
    png(target,rgba)

def export(asset, selections, budgets):
    directory=SOURCE/asset
    bpy.ops.wm.open_mainfile(filepath=str(directory/(asset+'_1k.blend')))
    target=OUTPUT/asset; target.mkdir(parents=True,exist_ok=True)
    record={'source':str((directory/(asset+'_1k.blend')).relative_to(ROOT)),'license':'CC0-1.0','lods':[]}
    basis=Matrix(((1,0,0),(0,0,1),(0,-1,0)))
    # Normalize the same source bounds for both LODs, anchored at the trunk/base.
    source=bpy.data.objects[selections[0][0][0]]
    points=[source.matrix_world.to_3x3()@v.co for v in source.data.vertices]
    height=max(v.z for v in points)-min(v.z for v in points)
    bottom=min(v.z for v in points)
    base=[v for v in points if v.z<bottom+height*.015]
    anchor=sum(base,Vector())/len(base)
    bounds_low=np.array([np.inf]*3);bounds_high=-bounds_low
    for lod,selected in enumerate(selections):
        groups={}
        for name,offset in selected:
            original=bpy.data.objects[name]
            obj=original.copy(); obj.data=original.data.copy(); bpy.context.collection.objects.link(obj)
            obj.modifiers.clear()
            if budgets[lod] and len(obj.data.polygons)>budgets[lod]:
                modifier=obj.modifiers.new('RuntimeBudget','DECIMATE')
                modifier.ratio=budgets[lod]/(len(obj.data.polygons)*1.7)
                modifier.use_collapse_triangulate=True
            mesh=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            mesh.calc_loop_triangles()
            # Keep whole disconnected leaf cards when thinning the far tier.
            parents=list(range(len(mesh.vertices)))
            def find(v):
                while parents[v]!=v:
                    parents[v]=parents[parents[v]];v=parents[v]
                return v
            if lod==1:
                for edge in mesh.edges:
                    a,b=edge.vertices;parents[find(a)]=find(b)
            rot=basis@original.matrix_world.to_3x3()
            normals=rot.inverted().transposed()
            # Ignore showcase translations; retain author rotations and scale.
            shift=basis@Vector((anchor.x,anchor.y,bottom))
            for tri in mesh.loop_triangles:
                if tri.area<1e-12: continue
                material=original.data.materials[tri.material_index]
                if material is None: continue
                if lod==1 and ('leaves' in material.name or 'twig' in material.name):
                    if (find(tri.vertices[0])*2654435761 & 0xffffffff)%100>=80: continue
                key=material.name
                if key not in groups: groups[key]={'vertices':[],'indices':[],'lookup':{},'material':material}
                group=groups[key]
                for loop_index in tri.loops:
                    loop=mesh.loops[loop_index]
                    pos=(rot@mesh.vertices[loop.vertex_index].co-shift)/height+Vector(offset)
                    normal=(normals@loop.normal).normalized()
                    if normal.length_squared<.5: normal=(normals@tri.normal).normalized()
                    uv=mesh.uv_layers.active.data[loop_index].uv
                    vertex=tuple(pos)+tuple(normal)+tuple(uv)
                    if vertex not in group['lookup']:
                        group['lookup'][vertex]=len(group['vertices']);group['vertices'].append(vertex)
                    group['indices'].append(group['lookup'][vertex])
                    bounds_low=np.minimum(bounds_low,pos);bounds_high=np.maximum(bounds_high,pos)
            bpy.data.objects.remove(obj,do_unlink=True)
        parts=[];triangles=0
        for number,(name,g) in enumerate(groups.items()):
            binary=f'lod{lod}_{number}.bin'; image=f'{name}.png'
            verts=np.asarray(g['vertices'],dtype='<f4');indices=np.asarray(g['indices'],dtype='<u4')
            (target/binary).write_bytes(struct.pack('<II',len(verts),len(indices))+verts.tobytes()+indices.tobytes())
            if lod==0: texture(g['material'],directory,target/image)
            parts.append((binary,image));triangles+=len(indices)//3
        record['lods'].append({'parts':parts,'triangles':triangles,'source_objects':[s[0] for s in selected]})
        print('EXPORTED',asset,lod,triangles,flush=True)
    # Shared bounds conservatively encompass both mesh tiers.
    for lod,info in enumerate(record['lods']):
        (target/f'lod{lod}.txt').write_text(' '.join(map(str,list(bounds_low)+list(bounds_high)))+'\n'+''.join(a+' '+b+'\n' for a,b in info['parts']),encoding='utf8')
    record['bounds']=[bounds_low.tolist(),bounds_high.tolist()]
    record['files']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in target.iterdir() if p.is_file() and p.name!='conversion.json'}
    (target/'conversion.json').write_text(json.dumps(record,indent=2),encoding='utf8')

zero=(0,0,0)
export('grass_medium_01',[[('grass_medium_01_geonodes_tall_a_LOD1',zero),('grass_medium_01_geonodes_mid_b_LOD2',(.18,0,.15)),('grass_medium_01_geonodes_mid_c_LOD2',(-.18,0,-.1))],[('grass_medium_01_geonodes_tall_a_LOD2',zero),('grass_medium_01_geonodes_mid_b_LOD2',(.18,0,.15))]],[0,0])
export('fern_02',[[('fern_02_b',zero)],[('fern_02_b',zero)]],[0,650])
export('tree_small_02',[[('tree_small_02_LOD1',zero)],[('tree_small_02_LOD1',zero)]],[120000,40000])
export('pine_tree_01',[[('pine_tree_01_b_LOD2',zero)],[('pine_tree_01_b_LOD2',zero)]],[120000,40000])
