"""Regression tests for v0.33 performance features (temporary site copies)."""
import importlib.util
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
IMAGE='assets/images/TetraClub_Logo_240727_L1.jpg'
class Images(HTMLParser):
    def __init__(self,html):
        super().__init__();self.images=[];self.feed(html)
    def handle_starttag(self,tag,attrs):
        if tag=='img':self.images.append(dict(attrs))
class PerformanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name)/'site'
        shutil.copytree(ROOT,self.p,ignore=shutil.ignore_patterns('tests','__pycache__','.git'))
    def load(self,n):return json.loads((self.p/'data'/f'{n}.json').read_text(encoding='utf-8'))
    def save(self,n,v):(self.p/'data'/f'{n}.json').write_text(json.dumps(v,ensure_ascii=False),encoding='utf-8')
    def build(self):
        r=subprocess.run([sys.executable,'build.py'],cwd=self.p,capture_output=True,encoding='utf-8');self.assertEqual(r.returncode,0,r.stdout+r.stderr);return r.stdout+r.stderr
    def read(self,n):return (self.p/n).read_text(encoding='utf-8')
    def photos(self):
        s=self.load('site');s['hero']['play_image']=IMAGE;self.save('site',s)
        w=self.load('products')
        for t in w:
            t['image']=IMAGE
            for k in ('gallery','overview','steps'):
                for b in t[k]:b['image']=IMAGE
        self.save('products',w)
        n=self.load('news');n[0]['image']=IMAGE;self.save('news',n)
    def test_30_priorities(self):
        self.photos();self.build()
        for f,eager,lazy in [('index.html',3,2),('products.html',2,0),('products/logicolorite.html',1,9),('products/onecoin.html',1,9),('news.html',0,1)]:
            images=[a for a in Images(self.read(f)).images if a.get('alt') and a['src'].endswith(IMAGE)]
            self.assertEqual(sum(a.get('loading')=='eager' for a in images),eager,f)
            self.assertEqual(sum(a.get('loading')=='lazy' for a in images),lazy,f)
            self.assertEqual(sum(a.get('fetchpriority')=='high' for a in images),int(f=='index.html' or f.startswith('products/')),f)
    def test_31_dimensions(self):
        self.photos();self.build()
        for f in ('index.html','products.html','products/logicolorite.html','news.html'):
            images=[a for a in Images(self.read(f)).images if a.get('alt') and a['src'].endswith(IMAGE)]
            self.assertTrue(images)
            for a in images:self.assertEqual((a['width'],a['height']),('768','543'))
    def test_32_font_loading(self):
        self.build();self.assertNotIn('@import',self.read('assets/css/style.css'))
        for f in ('index.html','products/logicolorite.html'):
            h=self.read(f);self.assertIn('rel="preconnect" href="https://fonts.googleapis.com"',h);self.assertIn('rel="preconnect" href="https://fonts.gstatic.com" crossorigin',h);self.assertIn('IBM+Plex+Mono:wght@400;500;600&amp;family=Noto+Sans+JP:wght@400;500;600;700;800;900&amp;display=swap',h)
    def test_33_size_warning(self):
        photo='assets/images/large.jpg';(self.p/photo).write_bytes((self.p/IMAGE).read_bytes()+b'\0'*310000)
        s=self.load('site');s['hero']['play_image']=photo;self.save('site',s)
        w=self.load('products');w[0]['gallery'][0]['image']=photo;self.save('products',w)
        log=self.build();self.assertIn('目安 300 KB',log);self.assertIn('目安 150 KB',log);self.assertIn(photo,self.read('index.html'))
    def test_34_unregistered_photo_no_warning(self):
        self.assertNotIn('Warning:',self.build());self.assertIn('Coming soon',self.read('index.html'))
    def test_35_archive_separated(self):
        self.assertFalse((self.p/'assets/original').exists());self.assertLess((self.p/IMAGE).stat().st_size,61198)
        for f in self.p.rglob('*.html'):self.assertNotIn('assets/original/',f.read_text(encoding='utf-8'))
    @unittest.skipUnless(importlib.util.find_spec('PIL'),'Pillow not installed')
    def test_36_image_conversion(self):
        from PIL import Image
        source=Path(self.tmp.name)/'source photo.jpg';Image.new('RGB',(2400,1800),'#bd7654').save(source,quality=95)
        digest=hashlib.sha256(source.read_bytes()).digest();out=Path(self.tmp.name)/'converted'
        for preset,size,ext in [('main',(1600,1200),'.webp'),('detail',(1200,900),'.webp'),('news',(1200,900),'.webp'),('ogp',(1200,630),'.jpg')]:
            r=subprocess.run([sys.executable,str(self.p/'tools/optimize_images.py'),'--preset',preset,'--out',str(out),str(source)],capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr)
            dest=out/(source.stem+'-'+preset+ext)
            with Image.open(dest) as im:self.assertEqual(im.size,size)
        existing=(out/'source photo-main.webp').read_bytes();subprocess.run([sys.executable,str(self.p/'tools/optimize_images.py'),'--preset','main','--out',str(out),str(source)],check=True,capture_output=True)
        self.assertTrue((out/'source photo-main-2.webp').exists());self.assertEqual(existing,(out/'source photo-main.webp').read_bytes());self.assertEqual(digest,hashlib.sha256(source.read_bytes()).digest())
    @unittest.skipUnless(importlib.util.find_spec('PIL'),'Pillow not installed')
    def test_37_formats_and_orientation(self):
        from PIL import Image
        sys.path.insert(0,str(ROOT));from image_info import dimensions
        for fmt in ('PNG','GIF','WEBP','JPEG'):
            p=Path(self.tmp.name)/fmt;Image.new('RGB',(320,240),'red').save(p,format=fmt);self.assertEqual(dimensions(p),(320,240))
        p=Path(self.tmp.name)/'rotated.jpg';exif=Image.Exif();exif[274]=6;Image.new('RGB',(320,240),'red').save(p,exif=exif);self.assertEqual(dimensions(p),(240,320))
if __name__=='__main__':unittest.main()
