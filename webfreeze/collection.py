"""Bounded same-origin collections, with an offline, script-free reader."""
from collections import deque
from html import escape
from urllib.parse import urlsplit, urljoin, urldefrag
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import json, time, hashlib, base64
from .engine import capture, public_url, CSP
from .navigation import origin, content_target, page_key

MAX_PAGES = 24
MAX_COLLECTION_BYTES = 48 * 1024 * 1024
MAX_COLLECTION_SECONDS = 300


def candidates(url, links):
    seen=set()
    for link in links:
        target=content_target(url,link)
        if target:
            key=page_key(target)
            if key not in seen:
                seen.add(key); yield key


BRIDGE = r'''(()=>{'use strict';
const scrollToFragment=value=>{let id;try{id=decodeURIComponent(value)}catch{id=value}if(!id){window.scrollTo(0,0);return}const el=document.getElementById(id)||Array.from(document.getElementsByName(id))[0];if(el)el.scrollIntoView();};
document.addEventListener('click',e=>{const a=e.target.closest('[data-wf-route]');if(!a)return;e.preventDefault();parent.postMessage({type:'wf:navigate',route:a.getAttribute('data-wf-route')},'*');});
document.addEventListener('keydown',e=>{if(e.key!=='Enter'&&e.key!==' ')return;const a=e.target.closest('[data-wf-route]');if(!a||a.tagName.toLowerCase()==='a')return;e.preventDefault();a.click();});
window.addEventListener('message',e=>{if(e.source!==parent||!e.data||e.data.type!=='wf:fragment'||typeof e.data.fragment!=='string')return;scrollToFragment(e.data.fragment);});
})();'''
CONTROLLER = r'''(()=>{'use strict';
const pages=Array.from(document.querySelectorAll('main>section'));let active=-1,fragment='',frame=null;
const read=()=>{const m=location.hash.match(/^#page-(\d+)(?:\/(.*))?$/);let i=m?Number(m[1])-1:0;return [Number.isInteger(i)&&i>=0&&i<pages.length?i:0,m?m[2]||'':''];};
const send=()=>{if(frame&&frame.contentWindow)frame.contentWindow.postMessage({type:'wf:fragment',fragment},'*');};
const render=()=>{const [i,f]=read();fragment=f;if(i!==active){if(frame)frame.remove();active=i;pages.forEach((p,j)=>p.hidden=j!==i);const section=pages[i];frame=document.createElement('iframe');frame.setAttribute('sandbox','allow-scripts');frame.title=section.dataset.title;frame.addEventListener('load',send);frame.srcdoc=section.querySelector('template').content.textContent;section.append(frame);document.querySelectorAll('nav a').forEach((a,j)=>a.setAttribute('aria-current',j===i?'page':'false'));document.getElementById('page-position').textContent=`${i+1} / ${pages.length}`;}else send();};
window.addEventListener('message',e=>{if(!frame||e.source!==frame.contentWindow||!e.data||e.data.type!=='wf:navigate'||typeof e.data.route!=='string')return;const route=e.data.route;if(!/^#page-\d+(?:\/[^\s]*)?$/.test(route)||route.length>4096)return;const i=Number(route.match(/^#page-(\d+)/)[1]);if(i<1||i>pages.length)return;if(location.hash===route)render();else location.hash=route;});
window.addEventListener('hashchange',render);window.addEventListener('popstate',render);render();
})();'''

def script_hash(script):
    return "'sha256-"+base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()+"'"

