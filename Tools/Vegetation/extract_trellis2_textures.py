"""Decode GLB images to lossless PNG for Blender versions without WebP.
Uses Pillow; preserves the original GLB and does not edit pixel content.
"""
import io, json, struct
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parents[2]
base=root/'Assets/ArtSource/Vegetation/Trellis2/Generated20261203'
for kind in ('pine','broadleaf'):
    folder=base/kind/'cuda'
    data=(folder/f'{kind}-trellis2-original.glb').read_bytes()
    assert data[:4]==b'glTF' and struct.unpack_from('<I',data,8)[0]==len(data)
    length,chunk=struct.unpack_from('<II',data,12)
    assert chunk==0x4e4f534a
    doc=json.loads(data[20:20+length]);offset=20+length
    bin_length,chunk=struct.unpack_from('<II',data,offset)
    assert chunk==0x004e4942
    binary=data[offset+8:offset+8+bin_length]
    textures=folder/'textures';textures.mkdir(exist_ok=True)
    for index,image in enumerate(doc.get('images',[])):
        view=doc['bufferViews'][image['bufferView']];start=view.get('byteOffset',0)
        decoded=Image.open(io.BytesIO(binary[start:start+view['byteLength']])).convert('RGBA')
        decoded.save(textures/f'image{index}.png')
    mapping={}
    for index,material in enumerate(doc['materials']):
        texture=doc['textures'][material['pbrMetallicRoughness']['baseColorTexture']['index']]
        mapping[str(index)]=texture.get('source',texture.get('extensions',{}).get('EXT_texture_webp',{}).get('source'))
    (textures/'mapping.json').write_text(json.dumps(mapping,indent=2)+'\n',encoding='utf8')
    print(kind,len(doc['images']),'embedded images decoded without pixel edits')
