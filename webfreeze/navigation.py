"""Conservative, same-origin content navigation. Never replay site scripts."""
from urllib.parse import urlsplit, urljoin, urldefrag

BLOCKED = frozenset('login signin sign-in signup sign-up register logout signout account checkout cart admin delete remove unsubscribe auth oauth password reset-password payment payments session settings billing purchase'.split())
FILES = ('.zip','.pdf','.exe','.dmg','.mp4','.png','.jpg','.jpeg','.svg','.webp','.gif','.xml','.rss')

def origin(url):
    p = urlsplit(url)
    return p.scheme, p.hostname, p.port or (443 if p.scheme == 'https' else 80)

def content_target(base, ref):
    from urllib.parse import unquote
    try:
        if not isinstance(ref,str) or not ref.strip() or len(ref)>2048 or any(ord(c)<32 for c in ref) or '\\' in ref: return None
        absolute = urljoin(base,ref)
        p = urlsplit(absolute)
        if p.scheme not in ('http','https') or not p.hostname or p.username or p.password or p.query or origin(absolute)!=origin(base): return None
        path = unquote(p.path).lower()
        if any(part in BLOCKED for part in path.split('/')) or path.endswith(FILES): return None
        # Normalize empty root paths, but never merge distinct trailing slash routes.
        return p._replace(path=p.path or '/').geturl()
    except (ValueError,UnicodeError): return None

def page_key(url):
    p=urlsplit(urldefrag(url)[0]); return p._replace(path=p.path or '/').geturl()
