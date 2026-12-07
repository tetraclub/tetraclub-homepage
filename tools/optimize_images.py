"""Web photo conversion. Original files are never modified."""
import argparse
import io
from pathlib import Path
import sys

PRESETS={'main':(1600,300,'WEBP'),'detail':(1200,150,'WEBP'),'news':(1200,200,'WEBP'),'ogp':(1200,200,'JPEG')}

def convert(source, folder, preset):
    from PIL import Image, ImageOps, ImageCms
    width,limit,fmt=PRESETS[preset]
    source=Path(source);folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    with Image.open(source) as raw:
        im=ImageOps.exif_transpose(raw)
        # Preserve appearance of embedded color profiles, when convertible.
        profile=im.info.get('icc_profile')
        if profile:
            try:
                im=ImageCms.profileToProfile(im,ImageCms.ImageCmsProfile(io.BytesIO(profile)),ImageCms.createProfile('sRGB'),outputMode='RGBA' if 'A' in im.getbands() else 'RGB')
            except (OSError,ValueError,ImageCms.PyCMSError):
                print('Warning: color profile could not be converted; check output colors.',file=sys.stderr)
        if 'A' in im.getbands() or 'transparency' in im.info:
            rgba=im.convert('RGBA'); background=Image.new('RGB',rgba.size,'white');background.paste(rgba,mask=rgba.getchannel('A'));im=background
        else: im=im.convert('RGB')
        if preset=='ogp':
            # Explicit OGP preset crops from center to the social-card ratio.
            im=ImageOps.fit(im,(1200,630),method=Image.Resampling.LANCZOS)
        else: im.thumbnail((width,width*10),Image.Resampling.LANCZOS)
        for quality in (90,86,82,78,74):
            buf=io.BytesIO()
            opts={'quality':quality, 'method':6} if fmt=='WEBP' else {'quality':quality,'optimize':True,'progressive':True,'subsampling':0}
            im.save(buf,format=fmt,**opts); data=buf.getvalue()
            if len(data)<=limit*1000:break
    ext='.webp' if fmt=='WEBP' else '.jpg'
    suffix='-'+preset; dest=folder/(source.stem+suffix+ext); i=2
    while True:
        try:
            with dest.open('xb') as f:f.write(data)
            break
        except FileExistsError:
            dest=folder/(source.stem+suffix+f'-{i}'+ext);i+=1
    print(f'{source.name}: {source.stat().st_size/1000:.1f} KB -> {dest.name}: {len(data)/1000:.1f} KB ({im.width}x{im.height})')
    if len(data)>limit*1000:print(f'Warning: target {limit} KB exceeded; retained quality. Review before publishing.',file=sys.stderr)
    return dest

def main():
    p=argparse.ArgumentParser(description='Convert photos for the website without changing original files.')
    p.add_argument('files',nargs='*');p.add_argument('--preset',choices=PRESETS);p.add_argument('--out',type=Path,default=Path.home()/'TetraClub-web-images');a=p.parse_args()
    preset=a.preset
    if not preset:
        print('1: main (1600px / 300KB)\n2: detail (1200px / 150KB)\n3: news (1200px / 200KB)\n4: OGP (1200x630 / 200KB, center crop)')
        try:preset=dict(zip('1234',PRESETS))[input('Choose 1-4: ').strip()]
        except (KeyError,EOFError):return 1
    files=a.files
    if not files:
        try:files=[input('Image file path: ').strip().strip('"')]
        except EOFError:return 1
    try:import PIL
    except ImportError:
        print('Pillow is required. Install once: py -3 -m pip install Pillow (or python -m pip install Pillow)',file=sys.stderr);return 1
    failed=False
    for f in files:
        try:convert(f,a.out,preset)
        except (OSError,ValueError) as e:print(f'Error: {f}: {e}',file=sys.stderr);failed=True
    print('Output folder:',a.out)
    return int(failed)

if __name__=='__main__':sys.exit(main())
