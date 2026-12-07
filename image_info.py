"""Image dimensions for common Web formats, without third-party dependencies."""
import struct
from functools import lru_cache

@lru_cache(maxsize=None)
def dimensions(path):
    try:
        with open(path,'rb') as f:
            h=f.read(32)
            if h[:8]==b'\x89PNG\r\n\x1a\n' and h[12:16]==b'IHDR':
                return struct.unpack('>II',h[16:24])
            if h[:6] in (b'GIF87a',b'GIF89a'):
                return struct.unpack('<HH',h[6:10])
            if h[:4]==b'RIFF' and h[8:12]==b'WEBP':
                kind=h[12:16]
                if kind==b'VP8X': return (1+int.from_bytes(h[24:27],'little'),1+int.from_bytes(h[27:30],'little'))
                if kind==b'VP8L' and h[20]==47:
                    v=int.from_bytes(h[21:25],'little'); return ((v&0x3fff)+1,((v>>14)&0x3fff)+1)
                if kind==b'VP8 ' and h[23:26]==b'\x9d\x01\x2a': return tuple(v&0x3fff for v in struct.unpack('<HH',h[26:30]))
            if h[:2]==b'\xff\xd8':
                f.seek(2); orientation=1
                while True:
                    if f.read(1)!=b'\xff': break
                    m=f.read(1)
                    while m==b'\xff': m=f.read(1)
                    if not m or m in (b'\xda',b'\xd9'): break
                    if m==b'\x01' or 0xd0<=m[0]<=0xd7: continue
                    n=int.from_bytes(f.read(2),'big')-2
                    if n<0: break
                    if m==b'\xe1':
                        data=f.read(n)
                        if data[:6]==b'Exif\0\0':
                            try:
                                t=data[6:]; endian='<' if t[:2]==b'II' else '>'
                                offset=struct.unpack_from(endian+'I',t,4)[0]
                                count=struct.unpack_from(endian+'H',t,offset)[0]
                                for i in range(count):
                                    pos=offset+2+i*12
                                    tag,typ,num=struct.unpack_from(endian+'HHI',t,pos)
                                    if tag==274 and typ==3 and num==1:
                                        orientation=struct.unpack_from(endian+'H',t,pos+8)[0];break
                            except (struct.error,IndexError): pass
                    elif m[0] in (0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf):
                        b=f.read(5); height,width=struct.unpack('>HH',b[1:5]);return (height,width) if orientation in (5,6,7,8) else (width,height)
                    else: f.seek(n,1)
    except (OSError,ValueError,IndexError,struct.error): pass
    return None
