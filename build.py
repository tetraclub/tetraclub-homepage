from pathlib import Path
from string import Template
from html import escape
import json, re, sys
from image_info import dimensions
from datetime import date
from urllib.parse import urlparse, parse_qs, quote
from xml.etree.ElementTree import Element, SubElement, tostring, register_namespace
P=Path(__file__).resolve().parent
load=lambda name:json.loads((P/'data'/f'{name}.json').read_text(encoding='utf-8'))
S=load('site'); W=load('products'); N=load('news'); PRE=bool(S['preview']); PHOTO_FREE=bool(S.get('photo_free',False))
E=lambda s:escape(str(s),quote=True)
# The published origin is shared with GitHub Pages' custom-domain setting.
DOMAIN=(P/'CNAME').read_text(encoding='utf-8').strip().lower()
if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+',DOMAIN):
    raise ValueError('CNAME: 正式なドメイン名を確認してください')
ORIGIN='https://'+DOMAIN
OG_DEFAULT='assets/images/ogp-default.jpg'
def public_url(path):
    return ORIGIN+'/'+quote('' if path=='index.html' else path,safe='/')

def tpl(template_name,**kw):return Template((P/'templates'/f'{template_name}.html').read_text(encoding='utf-8')).substitute(**kw)
def lines(s):return E(s).replace("\n","<br>")
def para(seq):return ''.join(f'<p>{E(s)}</p>' for s in seq)
def pic(label, path='', root='.', sub='', priority='lazy'):
    if path:
        size=dimensions(P/path)
        attrs=f' width="{size[0]}" height="{size[1]}"' if size and all(size) else ''
        # Unknown formats use a fallback ratio until the image is decoded.
        if not attrs: attrs=' style="aspect-ratio:auto 4/3"'
        load='eager' if priority in ('high','normal') else 'lazy'
        hint=' fetchpriority="high"' if priority=='high' else ''
        decode='' if priority=='high' else ' decoding="async"'
        return f'<img src="{E(root+"/"+path)}" alt="{E(label)}"{attrs} loading="{load}"{hint}{decode}>' 
    return f'<div class="placeholder" role="img" aria-label="{E(label)}：写真準備中"><strong>Coming soon</strong></div>'
def title(ja,en,tag='h1',circle=False,underline=False):
    mark = '<svg class="heading-ring" viewBox="0 0 419 268" preserveAspectRatio="none" aria-hidden="true"><path d="M 232 224 C 180 229 105 227 59 209 C 22 195 3 177 11 145 C 22 103 80 65 146 42 C 211 20 283 12 339 30 C 386 45 414 69 400 101 C 385 137 331 166 275 195 C 226 221 180 240 147 251"/></svg>' if circle else ''
    if underline:
        mark += '<svg class="heading-underline" viewBox="0 0 160 22" preserveAspectRatio="none" aria-hidden="true"><path d="M 3 15 Q 74 6 157 2 Q 89 9 3 18 Z" fill="currentColor"/><path d="M 19 21 Q 46 16 75 13" fill="none" stroke="currentColor" stroke-width="1.1" stroke-linecap="round"/></svg>'
    cls = ('circled ' if circle else '') + ('underlined' if underline else '')
    cls = cls.strip()
    return f'<div class="section-title {cls}"><{tag}>{E(ja)}{mark}</{tag}><span class="slash" aria-hidden="true">／</span><span class="en">{E(en)}</span></div>' 
def side(ja,en):return f'<div class="side-title"><h2>{E(ja)}</h2><span class="en">／ {E(en)}</span></div>'
def ext(url,label):return f'<a class="external" href="{E(url)}" target="_blank" rel="noopener noreferrer">{E(label)}</a>'
def subtitle(w):return f'<p class="subtitle">{E(w["subtitle"])}</p>' if w.get('subtitle') else ''
def full(w):return ' '.join(filter(None,[w['name'],w.get('subtitle')]))
def spec(w):return E(' / '.join(w[k] for k in ['players','time','age']))
def display_name(w):return w.get('name_display',E(w['name']))
def detail(w):return f'<a class="detail-link" href="products/{E(w["id"])}.html" aria-label="{E(full(w))}を詳しく見る">詳しく見る</a>'
for seq in (W,N):
    ids=[v['id'] for v in seq];assert len(ids)==len(set(ids)) and all(re.fullmatch(r'[a-z0-9][a-z0-9-]*',i) for i in ids),'IDを確認してください'