def reader(pages, aliases=None, *, report=None):
    """A single offline document with a trusted, hash-pinned navigation bridge."""
    from bs4 import BeautifulSoup
    from urllib.parse import quote
    index={page_key(s['url']):i for i,(_,s) in enumerate(pages,1)}
    for key,value in (aliases or {}).items():
        if value in index: index[key]=index[value]
    menu=[]; sections=[]; linked=0; unresolved=[]; total_links=0
    for i,(html,stats) in enumerate(pages,1):
        title=escape(stats.get('title') or stats['url'],quote=True)
        soup=BeautifulSoup(html,'html.parser')
        if not soup.html: soup=BeautifulSoup('<html><head></head><body>'+str(soup)+'</body></html>','html.parser')
        if not soup.head: soup.html.insert(0,soup.new_tag('head'))
        if not soup.body: soup.html.append(soup.new_tag('body'))
        for tag in soup.select('[data-wf-target]'):
            raw=tag.attrs.pop('data-wf-target'); target=content_target(stats['url'],raw)
            if not target: continue
            total_links+=1; key,frag=urldefrag(target); dest=index.get(page_key(key))
            if dest:
                route=f'#page-{dest}'+('/'+quote(frag,safe='%') if frag else '')
                tag['data-wf-route']=route
                if tag.name=='a': tag['href']='#'
                else:
                    tag.attrs.pop('disabled',None);tag['role']='link';tag['tabindex']='0'
                linked+=1
            else:
                tag.attrs.pop('href',None);tag['aria-disabled']='true';tag['title']='Not included in this archive';unresolved.append(target)
        # The only executable script is this fixed bridge; no original website code.
        for old in soup.find_all('script'): old.decompose()
        for meta in soup.select('meta[http-equiv]'):
            if meta.get('http-equiv','').lower()=='content-security-policy': meta.decompose()
        meta=soup.new_tag('meta');meta['http-equiv']='Content-Security-Policy';meta['content']=CSP+'; script-src '+script_hash(BRIDGE);soup.head.insert(0,meta)
        script=soup.new_tag('script');script.string=BRIDGE;soup.body.append(script)
        embedded=escape('<!doctype html>'+str(soup.html),quote=False)
        menu.append(f'<a href="#page-{i}">{i:02} · {title}</a>')
        sections.append(f'<section id="page-{i}" data-title="{title}" hidden><template>{embedded}</template></section>')
    if report is not None: report.update(navigation_links=total_links,navigation_resolved=linked,navigation_unresolved=total_links-linked,uncaptured_links=sorted(set(unresolved))[:100])
    policy="default-src 'none'; style-src 'unsafe-inline' data:; img-src data:; font-src data:; media-src data:; frame-src 'self'; form-action 'none'; base-uri 'none'; script-src "+script_hash(BRIDGE)+' '+script_hash(CONTROLLER)
    return '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="'''+policy+'''"><title>Webfreeze · Offline site</title><style>*{box-sizing:border-box}body{margin:0;background:#f7f7f2;color:#232720;font:13px system-ui,sans-serif;display:flex;flex-direction:column;height:100dvh}header{display:flex;align-items:center;gap:12px;padding:8px 14px;border-bottom:1px solid #d5d8ce}header b{font:18px Georgia,serif}header span{color:#656b61}details{position:relative;margin-left:auto}summary{cursor:pointer}nav{position:absolute;right:0;top:24px;z-index:9;background:#f7f7f2;border:1px solid #d5d8ce;max-height:60vh;overflow:auto;width:min(320px,80vw);padding:8px}nav a{display:block;color:#265b47;text-decoration:none;padding:8px}nav a[aria-current=page]{background:#e5ebe2}main{flex:1;min-height:0}section,iframe{width:100%;height:100%;border:0}iframe{display:block;background:white}section[hidden]{display:none}</style></head><body><header><b>webfreeze.</b><span>Offline archive</span><span id="page-position"></span><details><summary>Saved pages</summary><nav aria-label="Saved pages">'''+''.join(menu)+'''</nav></details></header><main>'''+''.join(sections)+'''</main><noscript>This offline site needs JavaScript enabled for its local navigation controller.</noscript><script>'''+CONTROLLER+'''</script></body></html>'''


def collect(url, width=1440, visual=True, limit=12, deep=True):
    public_url(url)
    limit=max(1,min(MAX_PAGES,int(limit)))
    queue=deque([page_key(url)]); seen=set(); pages=[]; errors=[]; total=0; started=time.monotonic(); root=None; aliases={}
    while queue and len(pages)<limit and len(seen)<limit*3:
        if time.monotonic()-started>MAX_COLLECTION_SECONDS: break
        target=queue.popleft()
        if target in seen: continue
        seen.add(target)
        try:
            html,stats=capture(target,width,visual and not pages,deep=deep,allowed_origin=root,resource_budget=min(40*1024*1024,max(1,(MAX_COLLECTION_BYTES-total)*3//5)))
            if root is None: root=origin(stats['url'])
            if origin(stats['url'])!=root: raise ValueError('Navigation left the collection origin.')
            aliases[page_key(target)]=page_key(stats['url'])
            if any(page_key(p[1]['url'])==page_key(stats['url']) for p in pages): continue
            size=len(html.encode())
            if total+size>MAX_COLLECTION_BYTES: raise ValueError('Collection size budget reached.')
            pages.append((html,stats)); total+=size
            for link in candidates(stats['url'],stats.pop('links',[])):
                if link not in seen and link not in queue and len(queue)<limit*4: queue.append(link)
        except Exception as e:
            if not pages: raise
            errors.append({'url':target,'error':str(e)[:200]})
    if not pages: raise ValueError('No pages were archived.')
    navigation={}
    html=reader(pages,aliases,report=navigation)
    first=pages[0][1]
    stats={**first,**navigation,'mode':'collection','pages':[{'url':s['url'],'title':s['title'],'bytes':s['bytes'],'missing':s['missing'],'embedded':s['embedded']} for _,s in pages], 'page_count':len(pages),'page_limit':limit,'errors':errors,'bytes':len(html.encode()),'embedded':sum(s['embedded'] for _,s in pages),'missing':sum(s['missing'] for _,s in pages),'seconds':round(time.monotonic()-started,2),'visual_scope':'First captured page only','remaining_candidates':len(queue)}
    stats['sha256']=hashlib.sha256(html.encode()).hexdigest()
    return html,stats,pages[0][0]


def report_only(stats):
    result={k:v for k,v in stats.items() if k!='links'}
    if isinstance(result.get('visual'),dict):
        result['visual']={k:v for k,v in result['visual'].items() if k not in ('original','archive','diff')}
    return result


def archive_zip(html,stats):
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr('index.html',html)
        z.writestr('capture.json',json.dumps(report_only(stats),indent=2,ensure_ascii=False))
    return out.getvalue()
