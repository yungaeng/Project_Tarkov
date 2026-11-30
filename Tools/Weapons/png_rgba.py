"""Lossless 8-bit RGB/RGBA PNG IO for deterministic atlas-cell replacement."""
import struct
import zlib
import numpy as np


def read(path):
    raw = path.read_bytes()
    if raw[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('Not a PNG')
    offset, compressed = 8, bytearray()
    while offset < len(raw):
        length = struct.unpack_from('>I', raw, offset)[0]
        kind, data = raw[offset+4:offset+8], raw[offset+8:offset+8+length]
        if kind == b'IHDR':
            w,h,depth,color,compression,filtering,interlace = struct.unpack('>IIBBBBB',data)
            if depth != 8 or color not in (2,6) or interlace != 0:
                raise ValueError('Expected noninterlaced RGB/RGBA8 PNG')
        elif kind == b'IDAT':
            compressed.extend(data)
        offset += length+12
    channels = 4 if color == 6 else 3
    data = zlib.decompress(compressed)
    stride = w*channels
    decoded = np.zeros((h,stride),dtype=np.uint8)
    for y in range(h):
        flag = data[y*(stride+1)]
        row = bytearray(data[y*(stride+1)+1:(y+1)*(stride+1)])
        prior = decoded[y-1] if y else np.zeros(stride,dtype=np.uint8)
        for x in range(stride):
            a = row[x-channels] if x >= channels else 0
            b = int(prior[x]); c = int(prior[x-channels]) if x >= channels else 0
            if flag == 0: predictor=0
            elif flag == 1: predictor=a
            elif flag == 2: predictor=b
            elif flag == 3: predictor=(a+b)//2
            elif flag == 4:
                p=a+b-c; pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
                predictor=a if pa<=pb and pa<=pc else b if pb<=pc else c
            else: raise ValueError('Invalid PNG row filter')
            row[x]=(row[x]+predictor)&255
        decoded[y]=np.frombuffer(row,dtype=np.uint8)
    decoded=decoded.reshape(h,w,channels)
    if channels==3:
        decoded=np.concatenate((decoded,np.full((h,w,1),255,dtype=np.uint8)),axis=2)
    return decoded


def write(path, pixels):
    h,w,c=pixels.shape
    assert c==4 and pixels.dtype==np.uint8
    def chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    rows=b''.join(b'\0'+pixels[y].tobytes() for y in range(h))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(rows,9))+chunk(b'IEND',b''))