assert all(re.fullmatch(r'[0-9]+',str(w['number'])) and int(w['number'])>0 for w in W),'作品番号は正の整数を指定してください'
assert len({int(w['number']) for w in W})==len(W),'作品番号が重複しています'
for n in N:
    if n.get('date'):date.fromisoformat(n['date'])
    for u in n.get('updates',[]):date.fromisoformat(u['date'])
    if not PRE and n.get('published') and not n.get('sample'):
        assert n.get('date'),'公開前にお知らせの掲載日を設定してください：'+n['title']
news=sorted([n for n in N if n.get('published') and (PRE or not n.get('sample'))],key=lambda n:n.get('date') or '9999-12-31',reverse=True)
if not PRE:
    assert all(w.get('price') not in ('未確定','') and w.get('status')!='確認中' for w in W),'公開前に価格・販売状況を確定してください'
    if not PHOTO_FREE:
        assert all(w.get('image') for w in W),'公開前に作品写真を登録してください'
        assert S['hero']['play_image'],'公開前にメイン写真を登録してください'
# Validate registered local files before writing any HTML. Empty optional fields
# remain valid (including the intentional photo placeholders in preview mode).
def validate_assets():
    errors=[]
    def check(value, label, optional=True, image_limit=None):
        if optional and (value is None or value==''):
            return
        if not isinstance(value,str) or not value.strip():
            errors.append(f'{label}: ファイルパスが未設定または不正です')
            return
        parsed=urlparse(value)
        if (parsed.scheme or parsed.netloc or parsed.query or parsed.fragment
                or value.startswith('/') or '\\' in value or '..' in value.split('/')
                or '%' in value):
            errors.append(f'{label}: サイト内の相対パスを指定してください：{value}')
            return
        path=(P/value).resolve()
        if P not in path.parents or not path.is_file():
            errors.append(f'{label}: ファイルが見つかりません：{value}')
        elif image_limit is not None:
            size=path.stat().st_size
            if size>image_limit*1000:
                print(f'Warning: {label}: 画像容量 {size/1000:.0f} KB（目安 {image_limit} KB）: {value}',file=sys.stderr)
            if not dimensions(path):
                print(f'Warning: {label}: 画像サイズを取得できません。JPEG・PNG・WebP・GIFを推奨します: {value}',file=sys.stderr)
    check(OG_DEFAULT, '共通OGP画像', optional=False, image_limit=200)
    check(S.get('og_image'), 'サイト共通 / og_image', image_limit=200)
    check(S['hero'].get('play_image'), 'トップページ / hero.play_image', image_limit=300)
    check(S['hero'].get('og_image'), 'トップページ / hero.og_image', image_limit=200)
    for w in W:
        label=full(w)
        check(w.get('image'), f'{label} / image', image_limit=300)
        check(w.get('og_image'), f'{label} / og_image', image_limit=200)
        check(w.get('rules'), f'{label} / rules')
        for section in ('gallery','overview','steps'):
            for i, block in enumerate(w.get(section,[]),1):
                if isinstance(block,dict):
                    check(block.get('image'), f'{label} / {section}[{i}].image', image_limit=150)
    for n in N:
        label=n['title']
        check(n.get('image'), f'{label} / image', image_limit=200)
        for i,a in enumerate(n.get('attachments',[]),1):
            check(a.get('path'), f'{label} / attachments[{i}].path', optional=False)
    if errors:
        print('Build failed: 登録ファイルを確認してください。HTMLは変更していません。',file=sys.stderr)
        for error in errors: print(' - '+error,file=sys.stderr)
        raise SystemExit(1)
validate_assets()

