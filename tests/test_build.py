"""Regression tests: all builds run in disposable copies, never the working site."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
IMAGE = 'assets/images/TetraClub_Logo_240727_L1.jpg'
PDF = 'assets/pdf/logicolorite_manual_web.pdf'

class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]; self.ids=set()
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if 'id' in a: self.ids.add(a['id'])
        for k in ('href','src'):
            if k in a: self.links.append(a[k])

class BuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)/'site'
        shutil.copytree(ROOT,self.p,ignore=shutil.ignore_patterns('tests','__pycache__','.git'))
    def load(self,n):
        return json.loads((self.p/'data'/f'{n}.json').read_text(encoding='utf-8'))
    def save(self,n,v):
        (self.p/'data'/f'{n}.json').write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
    def run_build(self,ok=True):
        r=subprocess.run([sys.executable,'build.py'],cwd=self.p,capture_output=True,encoding='utf-8',env={**os.environ,"PYTHONIOENCODING":"utf-8"})
        self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr)
        return r.stdout+r.stderr
    def html(self,n): return (self.p/n).read_text(encoding='utf-8')
    def snapshot(self):
        return {str(p.relative_to(self.p)):p.read_bytes() for p in self.p.rglob('*.html') if 'templates' not in p.parts}
    def crawler_snapshot(self):
        return {n:(self.p/n).read_bytes() for n in ('robots.txt','sitemap.xml') if (self.p/n).exists()}
    def sitemap_urls(self):
        return {n.text for n in ET.parse(self.p/'sitemap.xml').findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')}
    def modify_work(self,fn):
        w=self.load('products'); fn(w[0]); self.save('products',w)
    def add_work(self):
        w=self.load('products'); t=copy.deepcopy(w[0]); t.update(id='test-game',number='03',name='TEST GAME',name_display='TEST GAME',featured=True,home_order=0); w.append(t); self.save('products',w)
    def ready(self):
        s=self.load('site'); s['preview']=False;s['hero']['play_image']=IMAGE;self.save('site',s)
        w=self.load('products')
        for t in w:t['image']=IMAGE
        self.save('products',w)
        n=self.load('news'); n[0]['date']='2026-12-07';self.save('news',n)
    def bad_unchanged(self,expected):
        before=self.snapshot(); manifest=(self.p/'data/generated-products.json').read_bytes()
        log=self.run_build(False); self.assertIn(expected,log); self.assertEqual(before,self.snapshot()); self.assertEqual(manifest,(self.p/'data/generated-products.json').read_bytes())
    def test_01_rebuild_identical(self):
        before=self.snapshot();self.run_build();self.assertEqual(before,self.snapshot())
    def test_breadcrumb_plain_name(self):
        self.run_build()
        for w in self.load('products'):
            html=self.html('products/'+w['id']+'.html')
            name=' '.join(filter(None,[w['name'],w.get('subtitle')]))
            from html import escape
            self.assertIn('<span class="breadcrumb-current">'+escape(name)+'</span>',html)
            crumb=html.split('<div class="breadcrumbs">',1)[1].split('</div>',1)[0]
            self.assertNotIn('<br',crumb)

    def test_02_news_add_hide(self):
        n=self.load('news');n.append(dict(id='test-news',date='2026-12-06',title='TEST NEWS',body=['test body'],published=True));self.save('news',n);self.run_build()
        for f in ('news.html','index.html'):self.assertIn('TEST NEWS',self.html(f))
        n[-1]['published']=False;self.save('news',n);self.run_build()
        for f in ('news.html','index.html'):self.assertNotIn('TEST NEWS',self.html(f))
    def test_03_news_update_order(self):
        before=Links();before.feed(self.html('news.html'));n=self.load('news');n[-1].setdefault('updates',[]).append(dict(date='2026-12-07',body=['TEST UPDATE']));self.save('news',n);self.run_build()
        self.assertIn('TEST UPDATE',self.html('news.html'));self.assertEqual(before.ids, self.parse('news.html').ids)
        for a,b in zip(n,n[1:]):self.assertLess(self.html('news.html').index('id="'+a['id']+'"'),self.html('news.html').index('id="'+b['id']+'"'))
    def parse(self,f):
        l=Links();l.feed(self.html(f));return l
    def test_04_new_product(self):
        self.add_work();self.run_build()
        for f in ('products/test-game.html','products.html','index.html','contact.html'):self.assertIn('TEST GAME',self.html(f))
        self.assertIn('test-game',self.load('generated-products'))
    def test_05_price(self):
        self.modify_work(lambda w:w.update(price='3,333円'));self.run_build();self.assertIn('3,333円',self.html('products/logicolorite.html'))
    def test_06_sold_out_restore(self):
        old=self.load('products')[0]['status'];self.modify_work(lambda w:w.update(status='完売'));self.run_build();self.assertNotIn('class="external booth-banner"',self.html('products/logicolorite.html'))
        self.modify_work(lambda w:w.update(status=old));self.run_build();self.assertIn('class="external booth-banner"',self.html('products/logicolorite.html'))
    def test_07_all_21_photo_slots(self):
        s=self.load('site');s['hero']['play_image']=IMAGE;self.save('site',s)
        w=self.load('products');count=1
        for t in w:
            t['image']=IMAGE;count+=1
            for k in ('gallery','overview','steps'):
                for block in t[k]:block['image']=IMAGE;count+=1
        self.assertEqual(count,21);self.save('products',w);self.run_build()
        for f in ('index.html','products.html','products/logicolorite.html','products/onecoin.html'):self.assertNotIn('class="placeholder"',self.html(f))
    def test_08_video_add_remove(self):
        self.modify_work(lambda w:w.update(video='https://youtu.be/abcdefghijk'));self.run_build();self.assertIn('youtube-nocookie.com/embed/abcdefghijk',self.html('products/logicolorite.html'))
        self.modify_work(lambda w:w.update(video=''));self.run_build();self.assertNotIn('class="product-video"',self.html('products/logicolorite.html'))
    def test_09_pdf_replace(self):
        new='assets/pdf/test manual.pdf';shutil.copyfile(self.p/PDF,self.p/new);self.modify_work(lambda w:w.update(rules=new));self.run_build();self.assertEqual(self.html('products/logicolorite.html').count('../'+new),2)
    def test_10_internal_links(self):
        self.run_build()
        for f in self.snapshot():
            for link in self.parse(f).links:
                u=urlsplit(link)
                if u.scheme or u.netloc:continue
                dest=(self.p/f).parent/unquote(u.path) if u.path else self.p/f
                self.assertTrue(dest.is_file(),(f,link))
                if u.fragment and dest.suffix=='.html':self.assertIn(u.fragment,self.parse(str(dest.resolve().relative_to(self.p))).ids)
    def test_11_duplicate_id(self):
        w=self.load('products');w.append(copy.deepcopy(w[0]));self.save('products',w);self.bad_unchanged('ID')
    def test_12_restore_backup(self):
        before=self.snapshot();w=self.load('products');self.modify_work(lambda t:t.update(price='9,999円'));self.run_build();self.save('products',w);self.run_build();self.assertEqual(before,self.snapshot())
    def test_13_remove_generated_only(self):
        self.add_work();self.run_build();manual=self.p/'products/manual.html';manual.write_text('manual page',encoding='utf-8');w=self.load('products');self.save('products',w[:-1]);self.run_build()
        self.assertFalse((self.p/'products/test-game.html').exists());self.assertEqual(manual.read_text(),'manual page');self.assertNotIn('test-game',self.load('generated-products'));self.assertNotIn('TEST GAME',self.html('products.html'))
        self.assertTrue((self.p/'products/logicolorite.html').exists())
    def test_14_missing_paths_preview(self):
        s=self.load('site');s['hero']['play_image']='assets/images/no-hero.jpg';self.save('site',s)
        w=self.load('products');w[0]['rules']='assets/pdf/no.pdf';w[0]['image']='assets/images/no-main.jpg'
        for k in ('gallery','overview','steps'):w[0][k][0]['image']=f'assets/images/no-{k}.jpg'
        self.save('products',w);n=self.load('news');n[0]['image']='assets/images/no-news.jpg';n[0]['attachments']=[dict(path='assets/pdf/no-attachment.pdf',label='test')];self.save('news',n)
        before=self.snapshot();log=self.run_build(False)
        for x in ('no-hero.jpg','no.pdf','no-main.jpg','no-gallery.jpg','no-overview.jpg','no-steps.jpg','no-news.jpg','no-attachment.pdf'):self.assertIn(x,log)
        self.assertEqual(before,self.snapshot())
    def test_15_production_valid(self):
        self.ready();self.run_build();self.assertNotIn('noindex,nofollow',self.html('index.html'));self.assertIn('data-preview="false"',self.html('index.html'))
    def test_16_production_missing_file(self):
        self.ready();self.modify_work(lambda w:w.update(image='assets/images/no-main.jpg',rules='assets/pdf/no.pdf'));self.bad_unchanged('no-main.jpg')
    def test_17_production_date_missing(self):
        self.ready();n=self.load('news');n[0]['date']=None;self.save('news',n);self.bad_unchanged('掲載日')
    def test_18_production_image_blank(self):
        self.ready();s=self.load('site');s['photo_free']=False;self.save('site',s);self.modify_work(lambda w:w.update(image=''));self.bad_unchanged('作品写真')
    def test_19_no_cleanup_on_failed_build(self):
        self.add_work();self.run_build();w=self.load('products');self.save('products',w[:-1]);self.modify_work(lambda t:t.update(video='invalid'));self.bad_unchanged('video');self.assertTrue((self.p/'products/test-game.html').exists())
    def test_20_reject_bad_path(self):
        for value in ('../outside.jpg','https://example.com/a.jpg','/tmp/a.jpg','assets/images','assets\\images\\a.jpg'):
            with self.subTest(value=value):
                self.modify_work(lambda w:w.update(image=value));self.bad_unchanged(value)
    def test_21_delete_original_generated_page(self):
        w=self.load('products');self.save('products',w[1:]);self.run_build();self.assertFalse((self.p/'products/logicolorite.html').exists());self.assertTrue((self.p/'products/onecoin.html').exists())

    def test_22_preview_metadata(self):
        self.run_build()
        titles=set(); descriptions=set()
        for f in self.snapshot():
            h=self.html(f)
            self.assertIn('noindex,nofollow',h)
            url='https://tetraclub.jp/'+('' if f=='index.html' else f)
            self.assertIn(f'<link rel="canonical" href="{url}">',h)
            self.assertNotIn('<meta property="og:url"',h) if f=='thanks.html' else self.assertIn(f'<meta property="og:url" content="{url}">',h)
            titles.add(h.split('<title>')[1].split('</title>')[0])
            descriptions.add(h.split('<meta name="description" content="')[1].split('"')[0])
        self.assertEqual(len(titles),7);self.assertEqual(len(descriptions),7)
        self.assertFalse((self.p/'sitemap.xml').exists());self.assertNotIn('Sitemap:',self.html('robots.txt'))
        self.assertEqual(self.html('robots.txt'),'User-agent: *\nDisallow:\n')
    def test_23_production_sitemap(self):
        self.ready();self.run_build()
        expected={'https://tetraclub.jp/'+f for f in ('','products.html','news.html','contact.html','products/logicolorite.html','products/onecoin.html')}
        self.assertEqual(expected,self.sitemap_urls())
        self.assertIn('Sitemap: https://tetraclub.jp/sitemap.xml',self.html('robots.txt'))
        for f in self.snapshot():
            self.assertEqual('noindex,nofollow' in self.html(f),f=='thanks.html')
    def test_24_sitemap_add_delete_product(self):
        self.ready();self.add_work();self.run_build();url='https://tetraclub.jp/products/test-game.html';self.assertIn(url,self.sitemap_urls())
        w=self.load('products');self.save('products',w[:-1]);self.run_build();self.assertNotIn(url,self.sitemap_urls());self.assertFalse((self.p/'products/test-game.html').exists())
    def test_25_production_to_preview(self):
        self.ready();self.run_build();self.assertTrue((self.p/'sitemap.xml').exists())
        s=self.load('site');s['preview']=True;self.save('site',s);self.run_build();self.assertFalse((self.p/'sitemap.xml').exists());self.assertNotIn('Sitemap:',self.html('robots.txt'))
        for f in self.snapshot():self.assertIn('noindex,nofollow',self.html(f))
    def test_26_ogp_default_and_card(self):
        self.run_build()
        for f in self.snapshot():
            if f=='thanks.html':continue
            h=self.html(f)
            for tag in ('og:title','og:description','og:type','og:site_name','og:image','og:image:alt','og:image:width','og:image:height','twitter:card','twitter:title','twitter:description','twitter:image','twitter:image:alt'):self.assertIn(tag,h)
            self.assertIn('summary_large_image',h);self.assertIn('https://tetraclub.jp/assets/images/ogp-default.jpg',h)
        self.assertTrue((self.p/'assets/images/ogp-default.jpg').is_file())
    def test_27_ogp_image_priority_and_encoding(self):
        s=self.load('site');s['og_image']=IMAGE;self.save('site',s);self.run_build();self.assertIn('og:image" content="https://tetraclub.jp/'+IMAGE,self.html('news.html'))
        photo='assets/images/test photo.jpg';shutil.copyfile(self.p/IMAGE,self.p/photo)
        s['hero']['play_image']=photo;self.save('site',s);self.modify_work(lambda w:w.update(image=photo));self.run_build()
        for f in ('index.html','products/logicolorite.html'):
            self.assertIn('og:image" content="https://tetraclub.jp/assets/images/test%20photo.jpg',self.html(f));self.assertNotIn('og:image:width',self.html(f))
        s['hero']['og_image']=IMAGE;self.save('site',s);self.modify_work(lambda w:w.update(og_image=IMAGE));self.run_build()
        for f in ('index.html','products/logicolorite.html'):self.assertIn('og:image" content="https://tetraclub.jp/'+IMAGE,self.html(f))
    def test_28_ogp_missing_paths_no_output_changes(self):
        self.ready();self.run_build();before=self.crawler_snapshot();s=self.load('site');s['og_image']='assets/images/no-og.jpg';self.save('site',s);self.bad_unchanged('no-og.jpg');self.assertEqual(before,self.crawler_snapshot())
        s['og_image']='';s['hero']['og_image']='assets/images/no-hero-og.jpg';self.save('site',s);self.bad_unchanged('no-hero-og.jpg');self.assertEqual(before,self.crawler_snapshot())
        s['hero']['og_image']='';self.save('site',s);self.modify_work(lambda w:w.update(og_image='assets/images/no-product-og.jpg'));self.bad_unchanged('no-product-og.jpg');self.assertEqual(before,self.crawler_snapshot())
    def test_29_canonical_domain_and_escaping(self):
        (self.p/'CNAME').write_text('example.org\n');self.modify_work(lambda w:w.update(name='A & B "test"',short='a < b & c'));self.run_build();h=self.html('products/logicolorite.html');self.assertIn('https://example.org/products/logicolorite.html',h);self.assertIn('A &amp; B &quot;test&quot;',h);self.assertIn('a &lt; b &amp; c',h)

if __name__=='__main__':unittest.main()
