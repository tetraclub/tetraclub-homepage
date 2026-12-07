import unittest, json, tempfile, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
IMAGE='assets/images/TetraClub_Logo_240727_L1.jpg'
class PhotoFree(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name)/'site';shutil.copytree(ROOT,self.p,ignore=shutil.ignore_patterns('tests','__pycache__'))
    def load(self,n):return json.loads((self.p/'data'/f'{n}.json').read_text())
    def save(self,n,v):(self.p/'data'/f'{n}.json').write_text(json.dumps(v,ensure_ascii=False),encoding='utf-8')
    def build(self):subprocess.run([sys.executable,'build.py'],cwd=self.p,check=True,capture_output=True)
    def read(self,n):return (self.p/n).read_text()
    def slots(self,counts):
        for f,count in zip(('index.html','products.html','products/logicolorite.html','products/onecoin.html'),counts):
            h=self.read(f);self.assertEqual(h.count('Coming soon'),count,f);self.assertEqual(h.count('class="placeholder"'),count,f);self.assertNotIn('PHOTO / PLACEHOLDER',h)
        self.assertIn('class="hero"',self.read('index.html'));self.assertIn('class="gallery"',self.read('products/logicolorite.html'))
        self.assertNotIn('class="product-video"',self.read('products/logicolorite.html'))
    def test_photo_free_preview(self):
        self.build();self.slots((5,2,10,10))
    def test_release_no_photos(self):
        subprocess.run([sys.executable,'prepare_publish.py','2026-12-07'],cwd=self.p,check=True,capture_output=True)
        self.assertFalse(self.load('site')['preview']);self.assertEqual(self.load('news')[0]['date'],'2026-12-07')
        self.assertTrue((self.p/'sitemap.xml').exists());self.assertNotIn('noindex,nofollow',self.read('index.html'));self.assertIn('noindex,nofollow',self.read('thanks.html'))
        self.slots((5,2,10,10));self.assertIn('送信する</button>',self.read('contact.html'))
        self.assertIn('ogp-default.jpg',self.read('index.html'))
    def test_partial_then_full(self):
        w=self.load('products');w[0]['image']=IMAGE;w[0]['overview'][1]['image']=IMAGE;w[0]['steps'][0]['image']=IMAGE;self.save('products',w);self.build()
        self.slots((3,1,7,10));self.assertIn('game-overview-image',self.read('products/logicolorite.html'))
        for t in w:
            t['image']=IMAGE
            for k in ('gallery','overview','steps'):
                for b in t[k]:b['image']=IMAGE
        self.save('products',w);s=self.load('site');s['hero']['play_image']=IMAGE;self.save('site',s);self.build();self.slots((0,0,0,0))