# Only remove pages known to have been generated by this builder. Never sweep
# the whole products directory. The initial manifest is shipped with v0.31.
manifest=P/'data'/'generated-products.json'
previous=json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else []
if not isinstance(previous,list) or not all(isinstance(i,str) and re.fullmatch(r'[a-z0-9][a-z0-9-]*',i) for i in previous):
    raise ValueError('data/generated-products.json が不正です。バックアップから復元してください')
current={w['id'] for w in W}
stale=sorted(set(previous)-current)
pending_pages={}
navs=[('index.html','ホーム'),('products.html','作品紹介'),('news.html','お知らせ'),('contact.html','お問い合わせ')]
# Metadata is independent of the visible page content.
SEO={
    'index.html': ('てとら倶楽部｜オリジナルボードゲーム制作サークル','てとら倶楽部の公式サイト。家族や友人と楽しめるオリジナルボードゲームを制作しています。作品紹介、遊び方、ルールブック、イベント出展情報を掲載。'),
    'products.html': ('ボードゲーム作品紹介｜てとら倶楽部','てとら倶楽部が制作したオリジナルボードゲームの一覧。各作品の特徴、遊び方、ルールブック、販売情報をご紹介します。'),
    'news.html': ('お知らせ・イベント出展情報｜てとら倶楽部','てとら倶楽部の新作ゲームやイベント出展、公式サイトに関するお知らせと過去の活動記録。'),
    'contact.html': ('お問い合わせ｜てとら倶楽部','てとら倶楽部へのお問い合わせ窓口。ゲームのルール、製品、購入、取材、イベントやお取引に関するご連絡はこちら。'),
    'thanks.html': ('送信完了｜てとら倶楽部','てとら倶楽部のお問い合わせ送信完了ページ。'),
}
indexable=[]
def metadata(path, caption, desc, work):
    if work is not None:
        label=full(work)
        head_title=label+'｜遊び方・ルール｜てとら倶楽部'
        description=desc+' '+label+'の遊び方、ルールブック、商品情報を紹介します。'
        share_title=label+'｜てとら倶楽部'
        share_desc=desc
        image=work.get('og_image') or work.get('image')
        alt=label+'の作品画像'
    else:
        head_title,description=SEO[path]
        share_title=head_title
        share_desc=description
        image=(S['hero'].get('og_image') or S['hero'].get('play_image')) if path=='index.html' else None
        alt='ゲームのプレイ風景'
    if not image:
        image=S.get('og_image') or OG_DEFAULT
        alt='てとら倶楽部の共通画像'
    url=public_url(path)
    noindex=PRE or path=='thanks.html'
    tags=['<meta name="robots" content="noindex,nofollow">'] if noindex else []
    tags.append(f'<link rel="canonical" href="{E(url)}">')
    if path!='thanks.html':
        for key,value in [('og:type','website'),('og:locale','ja_JP'),('og:site_name','てとら倶楽部'),('og:title',share_title),('og:description',share_desc),('og:url',url),('og:image',public_url(image)),('og:image:alt',alt)]:
            tags.append(f'<meta property="{key}" content="{E(value)}">')
        # Dimensions are known for the bundled fallback only; do not invent them for uploaded photos.
        if image==OG_DEFAULT:
            tags.extend(['<meta property="og:image:width" content="1200">','<meta property="og:image:height" content="630">'])
        for key,value in [('twitter:card','summary_large_image'),('twitter:title',share_title),('twitter:description',share_desc),('twitter:image',public_url(image)),('twitter:image:alt',alt)]:
            tags.append(f'<meta name="{key}" content="{E(value)}">')
    if not noindex:indexable.append(url)
    return head_title,description,''.join(tags)
