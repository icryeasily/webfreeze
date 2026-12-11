"""Local, read-only snapshot engine. No server-side source or active scripts."""
import base64, ipaddress, os, re, socket, time, hashlib
from urllib.parse import urljoin, urlsplit, urldefrag
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, Error
from .visual import audit
from .navigation import content_target

MAX_RESOURCE = 8 * 1024 * 1024
MAX_TOTAL = 40 * 1024 * 1024
MAX_INLINE = 56 * 1024 * 1024
MAX_CSS = 4 * 1024 * 1024
CSP = "default-src 'none'; img-src data:; style-src 'unsafe-inline' data:; font-src data:; media-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'; frame-src 'none'; object-src 'none'"
URL_RE = re.compile(r'''url\(\s*(?:"([^"\n]*)"|'([^'\n]*)'|([^\s)]*))\s*\)''', re.I)
IMPORT_RE = re.compile(r'''@import\s+(?:url\(\s*(?:"([^"]*)"|'([^']*)'|([^\s)]*))\s*\)|"([^"]*)"|'([^']*)')\s*([^;]*);''', re.I)

def public_url(url):
    p = urlsplit(url)
    if p.scheme not in ('http','https') or not p.hostname or p.username or p.password or p.port not in (None,80,443):
        raise ValueError('Use a public HTTP(S) URL without credentials or custom ports.')
    host = p.hostname.rstrip('.').lower()
    if host in ('localhost','localhost.localdomain') or host.endswith(('.local','.internal','.localhost')):
        raise ValueError('Private network addresses are not supported.')
    try:
        ips = {ipaddress.ip_address(a[4][0].split('%')[0]) for a in socket.getaddrinfo(host, p.port or (443 if p.scheme=='https' else 80), type=socket.SOCK_STREAM)}
    except (OSError,ValueError) as e:
        raise ValueError('Could not resolve public host.') from e
    if not ips or any(not ip.is_global for ip in ips):
        raise ValueError('Private or reserved network addresses are not supported.')
    return url

def safe_style(text):
    return re.sub(r'</style', lambda m: '<\\/style', text, flags=re.I)

def data_uri(data, mime):
    return 'data:' + mime + ';base64,' + base64.b64encode(data).decode('ascii')

