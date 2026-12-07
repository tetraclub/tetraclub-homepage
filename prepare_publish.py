"""Prepare local release files; does not upload or send anything."""
from pathlib import Path
from datetime import date
import json, subprocess, sys
P=Path(__file__).resolve().parent
if __name__=='__main__':
    suggested=date.today().isoformat()
    raw=(sys.argv[1] if len(sys.argv)>1 else input(f'Publication date (YYYY-MM-DD) [{suggested}]: ')).strip() or suggested
    publication=date.fromisoformat(raw).isoformat()
    site=P/'data/site.json'; news=P/'data/news.json'
    originals={p:p.read_bytes() for p in (site,news)}
    s=json.loads(originals[site]); n=json.loads(originals[news]); renewal=next(x for x in n if x['id']=='site-renewal')
    # Preserve an existing publication date on subsequent builds.
    if renewal.get('date') and renewal['date']!=publication:
        sys.exit('Publication date already set. Edit data/news.json explicitly to change it.')
    s['preview']=False; renewal['date']=publication
    try:
        for p,v in ((site,s),(news,n)):
            p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        subprocess.run([sys.executable,str(P/'build.py')],cwd=P,check=True)
    except BaseException:
        for p,v in originals.items():p.write_bytes(v)
        raise
    print('Production files prepared locally. No upload performed. Review before deploying.')