def page(path,caption,active,body,desc='',home=False,work=None):
    root='..' if '/' in path else '.'
    nav=''.join(f'<a href="{root}/{f}"'+(' aria-current="page"' if f==active else '')+f'>{t}</a>' for f,t in navs)
    links=''.join(f'<a href="{root}/{f}">{t}</a>' for f,t in navs)
    head_title,description,tags=metadata(path,caption,desc,work)
    result=tpl('base',title=E(head_title),description=E(description),root=root,metadata=tags,preview=str(PRE).lower(),header=tpl('header',root=root,nav=nav),footer=tpl('footer',root=root,links=links,x=E(S['x']),booth=E(S['booth'])),main_class='home' if home else 'page',body=body)
    pending_pages[path]=result
lookup={w['id']:w for w in W}
hero=[lookup[x] for x in S['hero']['products'] if x in lookup]
while len(hero)<2:hero.append({'name':'作品写真','image':''})
collage=f'''<h1 class="skip">てとら倶楽部</h1><section class="hero" aria-label="メインビジュアル"><span class="crop tl" aria-hidden="true"></span><span class="crop tr" aria-hidden="true"></span><span class="crop bl" aria-hidden="true"></span><span class="crop br" aria-hidden="true"></span><div class="photo tape hero-main">{pic('ゲームのプレイ風景',S['hero']['play_image'],sub='メイン写真',priority='high')}</div><div class="photo tape-corner hero-two">{pic(hero[0]['name'],hero[0]['image'],sub='作品写真',priority='normal')}</div><div class="photo tape hero-three">{pic(hero[1]['name'],hero[1]['image'],sub='作品写真',priority='normal')}</div><svg class="proof" viewBox="0 0 1000 760" preserveAspectRatio="none" aria-hidden="true"><path class="proof-ring" d="M 232 224 C 180 229 105 227 59 209 C 22 195 3 177 11 145 C 22 103 80 65 146 42 C 211 20 283 12 339 30 C 386 45 414 69 400 101 C 385 137 331 166 275 195 C 226 221 180 240 147 251" transform="translate(25 42) scale(2.48 3.15) translate(-9 -22)"/><path class="proof-ring-mobile" d="M 232 224 C 180 229 105 227 59 209 C 22 195 3 177 11 145 C 22 103 80 65 146 42 C 211 20 283 12 339 30 C 386 45 414 69 400 101 C 385 137 331 166 275 195 C 226 221 180 240 147 251" transform="translate(25 42) scale(2.48 3.15) translate(-9 -22)"/><path class="proof-arrow" d="M -115 8 C -27 8 135 94 285 303 M 204 260 Q 247 281 285 303 Q 277 255 253 220"/><path class="proof-arrow-mobile" d="M -26 12 C 69 13 177 103 302 290 M 226 249 Q 263 272 302 290 Q 290 244 270 212"/></svg></section>'''
featured=sorted([w for w in W if w.get('featured')],key=lambda w:w.get('home_order',999))[:4]
def home_card(w):return f'<article class="home-work">{pic(w["name"],w["image"],sub="作品写真")}<div><span class="work-no">{E(w["number"])}</span><h3 class="work-name">{display_name(w)}</h3>{subtitle(w)}<p class="description">{E(w["short"])}</p><p class="spec">{spec(w)}</p>{detail(w)}</div></article>'
def date_label(n):return E(n['date'].replace('-','.')) if n.get('date') else '公開日未定'
def news_date(n):
    return f'<time class="date" datetime="{E(n["date"])}">{date_label(n)}</time>' if n.get('date') else f'<span class="date">{date_label(n)}</span>'