def build_archive(html, url, assets):
    soup = BeautifulSoup(html, 'html.parser')
    if not soup.html:
        soup = BeautifulSoup('<html><head></head><body>'+str(soup)+'</body></html>', 'html.parser')
    if not soup.head:
        soup.html.insert(0,soup.new_tag('head'))
    if not soup.body:
        soup.html.append(soup.new_tag('body'))
    base = urljoin(url, soup.base.get('href','')) if soup.base else url
    if soup.select_one('input[type="password" i]'):
        raise ValueError('Pages containing password fields are not archived. Choose a public content page.')
    missing=set(); used=set(); omitted=set(); inline_size=0; css_size=0; encoded={}
    def lookup(ref, parent):
        absolute=urldefrag(urljoin(parent,ref))[0]
        if absolute in assets: used.add(absolute); return assets[absolute]
        if absolute.startswith(('http://','https://')): missing.add(absolute)
        return None
    def embed(ref,parent):
        nonlocal inline_size
        if ref.startswith('#'): return ref
        if ref.lower().startswith(('data:image/','data:font/','data:audio/','data:video/','data:application/font','data:application/octet-stream')): return ref
        a=lookup(ref,parent)
        if a and a[1].startswith(('image/','font/','audio/','video/','application/font','application/vnd.ms-fontobject','application/octet-stream','application/x-font')):
            key=urldefrag(urljoin(parent,ref))[0]
            estimated=(len(a[0])+2)//3*4+len(a[1])+20
            if inline_size+estimated>MAX_INLINE:
                omitted.add(key); return 'data:,'
            inline_size+=estimated
            if key not in encoded: encoded[key]=data_uri(*a)
            return encoded[key]
        return 'data:,'
    def css(text,parent,depth=0):
        nonlocal css_size
        if depth>5 or css_size+len(text)>MAX_CSS:
            omitted.add(parent); return ''
        css_size+=len(text)
        def imp(m):
            ref=next((v for v in m.groups()[:5] if v is not None),'')
            a=lookup(ref,parent)
            if not a: return ''
            inner=css(a[0].decode('utf-8','replace'),urljoin(parent,ref),depth+1)
            media=m.group(6).strip()
            return '@media '+media+'{'+inner+'}' if media and re.fullmatch(r'[\w\s():.,/-]+',media) else inner if not media else ''
        text=IMPORT_RE.sub(imp,text)
        return URL_RE.sub(lambda m: 'url("'+embed(next(v for v in m.groups() if v is not None),parent).replace('"','%22')+'")',text)
    for tag in list(soup.find_all(['script','iframe','frame','frameset','object','embed','base','portal','fencedframe','noscript','template','foreignobject','animate','set','animatetransform','animatemotion'])):
        if tag.parent: tag.decompose()
    for tag in list(soup.find_all('meta')):
        if tag.get('http-equiv') or tag.get('name','').lower() in ('referrer','csrf-token'): tag.decompose()
    inline_styles=list(soup.find_all('style'))
    for tag in list(soup.find_all('link')):
        if 'stylesheet' in tag.get('rel',[]) and tag.get('href'):
            a=lookup(tag['href'],base)
            if a:
                st=soup.new_tag('style'); st.string=safe_style(css(a[0].decode('utf-8','replace'),urljoin(base,tag['href']))); tag.replace_with(st); continue
        tag.decompose()
    for tag in inline_styles:
        tag.string=safe_style(css(str(tag.string or ''),base))
    for tag in list(soup.find_all(['form'])):
        # Keep visible content, but remove the submission mechanism.
        tag.name='div'; tag.attrs={k:v for k,v in tag.attrs.items() if k in ('class','id','style')}
    for tag in soup.find_all(['input','textarea','select','button']):
        tag['disabled']='disabled'
        for k in ('value','name','form','formaction','autofocus'): tag.attrs.pop(k,None)
        if tag.name=='textarea': tag.clear()
    for tag in soup.find_all(True):
        # Only the sanitizer may create navigation metadata.
        for key in list(tag.attrs):
            if key.lower().startswith('data-wf-'): del tag.attrs[key]
        if tag.name == 'a' or tag.get('role') == 'link':
            raw = tag.get('href') or tag.get('data-href') or tag.get('data-url')
            target = content_target(url, urljoin(base,raw)) if isinstance(raw,str) and raw else None
            if target: tag['data-wf-target']=target
        for attr in list(tag.attrs):
            low=attr.lower()
            if low.startswith('on') or low in ('srcdoc','ping','action','formaction','autoplay','srcset','integrity','nonce','download','target','contenteditable','background','data','manifest','attributionsrc'):
                del tag.attrs[attr]
        if tag.has_attr('style'): tag['style']=css(str(tag['style']),base)
        for attr in ('src','poster'):
            if tag.has_attr(attr): tag[attr]=embed(str(tag[attr]),base)
        for attr in ('href','xlink:href'):
            if tag.has_attr(attr):
                val=str(tag[attr]);
                if val.startswith('#') and tag.name=='a': continue
                if val.startswith('#') and tag.name in ('image','use'): continue
                if tag.name in ('image','use'): tag[attr]=embed(val,base)
                else: del tag.attrs[attr]
    meta=soup.new_tag('meta'); meta['http-equiv']='Content-Security-Policy'; meta['content']=CSP
    soup.head.insert(0,meta)
    charset=soup.new_tag('meta',charset='utf-8'); soup.head.insert(0,charset)
    banner=soup.new_tag('div'); banner['style']='all:initial!important;display:block!important;position:fixed!important;bottom:0!important;left:0!important;right:0!important;z-index:2147483647!important;pointer-events:none!important;background:#222!important;color:#fff!important;padding:10px 16px!important;font:12px/1.5 monospace!important;overflow-wrap:anywhere!important;'
    banner.string='WEBFREEZE · Offline archive · Not the live website · '+urlsplit(url).hostname
    soup.body.insert(0,banner)
    return '<!DOCTYPE html>\n'+str(soup.html), {'embedded':len(used-omitted),'missing':len(missing|omitted),'missing_urls':sorted(missing|omitted)[:20],'budget_omissions':len(omitted)}

DYNAMIC_SNAPSHOT = r"""() => {
    let canvas=0, stylesheets=0, budget=4*1024*1024;
    for(const node of document.querySelectorAll('canvas')) {
        if(node.width*node.height>4000000) continue;
        try {
            const png=node.toDataURL('image/png');
            if(!png.startsWith('data:image/png')||png.length>budget) continue;
            const image=document.createElement('img');
            for(const a of node.attributes) image.setAttribute(a.name,a.value);
            image.src=png;image.width=node.width;image.height=node.height;
            image.style.cssText=node.style.cssText;
            const box=node.getBoundingClientRect();image.style.width=box.width+'px';image.style.height=box.height+'px';
            node.replaceWith(image);budget-=png.length;canvas++;
        }catch(e){}
    }
    for(const sheet of document.styleSheets) {
        if(!sheet.ownerNode||sheet.ownerNode.tagName!=='STYLE') continue;
        try {const css=[...sheet.cssRules].map(r=>r.cssText).join('\n');
            if(css.length<=budget){sheet.ownerNode.textContent=css;budget-=css.length;stylesheets++;}
        }catch(e){}
    }
    for(const sheet of document.adoptedStyleSheets||[]) {
        try {const css=[...sheet.cssRules].map(r=>r.cssText).join('\n');
            if(css.length<=budget){const style=document.createElement('style');style.textContent=css;document.head.append(style);budget-=css.length;stylesheets++;}
        }catch(e){}
    }
    return {canvas,stylesheets};
}"""