def newsrow(n):return f'<a class="news-row home-news" href="news.html#{E(n["id"])}">{news_date(n)}<span>{E(n["title"])}</span></a>'
home=collage+'<section class="home-works">'+title('作品紹介','WORKS','h2',True)+'<div class="work-grid">'+''.join(map(home_card,featured))+'</div><div class="more-row"><a class="more" href="products.html">すべての作品を見る</a></div></section><section class="split-section news-split">'+side('お知らせ','NEWS')+'<div class="split-content">'+(''.join(map(newsrow,news[:5])) or '<p>現在掲載中のお知らせはありません。</p>')+'<div class="more-row"><a class="more" href="news.html">すべてのお知らせを見る</a></div></div></section><section class="split-section about">'+side('サークルについて','ABOUT')+'<div class="split-content">'+para(S['about'])+'</div></section>'
page('index.html','','index.html',home,home=True)
def catalog(w,priority='lazy'):return f'<article class="catalog-card" id="{E(w["id"])}" data-number="{int(w["number"])}"><div class="photo tape">{pic(w["name"],w["image"],sub="作品写真",priority=priority)}</div><span class="work-no">No.{E(w["number"])}</span><h2 class="work-name">{display_name(w)}</h2>{subtitle(w)}<p class="description">{E(w["short"])}</p><p class="spec">{spec(w)}</p><div class="more-row">{detail(w)}</div></article>'
sort_control='<div class="catalog-sort" hidden><label for="catalog-order">並び順</label><select id="catalog-order" aria-controls="catalog-list"><option value="desc">新しい作品順（降順）</option><option value="asc">古い作品順（昇順）</option></select></div>'
page('products.html','作品紹介','products.html',title('作品紹介','WORKS',underline=True)+sort_control+'<div class="work-grid catalog" id="catalog-list">'+''.join(catalog(w,'normal' if i<2 else 'lazy') for i,w in enumerate(sorted(W,key=lambda w:int(w['number']),reverse=True)))+'</div>')
def video_block(w):
    url=(w.get('video') or '').strip()
    if not url:
        return ''
    parsed=urlparse(url)
    if parsed.scheme not in ('https','http') or not parsed.netloc:
        raise ValueError(f"{w['id']}: videoにはhttp(s)の動画URLを指定してください")
    host=parsed.hostname or ''
    parts=parsed.path.strip('/').split('/')
    vid=''
    if host=='youtu.be':
        vid=parts[0]
    elif host in ('youtube.com','www.youtube.com','m.youtube.com','www.youtube-nocookie.com','youtube-nocookie.com'):
        if parsed.path=='/watch':
            vid=parse_qs(parsed.query).get('v',[''])[0]
        elif len(parts)>=2 and parts[0] in ('embed','shorts','live'):
            vid=parts[1]
    link=f'<p>{ext(url,"プレイ動画を見る")}</p>'
    if re.fullmatch(r'[A-Za-z0-9_-]{11}',vid):
        return f'<div class="product-video"><iframe src="https://www.youtube-nocookie.com/embed/{E(vid)}" title="{E(full(w))}のプレイ動画" loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe>{link}</div>'
    return f'<div class="product-video">{link}</div>'
def overview_blocks(w):
    result=[]
    for block in w.get('overview',[]):
        if isinstance(block,str):
            result.append(f'<p>{E(block)}</p>')
        else:
            image=pic(block['title'],block.get('image',''),'..',sub='ゲーム紹介写真')
            content=''.join(f'<p>{lines(t)}</p>' for t in block['body'])
            result.append(f'<article class="game-overview-block"><div class="game-overview-image">{image}</div><div class="game-overview-copy"><h3>{E(block["title"])}</h3>{content}</div></article>')
    return '<div class="game-overview">'+''.join(result)+'</div>'
for w in W:
    gallery=''.join(pic(g['label'],g.get('image',''),'..') for g in w.get('gallery',[]))
    steps=''.join(f'<article>{pic(s["title"],s.get("image",""),"..")}<div><h3><span class="step-number">{i:02d}</span> {E(s["title"])}</h3><p>{lines(s["text"])}</p></div></article>' for i,s in enumerate(w['steps'],1))
    howto_end='<div class="howto-end">'+para(w["howto_end"])+'</div>' if w.get("howto_end") else ""
    catch=f'<p class="product-catch">{lines(w["catch"])}</p>' if w.get("catch") else ""
    video=video_block(w)
    rules=f'<p class="rule-links"><a href="../{E(w["rules"])}" target="_blank" rel="noopener">ルールブック（PDF）を開く</a>　<a href="../{E(w["rules"])}" download>ダウンロード ↓</a></p>' if w.get('rules') else ('<p class="optional-note">ルールブック（PDF）掲載予定（仮枠）</p>' if PRE else '<p>現在ダウンロードできる資料はありません。</p>')
    shop_ring = '<svg class="shop-ring" viewBox="0 0 419 268" preserveAspectRatio="none" aria-hidden="true"><path d="M 232 224 C 180 229 105 227 59 209 C 22 195 3 177 11 145 C 22 103 80 65 146 42 C 211 20 283 12 339 30 C 386 45 414 69 400 101 C 385 137 331 166 275 195 C 226 221 180 240 147 251"/></svg>'
    shop_link = f'<a class="external booth-banner" href="{E(w["booth"])}" target="_blank" rel="noopener noreferrer"><img src="https://asset.booth.pm/static-images/banner/200x40_01.png" width="200" height="40" loading="lazy" decoding="async" alt="{E(full(w))}をBOOTHで見る">{shop_ring}</a>' if w.get("booth") and w["status"]!="完売" else ""
    shop=f'<p>販売価格：{E(w["price"])}　／　販売状況：{E(w["status"])}</p>'+(f'<p>{shop_link}</p>' if shop_link else "")
    body=tpl('product',name=display_name(w),number=E(w['number']),id=E(w['id']),subtitle=subtitle(w),short=E(w['short']),spec=spec(w),main_image=pic(w['name'],w['image'],'..',priority='high'),gallery=gallery,overview=overview_blocks(w),steps=steps,howto_end=howto_end,catch=catch,video=video,contents='<ul>'+''.join(f'<li>{E(x)}</li>' for x in w['contents'])+'</ul>',rules=rules,shop=shop)
    page('products/'+w['id']+'.html',full(w),'products.html',body,w['short'],work=w)
def article(n):
    body=para(n['body'])
    if n.get('event'):
        body+='<div class="news-event"><h3>開催情報</h3><dl>'+''.join(f'<div><dt>{E(k)}：</dt><dd>{E(v)}</dd></div>' for k,v in n['event'].items())+'</dl></div>'
    if n.get('image'):body+=pic(n['title'],n['image'])
    for l in n.get('links',[]):body+=f'<p>{ext(l["url"],l["label"])}</p>'
    for a in n.get('attachments',[]):body+=f'<p><a href="{E(a["path"])}" download>{E(a["label"])} ↓</a></p>'
    for u in n.get('updates',[]):
        body+=f'<section class="news-update"><h3><time datetime="{E(u["date"])}">{E(u["date"].replace("-","."))}</time> {E(u.get("label","追記"))}</h3>{para(u["body"])}</section>'
    return f'<details id="{E(n["id"])}"><summary>{news_date(n)}<span class="news-title">{E(n["title"])}</span></summary><div class="news-body">{body}</div></details>'
page('news.html','お知らせ','news.html',title('お知らせ','NEWS')+('<p class="news-archive-note">過去の出展記事は、リニューアルに伴い活動記録をもとに再構成しています。掲載日は開催日の3か月前を基準とし、アニマーレは当落発表日としています。</p>' if any(n.get('archival') for n in news) else '')+'<div class="news-list">'+(''.join(map(article,news)) or '<p>現在掲載中のお知らせはありません。</p>')+'</div>')
fields=[('name','お名前',True),('email','メールアドレス',True),('category','お問い合わせ種別',True),('work','対象作品',False),('message','お問い合わせ内容',True)]
cats=['ゲームのルールについて','製品の不備・不足について','購入・販売について','取材・掲載について','イベント・お取引について','その他']
def options(seq):return '<option value="">選択してください</option>'+''.join(f'<option value="{E(x)}">{E(x)}</option>' for x in seq)
def field(key,label,required):
    req=' required' if required else ''; attrs=f'id="{key}" name="{key}" aria-describedby="error-{key}"{req}'
    if key=='category':inp=f'<select {attrs}>{options(cats)}</select>'
    elif key=='work':inp=f'<select {attrs}>{options([full(w) for w in W]+["特定の作品なし・その他"])}</select>'
    elif key=='message':inp=f'<textarea {attrs} rows="6" maxlength="5000" placeholder="お問い合わせ内容をご記入ください。"></textarea>'
    else:inp=f'<input {attrs} type="{"email" if key=="email" else "text"}" autocomplete="{"email" if key=="email" else "name"}" maxlength="200" placeholder="{"example@example.com" if key=="email" else "ニックネーム可"}">'
    return f'<div class="form-row"><label for="{key}">{label} <span class="{"required" if required else "optional"}">{"必須" if required else "任意"}</span></label><div>{inp}<span class="error" id="error-{key}" aria-live="polite"></span></div></div>'