def capture(url, width=1440, visual=True, *, deep=True, allowed_origin=None, resource_budget=MAX_TOTAL):
    public_url(url)
    width=max(375,min(1920,int(width)))
    started=time.monotonic(); assets={}; total=0; blocked=0; checks={}; pending=[]; requests=0
    resource_budget=max(1,min(MAX_TOTAL,int(resource_budget)))
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True, executable_path=os.environ.get("WEBFREEZE_CHROMIUM") or None, chromium_sandbox=(not hasattr(os,"geteuid") or os.geteuid()!=0))
        try:
            context=browser.new_context(viewport={'width':width,'height':900}, device_scale_factor=1, accept_downloads=False,service_workers='block',permissions=[])
            def route_handler(route):
                nonlocal blocked, requests
                requests+=1
                req=route.request; p=urlsplit(req.url)
                if requests>900 or time.monotonic()-started>60 or (allowed_origin and req.is_navigation_request() and (p.scheme,p.hostname,p.port or (443 if p.scheme=='https' else 80))!=allowed_origin):
                    blocked+=1; route.abort(); return
                if req.method not in ('GET','HEAD') or p.scheme not in ('http','https'):
                    blocked+=1; route.abort(); return
                key=(p.scheme,p.netloc)
                if key not in checks:
                    try: public_url(req.url); checks[key]=True
                    except (ValueError,OSError): checks[key]=False
                if not checks[key] or len(pending)>400:
                    blocked+=1; route.abort(); return
                route.continue_()
            context.route('**/*',route_handler)
            if hasattr(context,'route_web_socket'): context.route_web_socket('**/*',lambda ws:ws.close())
            page=context.new_page()
            context.on('page',lambda p: p.close() if p!=page else None)
            page.on('response',lambda r: pending.append(r) if r.request.resource_type in ('stylesheet','image','font','media') else None)
            response=page.goto(url,wait_until='domcontentloaded',timeout=25000)
            if response and response.status>=400: raise ValueError(f'The website returned HTTP {response.status}.')
            try: page.wait_for_load_state('networkidle',timeout=4000)
            except Error: pass
            if page.locator('input[type=password]').count(): raise ValueError('Login/password pages are not supported.')
            page.evaluate('''async (deep) => {if(deep){for(let i=0;i<16;i++){const y=scrollY;window.scrollBy(0,Math.max(500,innerHeight));await new Promise(r=>setTimeout(r,170));if(scrollY===y)break;}}window.scrollTo(0,0);await Promise.race([document.fonts.ready,new Promise(r=>setTimeout(r,1500))]);}''',deep)
            page.wait_for_timeout(350)
            page.evaluate('''() => {for(const i of document.images){if(i.currentSrc)i.setAttribute('src',i.currentSrc); i.removeAttribute('srcset');} for(const s of document.querySelectorAll('picture source'))s.remove();}''')
            links=page.locator('a[href], a[data-href], [role=link][data-href], [role=link][data-url]').evaluate_all('''nodes=>nodes.slice(0,1000).map(n=>{try{return new URL(n.getAttribute('href')||n.dataset.href||n.dataset.url,document.baseURI).href}catch{return null}}).filter(Boolean)''')
            original=None; visual_error=None
            if visual:
                try: original=page.screenshot(animations='disabled',timeout=10000)
                except Error as e: visual_error=str(e)[:200]
            dynamic=page.evaluate(DYNAMIC_SNAPSHOT) if deep else {'canvas':0,'stylesheets':0}
            html=page.content(); final_url=public_url(page.url)
            if len(html.encode())>16*1024*1024: raise ValueError('Rendered document exceeds the 16 MB limit.')
            for r in pending[:400]:
                if total>=resource_budget or time.monotonic()-started>55: break
                try:
                    h=r.headers; mime=h.get('content-type','').split(';')[0].lower().strip()
                    if not mime.startswith(('image/','font/','audio/','video/','text/css','application/font','application/vnd.ms-fontobject','application/octet-stream','application/x-font')): continue
                    if int(h.get('content-length','0') or 0)>MAX_RESOURCE: continue
                    b=r.body()
                    if len(b)>MAX_RESOURCE or total+len(b)>resource_budget: continue
                    key=urldefrag(r.url)[0]
                    if key not in assets:
                        assets[key]=(b,mime); total+=len(b)
                    previous=r.request.redirected_from
                    while previous:
                        assets.setdefault(urldefrag(previous.url)[0],assets[key]); previous=previous.redirected_from
                except (Error,ValueError): continue
            result,stats=build_archive(html,final_url,assets)
            if visual:
                try:
                    stats['visual']=audit(browser,original,result,width) if original else {'status':'unavailable','reason':visual_error or 'Original screenshot unavailable'}
                except Exception as e:
                    stats['visual']={'status':'unavailable','reason':str(e)[:200]}
            stats.update(sha256=hashlib.sha256(result.encode()).hexdigest(),links=links,dynamic=dynamic,requests=requests,url=final_url,title=page.title(),bytes=len(result.encode()),seconds=round(time.monotonic()-started,2),blocked=blocked,width=width)
            return result,stats
        finally: browser.close()