# preview deliberately omits action; no real submit possible without JS. In production JS sends only after confirmation.
contact=title('お問い合わせ','CONTACT')+'<div class="contact"><p class="intro">作品や活動に関するお問い合わせは、以下のフォームよりお願いいたします。</p>'+('<p class="notice">試作版：入力・確認の動作のみ確認できます。メールは送信されません。</p>' if PRE else '')+f'<form id="contact-form" data-endpoint="{E(S["form_endpoint"])}" method="post" novalidate><div id="edit-panel"><div class="honey" aria-hidden="true"><label>空欄のままにしてください<input type="text" name="_honey" tabindex="-1" autocomplete="off"></label></div>'+''.join(field(*f) for f in fields)+'<p class="spec">ご入力いただいた情報は、お問い合わせへの対応に使用いたします。</p><div class="actions"><button class="button" type="submit">送信内容を確認する →</button></div></div></form><noscript><p>お問い合わせフォームの利用にはJavaScriptが必要です。</p></noscript><section id="confirm-panel" hidden><h2 id="confirm-heading" tabindex="-1">お問い合わせ内容の確認</h2><p>入力内容をご確認ください。</p><dl>'+''.join(f'<div class="confirm-item"><dt>{l}</dt><dd id="value-{k}"></dd></div>' for k,l,_ in fields)+'</dl><div class="actions"><button type="button" id="edit-back" class="button secondary">入力内容を修正する</button><button type="button" id="send" class="button">送信する'+('（試作）' if PRE else '')+'</button></div><p class="status" id="form-status" role="status" hidden></p></section></div>'
page('contact.html','お問い合わせ','contact.html',contact)
page('thanks.html','送信完了','contact.html',title('送信完了','CONTACT')+('<p class="notice">試作版の送信完了画面サンプルです。実際には送信されていません。</p>' if PRE else '<p>お問い合わせを受け付けました。<br>内容を確認のうえ、ご入力いただいたメールアドレスへ必要に応じて返信いたします。</p>')+'<a class="back" href="index.html">トップページに戻る</a>')
# Generate crawler files only after all pages have rendered successfully.
# Keep preview crawlable so crawlers can read noindex; preview is never for public upload.
robots='User-agent: *\nDisallow:\n'
sitemap=None
if not PRE:
    robots+='Sitemap: '+public_url('sitemap.xml')+'\n'
    ns='http://www.sitemaps.org/schemas/sitemap/0.9'
    register_namespace('',ns)
    urlset=Element('{'+ns+'}urlset')
    for url in indexable:
        SubElement(SubElement(urlset,'{'+ns+'}url'),'{'+ns+'}loc').text=url
    sitemap=tostring(urlset,encoding='utf-8',xml_declaration=True)
# All pages have rendered successfully in memory before updating files.
for path,result in pending_pages.items():
    dest=P/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(result,encoding='utf-8')
for product_id in stale:
    dest=P/'products'/f'{product_id}.html'
    if dest.is_file() or dest.is_symlink():
        dest.unlink()
        print('Removed generated page:',f'products/{product_id}.html')
(P/'robots.txt').write_text(robots,encoding='utf-8')
if sitemap is not None:
    (P/'sitemap.xml').write_bytes(sitemap)
else:
    (P/'sitemap.xml').unlink(missing_ok=True)
manifest.write_text(json.dumps(sorted(current),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Generated: index, products, news, contact, thanks and',len(W),'product pages.')
